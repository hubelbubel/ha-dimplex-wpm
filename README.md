# Dimplex Wärmepumpe

Home-Assistant-Integration für den Dimplex-Wärmepumpenmanager (WPM) über Modbus. Sie ersetzt das YAML-Package `dimplex_wpm.yaml`: Einrichtung in der Oberfläche, Entitäten mit Klartext, ein eigenes Panel „Wärmepumpe“ in der Seitenleiste und eine Registeranalyse, mit der sich falsche Adressen finden und korrigieren lassen.

> [!WARNING]
> **Nutzung auf eigene Gefahr.** Dies ist ein privates, inoffizielles Projekt, nicht von Dimplex oder Glen Dimplex unterstützt. Die Integration schreibt auf Wunsch Einstellungen direkt in den Wärmepumpenmanager. Für Probleme, Fehlfunktionen oder Schäden an Wärmepumpe, Heizung, Gebäude oder anderen Dingen, die durch die Nutzung entstehen, wird keine Haftung und keine Verantwortung übernommen. Es gilt die MIT-Lizenz ohne jede Gewährleistung (siehe `LICENSE`).

![Übersicht auf dem Tablet](docs/uebersicht.png)

## Was sie kann

- **Einrichtung per UI:** Modbus TCP (Wandler übersetzt, Waveshare „Modbus TCP to RTU“), RTU über TCP (Wandler reicht durch) oder ein RS485-Adapter direkt am HA-Rechner. Beim Speichern liest die Integration Softwarestand und Außentemperatur.
- **Gemeinsame Modbus-Verbindung von Home Assistant** (seit 2026.9): Andere Integrationen mit gleichen Verbindungsdaten teilen sich die Verbindung, statt sich zu stören.
- **Entitäten:** Temperaturen, Leistung, Wärmemengen, Laufzeiten, Status, Sperre, Störung, Ein- und Ausgänge, Leistungszahl und Arbeitszahlen, Spreizung, Rücklaufabweichung, Verdichterstarts, Abtauungen, letzte Laufzeit und Pause. Einstellungen als `number` und `select`.
- **Betriebsprotokoll:** Die Integration merkt sich je Stunde, Tag und Verdichterlauf, wie die Wärmepumpe gelaufen ist, und jede Änderung an den Einstellungen.
- **Export für KI:** ein Text mit allem, was eine KI für Vorschläge zu Heizkurve, Hysterese, Warmwasser und Takten braucht. Im Panel zum Kopieren, Teilen und Herunterladen, für Automationen als Aktion `dimplex_wpm.export_for_ai`.
- **Panel „Wärmepumpe“** im Design „Anthrazit & Gold“ (dunkel, hell nach dem Design von Home Assistant) mit fünf Reitern in einer schwebenden Leiste unten:
  - **Übersicht:** plastisches Modell der Anlage mit Außengerät, Warmwasserspeicher, Kamin-Speicher, Kamin und Heizkörper. Aktive Leitungen fließen farbig, das Außengerät zeigt den Zustand (Lüfter dreht im Lauf, Reif beim Abtauen, rote Lampe bei Störung), im Kamin lodert das Feuer, wenn er an ist, und darunter steht die Abgastemperatur (mit Abgasfühler, siehe „Kamin“). Dazu Kennwerte mit Starts heute und letztem Lauf, Erklärung der aktuellen Sperre. Jeder Wert lässt sich antippen und öffnet den Dialog von Home Assistant mit dem Verlauf der Entität, ebenso die Namen unter Einstellungen und Diagnose.
  - **Einstellungen:** nach Themen in Reitern (Warmwasser, Heizung, Betrieb, Party und Urlaub, Verlauf), alle einstellbaren Werte mit Bereich und Erklärung, Änderung erst nach Rückfrage, die letzten Änderungen aus dem Logbuch.
  - **Effizienz:** Wärme und Arbeitszahl (heute, 7, 30 Tage), Wärme je Tag, Starts und Laufzeit des Verdichters, Betrieb je Tag aus dem Protokoll, Temperaturen der letzten 24 Stunden. Ein Tipp in ein Diagramm zeigt die Werte darunter.
  - **Diagnose:** Auffälligkeiten, Fühlersuche, Vorher/Nachher und alle Datenpunkte.
  - **KI:** Export für KI mit Vorschau und Beispielfragen.
- **Umzug vom YAML-Package:** Ein Reparaturhinweis übernimmt die alten Entitäts-IDs. Verlauf, Statistik, Dashboards und der Energy Hub laufen weiter.

## Datenpunkte

Abgelesen werden die Betriebsdaten alle 30 s, Einstellungen, Zähler und Softwarestand alle 5 min sowie sofort nach jedem Schreiben.

