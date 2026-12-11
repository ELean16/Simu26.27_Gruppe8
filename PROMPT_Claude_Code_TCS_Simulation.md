# Prompt für Claude Code – Gruppe 08: TCS-Simulation mit PyPSA

> **So benutzt ihr diesen Prompt:** In VS Code den Ordner `Simulation von Energiesystemen` öffnen, Claude Code starten und eingeben:
> `Lies PROMPT_Claude_Code_TCS_Simulation.md vollständig und arbeite den Auftrag darin ab.`
> (Alternativ den gesamten Inhalt ab „## Rolle“ in Claude Code einfügen.)

---

## Rolle

Du bist ein erfahrener Energiesystemmodellierer und Python-Entwickler (PyPSA, pandas, pvlib) und arbeitest für die Projektgruppe 08 im Modul „Simulation von Energiesystemen“ (TH Köln, Prof. Nebel, WiSe 2026/27). Du arbeitest direkt in diesem VS-Code-Workspace unter Windows. Du schreibst wissenschaftlich sauberen, dokumentierten Clean Code und belegst jede Annahme mit einer Quelle.

## Zentrales Ziel: die Forschungsfrage

Die gesamte Simulation dient ausschließlich dazu, folgende Forschungsfrage **quantitativ und möglichst abschließend** zu beantworten:

> **Hauptfrage:** Um wie viel verringert ein thermochemischer Wärmespeicher auf Ca(OH)₂/CaO-Basis (200 kWh chemisch gespeichert, 20 kW elektrische Beladeleistung, 10 kW thermische Entladeleistung) den jährlichen Netzstrombezug und die Strombezugskosten eines Einfamilienhauses in Köln mit 10-kWp-PV-Anlage, Luft-Wasser-Wärmepumpe und Batteriespeicher im Wetter- und Strompreisjahr 2025, wenn er ausschließlich mit eigenem PV-Überschuss beladen wird – und wie verändert sich das Ergebnis, wenn er unter einem dynamischen Stromtarif zusätzlich in Stunden mit negativen Day-Ahead-Preisen aus dem Netz laden darf?

**Teilfragen**, die du ebenfalls mit Zahlen beantwortest:

1. **Netzbezug:** Wie hoch sind jährlicher Netzstrombezug (kWh/a), Strombezugskosten (€/a), Eigenverbrauchsquote und Autarkiegrad mit und ohne TCS (absolut und in %)?
2. **EE-Spitzen und negative Preise:** Welcher Anteil der TCS-Beladeenergie fällt in Stunden mit negativen Day-Ahead-Preisen bzw. mit hohem EE-Anteil im deutschen Netz, und welche Kosten spart die zusätzliche Netzbeladung bei negativen Preisen gegenüber der reinen PV-Beladung?
3. **Robustheit:** Wie empfindlich reagieren die Ergebnisse auf den Beladewirkungsgrad des TCS (ideal ≈ 42 % vs. realer Reaktor ≈ 33 %), auf die Nutzbarkeit der Beladeabwärme und auf die Speichergröße (100 / 200 / 400 kWh)?

Methode: stündliche Betriebsoptimierung (lineares Programm, Kostenminimierung mit perfekter Voraussicht) mit **PyPSA** über die 8760 Stunden des Jahres 2025. Rechtlicher Rahmen: Wegfall der EEG-Vergütung bei negativen Preisen für Neuanlagen ab 25.02.2025 (§ 51 EEG, „Solarspitzengesetz“) und dynamische Stromtarife (§ 41a EnWG).

Halte dich bei allen Entscheidungen an dieses Ziel. Alles, was nicht zur Beantwortung beiträgt, lässt du weg.

## Kontext im Ordner (zuerst lesen!)

- `Simulation Präsi 2.pdf` – unsere Präsentation: Fragestellung, Datenquellen, Systemgrenzen, Input/Output.
- Systemskizze (siehe unten) – Busse: Strom, Speicherbus, Wärme; Komponenten: Strombezug, PV, Batteriespeicher, Wärmepumpe, Heizstab→TCS, Wasserspeicher, elektrische Last, Wärmelast.
- `TCS/Bacherlorarbeit_Sven-Brähmer_3524141_2025.pdf` – **Hauptquelle für das TCS-Modell** (Abb. 3.1 Energiebilanz, Kap. 5.3 Wirkungsgraddefinition, Tab. 9-4 Zwischenergebnisse, Kap. 4.2 Betriebsweise mit Abwärme in den Warmwasserspeicher).
- `TCS/Schmidt-2020-…pdf`, `TCS/Cosquillo Mejia-2020/2024-…pdf`, `TCS/fenrg-13-1617554.pdf` – ergänzende Literatur zur Plausibilisierung (Entladeverhalten, Wirkungsgrade, Leistungen).
- `Vorlesungen/V01–V08_….pdf` – PyPSA-Konventionen aus der Vorlesung (Komponenten-API `n.components…`, Carrier, GlobalConstraint, Vorgehen „Subsystem → schrittweise erweitern“, Clean Code, Git; V03: Kriterien Forschungsfrage; V05/V06: Kriterien für Daten: Nutzbarkeit, Vollständigkeit, Eignung, Aufwand, Passung).

Lies die Präsentation, die Bachelorarbeit (mindestens Kap. 2, 3.3, 4.2, 5.3, 6.1, Tab. 9-4) und V04–V08 bevor du Code schreibst. Halte dich an die PyPSA-Schreibweise aus der Vorlesung und an die installierte PyPSA-Version (prüfe sie).

Systemskizze (Textfassung):
```
Strombezug ~ ----\            PV ~
                  \           /
Batteriespeicher -- Speicherbus <-Beladung/Entladung-> [Strom] --Heizstab--> TCS -- [Wärme] -- Wasserspeicher
                                                         |   \______Wärmepumpe______/   |
                                                     Elek. Last                      Wärmelast
```

## Arbeitsweise

1. **Plan zuerst:** Lies den Kontext, dann lege mir einen kurzen Umsetzungsplan vor (Modellstruktur, Datenquellen, Szenarien, Ordnerstruktur) und **stelle mir gesammelt alle offenen Fragen** (siehe „Rückfragen“ unten). Danach arbeitest du selbstständig.
2. **Subsystem → erweitern** (wie in V08): Starte mit PV + Haushaltslast + Netz, prüfe die Energiebilanz, dann schrittweise Batterie → Wärmepumpe + Wärmelast + Wasserspeicher → TCS → Szenarien. Nach jedem Schritt: lauffähig, getestet, committet.
3. Nutze eine virtuelle Umgebung (`python -m venv .venv`, PowerShell: `.venv\Scripts\Activate.ps1`) und eine `requirements.txt` mit festen Versionen (mind. `pypsa`, `pandas`, `numpy`, `pvlib`, `demandlib`, `requests`, `python-dotenv`, `pyyaml`, `matplotlib`, `highspy`). Solver: **HiGHS**.
4. Keine Zahl ohne Quelle: jeder Parameter steht in `config.yaml` mit Einheit, Wert, Quelle (Link oder Literaturstelle mit Seite) und Abrufdatum.

## Datenbeschaffung (übernimmst du komplett per Skript)

Schreibe für jeden Datensatz ein reproduzierbares Download-/Aufbereitungsskript in `src/data/`, speichere Rohdaten in `data/raw/` und stündliche, bereinigte Zeitreihen (8760 Werte, einheitliche Zeitzone, keine Lücken) in `data/processed/`. Dokumentiere in `docs/datenquellen.md` jede Quelle mit Bewertung nach den Kriterien aus V05/V06.

Standort Köln: ca. 50,94° N, 6,96° E.

| Eingangsgröße | Primärquelle | Hinweise |
|---|---|---|
| **PV-Erzeugung 2025** | Einstrahlung + Temperatur 2025 aus **ERA5/ERA5-Land über die Open-Meteo Historical Weather API** (CC BY 4.0, kein Key), PV-Leistung mit **pvlib** berechnen (10 kWp, 30° Neigung, Süd, 14 % Systemverluste – wie Referenzhaushalt bei Brähmer) | **Wichtig:** Renewables.ninja-Punktsimulationen reichen nur bis Ende 2024, PVGIS (SARAH-3) nur bis 2023 – beide liefern **kein 2025**. Deshalb: **Validierung** deiner pvlib-Pipeline für das Jahr 2024 gegen Renewables.ninja 2024 (API-Token aus `.env`, frage mich danach) und/oder PVGIS 2023 (Jahresertrag, Korrelation der Stundenwerte). Open-Meteo-Strahlung ist Mittel der vorangehenden Stunde → Sonnenstand auf Stundenmitte berechnen. Plausibilität: Jahresertrag Köln ca. 900–1000 kWh/kWp. |
| **Außentemperatur 2025** | gleiche Open-Meteo-/ERA5-Abfrage (stündlich) | Optional gegen DWD-Station Köln/Bonn prüfen. |
| **Haushaltsstrom (ohne WP)** | **BDEW-Standardlastprofil H25** (2025, bdew.de, Profile.zip) inkl. Dynamisierung und NRW-Feiertagen | Viertelstunden → Stundenmittel, skalieren auf Jahresverbrauch aus `config.yaml`. |
| **Wärmebedarf (Raumwärme + Trinkwarmwasser)** | **TABULA** (IWU) Gebäudetyp EFH (laut Präsi „EFH, J, Niveau 1“) für den Jahresnutzwärmebedarf; stündlicher Verlauf über BDEW-Wärme-SLP mit `demandlib` und den Temperaturen 2025 | Wohnfläche und spez. Bedarf in `config.yaml`; Ergebnis gegen TABULA-Jahreswert prüfen. |
| **Wärmepumpe** | Referenz-WP aus Brähmer: Viessmann Vitocal 200-S, 7,3 kW; temperaturabhängiger COP nach **Ruhnau et al. (2019), Scientific Data (When2Heat)** für Luft-WP mit Heizkurve (Vorlauf z. B. 35–55 °C), temperaturabhängige max. Leistung | Plausibilität: JAZ ca. 3–4 (Brähmer: 3,72). |
| **Day-Ahead-Preise 2025 (DE-LU)** | **Energy-Charts API** (Fraunhofer ISE) oder SMARD (BNetzA) | Seit Oktober 2025 viertelstündliche Day-Ahead-Produkte → auf Stundenmittel aggregieren. Kontrolle: 2025 gab es laut BNetzA/SMARD 573 Stunden mit negativen Preisen. |
| **EE-Anteil im deutschen Netz 2025** | Energy-Charts API (öffentliche Nettostromerzeugung) | Für Teilfrage 2 (Beladung in Stunden hoher EE-Erzeugung). |
| **Strompreise Endkunde** | Festpreis-Tarif: BDEW-Strompreisanalyse 2025 (Haushalte); dynamischer Tarif: Day-Ahead + Netzentgelt (Netzbetreiber Köln) + Umlagen + Stromsteuer + MwSt | Recherchieren, Quellen angeben; Aufschläge als Parameter. |
| **Einspeisevergütung** | EEG-Vergütung 2025 für ≤ 10 kWp Teileinspeisung (BNetzA-Veröffentlichung) | **0 ct/kWh in Stunden mit negativem Day-Ahead-Preis** (§ 51 EEG, Neuanlage mit Smart Meter). |
| **TCS-Kennwerte** | Bachelorarbeit Brähmer (siehe nächster Abschnitt) | – |

Falls ein Download scheitert (Netzwerk, Key, geänderte API): melde es mir, nenne die Alternative und arbeite mit der nächstbesten wissenschaftlich zitierfähigen Quelle weiter. Erfinde niemals Daten.

## Modellierung des TCS (Kern der Arbeit)

Vorgaben der Gruppe: **Kapazität 200 kWh** (interpretiert als **chemisch gespeicherte Energie**, analog zur Moduldefinition bei Brähmer „20 kWh chemisch gespeichert“), **Beladeleistung 20 kW elektrisch** (Heizstab/Heizwendel), **Entladeleistung 10 kW thermisch**, **keine Selbstentladung**, **verlustfreie Abgabe der chemisch gespeicherten Energie**. Die Verhältnisse aus der Bachelorarbeit gelten skaliert auch für diese Größe.

Die beim Laden zugeführte Energie wird **nicht vollständig chemisch gespeichert**. Aus der idealen Energiebilanz der Dehydratisierung (Brähmer, Abb. 3.1; zugeführt 49,7 + 104,4 = 154,1 kJ/mol) ergibt sich je kWh elektrischer Beladeenergie:

| Anteil | kJ/mol | Anteil an Beladeenergie | Verbleib im Modell |
|---|---|---|---|
| Chemisch gespeichert (Langzeit, Hydratisierungsenthalpie) | 65,1 | **≈ 0,42** | TCS-Store, verlustfrei |
| Sofortige Abwärme (Kondensation Wasserdampf) | 61,2 | ≈ 0,40 | sofort auf Wärme-Bus (Brähmer Kap. 4.2: Abwärme → Warmwasserspeicher) |
| Kurzzeit-sensible Wärme (heißes CaO, rekuperierbar) | 23,5 | ≈ 0,15 | Basisfall: auf Wärme-Bus |
| Rest/Verluste | ≈ 4,3 | ≈ 0,03 | geht verloren |

Gegenprobe Brähmer Kap. 6.1: 20 kWh chemisch benötigen im Idealfall ca. 47 kWh Beladung (20/47 ≈ 0,43). Realer Reaktor mit sensiblen Reaktormassen (Tab. 9-4: 71,0 MJ Hydratisierungsenthalpie / 215,1 MJ Beladeenergie ohne Verluste) → **η_chem ≈ 0,33** als Sensitivität. Prüfe diese Zahlen selbst in der Arbeit nach und dokumentiere die Herleitung in `docs/methodik.md`.

Umsetzung in PyPSA (Vorschlag – begründe Abweichungen):

- Bus `TCS` (chemischer Speicherinhalt) mit **Store** `TCS` (`e_nom = 200 kWh`, `standing_loss = 0`, `e_cyclic = True`, damit kein „geschenkter“ Anfangsinhalt das Jahresergebnis verfälscht).
- Bus `Heizstab_in` und ein **Multi-Output-Link** `Heizstab_TCS`: `bus0 = Heizstab_in`, `bus1 = TCS` mit `efficiency = η_chem` (0,42), `bus2 = Wärme` mit `efficiency2 = η_abwärme` (0,55), `p_nom = 20 kW` (elektrisch). So begrenzt ein einziger Link die gesamte Beladeleistung.
- Link `TCS_Entladung`: `TCS → Wärme`, `efficiency = 1,0`, `p_nom = 10 kW`.
- **Wärme-Senke** auf dem Wärme-Bus (z. B. Generator mit `p_min_pu = -1`, `p_max_pu = 0` und minimalen Kosten), damit überschüssige Beladeabwärme im Sommer abgeführt werden kann, statt das Problem unlösbar zu machen. Die abgeführte Wärmemenge wird als eigene Kennzahl ausgewiesen.

### „Nur PV-Überschuss“ physikalisch erzwingen

Wenn PV und Netzbezug am selben Strom-Bus hängen, kann das LP nicht unterscheiden, woher der Heizstab-Strom kommt. Deshalb:

- Eigener Bus `PV` (PV-Generator), Links `PV → Strom`, `PV → Heizstab_in`, `PV → Batterie-Beladung` und Einspeisung aus dem PV-Bus.
- Netzbezug speist **nur** den Strom-Bus (Haushalt, Wärmepumpe). Die Batterie lädt in den PV-only-Szenarien nur aus PV.
- Netzladung des TCS (nur Szenario S3): eigener Generator `Netzbezug_TCS` (dynamischer Preis) → Link `Netz → Heizstab_in` mit `p_max_pu(t) = 1`, wenn Day-Ahead-Preis < 0, sonst 0.
- Dokumentiere in `docs/methodik.md`, dass diese Busstruktur die Skizze modelltechnisch präzisiert (aktualisierte Skizze als Abbildung erzeugen).

### Ökonomischer Zielkonflikt (bewusst prüfen)

1 kWh PV-Strom im TCS ergibt ≈ 0,42 kWh speicherbare Wärme, die später nur ≈ 0,42/COP ≈ 0,1–0,15 kWh WP-Strom ersetzt. Bei einer Einspeisevergütung von ca. 8 ct/kWh wird ein Kostenminimierer den TCS daher kaum aus PV laden. Deshalb zwei Zielfunktionsvarianten für die PV-only-Beladung:
- **S1 (Netzbezug minimieren):** Festpreis-Bezug, Einspeisung nur mit sehr kleinem Tie-Breaker-Erlös (z. B. 0,01 ct/kWh), damit der TCS nur geladen wird, wenn das den Netzbezug real senkt. Das beantwortet die Hauptfrage direkt.
- **S2 (reale Anreize):** Festpreis-Bezug und echte EEG-Vergütung (0 bei negativen Preisen). Zeigt, ob der TCS unter heutigen Marktbedingungen überhaupt geladen würde.
Diskutiere den Unterschied in den Ergebnissen ausdrücklich, denn genau das ist der kritische Punkt für die mündliche Prüfung.

## Weitere Komponenten (Startwerte in `config.yaml`, als Annahme kennzeichnen und mich bestätigen lassen)

- PV: 10 kWp (Brähmer-Referenzhaushalt, 4 Personen).
- Batterie: 10 kWh, 5 kW, Lade- und Entladewirkungsgrad je 0,95, geringe Selbstentladung, `e_cyclic = True`.
- Wärmepumpe: Link Strom → Wärme, `efficiency = COP(t)`, thermische Nennleistung 7,3 kW (temperaturabhängige Leistungsgrenze über `p_max_pu`).
- Wasserspeicher: z. B. 500 l, ΔT = 40 K (≈ 23 kWh), Selbstentladung 0,5 %/h (Wert aus Vorlesungsübung), `e_cyclic = True`.
- Haushaltsstrom: Jahresverbrauch für 4 Personen ohne WP (Quelle angeben).

## Szenarien

| ID | TCS | Beladung TCS | Tarif / Zielfunktion |
|---|---|---|---|
| S0 | nein | – | Festpreis, Netzbezug minimieren (Referenz) |
| S1 | ja | nur PV-Überschuss | Festpreis, Netzbezug minimieren |
| S2 | ja | nur PV-Überschuss | Festpreis + reale EEG-Vergütung (Kostenminimierung) |
| S0-dyn | nein | – | dynamischer Tarif (Referenz für S3) |
| S3 | ja | PV-Überschuss + Netz nur bei Day-Ahead < 0 | dynamischer Tarif (Kostenminimierung) |

Sensitivitäten auf S1 und S3: η_chem ∈ {0,33; 0,42}, Abwärme nutzbar ∈ {ja (0,55); nein (0)}, TCS-Kapazität ∈ {100; 200; 400} kWh. Optional, wenn Zeit bleibt: PV-Leistung ±50 %.

## Kennzahlen (Output, passend zur Präsentation)

Je Szenario in `results/kpis.csv` und als Tabelle in `docs/ergebnisse.md`:
- Netzstrombezug gesamt / davon WP / davon TCS (kWh/a); Δ gegenüber Referenz absolut und in %.
- Strombezugskosten, Einspeiseerlöse, Netto-Stromkosten (€/a); Δ gegenüber Referenz.
- PV-Eigenverbrauch, Einspeisung, Eigenverbrauchsquote, Autarkiegrad.
- WP-Wärme, WP-Strom, Jahresarbeitszahl.
- TCS: Beladeenergie elektrisch (aus PV / aus Netz), chemisch eingespeichert, Wärmeabgabe aus Entladung, genutzte Beladeabwärme, über die Wärme-Senke abgeführte Wärme, äquivalente Vollzyklen.
- **Teilfrage 2:** Anteil der TCS-Beladeenergie in Stunden mit negativem Day-Ahead-Preis und in Stunden mit hohem EE-Anteil (z. B. oberstes Quartil), mittlerer Preis der Beladeenergie (ct/kWh), Kostenersparnis S3 vs. S0-dyn.

Abbildungen (`results/figures/`, PNG, deutsch beschriftet, Einheiten): Jahresverlauf des TCS-Ladezustands (saisonale Verschiebung!), Monatsbilanz Strom und Wärme je Szenario, Beispielwochen Sommer/Winter (Dispatch), Beladung vs. Day-Ahead-Preis (Scatter), Sensitivitäts-Balkendiagramm, aktualisierte Systemskizze.

## Validierung und Plausibilität (Pflicht, vor den Ergebnissen)

- Energiebilanz jedes Busses über das Jahr schließt (Toleranz < 0,1 %); als automatisierte Tests in `tests/`.
- S1 ohne TCS (`e_nom = 0`) reproduziert S0 exakt.
- In S1/S2 fließt nachweislich kein Netzstrom in den TCS oder die Batterie.
- PV-Jahresertrag, Wärmebedarf, JAZ und Haushaltsverbrauch liegen im plausiblen Bereich (mit Literaturwert vergleichen).
- 2–3 Hypothesentests wie in V08, z. B.: „Sinkt η_chem, sinkt die Reduktion des Netzbezugs“; „Ohne negative Preise ist S3 = S1“; „Mit größerer Kapazität steigt die saisonale Verschiebung, aber mit abnehmendem Grenznutzen“.
- Nenne die Grenzen des Modells in `docs/methodik.md`: perfekte Voraussicht (überschätzt den Nutzen), stündliche Auflösung, lineares TCS-Modell ohne Reaktionskinetik/Mindestleistung/Aufheizphase, idealisierte Abwärmenutzung, keine Investitionskosten.

## Projektstruktur

```
├── README.md                 # Ziel, Forschungsfrage, Installation, Ausführung, Ergebnisse auf einen Blick
├── config.yaml               # alle Parameter mit Einheit + Quelle
├── requirements.txt
├── main.py                   # ein Befehl: Daten laden → alle Szenarien rechnen → Auswertung
├── src/
│   ├── data/                 # je ein Modul pro Datensatz (Download + Aufbereitung)
│   ├── model.py              # Aufbau des PyPSA-Netzwerks (Funktionen pro Komponente)
│   ├── scenarios.py          # Szenario-Definitionen
│   └── evaluate.py           # KPIs + Abbildungen
├── data/raw/  data/processed/
├── results/                  # kpis.csv, figures/
├── docs/                     # methodik.md, datenquellen.md, ergebnisse.md
└── tests/
```

`python main.py` muss auf einem frischen Rechner (nach `pip install -r requirements.txt`) alles reproduzieren.

## Git und GitHub

- Das Repository der Gruppe 8 existiert bereits. Prüfe mit `git status` / `git remote -v`, ob dieser Ordner damit verbunden ist. Wenn nicht: **frag mich nach der Repo-URL** und klone bzw. verbinde es. Lege kein neues Repository an, ohne mich zu fragen.
- Arbeite auf einem Branch (z. B. `feature/tcs-simulation`), committe nach jedem funktionsfähigen Zwischenschritt mit aussagekräftigen Nachrichten und pushe regelmäßig. Öffne am Ende einen Pull Request nach `main` mit Zusammenfassung der Ergebnisse (per `gh`-CLI, falls installiert). Frage mich vor dem ersten Push, ob direkt auf `main` gepusht werden soll.
- `.gitignore`: `.venv/`, `.env` (API-Token!), `__pycache__/`, und **die PDFs in `Vorlesungen/` und `TCS/` sowie die Präsentation** (urheberrechtlich geschützt, gehören nicht ins Repo). Aufbereitete Daten in `data/processed/` committen (klein, wichtig für Reproduzierbarkeit); große Rohdaten nur, wenn < 10 MB.
- Niemals Tokens oder Passwörter committen.

## Rückfragen, die du mir zu Beginn gesammelt stellst

1. GitHub-Repo-URL von Gruppe 8 und ob direkt auf `main` oder per Pull Request.
2. Bestätigung oder Korrektur der Annahmen: PV 10 kWp (30°, Süd), Batterie 10 kWh/5 kW, WP 7,3 kW, Wasserspeicher 500 l, Haushaltsstrom-Jahresverbrauch, TABULA-Gebäudetyp und Wohnfläche.
3. Ob die 200 kWh als chemisch gespeicherte Energie gemeint sind (Annahme) oder als elektrische Beladeenergie.
4. Renewables.ninja-API-Token für die Validierung (in `.env`), falls vorhanden.

Wenn ich eine Frage nicht beantworte, triff die begründete Standardannahme aus diesem Prompt, dokumentiere sie in `config.yaml` und mach weiter.

## Definition of Done

- [ ] `python main.py` läuft fehlerfrei durch, alle Tests grün.
- [ ] Alle Datensätze automatisiert beschafft, Quellen dokumentiert und bewertet.
- [ ] Alle Szenarien und Sensitivitäten gerechnet, KPIs und Abbildungen erzeugt.
- [ ] `docs/ergebnisse.md` beantwortet Hauptfrage und Teilfragen 1–3 **explizit mit Zahlen**, ordnet sie ein (Relevanz, kritische Reflexion der Methode, Grenzen) und endet mit einem Fazit in 3–5 Sätzen, das wir direkt in der Präsentation verwenden können.
- [ ] Alles auf GitHub im Repo der Gruppe 8 (Branch + Pull Request oder `main`, wie abgestimmt).
