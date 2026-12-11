# TCS-Simulation · Gruppe 08

Modul *Simulation von Energiesystemen*, TH Köln, Prof. Nebel, WiSe 2026/27

**Forschungsfrage:** Wie stark lassen sich Netzbezug und Stromkosten eines Einfamilienhauses in Köln senken? Das Haus hat PV, eine Luft-Wärmepumpe, eine Batterie und einen Warmwasserspeicher. Ergänzt wird ein thermochemischer Speicher (TCS, Ca(OH)₂/CaO), der nur aus PV-Überschuss beladen wird. Und was ändert sich mit einem dynamischen Tarif, wenn der TCS bei negativem Day-Ahead-Preis auch aus dem Netz laden darf?

**Methode:** stündliches PyPSA-LP für 8760 Stunden des Jahres 2025, gelöst mit HiGHS, perfekte Voraussicht.

## Ergebnis in Kürze

| | Δ Netzbezug | Δ Netto-Stromkosten |
|---|---|---|
| S1 gegenüber S0: TCS nur aus PV, Ziel min. Netzbezug | −138 kWh/a (−5,4 %) | +8 €/a |
| S2 gegenüber S0-kosten: TCS nur aus PV, reale EEG-Vergütung | −84 kWh/a (−3,3 %) | −39 €/a (−5,9 %) |
| S3 gegenüber S0-dyn: dynamischer Tarif mit Netzladung bei DA < 0 | −20 kWh/a (−0,8 %) | −40 €/a (−10,4 %) |

Details, Teilfragen, Sensitivitäten, Reflexion und Fazit stehen in [`docs/ergebnisse.md`](docs/ergebnisse.md).

## Schnellstart

Voraussetzung ist Python 3.12.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1      # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python main.py                    # alles: Daten, Szenarien, Sensitivitäten, Abbildungen (~8 min)
python main.py --quick            # nur Hauptszenarien (~1 min)
python -m pytest                  # Validierungstests (~40 s)
```

Fehlende Rohdaten lädt `main.py` automatisch herunter: Open-Meteo, PVGIS, Energy-Charts und BDEW. Ein API-Token ist nicht nötig.

## Struktur

```
config.yaml           alle Parameter mit Wert, Einheit, Quelle, Abrufdatum (+ Annahmen)
main.py               ein Befehl für alles
src/config.py         Pfade, Konfiguration, Zeitindex (UTC)
src/data/             ein Modul je Datensatz (Download → data/raw → data/processed)
  weather.py          ERA5-Wetter Köln (Open-Meteo)
  pv.py               PV-Kapazitätsfaktor (pvlib) + Bias-Korrektur/Validierung gegen PVGIS
  household_load.py   BDEW H25 inkl. Dynamisierung, NRW-Feiertage
  heat.py             Wärmebedarf (TABULA EFH_J, demandlib) und COP (When2Heat)
  market.py           Day-Ahead-Preise und EE-Anteil (Energy-Charts), dynamischer Tarif
src/model.py          PyPSA-Netzwerk, eine Funktion je Komponente
src/scenarios.py      Szenarien S0–S3 und Sensitivitäten
src/evaluate.py       KPIs, Bus-Bilanzen, Hypothesentests, Abbildungen
data/raw/             Rohdaten (9,3 MB)
data/processed/       stündliche, lückenlose Zeitreihen (8760 Werte, UTC)
results/kpis.csv      Kennzahlen der Hauptszenarien (+ Sensitivitäten, Bilanzen, Hypothesen)
results/figures/      Abbildungen (PNG, deutsche Beschriftung)
docs/                 methodik.md · datenquellen.md · ergebnisse.md
tests/                pytest: Bilanzen, Grenzfälle, Ladepfade, Datenplausibilität
```

## Szenarien

| ID | TCS | Beladung | Tarif / Ziel |
|---|---|---|---|
| S0 | nein | – | Festpreis, min. Netzbezug |
| S1 | ja | nur PV | Festpreis, min. Netzbezug |
| S2 | ja | nur PV | Festpreis + reale EEG-Vergütung (0 ct bei negativem Preis), min. Kosten |
| S0-dyn | nein | – | dynamischer Tarif, min. Kosten |
| S3 | ja | PV + Netz bei DA < 0 | dynamischer Tarif, min. Kosten |
| S0-kosten, S3-PV | | | Hilfsszenarien für faire Vergleiche (siehe Methodik) |

## Lizenzen der Daten

- ERA5/Open-Meteo, Energy-Charts/SMARD und When2Heat: CC BY 4.0.
- PVGIS: JRC/EU.
- BDEW-Profile: frei abrufbar.
- Vorlesungsunterlagen, die TCS-Bachelorarbeit und die Präsentation sind urheberrechtlich geschützt. Sie liegen deshalb **nicht** im Repository (siehe `.gitignore`).