| Bereich | Register | Faktor | Stand |
|---|---|---|---|
| Außen, Rücklauf, Warmwasser, Vorlauf | 1, 2, 3, 5 | 0,1 °C | geprüft |
| Regenerativspeicher (R13) | 25 | 0,1 °C | geprüft (Dimplex-Wiki nennt 10, das zeigt 0 °C) |
| Wärmequelle Ein/Aus, Raumtemperatur und -feuchte | 6, 7, 11–14 | 0,1 | anfangs aus, an der Anlage 0,0 |
| Rücklauf-Soll, Warmwasser-Soll aktuell | 53, 58 | 0,1 °C | geprüft |
| Heizleistung | 375 | 10 W | **ungeprüft**, Leistungszahl damit etwa 3. Rechenwert des WPM, 0 W bei stehendem Verdichter |
| Elektrische Leistung | 377 | 10 W | Faktor geprüft mit Stromklemme. Rechenwert des WPM, 0 W bei stehendem Verdichter (siehe „Gemessen oder gerechnet“) |
| Status, Sperre, Störung, Sensorfehler | 103–106 | Code | geprüft |
| Softwarestand | 65–67 | – | geprüft |
| Laufzeiten | 71–78 | h | geprüft |
| Wärmemenge Heizen / Warmwasser | 303–305, 306–308 | kWh | geprüft |
| Stromverbrauch (Dimplex: „Umweltenergie“) | 334–336 | kWh | Adresse geprüft, Wert vom WPM **gerechnet**, nicht gemessen: an der Anlage im Mittel 57 % der Stromklemme |
| Betriebsmodus, Smart Grid, Sperre extern | 222, 374, 337 | Code | – |
| Einstellungen Heizkreis und Warmwasser | 46, 47, 223, 224, 243–245, 252, 254, 255, 352 | – | – |
| Verdichter 1, Ventilator, Warmwasserpumpe M18, Erzeugerkreispumpe M16 | Coils 41, 43, 46, 49 | – | passt zum Display (Heizbetrieb), im Logbuch und im Mitschnitt zu Status und Sperre: Heizen, Warmwasser, Abtauen (Ventilator aus, Verdichter an), Sperre Regenerativ (M16 an, Verdichter aus) |
| Eingänge, Störmeldung H5 | Coils 3–6, 57 | – | passt zum Display; im Mitschnitt immer aus, ohne Gegenprobe |
| 2. Wärmeerzeuger, Flanschheizung E9 | Coils 44, 50 | – | aus, auch bei Warmwasser, ohne Gegenprobe |
| Heizkreispumpe 2 M15 | Coil 51 | – | **ungeprüft**: passte im Heizbetrieb zum Display; im Mitschnitt an in Heizen, Pause und Sperre, 30 s nach Beginn von Warmwasser aus |
| Heizungspumpen M13, M14 | Coils 45, 59 | – | **ungeprüft**: schalten im Mitschnitt genau wie 51; das Display zeigt dazu nichts |
| Kühlpumpe M17 | Coil 60 | – | **ungeprüft**: im Mitschnitt 12 Tage dauernd an, auch ohne Kühlen, also wohl kein Pumpenausgang |
| Mischer M21 auf/zu | Coils 47, 48 | – | **ungeprüft**; 48 war im Mitschnitt 12 Tage dauernd an, wie bei einem Mischer, der zu bleibt |
| 4-Wege-Ventil | Coil 54 | – | **ungeprüft**, nach dem Mitschnitt: bei allen 53 Abtauungen in 12 Tagen an, sonst nie |
| Zirkulationspumpe M24 | Coil 58 | – | **ungeprüft**, nach dem Mitschnitt: jeden Tag zweimal 30 min an wie die Zeitfenster 06:00–06:30 und 16:00–16:30, aber schon um 05:45 und 15:45 (die Uhr des WPM ging 15 min vor) |
| Mischer Regenerativ M27 zu/auf | Coils 73, 74 | – | **ungeprüft**, nach dem Mitschnitt: 73 dauernd an, bei Sperre Regenerativ (Kamin-Speicher warm) aus; 74 zu deren Beginn kurz an, dazu nach manchen Abtauungen, wenn der Speicher mindestens 27 °C hat |
| Mischer M22 auf/zu | Coils 52, 53 | – | **ungeprüft**: von Dimplex so für Software J und L dokumentiert; im Mitschnitt nur Impulse unter 30 s, 53 etwa einmal pro Minute in Serien, 52 selten und meist nach dem Abtauen |
| Düsenringheizung | Coil 55 | – | **ungeprüft**, wahrscheinlich: im Mitschnitt bei 48 von 53 Abtauungen an, alle bis 6,8 °C außen, ab 7,6 °C nicht |
| M20, N9 | Coils 61, 66 | – | **ungeprüft**, anfangs aus |

Unterstützt ist die WPM-Software J, L und M. Software H hat andere Adressen; die Integration meldet das als Reparaturhinweis und sperrt das Schreiben.

### Schreiben

Geschrieben wird nur, wenn die Grundprüfung passt: Softwarestand gelesen und J/L/M, Außentemperatur zwischen −40 und 50 °C. Sonst lehnt die Entität mit Begründung ab. Die Grenzen sind enger als im Dimplex-Wiki:

| Einstellung | Bereich |
|---|---|
| Warmwasser Soll / Max. / Min. | 30–60 / 40–65 / 10–50 °C |
| Warmwasser Hysterese | 2–15 K |
| Parallelverschiebung | −19 bis +19 K |
| Heizkurvenendpunkt | 20–70 °C |
| Heizkreis 1 Hysterese | 0,5–5 K |
| Partystunden / Urlaubstage | 0–72 h / 0–150 d |

Smart Grid (`hardware_input`, `normal`, `boost`, `setback`, `strong_boost`) und Sperre extern fallen nach einem Spannungsreset des WPM auf „Hardware-Eingang“ zurück.

### Effizienz

