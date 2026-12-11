# Ergebnisse

Grundlage sind das Wetter- und Preisjahr 2025 mit Standort Köln, ein EFH nach TABULA EFH_J (14,65 MWh Wärme pro Jahr), 3,8 MWh Haushaltsstrom, 10 kWp PV, 10 kWh Batterie und eine Luft-WP mit 7,3 kW. Der Basisfall des TCS hat 200 kWh_chem, η_chem 0,42 und η_Abwärme 0,55.

Alle Werte stammen aus `results/kpis.csv`, `results/kpis_sensitivitaeten.csv` und `results/hypothesentests.csv` und werden mit `python main.py` neu erzeugt.

**Kosten** sind Netto-Stromkosten in €/a: Bezugskosten minus Einspeiseerlöse, real bewertet, ohne Grundpreise.

## Übersicht der Hauptszenarien

| | S0 | S1 | S0-kosten | S2 | S0-dyn | S3 |
|---|---|---|---|---|---|---|
| Netzbezug [kWh/a] | 2.549 | **2.411** | 2.549 | 2.465 | 2.637 | 2.617 |
| davon für den TCS aus dem Netz [kWh/a] | – | 0 | – | 0 | – | 60 |
| Einspeisung [kWh/a] | 5.459 | 4.539 | 5.421 | 4.388 | 5.429 | 4.405 |
| davon bei negativem Preis (0 ct) [kWh/a] | 1.980 | 1.852 | 1.107 | 0 | 1.115 | 12 |
| Eigenverbrauchsquote | 50,0 % | 58,5 % | 50,4 % | 59,8 % | 50,3 % | 59,7 % |
| Autarkiegrad | 67,7 % | 72,2 % | 67,7 % | 72,1 % | 66,8 % | 70,8 % |
| Bezugskosten [€/a] | 1.009 | 955 | 1.009 | 976 | 732 | 698 |
| Einspeiseerlöse [€/a] | 276 | 213 | 343 | 348 | 343 | 349 |
| **Netto-Stromkosten [€/a]** | 733 | **742** | 667 | **628** | 389 | **349** |
| TCS-Beladung [kWh_el/a] | – | 1.080 | – | 1.291 | – | 1.343 |
| TCS-Wärme: Entladung + genutzte Abwärme [kWh_th/a] | – | 454 + 594 | – | 542 + 701 | – | 564 + 691 |
| Anteil TCS am Wärmebedarf | – | 7,2 % | – | 8,5 % | – | 8,6 % |
| Vollzyklen TCS [1/a] | – | 2,3 | – | 2,7 | – | 2,8 |
| Jahresarbeitszahl WP | 3,65 | 3,65 | 3,65 | 3,65 | 3,63 | 3,63 |

## Hauptfrage: Wie stark sinken Netzbezug und Stromkosten durch einen nur aus PV-Überschuss beladenen TCS?

Ist das Ziel möglichst wenig Netzbezug (**S1 gegenüber S0**):

- Der Netzbezug sinkt um **138 kWh/a (−5,4 %)**, von 2.549 auf 2.411 kWh.
- Die Eigenverbrauchsquote steigt von 50,0 % auf 58,5 %, der Autarkiegrad von 67,7 % auf 72,2 %.
- Die Netto-Stromkosten **steigen** dagegen um 8 €/a (+1,1 %).

Unter realen Anreizen, also mit EEG-Vergütung und 0 ct bei negativen Preisen (**S2 gegenüber S0-kosten**):

- Der Netzbezug sinkt um **84 kWh/a (−3,3 %)**.
- Die Netto-Stromkosten sinken um **39 €/a (−5,9 %)**.

Im Vergleich zum Nutzen ist der energetische Aufwand hoch. In S1 fließen 1.080 kWh PV-Strom in den TCS. Sie ersetzen aber nur 138 kWh Netzbezug, aus drei Gründen:

1. Eine kWh Strom ergibt im TCS höchstens 0,97 kWh Wärme. Die Wärmepumpe macht daraus 2,8–4,1 kWh.
2. Die Beladeabwärme fällt in den Überschussmonaten März bis September an. In diesen Monaten läuft die WP ohnehin großteils mit PV-Strom.
3. Die saisonal verschobene Energie ist mit 454 kWh_th im Jahr gering. Der TCS durchläuft nur 2,3 Vollzyklen pro Jahr.

### Der Zielkonflikt zwischen S1 und S2

S1 minimiert den Netzbezug und verbraucht dafür jede kWh PV-Strom, die sonst eingespeist würde. Nur 12,5 % der Beladung fallen in Stunden mit negativem Preis. Der Rest ist PV-Strom, der mit 7,94 ct/kWh vergütet worden wäre. Damit gehen 63 €/a an Einspeiseerlösen verloren, während nur 55 €/a Bezugskosten eingespart werden: Weniger Netzbezug kostet also Geld.

S2 bewertet Einspeisung real und belädt den TCS deshalb zu **99,5 % in Stunden mit negativem Day-Ahead-Preis**. In diesen Stunden erhält die Anlage nach § 51 EEG ohnehin keine Vergütung. Der TCS nutzt dann Strom, der für den Haushalt nichts wert ist, und verdrängt im Winter teuren Netzbezug.

Daraus folgt: Das Ziel „möglichst autark“ (S1) und das Ziel „möglichst günstig“ (S2) führen zu unterschiedlichem Betrieb. Wirtschaftlich sinnvoll ist nur der S2-Betrieb, bei dem der TCS auf die Stunden ohne Vergütung beschränkt ist.

Beim Vergleich mit S0 ist eine Verzerrung zu beachten: S2 gegenüber S0 ergibt −105 €/a. Davon gehen 66 €/a allein auf den Wechsel der Zielfunktion zurück, weil die Batterie dann gezielt bei 0-ct-Vergütung lädt. Der Effekt des TCS beträgt nur 39 €/a.

## Wie verändert sich das Ergebnis mit einem dynamischen Tarif und Netzladung bei DA < 0?

Mit dem dynamischen Tarif (**S3 gegenüber S0-dyn**):

- Die Netto-Stromkosten sinken um **40 €/a (−10,4 %)**, von 389 auf 349 €/a.
- Der Netzbezug sinkt nur um **20 kWh/a (−0,8 %)**. Darin enthalten sind 60 kWh Netzladung für den TCS.

Den Anteil der Netzladung zeigt der Vergleich mit S3-PV (dynamischer Tarif, TCS nur aus PV):

- Die Netzladung spart zusätzlich nur **6 €/a**.
- 34 €/a der Ersparnis entstehen bereits durch die Beladung aus PV.

Warum ist der Effekt der Netzladung so klein? Steuern, Umlagen und Netzentgelte machen 14,9 ct/kWh netto aus. Der Endkundenpreis wird daher erst bei einem Day-Ahead-Preis unter −148,6 €/MWh negativ. Das kam 2025 nur in **3 Stunden** vor.

Das LP lädt genau in diesen 3 Stunden aus dem Netz (60 kWh = 3 h × 20 kW). In den übrigen 573 Stunden mit negativem Day-Ahead-Preis zahlt der Kunde weiterhin 2–18 ct/kWh (Median 17,4 ct). Strom aus dem Netz in den TCS zu laden lohnt sich dann nicht, weil er nur 0,97 kWh Wärme pro kWh liefert; die WP macht aus derselben Wärme deutlich weniger Stromkosten.

### Teilfrage 1: Kennzahlen mit und ohne TCS

| Paar | Δ Netzbezug | Δ Netto-Kosten | Eigenverbrauch | Autarkie |
|---|---|---|---|---|
| S1 gegenüber S0 (Festpreis, min. Netzbezug) | −138 kWh (−5,4 %) | +8 € (+1,1 %) | 50,0 → 58,5 % | 67,7 → 72,2 % |
| S2 gegenüber S0-kosten (Festpreis, reale EEG-Vergütung) | −84 kWh (−3,3 %) | −39 € (−5,9 %) | 50,4 → 59,8 % | 67,7 → 72,1 % |
| S3 gegenüber S0-dyn (dynamisch, Netzladung) | −20 kWh (−0,8 %) | −40 € (−10,4 %) | 50,3 → 59,7 % | 66,8 → 70,8 % |

