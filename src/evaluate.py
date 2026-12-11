"""Kennzahlen (KPIs), Energiebilanzprüfung und Abbildungen.

Kosten werden für alle Szenarien ex post mit den *realen* Preisen des jeweiligen Tarifs
bewertet (Festpreis bzw. dynamisch; EEG-Vergütung 0 bei negativem Day-Ahead-Preis) – auch
für S0/S1, deren Zielfunktion den Netzbezug minimiert. So sind alle €-Werte vergleichbar.
Grundpreise sind nicht enthalten (für alle Varianten gleich, kein Einfluss auf Δ-Werte).
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pypsa  # noqa: E402

from src.config import FIGURES_DIR, param  # noqa: E402
from src.model import Inputs, ScenarioSettings, import_price, real_feed_in_tariff  # noqa: E402

plt.rcParams.update({"figure.dpi": 130, "font.size": 9, "axes.grid": True, "grid.alpha": 0.3})
COLORS = {"Netzbezug": "#7f7f7f", "PV-Eigenverbrauch": "#f2b701", "Einspeisung": "#e68310",
          "Wärmepumpe": "#3969ac", "TCS-Entladung": "#cf1c90", "Beladeabwärme": "#f97b72",
          "Back-up-Heizstab": "#4b4b8f", "Wasserspeicher": "#11a579"}


# -----------------------------------------------------------------------------
# Zugriff auf Ergebnisse (Komponenten-API nach V04)
# -----------------------------------------------------------------------------
def _gen(n: pypsa.Network, name: str) -> pd.Series:
    p = n.components.generators.dynamic.p
    return p[name] if name in p else pd.Series(0.0, index=n.snapshots)


def _link(n: pypsa.Network, name: str, port: int = 0) -> pd.Series:
    """Leistung an Port 0 (Eingang, positiv) bzw. 1/2 (Ausgang, als positive Größe)."""
    dyn = n.components.links.dynamic
    key = f"p{port}"
    p = dyn[key] if key in dyn else pd.DataFrame(index=n.snapshots)
    if name not in p:
        return pd.Series(0.0, index=n.snapshots)
    return p[name] if port == 0 else -p[name]


def _store_e(n: pypsa.Network, name: str) -> pd.Series:
    e = n.components.stores.dynamic.e
    return e[name] if name in e else pd.Series(0.0, index=n.snapshots)


def timeseries(n: pypsa.Network) -> pd.DataFrame:
    """Relevante Zeitreihen eines gelösten Netzwerks in kW (positiv)."""
    pv_avail = n.components.generators.static.loc["PV", "p_nom"] * n.components.generators.dynamic.p_max_pu["PV"]
    ts = pd.DataFrame({
        "pv_verfuegbar": pv_avail,
        "pv_erzeugung": _gen(n, "PV"),
        "einspeisung": -_gen(n, "Einspeisung"),
        "netzbezug_haus": _gen(n, "Netzbezug"),
        "netzbezug_tcs": _gen(n, "Netzbezug_TCS"),
        "haushalt": n.components.loads.dynamic.p["Haushalt"],
        "wp_strom": _link(n, "Wärmepumpe"),
        "wp_waerme": _link(n, "Wärmepumpe", 1),
        "backup_strom": _link(n, "Backup_Heizstab"),
        "batt_laden": _link(n, "PV_Batterie_Laden"),
        "batt_entladen": _link(n, "Batterie_Entladen", 1),
        "pv_heizstab": _link(n, "PV_Heizstab"),
        "tcs_beladung_el": _link(n, "Heizstab_TCS"),
        "tcs_chemisch_ein": _link(n, "Heizstab_TCS", 1),
        "tcs_abwaerme": _link(n, "Heizstab_TCS", 2),
        "tcs_entladung": _link(n, "TCS_Entladung", 1),
        "waermesenke": -_gen(n, "Wärmesenke"),
        "waermelast": n.components.loads.dynamic.p["Wärmelast"],
        "soc_tcs": _store_e(n, "TCS"),
        "soc_batterie": _store_e(n, "Batteriespeicher"),
        "soc_wasser": _store_e(n, "Wasserspeicher"),
    })
    ts["netzbezug"] = ts["netzbezug_haus"] + ts["netzbezug_tcs"]
    ts["abregelung"] = ts["pv_verfuegbar"] - ts["pv_erzeugung"]
    return ts


# -----------------------------------------------------------------------------
# Energiebilanzen
# -----------------------------------------------------------------------------
def bus_balances(n: pypsa.Network) -> pd.DataFrame:
    """Jahresbilanz je Bus: Summe aller Ein-/Ausspeisungen und relative Abweichung."""
    rows = []
    for bus in n.components.buses.static.index:
        flows = []
        for comp in ("generators", "loads", "stores"):
            c = n.components[comp]
            names = c.static.index[c.static.bus == bus]
            if len(names):
                sign = -1.0 if comp == "loads" else 1.0
                flows.append(sign * c.dynamic.p[names].sum(axis=1))
        links = n.components.links
        for port in ("0", "1", "2"):
            col = f"bus{port}"
            if col not in links.static:
                continue
            names = links.static.index[links.static[col] == bus]
            if len(names):
                flows.append(-links.dynamic[f"p{port}"][names].sum(axis=1))
        net = sum(flows)
        gross = sum(f.abs() for f in flows)
        rows.append({"bus": bus, "residuum_kWh": float(net.sum()),
                     "max_stunden_residuum_kW": float(net.abs().max()),
                     "umsatz_kWh": float(gross.sum() / 2)})
    df = pd.DataFrame(rows)
    df["relative_abweichung"] = df["residuum_kWh"].abs() / df["umsatz_kWh"].replace(0, np.nan)
    return df.fillna(0.0)


# -----------------------------------------------------------------------------
# KPIs
# -----------------------------------------------------------------------------
def kpis(n: pypsa.Network, cfg: dict, inputs: Inputs, s: ScenarioSettings) -> dict:
    """Alle Kennzahlen eines Szenarios (Jahreswerte)."""
    ts = timeseries(n)
    price = import_price(cfg, inputs, s.tariff)
    feed_tariff = real_feed_in_tariff(cfg, inputs)

    # Anteilige Zuordnung des Haushalts-Netzbezugs auf die Verbraucher am Strom-Bus
    demand_strom = ts["haushalt"] + ts["wp_strom"] + ts["backup_strom"]
    share_wp = ((ts["wp_strom"] + ts["backup_strom"]) / demand_strom).fillna(0.0)
    consumption = demand_strom + ts["tcs_beladung_el"]

    charge = ts["tcs_beladung_el"]
    neg = inputs.day_ahead < 0
    high_ee = inputs.renewable_share >= inputs.renewable_share.quantile(
        param(cfg, "prices", "renewable_share", "high_share_quantile"))
    e_nom_tcs = n.components.stores.static.e_nom.get("TCS", 0.0)
    waste_heat_used = (ts["tcs_abwaerme"] - ts["waermesenke"]).clip(lower=0)

    cost_import = float((ts["netzbezug"] * price).sum())
    revenue = float((ts["einspeisung"] * feed_tariff).sum())
    pv_gen = ts["pv_erzeugung"].sum()
    k = {
        "szenario": s.name,
        "tarif": s.tariff,
        "zielfunktion": s.objective,
        "eta_chem": float(n.components.links.static.efficiency.get("Heizstab_TCS", np.nan)),
        "eta_abwaerme": float(n.components.links.static.efficiency2.get("Heizstab_TCS", np.nan))
        if "efficiency2" in n.components.links.static else np.nan,
        "tcs_kapazitaet_kWh": float(e_nom_tcs),
        "pv_kWp": float(n.components.generators.static.loc["PV", "p_nom"]),
        # Strom
        "netzbezug_kWh": ts["netzbezug"].sum(),
        "netzbezug_wp_kWh": (ts["netzbezug_haus"] * share_wp).sum(),
        "netzbezug_haushalt_kWh": (ts["netzbezug_haus"] * (1 - share_wp)).sum(),
        "netzbezug_tcs_kWh": ts["netzbezug_tcs"].sum(),
        "stromverbrauch_gesamt_kWh": consumption.sum(),
        "pv_potenzial_kWh": ts["pv_verfuegbar"].sum(),
        "pv_erzeugung_kWh": pv_gen,
        "pv_abregelung_kWh": ts["abregelung"].sum(),
        "einspeisung_kWh": ts["einspeisung"].sum(),
        "einspeisung_bei_negativpreis_kWh": ts["einspeisung"][neg].sum(),
        "pv_eigenverbrauch_kWh": pv_gen - ts["einspeisung"].sum(),
        "eigenverbrauchsquote": (pv_gen - ts["einspeisung"].sum()) / pv_gen,
        "autarkiegrad": 1 - ts["netzbezug"].sum() / consumption.sum(),
        # Kosten (real bewertet)
        "strombezugskosten_EUR": cost_import,
        "einspeiseerloese_EUR": revenue,
        "netto_stromkosten_EUR": cost_import - revenue,
        "mittlerer_bezugspreis_ct_kWh": 100 * cost_import / max(ts["netzbezug"].sum(), 1e-9),
        # Wärme
        "waermebedarf_kWh": ts["waermelast"].sum(),
        "wp_waerme_kWh": ts["wp_waerme"].sum(),
        "wp_strom_kWh": ts["wp_strom"].sum(),
        "jahresarbeitszahl": ts["wp_waerme"].sum() / max(ts["wp_strom"].sum(), 1e-9),
        "backup_heizstab_kWh": ts["backup_strom"].sum(),
        # TCS
        "tcs_beladung_el_kWh": charge.sum(),
        "tcs_beladung_aus_pv_kWh": ts["pv_heizstab"].sum(),
        "tcs_beladung_aus_netz_kWh": ts["netzbezug_tcs"].sum(),
        "tcs_chemisch_eingespeichert_kWh": ts["tcs_chemisch_ein"].sum(),
        "tcs_entladung_waerme_kWh": ts["tcs_entladung"].sum(),
        "tcs_abwaerme_erzeugt_kWh": ts["tcs_abwaerme"].sum(),
        "tcs_abwaerme_genutzt_kWh": waste_heat_used.sum(),
        "waermesenke_abgefuehrt_kWh": ts["waermesenke"].sum(),
        "tcs_vollzyklen": ts["tcs_entladung"].sum() / e_nom_tcs if e_nom_tcs else 0.0,
        "tcs_waermeanteil_deckung": (ts["tcs_entladung"].sum() + waste_heat_used.sum()) / ts["waermelast"].sum(),
        # Teilfrage 2
        "tcs_anteil_beladung_negativpreis": charge[neg].sum() / charge.sum() if charge.sum() > 0 else np.nan,
        "tcs_anteil_beladung_hoher_ee_anteil": charge[high_ee].sum() / charge.sum() if charge.sum() > 0 else np.nan,
        "tcs_mittlerer_dayahead_beladung_ct_kWh": 100 * (charge * inputs.day_ahead).sum() / charge.sum()
        if charge.sum() > 0 else np.nan,
        "tcs_mittlerer_bezugspreis_netzladung_ct_kWh": 100 * (ts["netzbezug_tcs"] * price).sum() / ts["netzbezug_tcs"].sum()
        if ts["netzbezug_tcs"].sum() > 0 else np.nan,
        "stunden_negativer_dayahead": int(neg.sum()),
    }
    return {key: (float(v) if isinstance(v, (np.floating, np.integer)) else v) for key, v in k.items()}


def add_deltas(df: pd.DataFrame, reference: dict[str, str]) -> pd.DataFrame:
    """Δ gegenüber Referenzszenario (absolut und in %) für Netzbezug und Kosten."""
    df = df.set_index("szenario")
    for col in ("netzbezug_kWh", "netto_stromkosten_EUR", "strombezugskosten_EUR"):
        d_abs, d_rel = [], []
        for name in df.index:
            ref = reference.get(name)
            if ref is None or ref not in df.index:
                d_abs.append(np.nan)
                d_rel.append(np.nan)
                continue
            d_abs.append(df.at[name, col] - df.at[ref, col])
            d_rel.append(100 * (df.at[name, col] / df.at[ref, col] - 1))
        df[f"delta_{col}"] = d_abs
        df[f"delta_{col.rsplit('_', 1)[0]}_prozent"] = d_rel
    df["referenz"] = [reference.get(i, "") for i in df.index]
    return df.reset_index()


# -----------------------------------------------------------------------------
# Abbildungen
# -----------------------------------------------------------------------------
def _save(fig, name: str, layout: bool = True) -> None:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    if layout:
        fig.tight_layout()
    fig.savefig(FIGURES_DIR / name, bbox_inches="tight")
    plt.close(fig)


def plot_tcs_soc(series: dict[str, pd.DataFrame], e_nom: float) -> None:
    """Jahresverlauf des TCS-Ladezustands (saisonale Verschiebung)."""
    fig, ax = plt.subplots(figsize=(8, 3.6))
    for name, ts in series.items():
        ax.plot(ts.index, ts["soc_tcs"], lw=1.0, label=name)
    ax.axhline(e_nom, color="k", ls=":", lw=0.8, label=f"Kapazität {e_nom:.0f} kWh")
    ax.set_ylabel("Chemisch gespeicherte Energie [kWh]")
    ax.set_title("Ladezustand des thermochemischen Speichers 2025")
    ax.legend(loc="upper left", ncol=4)
    _save(fig, "tcs_ladezustand_jahr.png")


def plot_monthly_balances(series: dict[str, pd.DataFrame]) -> None:
    """Monatsbilanz Strom und Wärme je Szenario."""
    names = list(series)
    fig, axes = plt.subplots(2, len(names), figsize=(3.0 * len(names), 6), sharey="row")
    for j, name in enumerate(names):
        m = series[name].resample("ME").sum() / 1000.0
        months = m.index.month
        el = pd.DataFrame({"Netzbezug": m["netzbezug"], "PV-Eigenverbrauch": m["pv_erzeugung"] - m["einspeisung"]})
        el.index = months
        el.plot.bar(stacked=True, ax=axes[0, j], color=[COLORS[c] for c in el], width=0.8, legend=j == 0)
        axes[0, j].plot(range(12), -m["einspeisung"].to_numpy(), "v", color=COLORS["Einspeisung"], ms=4,
                        label="Einspeisung (negativ)")
        axes[0, j].set_title(f"{name}: Strom")
        axes[0, j].set_xlabel("Monat")
        heat = pd.DataFrame({
            "Wärmepumpe": m["wp_waerme"], "TCS-Entladung": m["tcs_entladung"],
            "Beladeabwärme": (m["tcs_abwaerme"] - m["waermesenke"]).clip(lower=0),
            "Back-up-Heizstab": m["backup_strom"]})
        heat.index = months
        heat.plot.bar(stacked=True, ax=axes[1, j], color=[COLORS[c] for c in heat], width=0.8, legend=j == 0)
        axes[1, j].set_title(f"{name}: Wärme")
        axes[1, j].set_xlabel("Monat")
    axes[0, 0].set_ylabel("Strom [MWh]")
    axes[1, 0].set_ylabel("Wärmeerzeugung [MWh]")
    if len(names):
        axes[0, 0].legend(fontsize=7)
        axes[1, 0].legend(fontsize=7)
    _save(fig, "monatsbilanz_strom_waerme.png")


def plot_dispatch_weeks(ts: pd.DataFrame, name: str, inputs: Inputs) -> None:
    """Beispielwochen Sommer/Winter: Strom- und Wärme-Dispatch."""
    weeks = {"Winter (13.–19.01.)": ("2025-01-13", "2025-01-19 23:00"),
             "Frühjahr (12.–18.05.)": ("2025-05-12", "2025-05-18 23:00")}
    fig, axes = plt.subplots(3, 2, figsize=(11, 7.5), sharex="col")
    for j, (label, (a, b)) in enumerate(weeks.items()):
        w = ts.loc[a:b]
        ax = axes[0, j]
        ax.fill_between(w.index, 0, w["pv_verfuegbar"], color=COLORS["PV-Eigenverbrauch"], alpha=0.35, label="PV verfügbar")
        ax.plot(w.index, w["haushalt"] + w["wp_strom"], color="k", lw=1, label="Haushalt + WP")
        ax.plot(w.index, w["netzbezug"], color=COLORS["Netzbezug"], lw=1, label="Netzbezug")
        ax.plot(w.index, w["tcs_beladung_el"], color=COLORS["TCS-Entladung"], lw=1.2, label="TCS-Beladung (el.)")
        ax.plot(w.index, w["einspeisung"], color=COLORS["Einspeisung"], lw=1, ls="--", label="Einspeisung")
        ax.set_ylabel("Leistung [kW]")
        ax.set_title(f"{name} – {label}")
        ax = axes[1, j]
        ax.stackplot(w.index, w["wp_waerme"], w["tcs_entladung"], (w["tcs_abwaerme"] - w["waermesenke"]).clip(lower=0),
                     colors=[COLORS["Wärmepumpe"], COLORS["TCS-Entladung"], COLORS["Beladeabwärme"]],
                     labels=["Wärmepumpe", "TCS-Entladung", "Beladeabwärme"])
        ax.plot(w.index, w["waermelast"], color="k", lw=1, label="Wärmelast")
        ax.set_ylabel("Wärme [kW]")
        ax = axes[2, j]
        ax.plot(w.index, w["soc_tcs"], color=COLORS["TCS-Entladung"], label="TCS [kWh]")
        ax.plot(w.index, w["soc_batterie"] * 10, color=COLORS["PV-Eigenverbrauch"], label="Batterie [kWh ×10]")
        ax.plot(w.index, w["soc_wasser"] * 10, color=COLORS["Wasserspeicher"], label="Wasserspeicher [kWh ×10]")
        ax2 = ax.twinx()
        ax2.plot(w.index, inputs.day_ahead.loc[a:b] * 1000, color="grey", lw=0.8, ls=":")
        ax2.set_ylabel("Day-Ahead [€/MWh]", color="grey")
        ax2.grid(False)
        ax.set_ylabel("Speicherinhalt")
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m."))
        if j == 0:
            for r in range(3):
                axes[r, j].legend(fontsize=7, loc="upper left")
    _save(fig, f"dispatch_beispielwochen_{name}.png")


def plot_charging_vs_price(series: dict[str, pd.DataFrame], inputs: Inputs) -> None:
    """Beladeleistung des TCS über dem Day-Ahead-Preis (Teilfrage 2)."""
    fig, ax = plt.subplots(figsize=(7, 4))
    for name, ts in series.items():
        mask = ts["tcs_beladung_el"] > 1e-3
        ax.scatter(inputs.day_ahead[mask] * 1000, ts.loc[mask, "tcs_beladung_el"], s=8, alpha=0.6, label=name)
    ax.axvline(0, color="k", lw=0.8)
    ax.set_xlabel("Day-Ahead-Preis DE-LU [€/MWh]")
    ax.set_ylabel("TCS-Beladeleistung [kW_el]")
    ax.set_title("Wann wird der TCS beladen? (nur Stunden mit Beladung)")
    ax.legend()
    _save(fig, "tcs_beladung_vs_dayahead.png")


def hypothesis_tests(kpi_main: pd.DataFrame, kpi_sens: pd.DataFrame,
                     series: dict[str, pd.DataFrame], inputs: Inputs) -> pd.DataFrame:
    """Hypothesentests im Stil von V08: Erwartung formulieren, mit Modelllauf prüfen."""
    s = kpi_sens.set_index("szenario")
    rows = []

    def d(name, col="delta_netzbezug_kWh"):
        return float(s.at[name, col])

    # H1: geringeres η_chem -> geringere Netzbezugsreduktion
    hi, lo = d("S1|eta=0.42|abw=0.55|E=200"), d("S1|eta=0.33|abw=0.55|E=200")
    rows.append({"hypothese": "H1", "erwartung": "Geringerer chemischer Wirkungsgrad (0,33 statt 0,42) verringert die "
                 "Netzbezugsreduktion des TCS (S1, 200 kWh, mit Abwärme).",
                 "ergebnis": "bestätigt" if lo > hi else "verworfen",
                 "befund": f"ΔNetzbezug η=0,42: {hi:.0f} kWh/a; η=0,33: {lo:.0f} kWh/a"})

    # H2: abnehmender Grenznutzen der Kapazität (S1)
    e100, e200, e400 = (d(f"S1|eta=0.42|abw=0.55|E={e}") for e in (100, 200, 400))
    m1, m2 = (e100 - e200) / 100, (e200 - e400) / 200
    rows.append({"hypothese": "H2", "erwartung": "Zusätzliche TCS-Kapazität hat abnehmenden Grenznutzen "
                 "(S1: Netzbezugsreduktion je zusätzlicher kWh Kapazität sinkt von 100→200 zu 200→400 kWh).",
                 "ergebnis": "bestätigt" if m2 < m1 * 0.95 else "verworfen",
                 "befund": f"Grenznutzen 100→200: {m1:.3f} kWh/(a·kWh); 200→400: {m2:.3f} kWh/(a·kWh)"})

    # H3: S3 lädt bevorzugt bei negativen Day-Ahead-Preisen; Netzladung nur bei negativem Endpreis
    ts = series["S3"]
    neg = inputs.day_ahead < 0
    k3 = kpi_main.set_index("szenario").loc["S3"]
    share_hours = float(neg.mean())
    share_charge = float(k3["tcs_anteil_beladung_negativpreis"])
    grid_hours = ts["netzbezug_tcs"] > 1e-6
    dyn_neg = inputs.dynamic_tariff < 0
    rows.append({"hypothese": "H3", "erwartung": "Im dynamischen Tarif (S3) wird der TCS überproportional in Stunden "
                 "mit negativem Day-Ahead-Preis beladen (Anteil Beladung > Anteil dieser Stunden am Jahr).",
                 "ergebnis": "bestätigt" if share_charge > share_hours else "verworfen",
                 "befund": f"{share_charge:.1%} der Beladung in {share_hours:.1%} der Stunden; Netzladung in "
                           f"{int(grid_hours.sum())} h, davon {int((grid_hours & dyn_neg).sum())} h mit negativem Endkundenpreis"})
    return pd.DataFrame(rows)


def plot_sensitivities(sens: pd.DataFrame) -> None:
    """Balkendiagramm: Netzbezugsreduktion (S1) und Kostenersparnis (S2, S3) je Variante."""
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
    for ax, base, col, unit in ((axes[0], "S1", "delta_netzbezug_kWh", "Δ Netzbezug ggü. S0 [kWh/a]"),
                                (axes[1], "S2", "delta_netto_stromkosten_EUR", "Δ Netto-Stromkosten ggü. S0-kosten [€/a]"),
                                (axes[2], "S3", "delta_netto_stromkosten_EUR", "Δ Netto-Stromkosten ggü. S0-dyn [€/a]")):
        d = sens[(sens["basis"] == base) & (sens["gruppe"] == "tcs")].copy()
        d["label"] = d.apply(lambda r: f"η={r.eta_chem:.2f}, Abw.={'ja' if r.eta_abwaerme > 0 else 'nein'}", axis=1)
        piv = d.pivot_table(index="label", columns="tcs_kapazitaet_kWh", values=col)
        piv.columns = [f"{c:.0f} kWh" for c in piv.columns]
        piv.plot.barh(ax=ax, width=0.8, legend=False)
        ax.set_xlabel(unit)
        ax.set_ylabel("")
        ax.set_title(f"Sensitivität {base}")
        ax.axvline(0, color="k", lw=0.8)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.tight_layout()
    fig.legend(handles, labels, title="TCS-Kapazität", loc="upper center", ncol=3, bbox_to_anchor=(0.5, 0.0))
    _save(fig, "sensitivitaeten.png", layout=False)


def plot_system_sketch() -> None:
    """Aktualisierte Systemskizze mit präzisierter Busstruktur."""
    fig, ax = plt.subplots(figsize=(10, 5.2))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6)
    ax.axis("off")
    buses = {"PV": (2.0, 4.5), "Strom": (5.0, 4.5), "Batterie": (3.5, 2.9), "Heizstab_in": (2.0, 2.0),
             "TCS": (5.0, 1.0), "Wärme": (8.0, 2.5)}
    for name, (x, y) in buses.items():
        ax.add_patch(plt.Circle((x, y), 0.32, fc="white", ec="k", lw=1.5))
        ax.text(x, y, name, ha="center", va="center", fontsize=7, fontweight="bold")

    def box(x, y, text, color):
        ax.text(x, y, text, ha="center", va="center", fontsize=7.5,
                bbox=dict(boxstyle="round,pad=0.3", fc=color, ec="k", lw=0.8))

    def arrow(a, b, text="", color="k", ls="-"):
        ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="->", color=color, lw=1.2, ls=ls))
        if text:
            ax.text((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 0.12, text, ha="center", fontsize=6.5, color=color)

    box(0.6, 5.5, "PV-Generator\n10 kWp", "#fde9a9")
    box(5.0, 5.6, "Netzbezug\n(Haushalt + WP)", "#dddddd")
    box(0.6, 3.6, "Einspeisung\n7,94 ct / 0 bei DA<0", "#fbd3a6")
    box(6.7, 5.6, "Haushalt\n3,8 MWh", "#ffffff")
    box(0.6, 0.9, "Netzbezug_TCS\nnur S3, nur DA<0", "#f6c1e4")
    box(4.55, 2.75, "Batterie\n10 kWh / 5 kW", "#e3f1d1")
    box(9.2, 1.2, "Wärmelast\n14,65 MWh", "#ffffff")
    box(9.2, 3.8, "Wasserspeicher\n23 kWh", "#c9efe2")
    box(9.3, 2.5, "Wärmesenke", "#eeeeee")
    box(5.0, 0.2, "TCS-Store 200 kWh_chem", "#f6c1e4")
    arrow((1.0, 5.3), (1.7, 4.7))
    arrow((2.35, 4.5), (4.65, 4.5), "PV_Eigenverbrauch")
    arrow((5.0, 5.3), (5.0, 4.85))
    arrow((5.35, 4.7), (6.3, 5.4))
    arrow((1.7, 4.3), (1.0, 3.8))
    arrow((2.2, 4.2), (3.3, 3.2), "PV_Batterie_Laden")
    arrow((3.8, 3.1), (4.75, 4.2), "Entladen")
    arrow((2.0, 4.15), (2.0, 2.35), "PV_Heizstab")
    arrow((1.0, 1.1), (1.75, 1.8), color="#cf1c90")
    arrow((2.3, 1.85), (4.7, 1.1), "Heizstab_TCS: η_chem", color="#cf1c90")
    arrow((2.35, 2.05), (7.65, 2.45), "η_Abwärme (bus2)", color="#e5584f")
    arrow((5.35, 1.1), (7.7, 2.3), "TCS_Entladung 10 kW", color="#cf1c90")
    arrow((5.35, 4.3), (7.75, 2.75), "Wärmepumpe COP(t)", color="#3969ac")
    arrow((8.3, 2.3), (8.9, 1.45))
    arrow((8.3, 2.7), (8.9, 3.55))
    arrow((8.35, 2.5), (8.85, 2.5))
    arrow((5.0, 0.65), (5.0, 0.4), ls=":")
    ax.set_title("Modellstruktur (präzisierte Systemskizze): PV-Strom nur über den PV-Bus zu TCS und Batterie")
    _save(fig, "systemskizze_modell.png")