| Kennwert | Quelle |
|---|---|
| Wärme je Tag | Tageswerte der Statistik von „Wärmemenge Heizen“ und „Wärmemenge Warmwasser“ |
| Arbeitszahl | Wärme ÷ Stromverbrauch (Register 334–336), mit eigenem Stromzähler Wärme ÷ gemessener Strom |
| Starts, Laufzeit | Verlauf von „Verdichter 1“ (heute und gestern) |
| Temperaturen | Verlauf von Vorlauf, Rücklauf, Warmwasser und Außen, letzte 24 Stunden |

Tageswerte gibt es ab dem Tag nach der Einrichtung.

### Eigener Stromzähler

Unter Einstellungen → Geräte & Dienste → Dimplex Wärmepumpe → Konfigurieren lassen sich ein Energiesensor (kWh) und ein Leistungssensor (W) eines eigenen Stromzählers an der Wärmepumpe hinterlegen. Eine Stromklemme reicht, auch eine, deren kWh-Zähler sich jeden Monat auf 0 zurücksetzt: Die Integration rechnet nur mit dem, was der Zähler zwischen zwei Lesungen dazugewinnt. Die Klemme sollte den ganzen Anschluss erfassen, also auch Heizstab bzw. Flanschheizung, sonst sieht die Arbeitszahl besser aus, als sie ist.

| Abgleich | Bedingung | Ergebnis |
|---|---|---|
| Arbeitszahl | Energiesensor hinterlegt | Wärme ÷ gemessener Strom statt Stromverbrauch aus Register 334–336 |
| Register 377 gegen gemessene Leistung | Verdichter läuft seit 5 min, Zähler über 300 W | Faktor 1, 10 oder 100, der am nächsten liegt; bis 35 % Abweichung gilt er als passend. Passt ein anderer als der eingestellte, schlägt die Diagnose ihn zum Übernehmen vor |
| Register 334–336 gegen Stromzähler | mindestens 3 Tage mit je 2 kWh | Median des Verhältnisses zwischen 85 und 115 %: passt zum Stromzähler, sonst weicht der Rechenwert des WPM ab |

Aus dem hinterlegten Stromzähler entstehen zwei eigene Sensoren. Sie laufen auch weiter, wenn die Verbindung zum WPM fehlt:

| Sensor | Wert | Verhalten |
|---|---|---|
| Stromzähler Leistung | Leistung der Klemme in W | folgt der Quelle sofort, ohne Quelle nicht verfügbar |
| Stromzähler Verbrauch gesamt | Summe der Zuwächse in kWh ab der Einrichtung | läuft über Rücksetzer hinweg weiter, für das Energie-Dashboard geeignet |

| Was der Zähler der Klemme tut | Was der Verbrauch macht |
|---|---|
| Fällt um mehr als 10 % und bleibt 3 Lesungen (etwa 90 s) unten | Rücksetzer: zählt ab 0 der Quelle weiter dazu |
| Fällt nur für 1 oder 2 Lesungen | Lesefehler, zählt nicht |
| Fällt um höchstens 10 % | Rundung, wartet auf den alten Höchststand |
| Springt um mehr als 5 kWh + 30 kW × Zeit seit der letzten Änderung | nach 3 Lesungen neuer Bezugspunkt, der Sprung zählt nicht |

**Umzug von Template-Sensoren:** Gibt es noch die Vorlagen mit den `unique_id` „Luftwärmepumpe Power Total“ und „Luftwärmepumpe Energy Total“, warten die beiden Sensoren. Erst die Vorlagen aus der YAML entfernen (nicht die Entitäten löschen) und Home Assistant neu starten, dann unter Einstellungen → Reparaturen „Stromzähler der Wärmepumpe übernehmen“ bestätigen. Die neuen Sensoren bekommen die alten IDs, Verlauf und Statistik laufen weiter, und der Verbrauch zählt ab dem letzten Stand der Statistik.

### Gemessen oder gerechnet

Der WPM misst seinen Strom nicht, er rechnet ihn aus Betriebsdaten aus. Dimplex schreibt in der Anleitung zum WPM Touch selbst, dass die angezeigte Energie erheblich vom echten Verbrauch abweichen kann und nicht zum Abrechnen taugt. An einer HPL 12S-TUW (Software M3.11) zeigte der Vergleich mit einer Stromklemme am 08.12.2026:

| Lage | Stromklemme | Register 377 (elektrische Leistung) |
|---|---|---|
| Verdichter steht | etwa 50 W | konstant etwa 820 W |
| nach dem Abschalten | sofort etwa 0 W | fällt über etwa 30 min langsam von 2,0 kW auf 820 W |
| im Lauf | 2,7–2,8 kW | 2,1–2,2 kW, also etwa 20 % weniger; der Verlauf passt aber |
| beim Start | steigt mit (Minutenmittel) | springt 1–2 min früher hoch |

Auch der Stromverbrauch-Zähler (Register 334–336) ist gerechnet: Bis zum 27.12.2026 lag er an 22 Tagen im Mittel bei 57 % der Stromklemme. Die „Arbeitszahl gesamt“ teilt durch ihn und sieht deshalb vermutlich zu gut aus.

Die Heizleistung (Register 375) verhält sich genauso: Bei stehendem Verdichter zeigt sie weiter einige Hundert Watt. Daraus folgt:

| Wofür | Quelle |
|---|---|
| Strom jetzt (Anlagenbild, Regelung nach PV-Überschuss, etwa im Energy Hub) | Stromklemme. Ohne Klemme Register 377 mit „≈“, nur bei laufendem Verdichter |
| Läuft die Wärmepumpe, Starts, Laufzeit | Bit „Verdichter 1“, nie die Leistung |
| Leistungszahl jetzt | Heizleistung (375) ÷ Stromklemme, erst nach 10 min Lauf und nicht beim Abtauen |
| Arbeitszahl heute, 7 und 30 Tage | Wärmemengen ÷ kWh-Zuwachs der Stromklemme |
| Arbeitszahl seit Einbau | Wärmemengen ÷ Register 334–336, beides laut WPM gerechnet |

Deshalb zeigen die Entitäten „Heizleistung“ und „Elektrische Leistung“ 0 W, solange der Verdichter steht. Den Rohwert des Registers zeigt weiter die Diagnose unter „Datenpunkte“. Die Leistungszahl prüft die Diagnose nur im ruhigen Lauf (Verdichter seit 10 min an, kein Abtauen, mindestens 300 W) und mit der Stromklemme, wenn eine hinterlegt ist. Eine Meldung „Heizleistung, obwohl der Verdichter steht“ gibt es nicht mehr; das ist eine Eigenart des WPM, kein Fehler.

### Zähler: Schutz gegen Lesefehler

Wärmemengen (Register 303–308), Stromverbrauch (334–336) und Laufzeiten (71–78) können nur steigen. Ein einzelner Lesefehler würde in der Statistik als Rücksetzen gelten, und danach zählte der ganze Stand noch einmal. Deshalb gilt ein neuer Stand nur unter diesen Bedingungen, sonst bleibt der letzte gute stehen:

| Prüfung | Grenze |
|---|---|
| kleiner als der letzte Stand | abgelehnt |
| Anstieg Energie | höchstens 40 kWh je Stunde seit dem letzten guten Stand, dazu 2 kWh Spielraum |
| Anstieg Laufzeit | höchstens 1 h je Stunde, dazu 2 h Spielraum |
| Energie insgesamt | höchstens 1.000.000 kWh, jedes der drei Register höchstens 9999 |
| 0 nach einem echten Stand | nie, auch nicht nach 10 min |
| 0 ohne früheren Stand (Laufzeit nie benutzt) | nach 10 min |

Nach einer Ablehnung liest die Integration die Zähler alle 30 s statt alle 5 min nach. Bleibt der abgelehnte Stand 10 min lang stimmig, gilt er, etwa nach einem Tausch des Reglers; die 40 kWh, die Spielräume und die 10 min sind angenommen, nicht an der Anlage geprüft. Die guten Stände überleben einen Neustart. Änderst du Adresse oder Faktor eines Zählers, beginnt die Prüfung für ihn neu. Eine Ablehnung steht als Warnung im Protokoll von Home Assistant und in der Diagnose-Datei unter `counters`.

### Leistungszahl und Arbeitszahl

Fünf gerechnete Sensoren ohne Einheit. Ist ein eigener Stromzähler hinterlegt, rechnen sie mit ihm: Er misst den ganzen Anschluss auf Wh genau, das Register zählt nur ganze kWh.

| Sensor | Rechnung | Strom aus | Wert nur, wenn |
|---|---|---|---|
| Leistungszahl aktuell | Heizleistung (375) ÷ elektrische Leistung | Stromzähler (Leistung), sonst Register 377 | Verdichter läuft seit 10 min, kein Abtauen, über 100 W |
| Arbeitszahl heute | Wärme ÷ Strom seit Mitternacht | Stromzähler (Energie), sonst Register 334–336 | Strom ab 0,5 kWh (Stromzähler) bzw. 2 kWh (Register) |
| Arbeitszahl 7 Tage | ebenso, heute und die 6 Tage davor | wie heute | wie heute |
| Arbeitszahl 30 Tage | ebenso, heute und die 29 Tage davor | wie heute | wie heute |
| Arbeitszahl gesamt | Wärmemenge Heizen + Warmwasser ÷ Register 334–336 seit Einbau | immer Register 334–336 | Strom ab 2 kWh |

Wärme ist „Wärmemenge Heizen“ + „Wärmemenge Warmwasser“. Für heute, 7 und 30 Tage merkt sich die Integration je Tag, um wie viel die Zähler gestiegen sind, und speichert das (überlebt Neustarts). Die Zeiträume füllen sich ab dem Update; das Attribut „Tage“ zeigt, wie viele Tage drin sind. Ein Tag, an dem der Stromzähler erst im Lauf des Tages dazukam oder getauscht wurde, zählt nur für die Rechnung mit Register 334–336. Setzt sich der Stromzähler auf 0 zurück, zählt er ab da weiter; Sprünge über 100 kWh zwischen zwei Lesungen zählen nicht.

Attribute: Strom aus (`meter` / `counter`), Wärme und Strom in kWh, Tage, Seit.

### Betriebsprotokoll

Bei jeder Abfrage (alle 30 s) schreibt die Integration mit, wie die Wärmepumpe läuft. „Läuft“ heißt immer: Bit „Verdichter 1“ an. „Im ruhigen Lauf“ heißt: Verdichter seit 5 min an, kein Abtauen. Das Protokoll liegt im `.storage` von Home Assistant (alle 10 min gesichert und beim Beenden), übersteht Neustarts und steht im Diagnose-Download.

