# Wärmepumpe: Betriebsdaten für Vorschläge zur Optimierung

Erstellt am 09.12.2026 um 11:56 von der Home-Assistant-Integration „Dimplex Wärmepumpe“ 0.2.0b9. Protokoll seit 07.12.2026.

## Auftrag an dich

Du bist Fachberater für Wärmepumpen. Unten stehen die Betriebsdaten einer Luft/Wasser-Wärmepumpe von Dimplex. Home Assistant liest sie alle 30 Sekunden über Modbus aus dem Wärmepumpenmanager (WPM). Bitte:

1. Bewerte den Betrieb: Arbeitszahl, Takten (Starts, Laufzeit je Start, Pausen), Spreizung, Heizkurve (Rücklauf-Soll nach Außentemperatur), Warmwasser, Abtauen, Heizstab und Sperren.
2. Schlage konkrete Änderungen vor: Einstellung, alter und neuer Wert, Begründung, erwartete Wirkung und woran man den Erfolg in diesen Daten erkennt.
3. Ändere nur eine Sache auf einmal. Rate, danach 3 bis 7 Tage zu beobachten und dann einen neuen Export zu schicken.
4. Sag, welche Daten für eine sichere Aussage fehlen.

Regeln:

- Über Home Assistant änderbar sind nur die Einstellungen im Abschnitt „Einstellungen“, und nur innerhalb der Bereiche dort. Alles andere (Heizgrenze, Absenkzeiten, Sperrzeiten, Pumpen, Mischer, hydraulischer Abgleich, Thermostate) als „am WPM-Display, an der Anlage oder durch den Fachbetrieb“ kennzeichnen.
- Wärmemengen, Heizleistung und der Stromverbrauch des WPM sind Rechenwerte des WPM, keine Messungen (Abschnitt „Datenqualität“). Eine Stromklemme misst dagegen.
- Komfort geht vor: Die Räume dürfen nicht auskühlen. Beim Warmwasser die Hygiene beachten.

## Anlage

|  |  |
|---|---|
| Wärmepumpenmanager | Dimplex WPM, Software M3.11 |
| Beschreibung des Nutzers | Fußbodenheizung im EG, Heizkörper im OG, 160 m², Baujahr 1998. |
| Stromzähler | Leistung sensor.wp_leistung |
| Raumtemperaturen | Wohnzimmer 21,4 °C |
| Regenerativspeicher (R13) | 58,3 °C; bei „Sperre Regenerativ“ liefert er die Wärme und der Verdichter steht (etwa wasserführender Kamin) |

## So regelt der WPM

- Heizen: Der WPM regelt den Rücklauf. Das Rücklauf-Soll folgt der Heizkurve aus Außentemperatur, Heizkurvenendpunkt (Rücklauf-Soll bei −20 °C) und Parallelverschiebung. Die Hysterese legt fest, wie weit der Rücklauf um das Soll schwanken darf, bevor der Verdichter startet oder stoppt.
- Warmwasser: Nachgeladen wird, wenn der Speicher um die Warmwasser-Hysterese unter dem Soll liegt. Smart Grid „verstärkt“ lädt bis zum Maximum, „abgesenkt“ nur bis zum Minimum.
- Sperren wie Pumpenvorlauf, Mindeststandzeit, Schaltspielsperre oder EVU-Sperre verzögern Starts. Bei „Sperre Regenerativ“ liefert der Regenerativspeicher die Wärme.
- Spreizung = Vorlauf − Rücklauf. Mittelwerte „im Lauf“ zählen erst ab 5 Minuten nach dem Start und ohne Abtauen.

## Einstellungen (über Home Assistant änderbar)

