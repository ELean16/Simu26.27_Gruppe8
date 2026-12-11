"""PV-Erzeugung mit pvlib aus ERA5-Strahlung (Open-Meteo) und Validierung gegen PVGIS.

Kette: GHI/DHI (Stundenmittel) -> Sonnenstand zur Stundenmitte -> DNI -> Perez-Transposition
-> Einstrahlwinkelverluste (ASHRAE) -> Zelltemperatur (Faiman) -> PVWatts-DC
-> pauschale Systemverluste 14 % (wie PVGIS) -> Begrenzung auf Wechselrichterleistung.

PVGIS (SARAH-3) liefert nur Jahre bis 2023 – deshalb wird die Pipeline für 2023 gegen
PVGIS validiert und anschließend unverändert auf 2025 angewendet.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pvlib
import requests

from src.config import PROCESSED_DIR, RAW_DIR, load_config, param
from src.data.weather import get_weather

PVGIS_URL = "https://re.jrc.ec.europa.eu/api/v5_3/seriescalc"


def pv_capacity_factor(weather: pd.DataFrame, cfg: dict) -> pd.Series:
    """Spezifische PV-AC-Leistung in kW/kWp (= p_max_pu) je Stunde."""
    lat = param(cfg, "meta", "location", "latitude")
    lon = param(cfg, "meta", "location", "longitude")
    tilt = param(cfg, "pv", "tilt")
    azimuth = param(cfg, "pv", "azimuth")
    losses = param(cfg, "pv", "system_losses")
    gamma = param(cfg, "pv", "gamma_pdc")
    inverter_pu = param(cfg, "pv", "inverter_limit") / param(cfg, "pv", "p_nom")

    mid_hour = weather.index + pd.Timedelta(minutes=30)
    solpos = pvlib.solarposition.get_solarposition(mid_hour, lat, lon)
    solpos.index = weather.index
    cos_zen = np.cos(np.radians(solpos["apparent_zenith"])).clip(lower=0.0)
    ghi, dhi = weather["ghi"].clip(lower=0), weather["dhi"].clip(lower=0)
    dni = ((ghi - dhi) / cos_zen.where(cos_zen > 0.065)).fillna(0.0).clip(lower=0, upper=1100)

    dni_extra = pvlib.irradiance.get_extra_radiation(weather.index)
    airmass = pvlib.atmosphere.get_relative_airmass(solpos["apparent_zenith"])
    poa = pvlib.irradiance.get_total_irradiance(
        tilt, azimuth, solpos["apparent_zenith"], solpos["azimuth"],
        dni, ghi, dhi, dni_extra=dni_extra, airmass=airmass, model="perez",
    )
    aoi = pvlib.irradiance.aoi(tilt, azimuth, solpos["apparent_zenith"], solpos["azimuth"])
    iam = pvlib.iam.ashrae(aoi)
    poa_eff = (poa["poa_direct"] * iam + poa["poa_diffuse"]).fillna(0.0).clip(lower=0)

    t_cell = pvlib.temperature.faiman(poa["poa_global"].fillna(0), weather["temp_air"], weather["wind_speed"])
    p_dc = pvlib.pvsystem.pvwatts_dc(poa_eff, t_cell, pdc0=1.0, gamma_pdc=gamma)
    cf = (p_dc * (1 - losses)).clip(lower=0, upper=inverter_pu)
    return cf.rename("pv_cf")


def download_pvgis(year: int, cfg: dict) -> pd.Series:
    """PVGIS-Stundenwerte (SARAH-3) für 1 kWp, gleiche Ausrichtung und Verluste."""
    raw_file = RAW_DIR / f"pvgis_sarah3_koeln_{year}.csv"
    if not raw_file.exists():
        query = {
            "lat": param(cfg, "meta", "location", "latitude"),
            "lon": param(cfg, "meta", "location", "longitude"),
            "startyear": year, "endyear": year, "pvcalculation": 1, "peakpower": 1,
            "loss": param(cfg, "pv", "system_losses") * 100,
            "angle": param(cfg, "pv", "tilt"),
            "aspect": param(cfg, "pv", "azimuth") - 180,  # PVGIS: 0 = Süd
            "outputformat": "json",
        }
        r = requests.get(PVGIS_URL, params=query, timeout=180)
        r.raise_for_status()
        rows = r.json()["outputs"]["hourly"]
        df = pd.DataFrame(rows)
        df.to_csv(raw_file, index=False)
    df = pd.read_csv(raw_file)
    # PVGIS-Zeitstempel "YYYYMMDD:HHMM" in UTC, Minute (z. B. :10) = Mitte der Messung
    idx = pd.to_datetime(df["time"], format="%Y%m%d:%H%M", utc=True).dt.floor("h")
    return pd.Series(df["P"].to_numpy() / 1000.0, index=idx, name="pvgis_cf")  # W -> kW/kWp


def monthly_bias_factors(years: list[int], cfg: dict) -> pd.Series:
    """Monatliche Korrekturfaktoren PVGIS/pvlib (Summe über mehrere Jahre).

    ERA5 überschätzt die Globalstrahlung bei Bewölkung systematisch gegenüber
    satellitengestützten Daten (SARAH); die Faktoren gleichen diesen Bias aus.
    """
    own_sum = pd.Series(0.0, index=range(1, 13))
    ref_sum = pd.Series(0.0, index=range(1, 13))
    for y in years:
        own = pv_capacity_factor(get_weather(y, cfg), cfg)
        ref = download_pvgis(y, cfg).reindex(own.index).fillna(0.0)
        own_sum += own.groupby(own.index.month).sum()
        ref_sum += ref.groupby(ref.index.month).sum()
    return (ref_sum / own_sum).rename("faktor")


def apply_bias_correction(cf: pd.Series, factors: pd.Series, inverter_pu: float) -> pd.Series:
    """Skaliert jede Stunde mit dem Faktor ihres Monats und begrenzt auf den Wechselrichter."""
    return (cf * cf.index.month.map(factors).to_numpy()).clip(upper=inverter_pu).rename(cf.name)


def _compare(own: pd.Series, ref: pd.Series, label: str) -> dict:
    return {
        "variante": label,
        "ertrag_pvlib_kWh_per_kWp": round(float(own.sum()), 1),
        "ertrag_pvgis_kWh_per_kWp": round(float(ref.sum()), 1),
        "abweichung_prozent": round(float((own.sum() / ref.sum() - 1) * 100), 2),
        "korrelation_stundenwerte": round(float(own.corr(ref)), 4),
        "korrelation_tageswerte": round(float(own.resample("D").sum().corr(ref.resample("D").sum())), 4),
    }


def validate_against_pvgis(cfg: dict) -> pd.DataFrame:
    """Validierung: unkorrigiert und out-of-sample korrigiert (Faktoren ohne Prüfjahr)."""
    test_year = cfg["pv"]["bias_correction"]["test_year"]
    train_years = [y for y in cfg["pv"]["bias_correction"]["years"] if y != test_year]
    inverter_pu = param(cfg, "pv", "inverter_limit") / param(cfg, "pv", "p_nom")
    own = pv_capacity_factor(get_weather(test_year, cfg), cfg)
    ref = download_pvgis(test_year, cfg).reindex(own.index).fillna(0.0)
    corrected = apply_bias_correction(own, monthly_bias_factors(train_years, cfg), inverter_pu)
    rows = [
        _compare(own, ref, f"{test_year} unkorrigiert"),
        _compare(corrected, ref, f"{test_year} korrigiert (Faktoren {train_years[0]}–{train_years[-1]})"),
    ]
    return pd.DataFrame(rows)


def get_pv(year: int, cfg: dict | None = None) -> pd.Series:
    """Aufbereitete, bias-korrigierte PV-Zeitreihe (kW/kWp) für das Modelljahr."""
    cfg = cfg or load_config()
    out = PROCESSED_DIR / f"pv_cf_{year}.csv"
    if out.exists():
        return pd.read_csv(out, index_col=0, parse_dates=True)["pv_cf"]
    inverter_pu = param(cfg, "pv", "inverter_limit") / param(cfg, "pv", "p_nom")
    factors = monthly_bias_factors(cfg["pv"]["bias_correction"]["years"], cfg)
    factors.to_frame().to_csv(PROCESSED_DIR / "pv_bias_factors.csv")
    raw_cf = pv_capacity_factor(get_weather(year, cfg), cfg)
    cf = apply_bias_correction(raw_cf, factors, inverter_pu)
    pd.DataFrame({"pv_cf": cf, "pv_cf_unkorrigiert": raw_cf}).to_csv(out)
    validate_against_pvgis(cfg).to_csv(PROCESSED_DIR / "pv_validierung.csv", index=False)
    return cf


if __name__ == "__main__":
    config = load_config()
    print(validate_against_pvgis(config).to_string(index=False))
    pv = get_pv(2025, config)
    print("PV 2025 (korrigiert):", round(pv.sum(), 1), "kWh/kWp, Max", round(pv.max(), 3))