| Teil | Inhalt | Aufbewahrt |
|---|---|---|
| Stunden und Tage | Laufzeit, Starts, Abtauungen, Zeit je Lage (Heizen, Warmwasser, Abtauen, Sperre Regenerativ, Pause …), Zeit je Stand von Smart Grid, Betriebsmodus und Sperre extern, mittlere Parallelverschiebung und Heizkurvenendpunkt, Flanschheizung und 2. Wärmeerzeuger in Stunden; Mittel von Außen, Vorlauf, Rücklauf, Rücklauf-Soll, Warmwasser und Kamin-Speicher, Minimum und Maximum von Außen, Vorlauf, Warmwasser und Kamin-Speicher; Spreizung und Vorlauf je Heizen und Warmwasser im ruhigen Lauf; Wärme und Strom aus den Leistungen | 8 Tage Stunden, 60 Tage |
| Außentemperatur | dieselben Werte in Klassen zu 2 K: gelebte Heizkurve und Leistungszahl je Außentemperatur | seit Beginn |
| Verdichterläufe | Beginn, Dauer, Pause davor, Lagen in Minuten, Abtauungen, Außen, Rücklauf-Soll, Rücklauf am Anfang und Ende, Vorlauf max., Spreizung, Warmwasser vorher/nachher, Wärme, Strom, Leistungszahl | die letzten 250 |
| Änderungen | Einstellung, alter und neuer Wert, Quelle: Home Assistant oder am WPM bzw. unbekannt | die letzten 300 |
| Räume (optional) | Mittel und Minimum der hinterlegten Raumfühler | wie Stunden und Tage |
| Zirkulation (optional) | Laufzeit, Einschaltvorgänge und Strom der Zirkulationspumpe; Abkühlung des Warmwassers in K/h, solange nichts lädt, getrennt nach Zirkulation an und aus | wie Stunden und Tage |

Fehlt eine Lesung länger als 2 min (Neustart, Verbindung weg), gilt ein laufender Verdichterlauf als unvollständig und zählt nicht als Start. Wärme und Strom integriert die Integration aus Heizleistung (375) und Strom; mit hinterlegter Stromklemme nimmt sie deren Leistung, wenn sie für mindestens 90 % der Stunde bzw. des Tages Werte hatte. Für ganze Tage gelten im Export die Zählerstände aus „Effizienz“ (Wärmemengen und Stromklemme bzw. Register 334–336).

Neue Sensoren aus dem Protokoll:

| Sensor | Rechnung | Attribute |
|---|---|---|
| Spreizung | Vorlauf (5) − Rücklauf (2) in K | Ø Heizen heute und Ø Warmwasser heute, jeweils im ruhigen Lauf |
| Rücklaufabweichung | Rücklauf (2) − Rücklauf-Soll (53) in K; positiv heißt wärmer als verlangt | Hysterese Heizkreis 1 |
| Verdichterstarts heute | Einschalten von „Verdichter 1“ seit Mitternacht | gestern, Laufzeit heute (h), Minuten je Start |
| Abtauungen heute | Wechsel in den Status „Abtauen“ seit Mitternacht | gestern, Minuten heute |
| Letzte Laufzeit | Dauer des letzten vollständigen Verdichterlaufs in min | Art (Heizen, Warmwasser …), läuft seit (min) |
| Letzte Pause | Pause vor dem letzten Start in min | – |

Die Spreizung zeigt der Sensor auch bei stehendem Verdichter; aussagekräftig sind die Mittel im ruhigen Lauf. Wärmepumpen werden im Heizbetrieb meist auf etwa 5 K ausgelegt; deutlich mehr spricht für zu wenig Durchfluss, deutlich weniger für zu viel.

### Export für KI

Im Panel unter **KI** oder über die Aktion `dimplex_wpm.export_for_ai`. Der Text ist Markdown auf Deutsch: nach zwei Tagen Protokoll etwa 25 kB, mit vollem Protokoll (30 Tage, 250 Läufe) etwa 60 kB oder 16.000 Wörter. Das lässt sich in ChatGPT, Claude oder Gemini einfügen oder als Datei anhängen. Der Export enthält:

| Abschnitt | Inhalt |
|---|---|
| Auftrag an dich | Rolle, Aufgaben (bewerten, konkrete Änderungen mit altem und neuem Wert, eine Sache nach der anderen, fehlende Daten nennen) und Regeln (nur Einstellungen aus der Liste, nur innerhalb der Bereiche) |
| Anlage | Modell, Software, deine Beschreibung, Stromzähler, Raumfühler |
| So regelt der WPM | Rücklaufregelung mit Hysterese, Heizkurve, Sperren, Abtauen, Warmwasser, Smart Grid; was gemessen und was gerechnet ist |
| Einstellungen | jeder schreibbare Wert mit aktuellem Wert, Bereich, Schritt, Wirkung und Auswahlmöglichkeiten |
| Jetzt | Lage, alle Werte, Spreizung, Lauf, Leistungszahl |
| Arbeitszahl | heute, 7 und 30 Tage, seit Einbau |
| Je Tag, je Außentemperatur, je Stunde | die Werte aus dem Protokoll als Tabellen |
| Einstellungen je Tag | Stunden je Stand von Smart Grid, Betriebsmodus und Sperre extern, mittlere Parallelverschiebung und Heizkurvenendpunkt, dazu das Rücklauf-Soll; in den Stundenwerten der Smart-Grid-Stand je Stunde |
| Verdichterläufe | die Läufe der letzten 7 Tage (höchstens 150), neueste zuerst |
| Änderungen, Auffälligkeiten, Datenqualität | Änderungen mit Quelle, Befunde der Diagnose, ungeprüfte Datenpunkte, was über Modbus nicht lesbar ist (Heizgrenze, Absenkzeiten, Sperrzeiten, Pumpen- und Mischereinstellungen, thermische Desinfektion) |