### Teilfrage 2: Wann wird der TCS geladen?

| | S1 | S2 | S3 |
|---|---|---|---|
| Anteil der Beladung in Stunden mit negativem DA-Preis (576 h = 6,6 % des Jahres) | 12,5 % | 99,5 % | 99,5 % |
| Anteil der Beladung in Stunden mit hohem EE-Anteil (oberstes Quartil, EE-Anteil ≥ 73,6 %) | 47,0 % | 99,5 % | 99,5 % |
| mittlerer DA-Preis während der Beladung [ct/kWh] | 5,98 | −2,19 | −2,82 |

Alle Stunden mit negativem Preis liegen im obersten EE-Quartil. Deshalb sind beide Anteile in S2 und S3 identisch.

Unter Kostenanreizen wirkt der TCS damit **netzdienlich**: Er nimmt Strom genau dann auf, wenn das System Überschüsse hat. Ersparnis S3 gegenüber S0-dyn: **40,4 €/a**.

![Beladung über Day-Ahead-Preis](../results/figures/tcs_beladung_vs_dayahead.png)

### Teilfrage 3: Sensitivitäten

Die Tabelle zeigt die Differenz zur jeweiligen Referenz.

| Variante | S1: Δ Netzbezug [kWh/a] | S2: Δ Kosten [€/a] | S3: Δ Kosten [€/a] |
|---|---|---|---|
| **Basis** (η 0,42, Abwärme 0,55, 200 kWh) | −138 | −39 | −40 |
| η_chem 0,33 (real, Brähmer Tab. 9-4) | −129 | −36 | −37 |
| ohne Abwärmenutzung (η_Abwärme 0) | −132 | −37 | −38 |
| η 0,33 und ohne Abwärme | −124 | −34 | −36 |
| Kapazität 100 kWh | −104 | −26 | −30 |
| Kapazität 400 kWh | −204 | −61 | −58 |
| PV 5 kWp (×0,5) | −88 | −7 | −20 |
| PV 15 kWp (×1,5) | −162 | −44 | −45 |

**Beobachtungen**

- Der **Wirkungsgrad** wirkt sich auf den Netzbezug nur schwach aus: −7 % weniger Reduktion bei η 0,33. In S1 werden die Kosten aber deutlich schlechter: +22 statt +8 €/a.
- **Ohne Abwärmenutzung** ändert sich wenig. Die Abwärme fällt von März bis September an und ersetzt dort überwiegend WP-Wärme, die ohnehin mit PV-Strom erzeugt würde.
- Die **Kapazität** wirkt nahezu linear. Mehr Speicher verschiebt mehr Sommer-PV in den Winter, und bis 400 kWh tritt noch keine Sättigung ein.
- **Mehr PV** erhöht den Nutzen deutlich, weil mehr Stunden mit Überschuss und mit 0-ct-Vergütung entstehen. Mit nur 5 kWp lohnt sich der TCS in S2 kaum (−7 €/a).
- In S3 kann der **Netzbezug** bei 100 kWh sogar steigen. Das Ziel ist dort die Kostenminimierung; das LP verschiebt Netzbezug in billige Stunden, statt ihn zu senken.

![Sensitivitäten](../results/figures/sensitivitaeten.png)

### Hypothesentests (wie in V08)

| | Erwartung | Ergebnis | Befund |
|---|---|---|---|
| H1 | Ein geringeres η_chem verringert die Netzbezugsreduktion. | **bestätigt** | −138 kWh (η 0,42) gegenüber −129 kWh (η 0,33) |
| H2 | Zusätzliche Kapazität hat abnehmenden Grenznutzen. | **verworfen** | 0,336 kWh/(a·kWh) bei 100→200 kWh gegenüber 0,329 bei 200→400 kWh, also praktisch konstant |
| H3 | S3 lädt überproportional bei negativen Preisen. | **bestätigt** | 99,5 % der Beladung fallen in 6,6 % der Stunden. Netzladung nur in den 3 Stunden mit negativem Endkundenpreis. |

