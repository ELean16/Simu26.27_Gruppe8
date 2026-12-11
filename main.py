"""Ein Befehl für alles: Daten laden → alle Szenarien rechnen → Auswertung.

    python main.py            # vollständiger Lauf (Hauptszenarien + Sensitivitäten)
    python main.py --quick    # nur Hauptszenarien
"""
from __future__ import annotations

import argparse
import logging
import time
import warnings

import pandas as pd

from src import evaluate as ev
from src.config import RESULTS_DIR, ensure_dirs, load_config, param
from src.model import build_network, solve
from src.scenarios import REFERENCE, load_inputs, main_scenarios, sensitivity_scenarios

warnings.filterwarnings("ignore", category=FutureWarning)
logging.getLogger("linopy").setLevel(logging.WARNING)
logging.getLogger("pypsa").setLevel(logging.WARNING)


ENCODING = "utf-8-sig"  # mit BOM, damit Excel Umlaute korrekt anzeigt


def save(df: pd.DataFrame, filename: str) -> None:
    df.to_csv(RESULTS_DIR / filename, index=False, encoding=ENCODING)


def run(scenarios, cfg, inputs, keep_timeseries: bool = False):
    """Rechnet eine Liste von Szenarien; gibt KPIs, Bilanzen und ggf. Zeitreihen zurück."""
    kpi_rows, balances, series = [], [], {}
    for s in scenarios:
        t0 = time.time()
        n = solve(build_network(cfg, inputs, s), cfg["meta"]["solver"])
        k = ev.kpis(n, cfg, inputs, s)
        k.update({"basis": s.extra.get("base", s.name), "gruppe": s.extra.get("group", "haupt")})
        kpi_rows.append(k)
        bal = ev.bus_balances(n)
        bal.insert(0, "szenario", s.name)
        balances.append(bal)
        if keep_timeseries:
            series[s.name] = ev.timeseries(n)
        print(f"  {s.name:32s} Netzbezug {k['netzbezug_kWh']:7.0f} kWh | Netto {k['netto_stromkosten_EUR']:7.1f} € "
              f"| TCS-Beladung {k['tcs_beladung_el_kWh']:6.0f} kWh ({time.time() - t0:.1f} s)")
    return pd.DataFrame(kpi_rows), pd.concat(balances, ignore_index=True), series


def main(quick: bool = False) -> None:
    ensure_dirs()
    cfg = load_config()
    print("1/4 Daten laden bzw. herunterladen …")
    inputs = load_inputs(cfg)

    print("2/4 Hauptszenarien rechnen …")
    kpi_main, bal_main, series = run(main_scenarios(cfg), cfg, inputs, keep_timeseries=True)
    kpi_main = ev.add_deltas(kpi_main, REFERENCE)
    save(kpi_main, "kpis.csv")
    save(bal_main, "energiebilanzen.csv")
    for name, ts in series.items():
        ts.to_csv(RESULTS_DIR / f"zeitreihen_{name}.csv", encoding=ENCODING)

    print("3/4 Sensitivitäten rechnen …")
    if not quick:
        sens_list = sensitivity_scenarios(cfg)
        kpi_sens, bal_sens, _ = run(sens_list, cfg, inputs)
        ref = {s.name: (s.extra.get("reference") or REFERENCE.get(s.extra.get("base", ""), "")) for s in sens_list}
        refs = sorted(set(REFERENCE.values()))
        ref_rows = kpi_main[kpi_main["szenario"].isin(refs)].drop(
            columns=[c for c in kpi_main.columns if c.startswith("delta_") or c == "referenz"])
        kpi_sens = ev.add_deltas(pd.concat([ref_rows, kpi_sens], ignore_index=True), ref)
        kpi_sens = kpi_sens[~kpi_sens["szenario"].isin(refs)]
        save(kpi_sens, "kpis_sensitivitaeten.csv")
        save(bal_sens, "energiebilanzen_sensitivitaeten.csv")
        ev.plot_sensitivities(kpi_sens)
        hyp = ev.hypothesis_tests(kpi_main, kpi_sens, series, inputs)
        save(hyp, "hypothesentests.csv")
        for _, h in hyp.iterrows():
            print(f"  {h['hypothese']}: {h['ergebnis']} – {h['befund']}")

    print("4/4 Abbildungen erzeugen …")
    tcs_series = {k: v for k, v in series.items() if k in ("S1", "S2", "S3")}
    ev.plot_tcs_soc(tcs_series, param(cfg, "tcs", "e_nom"))
    ev.plot_monthly_balances({k: series[k] for k in ("S0", "S1", "S2", "S3")})
    ev.plot_dispatch_weeks(series["S1"], "S1", inputs)
    ev.plot_dispatch_weeks(series["S3"], "S3", inputs)
    ev.plot_charging_vs_price({k: series[k] for k in ("S1", "S2", "S3")}, inputs)
    ev.plot_system_sketch()
    print("Fertig. Ergebnisse in", RESULTS_DIR)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="nur Hauptszenarien, keine Sensitivitäten")
    main(parser.parse_args().quick)