| Einstellung | Schlüssel | Jetzt | Bereich | Schritt | Wirkung |
|---|---|---|---|---|---|
| Betriebsmodus | `operating_mode` | Winter | Sommer (`summer`), Winter (`winter`), Urlaub (`vacation`), Party (`party`), 2. Wärmeerzeuger (`second_heat_generator`), Kühlen (`cooling`) | – | Sommer: nur Warmwasser. Winter: Heizen und Warmwasser. Urlaub und Party nutzen Urlaubstage bzw. Partystunden. 2. Wärmeerzeuger: ohne Wärmepumpe. |
| Smart Grid | `smart_grid` | Hardware-Eingang | Hardware-Eingang (`hardware_input`), Normalbetrieb (gelb) (`normal`), Verstärkter Betrieb (grün) (`boost`), Abgesenkter Betrieb (rot) (`setback`), Verstärkt Stufe 3 (dunkelgrün) (`strong_boost`) | – | Normal, verstärkt (Warmwasser bis Maximum, Heizung angehoben), stark verstärkt, abgesenkt; „Hardware-Eingang“: die Kontakte am WPM entscheiden. Wird oft von einer PV-Regelung gestellt, die eine Änderung wieder überschreibt. |
| Sperre extern | `external_lock` | Hardware-Eingang | Hardware-Eingang (`hardware_input`), Sperre nicht aktiv (`inactive`), Sperre aktiv (`active`) | – | Wirkt wie der Kontakt „Sperre extern“. |
| Partystunden | `party_hours` | 0 h | 0 bis 72 h | 1 | Stunden ohne Absenkung im Betriebsmodus Party. |
| Urlaubstage | `vacation_days` | 0 d | 0 bis 150 d | 1 | Tage mit Absenkung im Betriebsmodus Urlaub. |
| Parallelverschiebung | `parallel_shift` | 0 K | -19 bis 19 K | 1 | Verschiebt die Heizkurve: +1 K heißt etwa 1 K mehr Rücklauf-Soll bei jeder Außentemperatur. |
| Heizkurvenendpunkt | `heating_curve_end` | 45 °C | 20 bis 70 °C | 1 | Rücklauf-Soll bei −20 °C außen, bestimmt die Steigung der Heizkurve. Kleine Schritte (1–2 K), dann einige Tage beobachten. |
| Heizkreis 1 Hysterese | `heating_hysteresis` | 2,0 K | 0,5 bis 5,0 K | 0,1 | Wie weit der Rücklauf um das Rücklauf-Soll schwanken darf, bevor der Verdichter startet oder stoppt. Größer: weniger Starts, längere Läufe, stärkere Schwankung. |
| Raumsolltemperatur | `room_target_temperature` | 20,0 °C | 15,0 bis 30,0 °C | 0,5 | Nur wirksam mit Raumfühler am WPM (Raumregelung). |
| Festwertsolltemperatur | `fixed_target_temperature` | 35 °C | 18 bis 60 °C | 1 | Nur wirksam, wenn der Heizkreis auf Festwert statt Heizkurve steht. |
| Warmwasser Solltemperatur | `hot_water_target` | 50 °C | 30 bis 60 °C | 1 | Ziel beim Laden des Warmwassers im Normalbetrieb. |
| Warmwasser Maximaltemperatur | `hot_water_maximum` | 55 °C | 40 bis 65 °C | 1 | Ziel im verstärkten Betrieb (Smart Grid grün, etwa bei PV-Überschuss). |
| Warmwasser Minimaltemperatur | `hot_water_minimum` | 45 °C | 10 bis 50 °C | 1 | Ziel im abgesenkten Betrieb (Smart Grid rot). |
| Warmwasser Hysterese | `hot_water_hysteresis` | 7 K | 2 bis 15 K | 1 | Nachgeladen wird, wenn das Warmwasser um diesen Wert unter dem Soll liegt. Größer: seltener, dafür länger laden. |

## Jetzt

