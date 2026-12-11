"""Haushaltsstrom (ohne WP) aus dem BDEW-Standardlastprofil H25.

Quelle: BDEW (2025), Repräsentative Profile H25/G25/L25/P25/S25, xlsx von
https://www.bdew.de/energie/standardlastprofile-strom/ (Abruf 2026-12-11).
Aufbau: 12 Monate × 3 Typtage (WT Werktag, SA Samstag, FT Sonn-/Feiertag) × 96 Viertelstunden,
normiert auf 1 Mio. kWh/a, entdynamisiert. Dynamisierung (BDEW, Blatt "Dynamisierung"):
    x = x0 · (-3,92e-10·t⁴ + 3,20e-7·t³ - 7,02e-5·t² + 2,10e-3·t + 1,24),  t = Tag des Jahres.
Die Profile gelten in gesetzlicher Zeit (MEZ/MESZ); jede UTC-Stunde wird über ihre Ortszeit
dem Profil zugeordnet (Umstellungstage dadurch automatisch korrekt, 8760 Werte).
Feiertage: NRW (python-holidays); 24.12. und 31.12. werden wie Samstage behandelt
(VDEW/BDEW-Konvention der Typtagzuordnung).
"""
from __future__ import annotations

import holidays
import numpy as np
import pandas as pd

from src.config import PROCESSED_DIR, RAW_DIR, load_config, param, year_index

PROFILE_FILE = RAW_DIR / "bdew_profile_2025.xlsx"
PROFILE_URL = ("https://www.bdew.de/media/documents/"
               "Kopie_von_Repr%C3%A4sentative_Profile_BDEW_H25_G25_L25_P25_S25_Ver%C3%B6ffentlichung.xlsx")
DYNAMIZATION = (-3.92e-10, 3.20e-7, -7.02e-5, 2.10e-3, 1.24)


def download_profile() -> None:
    """Lädt die BDEW-Profildatei, falls noch nicht vorhanden."""
    if PROFILE_FILE.exists():
        return
    import requests
    r = requests.get(PROFILE_URL, timeout=120)
    r.raise_for_status()
    PROFILE_FILE.write_bytes(r.content)


def read_h25() -> dict[tuple[int, str], np.ndarray]:
    """Liest H25 als Dict {(Monat, Typtag): 96 Viertelstundenwerte}."""
    sheet = pd.read_excel(PROFILE_FILE, sheet_name="H25", header=None)
    months = pd.to_datetime(sheet.iloc[2, 2:38]).dt.month.to_numpy()
    daytypes = sheet.iloc[3, 2:38].to_numpy()
    values = sheet.iloc[4:100, 2:38].to_numpy(dtype=float)
    return {(int(m), str(d)): values[:, i] for i, (m, d) in enumerate(zip(months, daytypes))}


def daytype(day: pd.Timestamp, holiday_dates: set) -> str:
    """BDEW-Typtag einer lokalen Kalenderdatums."""
    if day.date() in holiday_dates or day.weekday() == 6:
        return "FT"
    if day.weekday() == 5 or (day.month == 12 and day.day in (24, 31)):
        return "SA"
    return "WT"


def dynamization_factor(day_of_year: np.ndarray) -> np.ndarray:
    """BDEW-Dynamisierungsfaktor, auf 4 Nachkommastellen gerundet (BDEW-Empfehlung)."""
    a4, a3, a2, a1, a0 = DYNAMIZATION
    t = day_of_year.astype(float)
    return np.round(a4 * t**4 + a3 * t**3 + a2 * t**2 + a1 * t + a0, 4)


def household_profile(year: int, annual_kwh: float, state: str) -> pd.Series:
    """Stündlicher Haushaltsverbrauch in kW (= kWh/h), UTC-Stundenanfang."""
    download_profile()
    profile = read_h25()
    holiday_dates = set(holidays.Germany(subdiv=state, years=year).keys())
    idx_utc = pd.date_range(f"{year}-01-01", f"{year + 1}-01-01", freq="15min", tz="UTC", inclusive="left")
    local = idx_utc.tz_convert("Europe/Berlin")
    days = local.normalize()
    unique_days = pd.Index(days.unique())
    day_types = {d: daytype(d, holiday_dates) for d in unique_days}
    quarter = (local.hour * 4 + local.minute // 15).to_numpy()
    base = np.array([profile[(d.month, day_types[d])][q] for d, q in zip(days, quarter)])
    dyn = dynamization_factor(local.day_of_year.to_numpy())
    qh = pd.Series(base * dyn, index=idx_utc)  # kWh je Viertelstunde (Normierung 1 Mio kWh)
    hourly_kwh = qh.resample("h").sum()
    hourly_kwh = hourly_kwh / hourly_kwh.sum() * annual_kwh
    return hourly_kwh.reindex(year_index(year)).rename("household_kw")


def get_household_load(year: int, cfg: dict | None = None) -> pd.Series:
    """Aufbereitete Haushaltslast (Cache in data/processed)."""
    cfg = cfg or load_config()
    out = PROCESSED_DIR / f"household_load_{year}.csv"
    if out.exists():
        return pd.read_csv(out, index_col=0, parse_dates=True)["household_kw"]
    s = household_profile(year, param(cfg, "household", "annual_demand"), param(cfg, "household", "holidays_state"))
    if s.isna().any() or len(s) != 8760:
        raise ValueError("Haushaltsprofil unvollständig")
    s.to_frame().to_csv(out)
    return s


if __name__ == "__main__":
    load = get_household_load(2025)
    print("Summe", round(load.sum()), "kWh, Max", round(load.max(), 3), "kW, Min", round(load.min(), 3), "kW")
    print("Monatssummen:", load.resample("ME").sum().round(0).to_list())
