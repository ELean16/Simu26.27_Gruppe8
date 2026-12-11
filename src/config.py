"""Laden der Parameterdatei und gemeinsame Pfade.

Jeder Parameter in config.yaml ist ein Dict mit ``value``, ``unit`` und ``source``.
``param(cfg, "tcs", "eta_chem")`` liefert direkt den Zahlenwert.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config.yaml"
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
RESULTS_DIR = ROOT / "results"
FIGURES_DIR = RESULTS_DIR / "figures"


def load_config(path: Path = CONFIG_PATH) -> dict:
    """Liest config.yaml ein."""
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def param(cfg: dict, *keys: str) -> Any:
    """Gibt den ``value`` eines verschachtelten Parameters zurück."""
    node = cfg
    for key in keys:
        node = node[key]
    return node["value"] if isinstance(node, dict) and "value" in node else node


def year_index(year: int) -> pd.DatetimeIndex:
    """Stündlicher UTC-Index (Stundenanfang) für ein Kalenderjahr, 8760/8784 Werte."""
    return pd.date_range(f"{year}-01-01 00:00", f"{year}-12-31 23:00", freq="h", tz="UTC")


def ensure_dirs() -> None:
    """Legt die Ausgabeordner an."""
    for d in (RAW_DIR, PROCESSED_DIR, RESULTS_DIR, FIGURES_DIR):
        d.mkdir(parents=True, exist_ok=True)