| Wert | Jetzt | Quelle | Hinweis |
|---|---|---|---|
| Lage | Heizen | Status |  |
| Außentemperatur | 2,5 °C | Register 1 |  |
| Rücklauftemperatur | 25,4 °C | Register 2 |  |
| Warmwassertemperatur | 50,4 °C | Register 3 |  |
| Vorlauftemperatur | 28,4 °C | Register 5 |  |
| Regenerativspeicher Temperatur | 58,3 °C | Register 25 |  |
| Rücklaufsolltemperatur | 26,2 °C | Register 53 |  |
| Warmwasser Soll aktuell | 50,0 °C | Register 58 |  |
| Heizleistung | 570 W | Register 375 | ungeprüft, Rechenwert, 0 bei stehendem Verdichter |
| Elektrische Leistung | 800 W | Register 377 | Rechenwert, 0 bei stehendem Verdichter |
| Status | Heizen | Register 103 |  |
| Sperre | Keine | Register 104 |  |
| Störung | Kein Fehler | Register 105 |  |
| Sensorfehler | Kein Fehler | Register 106 |  |
| Softwarestand | M3.11 | Register 65 |  |
| Laufzeit Zusatzumwälzpumpe | 120 h | Register 71 |  |
| Laufzeit Verdichter 1 | 5295 h | Register 72 |  |
| Laufzeit Ventilator | 5124 h | Register 74 |  |
| Laufzeit 2. Wärmeerzeuger | 3 h | Register 75 |  |
| Laufzeit Heizungspumpe | 9100 h | Register 76 |  |
| Laufzeit Warmwasserpumpe | 1400 h | Register 77 |  |
| Laufzeit Flanschheizung | 2 h | Register 78 |  |
| Wärmemenge Heizen | 25198 kWh | Register 303 |  |
| Wärmemenge Warmwasser | 6030 kWh | Register 306 |  |
| Stromverbrauch | 8105 kWh | Register 334 |  |
| Eingang Smart Grid 1 | aus | Coil 3 |  |
| Eingang Smart Grid 2 | aus | Coil 4 |  |
| Eingang EVU-Sperre | aus | Coil 5 |  |
| Eingang Sperre extern | aus | Coil 6 |  |
| Verdichter 1 | an | Coil 41 |  |
| Ventilator | an | Coil 43 |  |
| 2. Wärmeerzeuger | aus | Coil 44 |  |
| Heizungspumpe M13 | an | Coil 45 | ungeprüft |
| Warmwasserpumpe M18 | aus | Coil 46 |  |
| Mischer M21 zu | an | Coil 48 | ungeprüft |
| Erzeugerkreispumpe M16 | an | Coil 49 |  |
| Flanschheizung E9 | aus | Coil 50 |  |
| Heizkreispumpe 2 M15 | an | Coil 51 | ungeprüft |
| Sammelstörmeldung H5 | aus | Coil 57 |  |
| Heizungspumpe M14 | an | Coil 59 | ungeprüft |
| Kühlpumpe M17 | an | Coil 60 | ungeprüft |
| Spreizung (Vorlauf − Rücklauf) | 3,0 K | gerechnet |  |
| Verdichter läuft seit | 0 min | gerechnet |  |
| Stromklemme | 2750 W | gemessen |  |
| Leistungszahl jetzt | – | gerechnet | Heizleistung ÷ Stromklemme |

## Arbeitszahl

| Zeitraum | Wärme kWh | Strom kWh | Strom aus | Tage | Arbeitszahl |
|---|---|---|---|---|---|
| Heute | 60 | 17,0 | WPM (Register 334–336) | 1 | 3,53 |
| 7 Tage | 390 | 113,0 | WPM (Register 334–336) | 3 | 3,45 |
| 30 Tage | 390 | 113,0 | WPM (Register 334–336) | 3 | 3,45 |
| Seit Einbau | 31228 | 8105 | WPM (beides gerechnet) | – | 3,85 |

## Betrieb je Tag

Lauf = Verdichter an. Lagen in Stunden: Heizen, Warmwasser (WW), Abtauen, Sperre Regenerativ, Pause (keine Anforderung). Heizstab = Flanschheizung E9.

| Tag | Außen Ø (min…max) °C | Starts | Lauf h | min je Start | Heizen h | WW h | Abtauen | Regenerativ h | Pause h | Heizstab h |
|---|---|---|---|---|---|---|---|---|---|---|
| Mo 07.12. | 0,8 (-3,5…2,5) | 10 | 7,6 | 46 | 4,8 | 2,5 | 5 / 15 min | 1,7 | 2,7 | 0,0 |
| Di 08.12. | 0,8 (-3,5…2,5) | 21 | 15,5 | 44 | 10,0 | 5,0 | 11 / 33 min | 3,6 | 4,7 | 0,0 |
| Mi 09.12. | 0,7 (-3,5…2,5) | 17 | 13,3 | 47 | 8,4 | 4,5 | 8 / 24 min | 2,7 | 3,8 | 0,0 |