Warum H2 verworfen wird: Der Speicher wird selbst mit 400 kWh nicht zum Engpass. Begrenzend wirken die Zahl der Überschussstunden und die Beladeleistung von 20 kW, nicht die Kapazität.

## Abbildungen

- Ladezustand des TCS über das Jahr: `results/figures/tcs_ladezustand_jahr.png`. Im Frühjahr gibt es kurze Zyklen, von Juni bis September füllt sich der Speicher saisonal, von Oktober bis Februar wird er entladen.
- Monatsbilanzen Strom und Wärme: `results/figures/monatsbilanz_strom_waerme.png`.
- Dispatch-Beispielwochen für Winter und Frühjahr: `results/figures/dispatch_beispielwochen_S1.png` und `results/figures/dispatch_beispielwochen_S3.png`.
- Beladung über dem Day-Ahead-Preis: `results/figures/tcs_beladung_vs_dayahead.png`.
- Sensitivitäten: `results/figures/sensitivitaeten.png`.
- Präzisierte Systemskizze: `results/figures/systemskizze_modell.png`.

## Reflexion

- **Physikalische Bewertung:** Das System ist für den TCS ungünstig. Er konkurriert mit einer Wärmepumpe, die aus jeder kWh Strom etwa dreieinhalbmal so viel Wärme macht. Der TCS ist deshalb nur dann sinnvoll, wenn der Strom ohnehin wertlos wäre. Unter realen Anreizen ist das in den rund 576 Negativpreisstunden pro Jahr der Fall, mit steigender Tendenz.
- **Wirtschaftliche Größenordnung:** Die Ersparnis liegt bei 40 €/a für 200 kWh, also 0,2 €/(kWh·a). Eine Investitionsrechnung fehlt mangels Kostendaten. Selbst bei sehr niedrigen Speicherkosten ist aber eine lange Amortisationszeit zu erwarten.
- **Wichtigster Hebel:** Die Zahl der Stunden ohne Vergütung, also mit negativem Preis, und die PV-Größe beeinflussen den Nutzen stärker als η_chem.
- **Dynamischer Tarif:** Die Netzladung bei negativem Day-Ahead-Preis ist regulatorisch fast wirkungslos. Netzentgelte und Abgaben sind fixe Arbeitspreise, deshalb wird der Endkundenpreis nur in 3 Stunden negativ. Variable Netzentgelte nach § 14a Modul 3 oder dynamische Abgaben würden das ändern; das ist nicht modelliert.
- **Grenzen:** Das Modell kennt Wetter, Lasten und Preise im Voraus (perfekte Voraussicht). Die Abwärme gilt als voll nutzbar, die Wirkungsgrade als konstant. Die Ergebnisse sind daher **Obergrenzen**. Eine reale Regelung, die den Sommer-Überschuss nicht kennt, erreicht weniger. Weitere Grenzen stehen in `docs/methodik.md`, Abschnitt 7.

## Fazit

Ein nur aus PV-Überschuss beladener Ca(OH)₂-Speicher mit 200 kWh senkt den Netzbezug des EFH in Köln um höchstens 5,4 % (138 kWh/a). Wird er auf minimalen Netzbezug betrieben, steigen die Stromkosten sogar leicht, weil er vergüteten PV-Strom verbraucht. Unter realen Anreizen lädt er fast ausschließlich in Stunden mit negativem Strompreis und spart 39 €/a (Festpreis) bzw. 40 €/a (dynamischer Tarif). Die Netzladung bei negativem Day-Ahead-Preis bringt nur 6 €/a zusätzlich, weil Steuern und Netzentgelte den Endkundenpreis fast immer positiv halten. Gegenüber der Wärmepumpe ist der TCS energetisch klar unterlegen und nur als Senke für sonst wertlosen Überschussstrom sinnvoll; sein Nutzen wächst mit PV-Größe, Speicherkapazität und der Zahl der Negativpreisstunden.
