"""Day-Ahead-Preise (DE-LU) und EE-Anteil an der Last aus der Energy-Charts API.

Quelle: Fraunhofer ISE, Energy-Charts API (https://api.energy-charts.info),
Preise: Bundesnetzagentur | SMARD.de, Lizenz CC BY 4.0.
Seit 01.10.2025 gibt es viertelstündliche Day-Ahead-Produkte; alle Werte werden auf
Stundenmittel (UTC, Stundenanfang) aggregiert.
"""
from __future__ import annotations

import time

import pandas as pd
import requests

from src.config import PROCESSED_DIR, RAW_DIR, load_config, param, year_index

API = "https://api.energy-charts.info"


def _month_ranges(year: int):
    starts = pd.date_range(f"{year}-01-01", f"{year}-12-01", freq="MS", tz="UTC")
    for s in starts:
        yield s, s + pd.offsets.MonthBegin(1)


def _get(endpoint: str, query: dict, retries: int = 6) -> dict:
    """GET mit Wartezeit und exponentiellem Back-off (API begrenzt die Anfragerate, HTTP 429)."""
    for attempt in range(retries):
        time.sleep(2)
        r = requests.get(f"{API}/{endpoint}", params=query, timeout=180)
        if r.status_code == 429:
            time.sleep(15 * 2**attempt)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"Energy-Charts: {endpoint} nach {retries} Versuchen weiter gedrosselt")


def download_day_ahead(year: int) -> pd.Series:
    """Day-Ahead-Preis in €/MWh in Originalauflösung (Rohdaten-CSV)."""
    raw_file = RAW_DIR / f"energycharts_dayahead_DE-LU_{year}.csv"
    if not raw_file.exists():
        js = _get("price", {"bzn": "DE-LU", "start": f"{year}-01-01T00:00Z", "end": f"{year + 1}-01-01T00:00Z"})
        pd.DataFrame({"unix_seconds": js["unix_seconds"], "price_eur_mwh": js["price"]}).to_csv(raw_file, index=False)
    df = pd.read_csv(raw_file)
    idx = pd.to_datetime(df["unix_seconds"], unit="s", utc=True)
    return pd.Series(df["price_eur_mwh"].to_numpy(), index=idx).sort_index()


def download_renewable_share(year: int) -> pd.Series:
    """EE-Anteil an der Last in % (öffentliche Nettostromerzeugung), Originalauflösung."""
    raw_file = RAW_DIR / f"energycharts_public_power_DE_{year}.csv"
    if not raw_file.exists():
        frames = []
        for start, end in _month_ranges(year):
            js = _get("public_power", {"country": "de", "start": start.strftime("%Y-%m-%dT%H:%MZ"),
                                       "end": end.strftime("%Y-%m-%dT%H:%MZ")})
            cols = {p["name"]: p["data"] for p in js["production_types"]}
            frame = pd.DataFrame(cols)
            frame.insert(0, "unix_seconds", js["unix_seconds"])
            frames.append(frame)
        pd.concat(frames).drop_duplicates("unix_seconds").to_csv(raw_file, index=False)
    df = pd.read_csv(raw_file)
    idx = pd.to_datetime(df["unix_seconds"], unit="s", utc=True)
    return pd.Series(df["Renewable share of load"].to_numpy(), index=idx).sort_index()


def to_hourly(series: pd.Series, year: int) -> pd.Series:
    """Stundenmittel auf dem Modellindex; kurze Lücken (≤ 3 h) werden interpoliert."""
    hourly = series.resample("h").mean().reindex(year_index(year))
    n_missing = int(hourly.isna().sum())
    hourly = hourly.interpolate(limit=3)
    if hourly.isna().any():
        raise ValueError(f"{n_missing} fehlende Stundenwerte, nicht interpolierbar")
    return hourly


def get_market(year: int, cfg: dict | None = None) -> pd.DataFrame:
    """Day-Ahead-Preis (€/kWh) und EE-Anteil (0–1) je Stunde (Cache)."""
    cfg = cfg or load_config()
    out = PROCESSED_DIR / f"market_{year}.csv"
    if out.exists():
        return pd.read_csv(out, index_col=0, parse_dates=True)
    df = pd.DataFrame({
        "day_ahead_eur_kwh": to_hourly(download_day_ahead(year), year) / 1000.0,
        "renewable_share": to_hourly(download_renewable_share(year), year) / 100.0,
    })
    df.to_csv(out)
    return df


def dynamic_tariff(day_ahead_eur_kwh: pd.Series, cfg: dict) -> pd.Series:
    """Brutto-Arbeitspreis eines dynamischen Tarifs in €/kWh (§ 41a EnWG).

    Preis = (Day-Ahead + Lieferantenaufschlag + Netzentgelt + Konzessionsabgabe
             + Umlagen + Stromsteuer) · (1 + MwSt)
    Grundpreise/Messstellenentgelte sind fix und beeinflussen den Einsatz nicht; sie bleiben
    außen vor (gilt identisch für den Festpreistarif-Vergleich der Δ-Werte).
    """
    d = cfg["prices"]["dynamic"]
    adders = sum(param(cfg, "prices", "dynamic", k) for k in
                 ("supplier_markup", "grid_fee", "concession_fee", "offshore_levy",
                  "special_grid_levy", "chp_levy", "electricity_tax"))
    return ((day_ahead_eur_kwh + adders) * (1 + d["vat"]["value"])).rename("dynamic_tariff_eur_kwh")


if __name__ == "__main__":
    config = load_config()
    m = get_market(2025, config)
    da = m["day_ahead_eur_kwh"]
    print("Stunden:", len(m), "| Mittel DA:", round(da.mean() * 1000, 2), "€/MWh")
    print("Stunden mit negativem DA-Preis:", int((da < 0).sum()), "(Referenz BNetzA/SMARD: 573)")
    print("Min/Max DA:", round(da.min() * 1000, 1), "/", round(da.max() * 1000, 1), "€/MWh")
    print("EE-Anteil Mittel:", round(m["renewable_share"].mean(), 3), "| 75%-Quantil:", round(m["renewable_share"].quantile(0.75), 3))
    dyn = dynamic_tariff(da, config)
    print("Dyn. Tarif Mittel:", round(dyn.mean() * 100, 2), "ct/kWh | Stunden < 0:", int((dyn < 0).sum()), "| Min:", round(dyn.min() * 100, 2))