## Temperaturen und Energie je Tag

RL = Rücklauf, VL = Vorlauf. „Im Lauf“ = Verdichter seit 5 min an, ohne Abtauen. Wärme und Strom aus den Zählern (wie die Arbeitszahl-Sensoren); fehlen sie, aus den Leistungen gerechnet (mit „≈“).

| Tag | RL-Soll Ø | RL Ø | RL − Soll Ø | VL Heizen im Lauf Ø | Spreizung Heizen | Spreizung WW | WW min…max | Speicher max | Raum Ø / kältester | Wärme kWh | Strom kWh | Arbeitszahl |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mo 07.12. | 31,8 | 33,6 | 1,8 | 37,6 | 5,4 | 6,0 | 47,0…50,0 | 61,0 | 21,4 / 21,4 | 180 | 52,0 | 3,46 |
| Di 08.12. | 31,8 | 33,6 | 1,8 | 37,6 | 5,4 | 6,0 | 47,0…50,0 | 61,0 | 21,4 / 21,4 | 150 | 44,0 | 3,41 |
| Mi 09.12. | 31,9 | 34,0 | 2,1 | 37,7 | 5,4 | 6,0 | 47,0…50,0 | 61,0 | 21,4 / 21,4 | 60 | 17,0 | 3,53 |

### Räume je Tag (Ø °C)

| Tag | Wohnzimmer |
|---|---|
| Mo 07.12. | 21,4 |
| Di 08.12. | 21,4 |
| Mi 09.12. | 21,4 |

## Betrieb nach Außentemperatur (seit Beginn des Protokolls)

Je Klasse von 2 K: Stunden, Anteil mit laufendem Verdichter, Takten, die gelebte Heizkurve (Rücklauf-Soll) und die Leistungszahl aus Heizleistung ÷ Strom.

| Außen | Stunden | Laufanteil | Starts je h | min je Start | RL-Soll Ø | RL Ø | VL Heizen im Lauf | Spreizung Heizen | Abtauungen je h | Leistungszahl |
|---|---|---|---|---|---|---|---|---|---|---|
| -4 bis -2 °C | 16,0 | 100 % | 0,00 | – | 34,0 | 33,0 | 38,5 | 5,5 | 0,00 | 3,18 |
| 2 bis 4 °C | 40,0 | 51 % | 1,20 | 26 | 31,0 | 34,1 | 35,0 | 5,0 | 0,60 | 2,94 |

## Stundenwerte (letzte 2 Tage)

Lagen in Minuten: H Heizen, W Warmwasser, A Abtauen, D Durchflussüberwachung, R Sperre Regenerativ, S andere Sperre, P Pause. Energie aus den Leistungen (Wärme laut WPM, Strom von der Stromklemme oder laut WPM).