Ein Beispiel mit Testdaten steht in [`dev/export-beispiel.md`](dev/export-beispiel.md).

Bessere Vorschläge gibt es mit zwei Angaben unter Einstellungen → Geräte & Dienste → Dimplex Wärmepumpe → Konfigurieren:

| Option | Wofür |
|---|---|
| Raumtemperaturen | Temperatursensoren aus den Räumen. Erst damit sieht die KI, ob die Heizkurve tiefer darf, ohne dass es zu kalt wird |
| Zirkulationspumpe (Schalter) | Steckdose, Schalter, Helfer oder Rückmeldekontakt (`switch`, `input_boolean`, `binary_sensor`, `fan`, `light`), der die Zirkulationspumpe schaltet. Der Export bekommt dann den Abschnitt „Zirkulation je Tag“ und eine Spalte in den Stundenwerten |
| Leistung der Zirkulationspumpe | Leistungssensor der Steckdose in W, falls sie misst; daraus Strom je Tag |
| Beschreibung der Anlage | Freitext: Heizkörper oder Fußbodenheizung, Wohnfläche, Baujahr, Speicher, Kamin, Wünsche |

Die KI sieht nur diese Daten und ändert nichts selbst. Jeden Vorschlag prüfen, eine Sache nach der anderen ändern und nach 3–7 Tagen einen neuen Export schicken.

Die Aktion liefert `markdown` (der Text) und `data` (dieselben Zahlen als Struktur). Beispiel: jeden Sonntag mit einer KI-Integration von Home Assistant auswerten lassen und die Antwort als Benachrichtigung schicken:

```yaml
automation:
  - alias: Wärmepumpe wöchentlich auswerten
    triggers:
      - trigger: time
        at: "18:00:00"
    conditions:
      - condition: time
        weekday: sun
    actions:
      - action: dimplex_wpm.export_for_ai
        response_variable: export
      - action: ai_task.generate_data
        data:
          task_name: Wärmepumpe
          instructions: >-
            Bewerte den Betrieb und nenne höchstens drei Änderungen.
            {{ export.markdown }}
        response_variable: antwort
      - action: notify.notify
        data:
          title: Wärmepumpe
          message: "{{ antwort.data }}"

### Kamin

Der WPM kennt nur den Kamin-Speicher, nicht das Feuer. Mit der Kaminsteuerung in Home Assistant (etwa Spartherm S-Thermatik NEO über [esphome-thermatik](https://github.com/vk496/esphome-thermatik)) zeigt das Panel das Feuer in passender Größe, den Status und die Abgastemperatur. Einrichten unter Konfigurieren:

| Option | Entität bei esphome-thermatik |
|---|---|
| Status der Kaminsteuerung | Text-Sensor „Status“ |
| Abgastemperatur des Kamins | Sensor „Exhaust temperature“ |

| Status der Thermatik | Im Bild | Feuer |
|---|---|---|
| Standby | – | aus |
| Ignition | Anzünden | klein |
| Rising | Anheizen | groß |
| Falling | Abbrand | mittel |
| Chamber flush | Brennraum spülen | mittel |
| Glowing | Glut | nur Glut |
| Reducing glow | Glut geht aus | nur Glut |
| No ignition | Nicht gezündet (rot) | aus |
| Overheated | Überhitzt (rot) | groß |

Ohne Status (oder wenn die Steuerung nicht erreichbar ist) richtet sich das Feuer nach der Abgastemperatur, ohne beides wie bisher nach „Sperre Regenerativ“:

| Abgastemperatur | Feuer |
|---|---|
| unter 50 °C | aus |
| 50–99 °C | nur Glut |
| 100–159 °C | klein |
| 160–249 °C | mittel |
| ab 250 °C | groß |

Unter dem Kamin stehen Status und Abgastemperatur, etwa „Abbrand · 184 °C“; antippen öffnet den Verlauf.

## Registeranalyse

Unter **Wärmepumpe → Diagnose** (nur für Administratoren):

- **Fühlersuche:** Wert vom Display eintragen. Die Integration liest die Register 1 bis 400 und zeigt alle, deren Wert mit Faktor 0,1 oder 1 auf ±0,5 passt. Ein paar Minuten später ein zweites Mal suchen: Dann bleiben nur die Register übrig, die beide Male passten. „Zuordnen“ speichert die Adresse für den Datenpunkt.
- **Mitschnitt der Ein- und Ausgänge:** Bei jeder Abfrage (alle 30 s) liest die Integration alle Bits 1–128 und zählt je Bit, wie lange es in welcher Lage an war. Die Lage ist der Status, bei „Gesperrt“ mit Grund: Heizen, Pause, Warmwasser, Abtauen, Durchflussüberwachung, Sperre Regenerativ, Sperre Pumpenvorlauf und so weiter. Die Tabelle zeigt je Bit und Lage, wie viel Prozent der Zeit es an war. Ein Bit, das nur beim Abtauen an ist, gehört zum Abtauen; eines, das bei Warmwasser ausgeht, ist eine Heizungspumpe. Der Diagnose-Download enthält dazu eine Zeitleiste in Ortszeit mit den letzten 10.000 Lagewechseln und Schaltvorgängen. Zu jeder Runde mit einem Wechsel stehen dort Außen, Vorlauf, Rücklauf, Rücklauf-Soll, Warmwasser, Kamin-Speicher und die Leistung der Stromklemme; daran lässt sich ablesen, worauf ein unbekanntes Bit reagiert. Der Mitschnitt liegt im `.storage` von Home Assistant und übersteht Neustarts; „Neu beginnen“ (nur Administratoren) löscht ihn. Er kostet zwei Modbus-Anfragen mehr je Abfrage.
- **Vorher/Nachher:** Register und Bits 1–128 merken, am Display einen Wert verstellen oder einen Betriebswechsel abwarten, vergleichen. So findet man Einstellregister und ordnet die Ausgänge zu: beim Heizen merken, vergleichen bei Warmwasser, Abtauen oder wenn der Kamin-Mischer fährt.
- **Datenpunkte:** Register, Rohwert und Wert jedes Datenpunkts. Adresse und Faktor lassen sich ändern. Änderungen gelten sofort, stehen in den Optionen des Eintrags und bleiben bei Updates erhalten. Ansehen und zurücksetzen lassen sie sich auch ohne Panel: Einstellungen → Geräte & Dienste → Dimplex Wärmepumpe → Konfigurieren.
- **Auffälligkeiten:** dauerhaft 0,0, −99,9, unbekannte Codes, eine Leistungszahl außerhalb von 1 bis 7, Heizleistung bei stehendem Verdichter und das Verhältnis Wärmemenge zu Register 334–336 (solange nicht bestätigt).

| Fühlersuche | Diagnose |
|---|---|
| ![Fühlersuche](docs/fuehlersuche.png) | ![Diagnose](docs/diagnose.png) |

| Einstellungen | Effizienz |
|---|---|
| ![Einstellungen](docs/einstellungen.png) | ![Effizienz](docs/effizienz.png) |

Die Diagnose-Datei (Einstellungen → Geräte & Dienste → Dimplex Wärmepumpe → ⋮ → Diagnose herunterladen) reicht für eine Fehlersuche ohne weitere Angaben:

| Inhalt | Umfang |
|---|---|
| Dimplex Wärmepumpe | alle Rohwerte, Datenpunkte, Auffälligkeiten, Mitschnitt der Bits, Betriebsprotokoll |
| Entitäten | eigene und gewählte mit Zustand, Attributen und Gerät; fehlende mit ähnlichen Namen |
| Verlauf | 48 Stunden, Zahlen als Viertelstunden-Mittel, höchstens 80 Entitäten |
| Statistik | Tageswerte der letzten 14 Tage |
| Automationen, Skripte | die eine dieser Entitäten benutzen, mit Konfiguration |
| Protokoll | Warnungen und Fehler seit dem Start von Home Assistant, höchstens 30 |

Geschwärzt sind IP- und MAC-Adressen, Zugangsdaten, E-Mail-Adressen und Standort. Vor dem Veröffentlichen, etwa in einem Issue, trotzdem durchsehen: Der Verlauf zeigt, wann jemand zu Hause war.

## Installation

1. In HACS „Benutzerdefinierte Repositories“ → `https://github.com/hubelbubel/ha-dimplex-wpm`, Typ Integration, installieren, Home Assistant neu starten.
2. **Vorher** `packages/dimplex_wpm.yaml` aus `/config/packages` entfernen und neu starten. Läuft das Package weiter, meldet die Integration das als Reparaturhinweis.
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → „Dimplex Wärmepumpe“. Beim Waveshare im Modus „Modbus TCP to RTU“: „Modbus TCP“, IP, Port 502, Adresse 1.
4. Einstellungen → Reparaturen → „Entitäten aus dem YAML-Package übernehmen“. Die neuen Entitäten (anfangs nach dem Gerät benannt, etwa `sensor.warmepumpe_aussentemperatur`) bekommen die alten IDs, etwa `sensor.wp_aussentemperatur`, `select.wp_smart_grid_setzen` oder `number.wp_warmwasser_hysterese_setzen`.

Beta-Versionen (etwa `0.2.0b1`) bietet HACS nur an, wenn beim Repository „Beta-Versionen anzeigen“ eingeschaltet ist. Sie dienen zum Testen an der Anlage, bevor eine Version stabil wird.

Voraussetzung ist Home Assistant 2026.10 oder neuer.

### Hinweis zum Energy Hub

Status, Sperre und Störung liefern jetzt Zustände wie `heating`, `none` oder `regenerative` statt deutschem Text. In der Oberfläche erscheinen sie weiter deutsch. Der Smart-Grid-Select hat die Optionen `normal`, `boost`, `strong_boost` und `setback`. Der Energy Hub versteht beides ab Version 0.8.1. Für „Elektrische Leistung“ im Energy Hub besser die Stromklemme nehmen als Register 377 (siehe „Gemessen oder gerechnet“).

