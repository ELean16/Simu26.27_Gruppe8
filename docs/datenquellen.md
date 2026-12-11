# Datenquellen

Die Datenquellen werden nach den Kriterien aus V05/V06 bewertet:

- **Herkunft/Seriosität:** Wer hat die Daten erzeugt?
- **Zeitliche und räumliche Auflösung**
- **Abdeckung:** Jahr 2025, Standort Köln
- **Aktualität**
- **Lizenz/Nachnutzbarkeit**
- **Reproduzierbarkeit:** API oder Skript
- **Bekannte Schwächen**

Die einzelnen Parameter stehen mit Wert, Einheit, Quelle und Abrufdatum in `config.yaml`. Alle Abrufe erfolgten am **11.12.2026**.

## Zeitreihen

| Datensatz | Quelle | Auflösung | Lizenz | Skript | Bewertung |
|---|---|---|---|---|---|
| Wetter Köln 2025 (Temperatur, GHI, DHI, Wind) | Open-Meteo Historical Weather API, Modell ERA5 (Copernicus/ECMWF) | 1 h, ~0,25° | CC BY 4.0 | `src/data/weather.py` | + jahresgenau, API, frei. − Die Reanalyse überschätzt die Strahlung bei Bewölkung, deshalb wird der PV-Ertrag bias-korrigiert (s. u.). |
| PV-Referenz 2020–2023 | PVGIS v5.3 (JRC), SARAH-3 | 1 h, ~5 km | frei (EU) | `src/data/pv.py` | + Satellitendaten, gilt als Referenz für PV-Erträge. − Endet 2023, daher nicht direkt für 2025 nutzbar. Die Präsentation plante „PVGIS 6“ für 2025; das ist nicht verfügbar. Begründung siehe unten. |
| Day-Ahead-Preis DE-LU 2025 | Energy-Charts API (Fraunhofer ISE), Daten BNetzA/SMARD | 1 h, ab 01.10.2025 ¼ h → Stundenmittel | CC BY 4.0 | `src/data/market.py` | + amtliche Herkunft, API. Abgleich: 576 statt 573 negative Stunden (BNetzA); der Unterschied kommt von der Stundenmittelung der ¼-h-Werte. |
| EE-Anteil an der Last 2025 | Energy-Charts `/public_power`, Reihe „Renewable share of load“ | ¼ h → 1 h | CC BY 4.0 | `src/data/market.py` | + konsistent mit der Preisquelle. − Bezieht sich auf die öffentliche Nettostromerzeugung (ohne Eigenverbrauch der Industrie). |
| Haushaltslastprofil | BDEW H25 (2025) inkl. Dynamisierung | ¼ h → 1 h | frei abrufbar | `src/data/household_load.py` | + aktuelles SLP (löst H0 ab), NRW-Feiertage. − Mittelprofil, keine Einzelhaushaltsspitzen. |
| Wärmelastprofil | BDEW/BGW-Gas-SLP (SigLinDe) via demandlib 0.2.2 | 1 h | MIT (demandlib) | `src/data/heat.py` | + temperaturabhängig, etabliert. − Statistisches Profil, auf TABULA skaliert. |
| COP der Wärmepumpe | Ruhnau et al. (2019), When2Heat | Formel | CC BY 4.0 (Paper) | `src/data/heat.py` | + peer-reviewed, für Energiesystemmodelle gemacht. − Generische Kurve, kein Herstellerkennfeld. |

## Kennwerte

| Größe | Wert | Quelle |
|---|---|---|
| Gebäude | TABULA EFH_J (2002–2009), Ist-Zustand: 146,5 m², 89,0 + 11,0 kWh/(m²a) → 14.650 kWh/a | IWU (2015): Deutsche Wohngebäudetypologie, 2. Aufl., Anhang C.3, S. 110 |
| Haushaltsstrom | 3.800 kWh/a | co2online Stromspiegel 2025 (4 Personen, EFH, ohne elektrische Warmwasserbereitung) |
| Festpreis | 39,6 ct/kWh | BDEW-Strompreisanalyse 10/2025 (Durchschnitt Haushalte 2025) |
| EEG-Vergütung | 7,94 ct/kWh (≤ 10 kWp, Teileinspeisung, IBN 02–07/2025), 0 bei negativem Preis | BNetzA `VergSaetzeFebbisJul25.xlsx` (in `data/raw`), § 51 EEG (Solarspitzengesetz) |
| Netzentgelt und Umlagen | 5,77 / 2,39 / 0,816 / 1,558 / 0,277 ct/kWh | RheinNetz GmbH, Preisblätter 2025 |
| Stromsteuer, MwSt | 2,05 ct/kWh, 19 % | StromStG § 3, UStG § 12 |
| TCS | η_chem 0,42 (real 0,33), η_Abwärme 0,55 | Brähmer (2025), BA FH Aachen/DLR, Abb. 3.1, Kap. 6.1, Tab. 9-4 |
| WP | 7,3 kW_th; Referenz-JAZ 3,72 | Brähmer (2025), S. 3, Fn. 3 |
| Wasserspeicher | Verlust 0,5 %/h | Vorlesung V06 |

## Abweichungen von der Präsentation und Begründungen

**PV-Erzeugung 2025.** PVGIS (SARAH-3) liefert nur Daten bis 2023. Die Präsentation nennt „PVGIS 6“; das ist keine Datenquelle für 2025. Deshalb wird der PV-Ertrag mit pvlib aus ERA5-Wetterdaten 2025 berechnet:

- Modellkette: Perez-Transposition, Faiman-Zelltemperatur, PVWatts.
- Danach folgt eine **monatliche Bias-Korrektur** auf PVGIS. Die Faktoren stammen aus 2020–2023 und liegen zwischen 0,77 (Januar) und 0,95.
- Ohne Korrektur liegt pvlib/ERA5 2023 um +9,3 % über PVGIS, vor allem im Winter. Das passt zur bekannten Überschätzung durch ERA5 bei Bewölkung.
- Out-of-sample-Test (Faktoren 2020–2022, Testjahr 2023): +0,65 % Abweichung, Korrelation der Stundenwerte 0,913.
- Ergebnis 2025: **1.093 kWh/kWp**. Das liegt über dem Kölner Durchschnitt von etwa 900–1000 kWh/kWp, weil 2025 ein sehr strahlungsreiches Jahr war: GHI 1.161 kWh/m² gegenüber 1.111 kWh/m² im Jahr 2023.

**Renewables.ninja** wurde nicht genutzt, weil kein API-Token vorlag. Die Validierung erfolgte deshalb nur gegen PVGIS.

**BDEW-Strompreisanalyse 10/2025.** Das Original-PDF ist nicht mehr abrufbar (HTTP 404). Die Komponenten für 2025 wurden mit der Ausgabe 10/2026 (S. 2, Vorjahreswerte) gegengeprüft.

## Rohdaten im Repository

Alle Rohdaten in `data/raw/` zusammen sind 9,3 MB groß und werden committet; die Vorgabe ist < 10 MB. Jedes Skript lädt fehlende Dateien automatisch neu. `python main.py` funktioniert also auch ohne `data/`.