| Stunde | Außen | RL-Soll | RL | VL | Spreizung Heizen | WW | Speicher | Raum | Lauf min | Starts | Lagen min | Wärme kWh | Strom kWh |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mo 07.12. 11:00 | 2,5 | 31,0 | 28,5 | 29,0 | – | 47,0 | – | 21,4 | 0 | 0 | P4 | – | – |
| Mo 07.12. 12:00 | 2,5 | 31,0 | 29,0 | 31,1 | 5,0 | 47,4 | 61,0 | 21,4 | 21 | 1 | H18 A3 R16 S1 P22 | 2,00 | 0,77 |
| Mo 07.12. 13:00 | -0,1 | 32,3 | 39,2 | 44,7 | 5,5 | 48,9 | 61,0 | 21,4 | 56 | 1 | H26 W30 R4 | 6,59 | 2,07 |
| Mo 07.12. 14:00 | 1,1 | 31,7 | 29,9 | 32,9 | 5,3 | 47,5 | – | 21,4 | 31 | 1 | H28 A3 S1 P28 | 3,17 | 1,14 |
| Mo 07.12. 15:00 | 1,9 | 31,3 | 37,8 | 41,9 | 5,3 | 48,7 | 61,0 | 21,4 | 40 | 1 | H10 W30 R20 | 4,67 | 1,47 |
| Mo 07.12. 16:00 | -0,8 | 32,7 | 31,0 | 34,3 | 5,5 | 47,6 | – | 21,4 | 34 | 0 | H34 P26 | 3,91 | 1,23 |
| Mo 07.12. 17:00 | 2,5 | 31,0 | 33,8 | 37,4 | 5,0 | 48,2 | 61,0 | 21,4 | 37 | 2 | H18 W16 A3 R20 S1 P2 | 3,92 | 1,37 |
| Mo 07.12. 18:00 | -1,5 | 33,0 | 35,4 | 40,5 | 5,5 | 48,3 | – | 21,4 | 53 | 0 | H40 W14 P6 | 6,24 | 1,96 |
| Mo 07.12. 19:00 | 2,5 | 31,0 | 29,0 | 31,1 | 5,0 | 47,4 | 61,0 | 21,4 | 21 | 1 | H18 A3 R16 S1 P22 | 2,00 | 0,77 |
| Mo 07.12. 20:00 | -0,1 | 32,3 | 39,2 | 44,7 | 5,5 | 48,9 | 61,0 | 21,4 | 56 | 1 | H26 W30 R4 | 6,59 | 2,07 |
| Mo 07.12. 21:00 | 1,1 | 31,7 | 29,9 | 32,9 | 5,3 | 47,5 | – | 21,4 | 31 | 1 | H28 A3 S1 P28 | 3,17 | 1,14 |
| Mo 07.12. 22:00 | 1,9 | 31,3 | 37,8 | 41,9 | 5,3 | 48,7 | 61,0 | 21,4 | 40 | 1 | H10 W30 R20 | 4,67 | 1,47 |
| Mo 07.12. 23:00 | -0,8 | 32,7 | 31,0 | 34,3 | 5,5 | 47,6 | – | 21,4 | 34 | 0 | H34 P26 | 3,91 | 1,23 |
| Di 08.12. 00:00 | 2,5 | 31,0 | 33,8 | 37,4 | 5,0 | 48,2 | 61,0 | 21,4 | 37 | 2 | H18 W16 A3 R20 S1 P2 | 3,92 | 1,37 |
| Di 08.12. 01:00 | -1,5 | 33,0 | 35,4 | 40,5 | 5,5 | 48,3 | – | 21,4 | 53 | 0 | H40 W14 P6 | 6,24 | 1,96 |
| Di 08.12. 02:00 | 2,5 | 31,0 | 29,0 | 31,1 | 5,0 | 47,4 | 61,0 | 21,4 | 21 | 1 | H18 A3 R16 S1 P22 | 2,00 | 0,77 |
| Di 08.12. 03:00 | -0,1 | 32,3 | 39,2 | 44,7 | 5,5 | 48,9 | 61,0 | 21,4 | 56 | 1 | H26 W30 R4 | 6,59 | 2,07 |
| Di 08.12. 04:00 | 1,1 | 31,7 | 29,9 | 32,9 | 5,3 | 47,5 | – | 21,4 | 31 | 1 | H28 A3 S1 P28 | 3,17 | 1,14 |
| Di 08.12. 05:00 | 1,9 | 31,3 | 37,8 | 41,9 | 5,3 | 48,7 | 61,0 | 21,4 | 40 | 1 | H10 W30 R20 | 4,67 | 1,47 |
| Di 08.12. 06:00 | -0,8 | 32,7 | 31,0 | 34,3 | 5,5 | 47,6 | – | 21,4 | 34 | 0 | H34 P26 | 3,91 | 1,23 |
| Di 08.12. 07:00 | 2,5 | 31,0 | 33,8 | 37,4 | 5,0 | 48,2 | 61,0 | 21,4 | 37 | 2 | H18 W16 A3 R20 S1 P2 | 3,92 | 1,37 |
| Di 08.12. 08:00 | -1,5 | 33,0 | 35,4 | 40,5 | 5,5 | 48,3 | – | 21,4 | 53 | 0 | H40 W14 P6 | 6,24 | 1,96 |
| Di 08.12. 09:00 | 2,5 | 31,0 | 29,0 | 31,1 | 5,0 | 47,4 | 61,0 | 21,4 | 21 | 1 | H18 A3 R16 S1 P22 | 2,00 | 0,77 |
| Di 08.12. 10:00 | -0,1 | 32,3 | 39,2 | 44,7 | 5,5 | 48,9 | 61,0 | 21,4 | 56 | 1 | H26 W30 R4 | 6,59 | 2,07 |
| Di 08.12. 11:00 | 1,1 | 31,7 | 29,9 | 32,9 | 5,3 | 47,5 | – | 21,4 | 31 | 1 | H28 A3 S1 P28 | 3,17 | 1,14 |
| Di 08.12. 12:00 | 1,9 | 31,3 | 37,8 | 41,9 | 5,3 | 48,7 | 61,0 | 21,4 | 40 | 1 | H10 W30 R20 | 4,67 | 1,47 |
| Di 08.12. 13:00 | -0,8 | 32,7 | 31,0 | 34,3 | 5,5 | 47,6 | – | 21,4 | 34 | 0 | H34 P26 | 3,91 | 1,23 |
| Di 08.12. 14:00 | 2,5 | 31,0 | 33,8 | 37,4 | 5,0 | 48,2 | 61,0 | 21,4 | 37 | 2 | H18 W16 A3 R20 S1 P2 | 3,92 | 1,37 |
| Di 08.12. 15:00 | -1,5 | 33,0 | 35,4 | 40,5 | 5,5 | 48,3 | – | 21,4 | 53 | 0 | H40 W14 P6 | 6,24 | 1,96 |
| Di 08.12. 16:00 | 2,5 | 31,0 | 29,0 | 31,1 | 5,0 | 47,4 | 61,0 | 21,4 | 21 | 1 | H18 A3 R16 S1 P22 | 2,00 | 0,77 |
| Di 08.12. 17:00 | -0,1 | 32,3 | 39,2 | 44,7 | 5,5 | 48,9 | 61,0 | 21,4 | 56 | 1 | H26 W30 R4 | 6,59 | 2,07 |
| Di 08.12. 18:00 | 1,1 | 31,7 | 29,9 | 32,9 | 5,3 | 47,5 | – | 21,4 | 31 | 1 | H28 A3 S1 P28 | 3,17 | 1,14 |
| Di 08.12. 19:00 | 1,9 | 31,3 | 37,8 | 41,9 | 5,3 | 48,7 | 61,0 | 21,4 | 40 | 1 | H10 W30 R20 | 4,67 | 1,47 |
| Di 08.12. 20:00 | -0,8 | 32,7 | 31,0 | 34,3 | 5,5 | 47,6 | – | 21,4 | 34 | 0 | H34 P26 | 3,91 | 1,23 |
| Di 08.12. 21:00 | 2,5 | 31,0 | 33,8 | 37,4 | 5,0 | 48,2 | 61,0 | 21,4 | 37 | 2 | H18 W16 A3 R20 S1 P2 | 3,92 | 1,37 |
| Di 08.12. 22:00 | -1,5 | 33,0 | 35,4 | 40,5 | 5,5 | 48,3 | – | 21,4 | 53 | 0 | H40 W14 P6 | 6,24 | 1,96 |
| Di 08.12. 23:00 | 2,5 | 31,0 | 29,0 | 31,1 | 5,0 | 47,4 | 61,0 | 21,4 | 21 | 1 | H18 A3 R16 S1 P22 | 2,00 | 0,77 |
| Mi 09.12. 00:00 | -0,1 | 32,3 | 39,2 | 44,7 | 5,5 | 48,9 | 61,0 | 21,4 | 56 | 1 | H26 W30 R4 | 6,59 | 2,07 |
| Mi 09.12. 01:00 | 1,1 | 31,7 | 29,9 | 32,9 | 5,3 | 47,5 | – | 21,4 | 31 | 1 | H28 A3 S1 P28 | 3,17 | 1,14 |
| Mi 09.12. 02:00 | 1,9 | 31,3 | 37,8 | 41,9 | 5,3 | 48,7 | 61,0 | 21,4 | 40 | 1 | H10 W30 R20 | 4,67 | 1,47 |
| Mi 09.12. 03:00 | -0,8 | 32,7 | 31,0 | 34,3 | 5,5 | 47,6 | – | 21,4 | 34 | 0 | H34 P26 | 3,91 | 1,23 |
| Mi 09.12. 04:00 | 2,5 | 31,0 | 33,8 | 37,4 | 5,0 | 48,2 | 61,0 | 21,4 | 37 | 2 | H18 W16 A3 R20 S1 P2 | 3,92 | 1,37 |
| Mi 09.12. 05:00 | -1,5 | 33,0 | 35,4 | 40,5 | 5,5 | 48,3 | – | 21,4 | 53 | 0 | H40 W14 P6 | 6,24 | 1,96 |
| Mi 09.12. 06:00 | 2,5 | 31,0 | 29,0 | 31,1 | 5,0 | 47,4 | 61,0 | 21,4 | 21 | 1 | H18 A3 R16 S1 P22 | 2,00 | 0,77 |
| Mi 09.12. 07:00 | -0,1 | 32,3 | 39,2 | 44,7 | 5,5 | 48,9 | 61,0 | 21,4 | 56 | 1 | H26 W30 R4 | 6,59 | 2,07 |
| Mi 09.12. 08:00 | 1,1 | 31,7 | 29,9 | 32,9 | 5,3 | 47,5 | – | 21,4 | 31 | 1 | H28 A3 S1 P28 | 3,17 | 1,14 |
| Mi 09.12. 09:00 | 1,9 | 31,3 | 37,8 | 41,9 | 5,3 | 48,7 | 61,0 | 21,4 | 40 | 1 | H10 W30 R20 | 4,67 | 1,47 |
| Mi 09.12. 10:00 | -0,8 | 32,7 | 31,0 | 34,3 | 5,5 | 47,6 | – | 21,4 | 34 | 0 | H34 P26 | 3,91 | 1,23 |
| Mi 09.12. 11:00 | 2,5 | 31,0 | 33,8 | 37,4 | 5,0 | 48,2 | 61,0 | 21,4 | 37 | 2 | H18 W16 A3 R20 S1 P2 | 3,92 | 1,37 |
| Mi 09.12. 12:00 | -1,5 | 33,0 | 35,4 | 40,5 | 5,5 | 48,3 | – | 21,4 | 53 | 0 | H40 W14 P6 | 6,24 | 1,96 |
| Mi 09.12. 13:00 | 2,5 | 31,0 | 29,0 | 31,1 | 5,0 | 47,4 | 61,0 | 21,4 | 21 | 1 | H18 A3 R16 S1 P22 | 2,00 | 0,77 |
| Mi 09.12. 14:00 | -0,1 | 32,3 | 39,2 | 44,7 | 5,5 | 48,9 | 61,0 | 21,4 | 56 | 1 | H26 W30 R4 | 6,59 | 2,07 |
| Mi 09.12. 15:00 | 1,1 | 31,7 | 29,9 | 32,9 | 5,3 | 47,5 | – | 21,4 | 31 | 1 | H28 A3 S1 P28 | 3,17 | 1,14 |
| Mi 09.12. 16:00 | 1,9 | 31,3 | 37,8 | 41,9 | 5,3 | 48,7 | 61,0 | 21,4 | 40 | 1 | H10 W30 R20 | 4,67 | 1,47 |
| Mi 09.12. 17:00 | -0,8 | 32,7 | 31,0 | 34,3 | 5,5 | 47,6 | – | 21,4 | 34 | 0 | H34 P26 | 3,91 | 1,23 |
| Mi 09.12. 18:00 | 2,5 | 31,0 | 33,8 | 37,4 | 5,0 | 48,2 | 61,0 | 21,4 | 37 | 2 | H18 W16 A3 R20 S1 P2 | 3,92 | 1,37 |
| Mi 09.12. 19:00 | -1,8 | 33,1 | 35,9 | 41,3 | 5,5 | 48,4 | – | 21,4 | 53 | 0 | H40 W14 P2 | 6,24 | 1,96 |

