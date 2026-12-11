# Methodik

Gruppe 08 · Simulation von Energiesystemen (TH Köln, Prof. Nebel, WiSe 2026/27)

## 1 Modellansatz

- **Werkzeug:** PyPSA 1.4 mit linopy und dem LP-Solver HiGHS.
- **Optimierung:** lineare Einsatzoptimierung über 8760 Stunden des Jahres 2025 mit perfekter Voraussicht.
- **Zeitbasis:** UTC-Stundenanfang. Für PyPSA wird der Index ohne Zeitzonenattribut übergeben, die Werte sind trotzdem UTC.
- **Komponentendimensionen sind fest vorgegeben:** Es findet keine Kapazitätsoptimierung statt.
- **Zielfunktion:** Das Modell minimiert die Summe der variablen Kosten (`marginal_cost`). Wie die Szenarien den Netzbezug oder die Kosten minimieren, beschreibt Abschnitt 5.

Das Modell wurde schrittweise aufgebaut, wie in V08 empfohlen:

1. PV, Haushaltslast und Netz,
2. Batterie,
3. Wärmepumpe mit Wärmebus und Wasserspeicher,
4. TCS,
5. Szenarien.

Jeder Komponente entspricht eine Funktion in `src/model.py`.

## 2 Busstruktur

![Systemskizze](../results/figures/systemskizze_modell.png)

| Bus | Träger | Zweck |
|---|---|---|
| `PV` | Strom | Ausgang des PV-Generators. Von hier gehen alle PV-Pfade ab. |
| `Strom` | Strom | Hausnetz mit Haushaltslast, Wärmepumpe, Back-up-Heizstab und Netzbezug. |
| `Batterie` | Batterie | Innerer Bus der Batterie. Er hat nur einen Zufluss vom PV-Bus. |
| `Heizstab_in` | Strom | Elektrischer Eingang des TCS-Heizstabs. |
| `TCS` | chemisch | Speicherinhalt Ca(OH)₂ ⇌ CaO + H₂O in kWh_chem. |
| `Wärme` | Wärme | Heizungs- und Trinkwasserwärme mit Wasserspeicher, Wärmelast und Wärmesenke. |

### Warum ein eigener PV-Bus?

Der Auftrag fordert, dass TCS und Batterie in S1 und S2 **nur aus PV** geladen werden. Die Busstruktur erzwingt das physikalisch:

- Der Netzbezug hängt am Bus `Strom`.
- Batterie und Heizstab sind nur über Links vom Bus `PV` aus erreichbar.
- Es gibt keine Verbindung `Strom → PV`.

Netzstrom kann diese Speicher deshalb nicht erreichen. Ein Test prüft das zusätzlich (`tests/test_model.py`). Das Muster entspricht dem PV-Bus mit Eigenverbrauchs- und Einspeise-Link aus V08, Übung 5.

### Einspeisung

Die Einspeisung ist ein Generator am PV-Bus:

- `p_max_pu = 0` und `p_min_pu = −1`, die Leistung ist also nur negativ oder null.
- `marginal_cost` = Vergütung. Weil `p < 0` ist, entsteht ein Erlös.
- Die Einspeiseleistung ist durch die Wechselrichterleistung begrenzt.

### Netzladung in S3

In S3 hängt ein zweiter Generator `Netzbezug_TCS` direkt am Bus `Heizstab_in`:

- `p_nom` = 20 kW.
- `p_max_pu` = 1, wenn der Day-Ahead-Preis kleiner als 0 ist, sonst 0.
- Bezahlt wird der dynamische Tarif.

Das ist eine Vereinfachung gegenüber einer zusätzlichen Link-Kette vom Netz zum Heizstab, mit identischer Wirkung. Die Netzladung lässt sich so direkt auswerten, getrennt vom übrigen Netzbezug.

## 3 Thermochemischer Speicher (TCS)

Der TCS besteht aus drei PyPSA-Komponenten.

**1. `Heizstab_TCS`:** ein Multi-Output-Link mit 20 kW_el.

- Eingang ist `Heizstab_in`.
- `bus1 = TCS` mit dem Wirkungsgrad η_chem.
- `bus2 = Wärme` mit dem Wirkungsgrad η_Abwärme.

Die Werte stammen aus der Energiebilanz der Beladung (Brähmer 2025, Abb. 3.1, je mol Ca(OH)₂):

| Anteil | kJ/mol | Anteil an 154,1 kJ/mol |
|---|---|---|
| Reaktionsenthalpie (chemisch gespeichert) | 65,1 | **0,42 → η_chem** |
| Kondensationswärme des Wasserdampfs | 61,2 | 0,40 |
| sensible Wärme CaO | 23,5 | 0,15 |
| Rest (Verluste) | 4,3 | 0,03 |

Daraus folgt:

- **η_Abwärme = 0,40 + 0,15 = 0,55.**
- Die Gegenprobe passt: Laut Kap. 6.1 entsprechen 20 kWh chemisch etwa 47 kWh Beladeenergie, also 0,43.
- Für die Sensitivität wird zusätzlich η_chem = 0,33 betrachtet. Das ist der reale Wert aus Tab. 9-4: 71,0 MJ / 215,1 MJ.
- Die Abwärme fließt wie in Kap. 4.2 in den Warmwasserspeicher. Im Modell geht sie direkt auf den Bus `Wärme`. Kann sie nicht genutzt werden, nimmt die Wärmesenke sie mit kleinen Strafkosten auf.

**2. Store `TCS`:**

- `e_nom` = 200 kWh_chem.
- `standing_loss` = 0: Die chemisch gespeicherte Energie verliert nichts.
- `e_cyclic` = True: Der Speicherinhalt ist am Jahresanfang und am Jahresende gleich, Energie entsteht also nicht aus dem Nichts.

**3. `TCS_Entladung`:** ein Link TCS → Wärme mit η = 1 und 10 kW_th. Die Entladung ist laut Vorgabe verlustfrei.

Bilanz je kWh_el Beladung, wenn die gesamte Abwärme genutzt wird:

- 0,42 kWh_th später, saisonal verschiebbar,
- plus 0,55 kWh_th sofort,
- zusammen 0,97 kWh_th.

Zum Vergleich liefert die Wärmepumpe 2,8–4,1 kWh_th je kWh_el. Physikalisch lohnt sich der TCS also nur, wenn der Strom sonst wertlos wäre: Abregelung, Einspeisung zu 0 ct oder negative Preise.

## 4 Weitere Komponenten

| Komponente | Umsetzung | Parameter (Quelle siehe `config.yaml`) |
|---|---|---|
| PV | Generator am PV-Bus, `p_max_pu` = Kapazitätsfaktor | 10 kWp, 30°, Süd, 14 % Verluste |
| Batterie | Store am Bus `Batterie` mit Lade- und Entlade-Link | 10 kWh, 5 kW, η 0,95/0,95, Selbstentladung 0,004 %/h |
| Wärmepumpe | Link Strom → Wärme, `efficiency = COP(t)` | P_el,nom = 7,3 kW_th / COP(A2/W35) = 2,35 kW, siehe Hinweis unten |
| Back-up-Heizstab | Link Strom → Wärme, η = 1 | 9 kW. Dient nur der Lösbarkeit. Er wird praktisch nicht genutzt (≤ 34 kWh/a). |
| Wasserspeicher | Store am Bus `Wärme` | 500 l · 40 K = 23,3 kWh, Verlust 0,5 %/h (V06) |
| Wärmesenke | Generator mit p ≤ 0 | Strafkosten 0,001 ct/kWh |

Hinweis zur Wärmepumpe: Weil P_el fest ist, steigt die thermische Leistung mit dem COP. Der Tiefstwert über das Jahr liegt bei 6,65 kW_th und damit über der Spitzenlast von 5,95 kW.

### COP

Der COP folgt Ruhnau et al. (2019), Gl. 4 und 6:

- COP = 0,85 · (6,08 − 0,09 ΔT + 0,0005 ΔT²) mit ΔT ≥ 15 K.
- Senkentemperatur der Fußbodenheizung: 30 − 0,5·T_Luft.
- Senkentemperatur Warmwasser: 50 °C.

Raumwärme und Warmwasser fließen über ihre stündlichen Wärmeanteile in einen gemeinsamen COP_mix ein. Gemittelt wird harmonisch über den Strombedarf. Die modellierte Jahresarbeitszahl liegt bei 3,63–3,65. Zum Vergleich: Die reale WP im Referenzhaus von Brähmer (2025) erreicht 3,72.

## 5 Szenarien und Zielfunktion

| ID | TCS | Beladung | Tarif | Einspeisewert in der Zielfunktion |
|---|---|---|---|---|
| S0 | – | – | Festpreis 39,6 ct | 0,01 ct (Tie-Breaker) → Zielfunktion ≈ min. Netzbezug |
| S1 | 200 kWh | nur PV | Festpreis | 0,01 ct → min. Netzbezug |
| S2 | 200 kWh | nur PV | Festpreis | EEG 7,94 ct, 0 ct bei DA < 0 (+ Tie-Breaker) |
| S0-dyn | – | – | dynamisch | wie S2 |
| S3 | 200 kWh | PV + Netz bei DA < 0 | dynamisch | wie S2 |
| *S0-kosten* | – | – | Festpreis | wie S2 (Hilfsszenario: Referenz für S2) |
| *S3-PV* | 200 kWh | nur PV | dynamisch | wie S2 (Hilfsszenario: trennt den Effekt der Netzladung ab) |

