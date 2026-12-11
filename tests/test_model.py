"""Validierung des Modells: Energiebilanzen, Grenzfall e_nom = 0, keine Netzladung in S1/S2."""
import pytest

from src.evaluate import bus_balances, kpis, timeseries
from src.model import ScenarioSettings, build_network, solve


def scenario(cfg, name, **kw):
    return ScenarioSettings(name=name, **cfg["scenarios"][name], **kw)


@pytest.fixture(scope="module")
def solved(cfg, inputs):
    return {name: solve(build_network(cfg, inputs, scenario(cfg, name))) for name in ("S0", "S1", "S2", "S3")}


@pytest.mark.parametrize("name", ["S0", "S1", "S2", "S3"])
def test_energiebilanz_je_bus(solved, name):
    """Jahresbilanz jedes Busses schließt auf < 0,1 % (Vorgabe) – LP liefert praktisch exakt 0."""
    bal = bus_balances(solved[name])
    assert (bal["relative_abweichung"] < 1e-3).all(), bal
    assert (bal["max_stunden_residuum_kW"] < 1e-6).all(), bal


def test_s1_ohne_kapazitaet_reproduziert_s0(cfg, inputs, solved):
    n = solve(build_network(cfg, inputs, scenario(cfg, "S1", tcs_e_nom=0.0)))
    k_s1 = kpis(n, cfg, inputs, scenario(cfg, "S1", tcs_e_nom=0.0))
    k_s0 = kpis(solved["S0"], cfg, inputs, scenario(cfg, "S0"))
    assert k_s1["tcs_beladung_el_kWh"] == pytest.approx(0.0, abs=1e-6)
    assert k_s1["netzbezug_kWh"] == pytest.approx(k_s0["netzbezug_kWh"], abs=1e-3)


@pytest.mark.parametrize("name", ["S1", "S2"])
def test_kein_netzstrom_in_tcs_oder_batterie(solved, name):
    """Strukturell: Heizstab_in und Batterie haben nur PV als Quelle; numerisch geprüft."""
    n = solved[name]
    gens = n.components.generators.static
    assert not gens.bus.isin(["Heizstab_in", "Batterie"]).any()
    ts = timeseries(n)
    assert ts["netzbezug_tcs"].abs().max() == 0
    assert (ts["tcs_beladung_el"] - ts["pv_heizstab"]).abs().max() < 1e-6
    links = n.components.links.static
    batt_in = links.index[links.bus1 == "Batterie"]
    assert set(links.loc[batt_in, "bus0"]) == {"PV"}


def test_s3_netzladung_nur_bei_negativem_dayahead(solved, inputs):
    ts = timeseries(solved["S3"])
    assert (ts["netzbezug_tcs"][inputs.day_ahead >= 0] <= 1e-9).all()


def test_tcs_speicherverlustfrei_und_zyklisch(solved, cfg):
    n = solved["S1"]
    e = n.components.stores.dynamic.e["TCS"]
    ts = timeseries(n)
    # e_cyclic: Jahresbilanz Ein- = Ausspeicherung (keine Standverluste)
    assert ts["tcs_chemisch_ein"].sum() == pytest.approx(ts["tcs_entladung"].sum(), rel=1e-6)
    assert e.max() <= cfg["tcs"]["e_nom"]["value"] + 1e-6
