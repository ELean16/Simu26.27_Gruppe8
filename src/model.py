"""Aufbau des PyPSA-Netzwerks – eine Funktion pro Komponente (Vorgehen nach V08).

Busstruktur (präzisiert die Systemskizze der Präsentation, siehe docs/methodik.md):

    PV ──► [PV] ──PV_Eigenverbrauch──► [Strom] ◄── Netzbezug (nur Haushalt/WP)
             │ └─PV_Batterie_Laden──► [Batterie] ──Batterie_Entladen──► [Strom]
             │ └─PV_Heizstab────────► [Heizstab_in] ◄── Netzbezug_TCS (nur S3, nur DA < 0)
             └─ Einspeisung (Senke)        │
                                     Heizstab_TCS (Multi-Output-Link, 20 kW_el)
                                       ├─ bus1: [TCS]  η_chem          ──TCS_Entladung──► [Wärme]
                                       └─ bus2: [Wärme] η_Abwärme
    [Strom] ──Wärmepumpe (COP(t))──► [Wärme] ◄─► Wasserspeicher;  Wärmelast, Wärmesenke

Damit ist physikalisch erzwungen, dass der TCS nur aus PV (bzw. in S3 zusätzlich bei
negativem Day-Ahead-Preis aus dem Netz) und die Batterie nur aus PV geladen wird.
Einheiten: kW / kWh / €.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd
import pypsa

from src.config import param
from src.data.heat import heat_pump_electric_rating

BIG = 1e3  # kW, "unbegrenzte" Leistung für reine Verteil-Links
pypsa.options.api.legacy_string_dtype = True  # aktuelles Verhalten explizit festlegen (PyPSA 1.x)


@dataclass
class ScenarioSettings:
    """Stellschrauben eines Modelllaufs."""
    name: str
    tcs: bool
    tcs_grid_charging: bool
    tariff: str             # "fixed" | "dynamic"
    objective: str          # "grid_import" | "cost"
    eta_chem: float | None = None
    eta_waste_heat: float | None = None
    tcs_e_nom: float | None = None
    pv_scale: float = 1.0
    extra: dict = field(default_factory=dict)


@dataclass
class Inputs:
    """Alle Zeitreihen für das Modelljahr (UTC-Stundenindex)."""
    pv_cf: pd.Series
    household_kw: pd.Series
    heat_kw: pd.Series
    cop: pd.Series
    day_ahead: pd.Series
    renewable_share: pd.Series
    dynamic_tariff: pd.Series


def add_carriers(n: pypsa.Network) -> None:
    for carrier in ("Strom", "PV", "Wärme", "TCS_chemisch", "Batterie"):
        n.add("Carrier", carrier)


def add_buses(n: pypsa.Network, with_tcs: bool) -> None:
    n.add("Bus", "PV", carrier="PV")
    n.add("Bus", "Strom", carrier="Strom")
    n.add("Bus", "Batterie", carrier="Batterie")
    n.add("Bus", "Wärme", carrier="Wärme")
    if with_tcs:
        n.add("Bus", "Heizstab_in", carrier="Strom")
        n.add("Bus", "TCS", carrier="TCS_chemisch")


def add_pv(n: pypsa.Network, cfg: dict, inputs: Inputs, s: ScenarioSettings) -> None:
    """PV-Generator auf eigenem Bus, Eigenverbrauch und Einspeisung."""
    n.add("Generator", "PV", bus="PV", carrier="PV",
          p_nom=param(cfg, "pv", "p_nom") * s.pv_scale, p_max_pu=inputs.pv_cf, marginal_cost=0.0)
    n.add("Link", "PV_Eigenverbrauch", bus0="PV", bus1="Strom", p_nom=BIG, efficiency=1.0)
    feed_in = feed_in_price(cfg, inputs, s)
    # Einspeisung als Senke: negativer Generator; Kosten = marginal_cost · p (p < 0) -> Erlös
    n.add("Generator", "Einspeisung", bus="PV", carrier="PV",
          p_nom=param(cfg, "pv", "inverter_limit") * s.pv_scale, p_min_pu=-1.0, p_max_pu=0.0,
          marginal_cost=feed_in)


def feed_in_price(cfg: dict, inputs: Inputs, s: ScenarioSettings) -> pd.Series:
    """Einspeisevergütung in der Zielfunktion (€/kWh).

    In allen Szenarien wird ein Tie-Breaker (0,01 ct/kWh) addiert: Bei Vergütung 0 (negativer
    Preis) wäre das LP sonst indifferent zwischen Einspeisen und Abregeln; so wird – wie bei
    einer ungesteuerten Kleinanlage – eingespeist statt abgeregelt.
    """
    tie_breaker = param(cfg, "prices", "tie_breaker_feed_in")
    if s.objective == "grid_import":
        return pd.Series(tie_breaker, index=inputs.pv_cf.index)
    return real_feed_in_tariff(cfg, inputs) + tie_breaker


def real_feed_in_tariff(cfg: dict, inputs: Inputs) -> pd.Series:
    """EEG-Vergütung, 0 bei negativem Day-Ahead-Preis (§ 51 EEG, Solarspitzengesetz)."""
    tariff = pd.Series(param(cfg, "prices", "feed_in_tariff"), index=inputs.day_ahead.index)
    if param(cfg, "prices", "feed_in_zero_at_negative_price"):
        tariff = tariff.where(inputs.day_ahead >= 0, 0.0)
    return tariff


def import_price(cfg: dict, inputs: Inputs, tariff: str) -> pd.Series:
    """Bezugspreis (€/kWh brutto) je Stunde."""
    if tariff == "dynamic":
        return inputs.dynamic_tariff
    return pd.Series(param(cfg, "prices", "fixed_tariff"), index=inputs.day_ahead.index)


def add_grid(n: pypsa.Network, cfg: dict, inputs: Inputs, s: ScenarioSettings) -> None:
    """Netzbezug speist nur den Strom-Bus (Haushalt, WP)."""
    n.add("Generator", "Netzbezug", bus="Strom", carrier="Strom", p_nom=BIG,
          marginal_cost=import_price(cfg, inputs, s.tariff))


def add_household(n: pypsa.Network, inputs: Inputs) -> None:
    n.add("Load", "Haushalt", bus="Strom", p_set=inputs.household_kw)


def add_battery(n: pypsa.Network, cfg: dict) -> None:
    """Batterie: Laden nur aus PV, Entladen in den Strom-Bus."""
    p_nom = param(cfg, "battery", "p_nom")
    n.add("Store", "Batteriespeicher", bus="Batterie", carrier="Batterie",
          e_nom=param(cfg, "battery", "e_nom"), e_cyclic=True,
          standing_loss=param(cfg, "battery", "standing_loss"))
    n.add("Link", "PV_Batterie_Laden", bus0="PV", bus1="Batterie", p_nom=p_nom,
          efficiency=param(cfg, "battery", "eta_charge"))
    n.add("Link", "Batterie_Entladen", bus0="Batterie", bus1="Strom", p_nom=p_nom,
          efficiency=param(cfg, "battery", "eta_discharge"))


def add_heat_system(n: pypsa.Network, cfg: dict, inputs: Inputs) -> None:
    """Wärmepumpe (COP(t)), Back-up-Heizstab, Wasserspeicher und Wärmelast."""
    n.add("Link", "Wärmepumpe", bus0="Strom", bus1="Wärme", carrier="Wärme",
          p_nom=heat_pump_electric_rating(cfg), efficiency=inputs.cop)
    n.add("Link", "Backup_Heizstab", bus0="Strom", bus1="Wärme", carrier="Wärme",
          p_nom=param(cfg, "heat_pump", "backup_heater_p_nom"), efficiency=1.0)
    e_tank = param(cfg, "water_tank", "volume") * 4.186 * param(cfg, "water_tank", "delta_t") / 3600.0
    n.add("Store", "Wasserspeicher", bus="Wärme", carrier="Wärme", e_nom=e_tank, e_cyclic=True,
          standing_loss=param(cfg, "water_tank", "standing_loss"))
    n.add("Load", "Wärmelast", bus="Wärme", p_set=inputs.heat_kw)
    # Wärmesenke für überschüssige Beladeabwärme (kleine Strafkosten, p ≤ 0)
    n.add("Generator", "Wärmesenke", bus="Wärme", carrier="Wärme", p_nom=BIG,
          p_min_pu=-1.0, p_max_pu=0.0, marginal_cost=-param(cfg, "tcs", "heat_sink_penalty"))


def add_tcs(n: pypsa.Network, cfg: dict, inputs: Inputs, s: ScenarioSettings) -> None:
    """Thermochemischer Speicher: Heizstab (Multi-Output-Link), Store, Entladung."""
    eta_chem = s.eta_chem if s.eta_chem is not None else param(cfg, "tcs", "eta_chem")
    eta_heat = s.eta_waste_heat if s.eta_waste_heat is not None else param(cfg, "tcs", "eta_waste_heat")
    e_nom = s.tcs_e_nom if s.tcs_e_nom is not None else param(cfg, "tcs", "e_nom")
    n.add("Link", "PV_Heizstab", bus0="PV", bus1="Heizstab_in", p_nom=BIG, efficiency=1.0)
    n.add("Link", "Heizstab_TCS", bus0="Heizstab_in", bus1="TCS", bus2="Wärme",
          p_nom=param(cfg, "tcs", "p_charge_el"), efficiency=eta_chem, efficiency2=eta_heat)
    n.add("Store", "TCS", bus="TCS", carrier="TCS_chemisch", e_nom=e_nom, e_cyclic=True,
          standing_loss=param(cfg, "tcs", "standing_loss"))
    n.add("Link", "TCS_Entladung", bus0="TCS", bus1="Wärme", carrier="Wärme",
          p_nom=param(cfg, "tcs", "p_discharge_th"), efficiency=param(cfg, "tcs", "eta_discharge"))
    if s.tcs_grid_charging:
        allowed = (inputs.day_ahead < 0).astype(float)
        n.add("Generator", "Netzbezug_TCS", bus="Heizstab_in", carrier="Strom",
              p_nom=param(cfg, "tcs", "p_charge_el"), p_max_pu=allowed,
              marginal_cost=import_price(cfg, inputs, "dynamic"))


def build_network(cfg: dict, inputs: Inputs, s: ScenarioSettings) -> pypsa.Network:
    """Baut das vollständige Netzwerk eines Szenarios."""
    n = pypsa.Network()
    n.set_snapshots(inputs.pv_cf.index)
    add_carriers(n)
    add_buses(n, with_tcs=s.tcs)
    add_pv(n, cfg, inputs, s)
    add_grid(n, cfg, inputs, s)
    add_household(n, inputs)
    add_battery(n, cfg)
    add_heat_system(n, cfg, inputs)
    if s.tcs:
        add_tcs(n, cfg, inputs, s)
    return n


def solve(n: pypsa.Network, solver: str = "highs") -> pypsa.Network:
    """Löst das LP (perfekte Voraussicht, Kostenminimierung)."""
    status, condition = n.optimize(solver_name=solver, log_to_console=False)
    if status != "ok":
        raise RuntimeError(f"Optimierung fehlgeschlagen: {status} / {condition}")
    return n