## Verdichterläufe (letzte 7 Tage, neueste zuerst)

Art = Minuten je Lage im Lauf. Pause = Stillstand vor dem Start. „unvollständig“: Beginn oder Ende nicht beobachtet (Neustart, Verbindung weg). RL-Soll ist das Mittel im Lauf.

| Start | Art | Lauf min | Pause davor min | Abtauen | Außen | RL Start → Ende (Soll) | VL max | Spreizung | WW Start → Ende | Wärme kWh | Strom kWh | Leistungszahl |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mi 09.12. 10:43 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mi 09.12. 10:02 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mi 09.12. 08:23 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mi 09.12. 07:42 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mi 09.12. 06:03 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mi 09.12. 05:22 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mi 09.12. 03:43 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mi 09.12. 03:02 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mi 09.12. 01:23 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mi 09.12. 00:42 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Di 08.12. 23:03 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Di 08.12. 22:22 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Di 08.12. 20:43 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Di 08.12. 20:02 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Di 08.12. 18:23 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Di 08.12. 17:42 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Di 08.12. 16:03 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Di 08.12. 15:22 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Di 08.12. 13:43 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Di 08.12. 13:02 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Di 08.12. 11:23 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Di 08.12. 10:42 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Di 08.12. 09:03 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Di 08.12. 08:22 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Di 08.12. 06:43 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Di 08.12. 06:02 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Di 08.12. 04:23 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Di 08.12. 03:42 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Di 08.12. 02:03 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Di 08.12. 01:22 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 07.12. 23:43 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 07.12. 23:02 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 07.12. 21:23 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 07.12. 20:42 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 07.12. 19:03 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 07.12. 18:22 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 07.12. 16:43 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 07.12. 16:02 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 07.12. 14:23 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 07.12. 13:42 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 07.12. 12:03 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 07.12. 11:22 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 07.12. 09:43 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 07.12. 09:02 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 07.12. 07:23 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 07.12. 06:42 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 07.12. 05:03 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 07.12. 04:22 | Heizen 18, Abtauen 3 | 21 | – | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |

## Änderungen an Einstellungen

| Zeit | Einstellung | alt → neu | über |
|---|---|---|---|
| 09.12.2026 10:56 | Heizkreis 1 Hysterese | 2,0 K → 1,5 K | Home Assistant |
| 09.12.2026 09:56 | Smart Grid | Normalbetrieb (gelb) → Verstärkter Betrieb (grün) | am WPM oder unbekannt |

„Home Assistant“ umfasst auch Automationen und PV-Regelungen wie den Energy Hub.

## Auffälligkeiten

- Kühlpumpe M17 meldet „an“ beim Heizen (Bit vermutlich anders belegt).

## Datenqualität

- Abfrage alle 30 Sekunden; kürzere Ereignisse (Mischerimpulse) fehlen.
- Heizleistung (Register 375) und elektrische Leistung (Register 377) rechnet der WPM aus. Bei stehendem Verdichter gelten sie hier als 0. Register 377 lag im Lauf etwa 20 % unter einer Stromklemme.
- Wärmemengen und Stromverbrauch des WPM zählen ganze kWh; Tageswerte unter etwa 5 kWh sind grob.
- Die Stromklemme misst den ganzen Anschluss, also auch Steuerung, Pumpen im WPM und Flanschheizung.
- Ungeprüfte Datenpunkte: Heizleistung (Faktor 10 wie bei Dimplex („W/10“)); Heizungspumpe M13 (Dimplex dokumentiert die Ausgänge nur für Software J und L); Heizkreispumpe 2 M15 (Dimplex dokumentiert die Ausgänge nur für Software J und L).
- Nicht lesbar über Modbus: Heizgrenze, Absenk- und Anhebezeiten, Sperrzeiten, Einstellungen von Pumpen, Mischern und Flanschheizung, thermische Desinfektion.
