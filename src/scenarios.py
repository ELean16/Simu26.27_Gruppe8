"""Szenario-Definitionen (S0, S1, S2, S0-dyn, S3) und Sensitivitäten aus config.yaml."""
from __future__ import annotations

import itertools

from src.config import load_config, param
from src.data.heat import get_heat
from src.data.household_load import get_household_load
from src.data.market import dynamic_tariff, get_market
from src.data.pv import get_pv
from src.model import Inputs, ScenarioSettings

REFERENCE = {"S1": "S0", "S2": "S0-kosten", "S3": "S0-dyn", "S3-PV": "S0-dyn"}


def load_inputs(cfg: dict | None = None) -> Inputs:
    """Lädt bzw. erzeugt alle aufbereiteten Zeitreihen des Modelljahres."""
    cfg = cfg or load_config()
    year = cfg["meta"]["year"]
    heat = get_heat(year, cfg)
    market = get_market(year, cfg)
    series = {
        "pv_cf": get_pv(year, cfg),
        "household_kw": get_household_load(year, cfg),
        "heat_kw": heat["heat_kw"],
        "cop": heat["cop_mix"],
        "day_ahead": market["day_ahead_eur_kwh"],
        "renewable_share": market["renewable_share"],
        "dynamic_tariff": dynamic_tariff(market["day_ahead_eur_kwh"], cfg),
    }
    # PyPSA-Snapshots müssen zeitzonenfrei sein: Index bleibt UTC, nur ohne tz-Attribut
    return Inputs(**{k: _naive_utc(v) for k, v in series.items()})


def _naive_utc(s):
    idx = s.index if s.index.tz is not None else s.index.tz_localize("UTC")
    return s.set_axis(idx.tz_convert("UTC").tz_localize(None))


def main_scenarios(cfg: dict) -> list[ScenarioSettings]:
    """Die fünf Hauptszenarien."""
    return [ScenarioSettings(name=name, **spec) for name, spec in cfg["scenarios"].items()]


def sensitivity_scenarios(cfg: dict) -> list[ScenarioSettings]:
    """Vollfaktorielle Variation η_chem × Abwärme × Kapazität auf S1 und S3, plus PV-Skalierung.

    Für die PV-Variation werden auch die Referenzen (S0/S0-dyn) mit skaliert, damit Δ-Werte
    gegenüber derselben PV-Größe gebildet werden.
    """
    sens = cfg["sensitivities"]
    out: list[ScenarioSettings] = []
    for base in sens["base_scenarios"]:
        spec = cfg["scenarios"][base]
        for eta, heat, e_nom in itertools.product(sens["eta_chem"], sens["eta_waste_heat"], sens["tcs_e_nom"]):
            out.append(ScenarioSettings(
                name=f"{base}|eta={eta}|abw={heat}|E={e_nom}", **spec,
                eta_chem=eta, eta_waste_heat=heat, tcs_e_nom=e_nom,
                extra={"base": base, "group": "tcs"},
            ))
        for scale in sens["pv_scale"]:
            if scale == 1.0:
                continue
            ref = REFERENCE[base]
            out.append(ScenarioSettings(name=f"{base}|pv={scale}", **spec, pv_scale=scale,
                                        extra={"base": base, "group": "pv", "reference": f"{ref}|pv={scale}"}))
            out.append(ScenarioSettings(name=f"{ref}|pv={scale}", **cfg["scenarios"][ref], pv_scale=scale,
                                        extra={"base": ref, "group": "pv_ref"}))
    return out


def default_tcs_parameters(cfg: dict) -> dict:
    return {"eta_chem": param(cfg, "tcs", "eta_chem"), "eta_waste_heat": param(cfg, "tcs", "eta_waste_heat"),
            "tcs_e_nom": param(cfg, "tcs", "e_nom")}
