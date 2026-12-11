"""Wetterdaten (ERA5) über die Open-Meteo Historical Weather API.

Lizenz: CC BY 4.0 (Open-Meteo, Copernicus/ECMWF ERA5). Kein API-Key nötig.
Open-Meteo liefert Strahlungswerte als Mittel der *vorangehenden* Stunde mit dem
Zeitstempel am Stundenende. Wir verschieben den Index um -1 h, sodass jeder Wert
mit dem Stundenanfang indiziert ist (Konvention aller Zeitreihen in diesem Projekt).
Temperatur ist ein Momentanwert; sie wird mit demselben Versatz behandelt (Fehler
< 1 h, für Stundenmodell vernachlässigbar).
"""
from __future__ import annotations

import pandas as pd
import requests

from src.config import PROCESSED_DIR, RAW_DIR, load_config, param, year_index

API_URL = "https://archive-api.open-meteo.com/v1/archive"
VARIABLES = ["temperature_2m", "shortwave_radiation", "diffuse_radiation", "direct_radiation", "wind_speed_10m"]


def download_weather(year: int, cfg: dict) -> pd.DataFrame:
    """Lädt stündliche ERA5-Daten für Köln und speichert die Rohantwort als CSV."""
    raw_file = RAW_DIR / f"openmeteo_era5_koeln_{year}.csv"
    if raw_file.exists():
        return pd.read_csv(raw_file, index_col=0, parse_dates=True)
    query = {
        "latitude": param(cfg, "meta", "location", "latitude"),
        "longitude": param(cfg, "meta", "location", "longitude"),
        # einen Tag davor/danach, damit nach der Verschiebung das Jahr vollständig ist
        "start_date": f"{year - 1}-12-31",
        "end_date": f"{year + 1}-01-01",
        "hourly": ",".join(VARIABLES),
        "models": cfg["weather"]["model"],
        "timezone": "UTC",
    }
    response = requests.get(API_URL, params=query, timeout=120)
    response.raise_for_status()
    hourly = response.json()["hourly"]
    df = pd.DataFrame(hourly).set_index("time")
    df.index = pd.to_datetime(df.index, utc=True)
    df.to_csv(raw_file)
    return df


def process_weather(raw: pd.DataFrame, year: int) -> pd.DataFrame:
    """Verschiebt auf Stundenanfang, schneidet auf das Jahr zu und prüft Vollständigkeit."""
    df = raw.copy()
    df.index = pd.to_datetime(df.index, utc=True) - pd.Timedelta(hours=1)
    df = df.reindex(year_index(year))
    if df.isna().any().any():
        n_missing = int(df.isna().sum().sum())
        df = df.interpolate(limit=3)
        if df.isna().any().any():
            raise ValueError(f"Wetterdaten {year}: {n_missing} fehlende Werte, nicht interpolierbar")
    df = df.rename(columns={
        "temperature_2m": "temp_air",
        "shortwave_radiation": "ghi",
        "diffuse_radiation": "dhi",
        "direct_radiation": "bhi",
        "wind_speed_10m": "wind_speed",
    })
    df["wind_speed"] = df["wind_speed"] / 3.6  # km/h -> m/s
    return df


def get_weather(year: int, cfg: dict | None = None) -> pd.DataFrame:
    """Gibt die aufbereiteten Wetterdaten zurück (Cache in data/processed)."""
    cfg = cfg or load_config()
    out = PROCESSED_DIR / f"weather_{year}.csv"
    if out.exists():
        return pd.read_csv(out, index_col=0, parse_dates=True)
    df = process_weather(download_weather(year, cfg), year)
    df.to_csv(out)
    return df


if __name__ == "__main__":
    for y in (2023, 2025):
        w = get_weather(y)
        print(y, len(w), "h, T_mittel =", round(w["temp_air"].mean(), 2), "°C, GHI =", round(w["ghi"].sum() / 1000), "kWh/m²")