- **Dynamischer Tarif:** Er ergibt sich als 1,19 · (DA + 2,0 Aufschlag + 5,77 NNE + 2,39 KA + 0,816 Offshore + 1,558 §19 + 0,277 KWKG + 2,05 StromSt) in ct/kWh. Der Endpreis wird erst bei DA < −148,6 €/MWh negativ; das war 2025 in 3 Stunden der Fall.
- **Kostenbewertung:** Alle Kosten-KPIs werden **ex post mit realen Preisen** berechnet. Das gilt auch für S0 und S1, deren Zielfunktion den Netzbezug minimiert.
- **Grundpreise** werden nicht betrachtet. Sie sind in allen Varianten gleich und ändern daher keine Differenz.

### Warum S0-kosten?

S0 minimiert den Netzbezug, S2 die Kosten. Ein Vergleich S2 gegen S0 würde den TCS-Effekt mit dem Wechsel der Zielfunktion vermischen. Allein dieser Wechsel spart in S0 schon 66 €/a, weil die Batterie dann gezielt in Stunden mit 0-ct-Vergütung geladen wird. Deshalb ist S0-kosten die Referenz für S2.

## 6 Validierung

| Prüfung | Ergebnis | Ort |
|---|---|---|
| Energiebilanz aller Busse < 0,1 % | max. 5·10⁻¹⁷ (relativ), stündliches Residuum < 10⁻⁶ kW | `results/energiebilanzen*.csv`, Test |
| S1 mit e_nom = 0 reproduziert S0 | Netzbezug identisch (< 0,001 kWh) | Test |
| Kein Netzstrom in TCS oder Batterie (S1, S2) | strukturell und numerisch 0 | Test |
| Netzladung in S3 nur bei DA < 0 | erfüllt | Test |
| PV-Ertrag | 1.093 kWh/kWp (2025). Out-of-sample-Abweichung zu PVGIS 2023: 0,65 % | `data/processed/pv_validierung.csv` |
| Wärmebedarf | 14.650 kWh = TABULA-Wert (exakt skaliert), Spitzenlast 5,95 kW | Test |
| JAZ | 3,57 bis 3,65 (Referenz 3,72) | Test |
| Haushalt | 3.800 kWh, Spitze 0,86 kW | Test |
| Negative Preisstunden | 576 Stundenmittel gegenüber 573 laut BNetzA (Abweichung durch Mittelung der ¼-h-Werte ab 10/2025) | Test |

Zusätzlich gibt es drei Hypothesentests im Stil von V08. Die Ergebnisse stehen in `results/hypothesentests.csv` und `docs/ergebnisse.md`.

## 7 Modellgrenzen

- **Perfekte Voraussicht:** Das LP kennt Wetter, Lasten und Preise des ganzen Jahres. Die Ergebnisse sind daher eine Obergrenze für das, was eine reale Regelung erreicht. Für die saisonale TCS-Bewirtschaftung ist das besonders optimistisch.
- **Linearität:** Wirkungsgrade sind konstant. Teillastverhalten, Mindestleistungen, Taktung und An- und Abfahrverluste fehlen.
- **TCS-Thermodynamik vereinfacht:** Die Reaktionskinetik, die Temperaturniveaus (Dehydratisierung bei ca. 450–510 °C, Heizwendel bis 800 °C; Brähmer 2025, Kap. 3), die Wasserdampfführung und der Zeitbedarf der Entladung sind nicht abgebildet. Dass die Abwärme vollständig nutzbar ist, ist eine Obergrenze.
- **Wärmebedarf:** BDEW-SLP über demandlib, skaliert auf den TABULA-Normbedarf. Eine Klimakorrektur für 2025 findet nicht statt, und Gebäudedynamik sowie Speicherverhalten der Gebäudemasse fehlen.
- **Warmwasser:** Das Warmwasserprofil stammt aus demandlib (Tagesgang). Legionellenschaltungen werden nicht abgebildet.
- **Haushaltsprofil:** Das H25-SLP ist ein Mittel vieler Haushalte. Reale Einzelhaushalte haben deutlich höhere Spitzen, deshalb ist der Eigenverbrauch eher überschätzt.
- **PV:** ERA5-Strahlung mit monatlicher Bias-Korrektur auf PVGIS-SARAH-3 (2020–2023). Verschattung und Degradation fehlen.
- **Preise:** Day-Ahead-Stundenmittel (ab Oktober 2025 aus ¼-h-Preisen). Der dynamische Tarif ist ein Modelltarif mit angenommenem Lieferantenaufschlag. Die § 14a-Netzentgeltreduktion wird nicht berücksichtigt.
- **Investitionskosten:** Sie werden nicht betrachtet, es gibt keine Wirtschaftlichkeitsrechnung über die Lebensdauer. Belastbare Kostendaten für einen Ca(OH)₂-Hausspeicher liegen nicht vor.