## Entfernen

Einstellungen → Geräte & Dienste → Dimplex Wärmepumpe → Löschen. An der Wärmepumpe wird dabei nichts verstellt. Danach in HACS deinstallieren.

## Bekannte Grenzen

- Die Zirkulationspumpe sieht das Protokoll nur alle 30 s: Läufe unter 30 s können fehlen. In der Abkühlung „Zirkulation an“ steckt auch gezapftes Wasser, wenn die Pumpe über einen Bewegungsmelder mit dem Zapfen zusammen läuft.
- Die Integration ist noch nicht an der echten Anlage gelaufen; Tests und Sandkasten nutzen einen simulierten WPM mit den Werten der Anlage.
- Die Eindeutige ID hängt am Konfigurationseintrag, weil der WPM über Modbus keine Seriennummer liefert.
- Die Leistungszahl hängt an der Heizleistung (Register 375, Faktor ungeprüft). Wärmemengen und Heizleistung sind immer Rechenwerte des WPM; ohne Wärmemengenzähler gibt es keine gemessene Wärme.
- Heizleistung und die Ausgänge M13/M14/M15/M17/M20/M21/M22 sind ungeprüft (siehe Tabelle). Bei Software M3.11 zeigt das Display Ausgänge, für die es kein dokumentiertes Bit gibt. Nach dem Mitschnitt zugeordnet, aber nicht am Display bestätigt: 4-Wege-Ventil (54), Zirkulationspumpe M24 (58), Mischer Regenerativ M27 (73, 74), Mischer M22 (52, 53) und Düsenringheizung (55). Noch offen: Tauchheizkörper E10.1 und die Eingänge 9, 11–13, 20 und 33, die im Mitschnitt dauernd an waren.
- Die Uhr des WPM ist über Modbus nicht lesbar. Wie weit sie falsch geht, verrät nur ein Zeitprogramm im Mitschnitt (etwa die Zirkulationspumpe).
- Der Mitschnitt fragt alle 30 s ab. Mischer fahren in kurzen Impulsen; die erscheinen nur als kleiner Anteil, nicht als einzelne Fahrt.
- Das Betriebsprotokoll sieht ebenfalls nur alle 30 s hin: Läufe unter einer Minute zählen, ihre Dauer ist auf 30 s genau. Wärme und Strom je Lauf sind aus Rechenwerten des WPM integriert, ohne Stromklemme also Schätzungen.
- Heizgrenze, Absenkzeiten, Sperrzeiten und die Einstellungen von Pumpen, Mischern und Flanschheizung sind über Modbus nicht bekannt; die KI kann sie nur als Frage an dich zurückgeben.
- 2./3. Heizkreis, Schwimmbad, Lüftung, Solar und passive Kühlung sind nicht dabei.
- Software H wird nicht unterstützt.

## Fehlersuche

| Meldung | Ursache |
|---|---|
| „Keine Antwort“ beim Einrichten | IP, Port, Modus des Waveshare, Baudrate am WPM (9600 8N1) und Adresse prüfen |
| „Der Wandler wird schon mit anderen Einstellungen benutzt“ | Eine andere Integration nutzt denselben Wandler mit anderem Modus |
| Werte „nicht verfügbar“ | WPM antwortet nicht; nach drei Zeitüberschreitungen wird die Verbindung neu aufgebaut |
| „Schreiben gesperrt“ | Grundprüfung nicht bestanden, Diagnose ansehen |

## Entwicklung

Gedacht für Claude Code in der Cloud: Beim Start einer Sitzung richtet `dev/setup.sh` (über `.claude/settings.json`) eine `.venv` mit Python 3.14, Home Assistant, Test-Werkzeugen und Playwright ein.

```bash
bash dev/setup.sh && source .venv/bin/activate   # von Hand, außerhalb von Claude Code
pytest tests -q                          # Tests mit echtem Home Assistant 2026.10 und simuliertem WPM
node --test tests/test_panel.mjs         # Panel-Funktionen
ruff check custom_components tests dev && mypy   # Stil und strenge Typprüfung
python dev/build_translations.py         # strings.json und Übersetzungen erzeugen
python dev/brand.py                      # Icon (brand/) aus der Zeichnung erzeugen
DIMPLEX_PREVIEW=1 pytest tests/test_websocket.py && python dev/screenshot.py /tmp/shots   # Panel-Vorschau
python dev/ha_sandbox.py /tmp/ha-shots   # echtes HA mit WPM-Simulator, Einrichtung per Config-Flow, Screenshots
```

`dev/ha_sandbox.py` startet `dev/wpm_simulator.py` (Modbus TCP mit den Werten der Anlage), ein frisches Home Assistant mit dieser Integration, richtet sie über die Config-Flow-API ein und fotografiert die Seiten aus `dev/sandbox.json`. Mit `--offen` bleibt HA laufen.

Rückkanal von der echten Anlage: Diagnose herunterladen (Gerät → ⋮ → Diagnose herunterladen) und im Chat anhängen. Die Rohwerte lassen sich in den Simulator laden und als Test festhalten.

## Stand

Version 0.6.5, 134 pytest- und 34 node-Tests, mypy strict.
