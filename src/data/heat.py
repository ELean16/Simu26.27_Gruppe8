"""Wärmebedarf (Raumwärme + Trinkwarmwasser) und temperaturabhängiger COP der Luft-WP.

Jahreswerte: TABULA/IWU (2015) EFH_J, Ist-Zustand – Nutzwärme Heizung 89,0 kWh/(m²a) und
Warmwasser 11,0 kWh/(m²a) bei 146,5 m² beheizter Wohnfläche.
Stundenverlauf: BDEW-Gas-SLP (SigLinDe) über demandlib mit den Außentemperaturen 2025.
demandlib rechnet auf einem Kalenderjahr in Normalzeit; wir verwenden MEZ (UTC+1) ohne
Zeitumstellung und verschieben danach auf UTC.

COP: Ruhnau et al. (2019), Scientific Data 6:189 (When2Heat):
    COP = 0,85 · (6,08 − 0,09·ΔT + 0,0005·ΔT²),  ΔT = max(T_Senke − T_Luft, 15 K)
    T_Senke Fußbodenheizung = 30 °C − 0,5·T_Luft,  Warmwasser = 50 °C.
Ein gemeinsamer COP je Stunde wird mit den Wärmeanteilen gewichtet (harmonisches Mittel):
    COP_mix = Q_ges / (Q_RH / COP_RH + Q_WW / COP_WW).
"""
from __future__ import annotations

import holidays
import numpy as np
import pandas as pd
from demandlib import bdew

from src.config import PROCESSED_DIR, load_config, param, year_index
from src.data.weather import get_weather


def annual_heat_demand(cfg: dict) -> tuple[float, float]:
    """Jahresnutzwärme (Raumwärme, Warmwasser) in kWh/a aus TABULA."""
    area = param(cfg, "building", "heated_area")
    return area * param(cfg, "building", "q_heating_need"), area * param(cfg, "building", "q_dhw_need")


def _demandlib_profile(temp_cet: pd.Series, annual: float, cfg: dict, year: int, **flags) -> pd.Series:
    hol = holidays.Germany(subdiv=param(cfg, "household", "holidays_state"), years=year)
    profile = bdew.HeatBuilding(
        temp_cet.index,
        holidays={pd.Timestamp(d): n for d, n in hol.items()},
        temperature=temp_cet,
        shlp_type=param(cfg, "building", "demandlib_shlp_type"),
        building_class=param(cfg, "building", "demandlib_building_class"),
        wind_class=param(cfg, "building", "demandlib_wind_class"),
        annual_heat_demand=annual,
        name="EFH_J",
        **flags,
    ).get_bdew_profile()
    return profile / profile.sum() * annual


def heat_demand(year: int, cfg: dict) -> pd.DataFrame:
    """Stündliche Wärmelast in kW_th, getrennt nach Raumwärme und Warmwasser (UTC)."""
    temp_utc = get_weather(year, cfg)["temp_air"]
    idx_cet = pd.date_range(f"{year}-01-01", periods=len(temp_utc), freq="h")  # naive MEZ
    temp_cet = pd.Series((temp_utc.shift(-1).ffill()).to_numpy(), index=idx_cet)  # UTC+1
    q_sh, q_dhw = annual_heat_demand(cfg)
    sh = _demandlib_profile(temp_cet, q_sh, cfg, year, ww_incl=False)
    dhw = _demandlib_profile(temp_cet, q_dhw, cfg, year, ww_only=True)
    df = pd.DataFrame({"space_heating_kw": sh.to_numpy(), "dhw_kw": dhw.to_numpy()})
    df.index = year_index(year)
    df = df.shift(-1).ffill()  # MEZ -> UTC (Werte eine Stunde früher in UTC)
    df = df / df.sum() * pd.Series({"space_heating_kw": q_sh, "dhw_kw": q_dhw})
    df["heat_kw"] = df["space_heating_kw"] + df["dhw_kw"]
    return df


