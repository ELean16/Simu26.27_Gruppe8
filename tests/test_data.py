"""Plausibilität der aufbereiteten Eingangsdaten (8760 h, keine Lücken, Größenordnungen)."""
import pytest

from src.config import param
from src.data.heat import annual_heat_demand, heat_pump_electric_rating


def test_alle_zeitreihen_vollstaendig(inputs):
    for name, series in vars(inputs).items():
        assert len(series) == 8760, name
        assert not series.isna().any(), name
        assert series.index.is_monotonic_increasing and series.index.is_unique, name


def test_pv_ertrag_plausibel(inputs):
    """Spezifischer Ertrag Köln: typisch 900–1000 kWh/kWp; 2025 war ein sehr sonniges Jahr,
    daher Toleranz bis 1150 kWh/kWp (PVGIS-Referenz 2023: ~1020 kWh/kWp)."""
    specific_yield = inputs.pv_cf.sum()
    assert 900 <= specific_yield <= 1150
    assert 0 <= inputs.pv_cf.min() and inputs.pv_cf.max() <= 1.0


def test_haushaltsverbrauch_entspricht_vorgabe(inputs, cfg):
    assert inputs.household_kw.sum() == pytest.approx(param(cfg, "household", "annual_demand"), rel=1e-6)
    assert inputs.household_kw.min() > 0


def test_waermebedarf_entspricht_tabula(inputs, cfg):
    q_sh, q_dhw = annual_heat_demand(cfg)
    assert inputs.heat_kw.sum() == pytest.approx(q_sh + q_dhw, rel=1e-6)
    # Wärmelast muss stets von der WP gedeckt werden können (Auslegung)
    assert (inputs.heat_kw <= heat_pump_electric_rating(cfg) * inputs.cop + 1e-9).all()


def test_jahresarbeitszahl_plausibel(inputs):
    """Luft-WP im Neubau-EFH: Plausibilitätsband 3–4,5; Referenz Brähmer (2025): JAZ 3,72."""
    jaz = inputs.heat_kw.sum() / (inputs.heat_kw / inputs.cop).sum()
    assert 3.0 <= jaz <= 4.5


def test_negative_preise_wie_bnetza(inputs):
    """BNetzA/SMARD: 573 Stunden mit negativen Day-Ahead-Preisen 2025 (Stundenmittel: ±1 %)."""
    assert abs(int((inputs.day_ahead < 0).sum()) - 573) <= 6