def cop_curve(delta_t: np.ndarray | pd.Series, cfg: dict) -> np.ndarray | pd.Series:
    """COP nach Ruhnau et al. (2019) inkl. Korrekturfaktor und Mindest-ΔT."""
    a, b, c = param(cfg, "heat_pump", "cop_coefficients")
    dt = np.maximum(delta_t, param(cfg, "heat_pump", "min_delta_t"))
    return param(cfg, "heat_pump", "cop_correction_factor") * (a + b * dt + c * dt**2)


def sink_temperature_space_heating(t_amb: pd.Series, cfg: dict) -> pd.Series:
    curve = param(cfg, "heat_pump", "heating_curve")
    a, b = param(cfg, "heat_pump", f"heating_curve_{curve}")
    return a + b * t_amb


def cop_series(year: int, cfg: dict, heat: pd.DataFrame) -> pd.DataFrame:
    """COP für Raumwärme, Warmwasser und gewichteten Mix je Stunde."""
    t_amb = get_weather(year, cfg)["temp_air"]
    cop_sh = cop_curve(sink_temperature_space_heating(t_amb, cfg) - t_amb, cfg)
    cop_dhw = cop_curve(param(cfg, "heat_pump", "dhw_sink_temperature") - t_amb, cfg)
    denom = heat["space_heating_kw"] / cop_sh + heat["dhw_kw"] / cop_dhw
    cop_mix = (heat["heat_kw"] / denom).where(heat["heat_kw"] > 0, cop_sh)
    return pd.DataFrame({"cop_space_heating": cop_sh, "cop_dhw": cop_dhw, "cop_mix": cop_mix})


def heat_pump_electric_rating(cfg: dict) -> float:
    """Elektrische Nennaufnahme aus thermischer Nennleistung am Nennpunkt A2/W35 (kW_el).

    Die thermische Maximalleistung ist damit temperaturabhängig: P_th,max(t) = P_el,nom · COP(t).
    """
    dt = param(cfg, "heat_pump", "rating_point_sink") - param(cfg, "heat_pump", "rating_point_ambient")
    return param(cfg, "heat_pump", "p_th_nom") / float(cop_curve(np.array(dt), cfg))


def get_heat(year: int, cfg: dict | None = None) -> pd.DataFrame:
    """Wärmelast und COP-Zeitreihen (Cache in data/processed)."""
    cfg = cfg or load_config()
    out = PROCESSED_DIR / f"heat_cop_{year}.csv"
    if out.exists():
        return pd.read_csv(out, index_col=0, parse_dates=True)
    heat = heat_demand(year, cfg)
    df = pd.concat([heat, cop_series(year, cfg, heat)], axis=1)
    if df.isna().any().any() or len(df) != 8760:
        raise ValueError("Wärme-/COP-Zeitreihe unvollständig")
    df.to_csv(out)
    return df


if __name__ == "__main__":
    config = load_config()
    h = get_heat(2025, config)
    q_sh, q_dhw = annual_heat_demand(config)
    print(f"TABULA: Raumwärme {q_sh:.0f} kWh, Warmwasser {q_dhw:.0f} kWh")
    print("Summen:", h[["space_heating_kw", "dhw_kw", "heat_kw"]].sum().round(0).to_dict())
    print("Spitze Wärmelast:", round(h["heat_kw"].max(), 2), "kW")
    print("COP_mix min/mittel/max:", *(round(float(v), 2) for v in (h["cop_mix"].min(), h["cop_mix"].mean(), h["cop_mix"].max())))
    print("Arbeitszahl (lastgewichtet):", round(h["heat_kw"].sum() / (h["heat_kw"] / h["cop_mix"]).sum(), 2))
    p_el = heat_pump_electric_rating(config)
    print("P_el,nom =", round(p_el, 3), "kW; P_th,max min =", round((p_el * h["cop_mix"]).min(), 2), "kW")
    print("Stunden Last > P_th,max:", int((h["heat_kw"] > p_el * h["cop_mix"]).sum()))
