# Wärmepumpe: Betriebsdaten für Vorschläge zur Optimierung

Erstellt am 21.12.2026 um 19:30 von der Home-Assistant-Integration „Dimplex Wärmepumpe“ 0.5.1. Protokoll seit 19.12.2026.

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
| Zirkulationspumpe | geschaltet über „Zirkulationspumpe“ (switch.zirkulation), Leistung sensor.zirkulation_leistung (aus Home Assistant, nicht vom WPM) |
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
| 4-Wege-Ventil | aus | Coil 54 | ungeprüft |
| Ausgang 55 (Abtauen) | aus | Coil 55 | ungeprüft |
| Sammelstörmeldung H5 | aus | Coil 57 |  |
| Zirkulationspumpe M24 | aus | Coil 58 | ungeprüft |
| Heizungspumpe M14 | an | Coil 59 | ungeprüft |
| Kühlpumpe M17 | an | Coil 60 | ungeprüft |
| Mischer Regenerativ M27 zu | aus | Coil 73 | ungeprüft |
| Mischer Regenerativ M27 auf | aus | Coil 74 | ungeprüft |
| Spreizung (Vorlauf − Rücklauf) | 3,0 K | gerechnet |  |
| Verdichter läuft seit | 0 min | gerechnet |  |
| Stromklemme | 2750 W | gemessen |  |
| Zirkulationspumpe (Schalter in Home Assistant) | an | Home Assistant |  |
| Leistungszahl jetzt | – | gerechnet | Heizleistung ÷ Stromklemme |

## Arbeitszahl

| Zeitraum | Wärme kWh | Strom kWh | Strom aus | Tage | Arbeitszahl |
|---|---|---|---|---|---|
| Heute | 150 | 44,0 | WPM (Register 334–336) | 1 | 3,41 |
| 7 Tage | 330 | 96,0 | WPM (Register 334–336) | 2 | 3,44 |
| 30 Tage | 330 | 96,0 | WPM (Register 334–336) | 2 | 3,44 |
| Seit Einbau | 31228 | 8105 | WPM (beides gerechnet) | – | 3,85 |

## Betrieb je Tag

Lauf = Verdichter an. Lagen in Stunden: Heizen, Warmwasser (WW), Abtauen, Sperre Regenerativ, Pause (keine Anforderung). Heizstab = Flanschheizung E9.

| Tag | Außen Ø (min…max) °C | Starts | Lauf h | min je Start | Heizen h | WW h | Abtauen | Regenerativ h | Pause h | Heizstab h |
|---|---|---|---|---|---|---|---|---|---|---|
| Sa 19.12. | 0,9 (-3,5…2,5) | 4 | 2,9 | 44 | 1,8 | 1,0 | 2 / 6 min | 0,7 | 0,9 | 0,0 |
| So 20.12. | 0,8 (-3,5…2,5) | 21 | 15,3 | 44 | 9,8 | 5,0 | 10 / 30 min | 3,3 | 5,1 | 0,0 |
| Mo 21.12. | 0,8 (-3,5…2,5) | 21 | 15,5 | 44 | 9,9 | 5,0 | 11 / 33 min | 3,7 | 4,7 | 0,0 |
| Di 22.12. | 0,2 (-3,5…2,5) | 2 | 2,6 | 79 | 1,6 | 0,9 | 1 / 3 min | 0,3 | 0,5 | 0,0 |

## Einstellungen je Tag

Wie lange welcher Stand galt (Stunden) und die mittlere Heizkurve. Der WPM hebt bei Smart Grid „verstärkt“ das Rücklauf-Soll an und senkt es bei „abgesenkt“; das zeigt die Spalte RL-Soll Ø. Die Integration liest die Einstellungen alle 5 Minuten und sofort nach einer Änderung über Home Assistant; Wechsel am WPM oder über die Smart-Grid-Kontakte erscheinen also bis zu 5 Minuten später.

| Tag | Smart Grid h | Betriebsmodus h | Sperre extern h | Parallelverschiebung Ø K | Heizkurvenendpunkt Ø °C | RL-Soll Ø |
|---|---|---|---|---|---|---|
| Sa 19.12. | Normalbetrieb (gelb) 3,5, Verstärkter Betrieb (grün) 1,0 | – | – | – | – | 31,8 |
| So 20.12. | Normalbetrieb (gelb) 19,0, Verstärkter Betrieb (grün) 5,0 | – | – | – | – | 31,8 |
| Mo 21.12. | Normalbetrieb (gelb) 18,9, Verstärkter Betrieb (grün) 5,0 | – | – | – | – | 31,8 |
| Di 22.12. | Normalbetrieb (gelb) 2,5, Verstärkter Betrieb (grün) 0,9 | – | – | – | – | 32,1 |

## Temperaturen und Energie je Tag

RL = Rücklauf, VL = Vorlauf. „Im Lauf“ = Verdichter seit 5 min an, ohne Abtauen. Wärme und Strom aus den Zählern (wie die Arbeitszahl-Sensoren); fehlen sie, aus den Leistungen gerechnet (mit „≈“).

| Tag | RL-Soll Ø | RL Ø | RL − Soll Ø | VL Heizen im Lauf Ø | Spreizung Heizen | Spreizung WW | WW min…max | Speicher max | Raum Ø / kältester | Wärme kWh | Strom kWh | Arbeitszahl |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Sa 19.12. | 31,8 | 33,8 | 2,0 | 37,6 | 5,4 | 6,0 | 47,0…50,0 | 61,0 | 21,4 / 21,4 | ≈20 | ≈6,4 | ≈3,04 |
| So 20.12. | 31,8 | 33,6 | 1,8 | 37,7 | 5,4 | 6,0 | 47,0…50,0 | 61,0 | 21,4 / 21,4 | 180 | 52,0 | 3,46 |
| Mo 21.12. | 31,8 | 33,7 | 1,8 | 37,6 | 5,4 | 6,0 | 47,0…50,0 | 61,0 | 21,4 / 21,4 | 150 | 44,0 | 3,41 |
| Di 22.12. | 32,1 | 35,1 | 3,0 | 38,0 | 5,4 | 6,0 | 47,0…50,0 | 61,0 | 21,4 / 21,4 | 60 | 17,0 | 3,53 |

### Räume je Tag (Ø °C)

| Tag | Wohnzimmer |
|---|---|
| Sa 19.12. | 21,4 |
| So 20.12. | 21,4 |
| Mo 21.12. | 21,4 |
| Di 22.12. | 21,4 |

## Zirkulation je Tag

Die Zirkulationspumpe hält warmes Wasser in der Leitung bis zu den Zapfstellen und kühlt dabei den Speicher aus. Abkühlung = wie schnell das Warmwasser im Speicher fällt, solange weder die Wärmepumpe noch der Heizstab lädt, getrennt nach „Zirkulation an“ und „aus“ (K je Stunde, Stunden in Klammern). In „an“ steckt oft auch gezapftes Wasser, wenn die Pumpe etwa über einen Bewegungsmelder mit dem Zapfen zusammen läuft. WW laden = Stunden in der Lage Warmwasser.

| Tag | an h | Starts | min je Start | Strom kWh | Abkühlung an K/h | Abkühlung aus K/h | WW laden h |
|---|---|---|---|---|---|---|---|
| Sa 19.12. | 0,00 | 0 | – | – | – (0,0 h) | – (0,0 h) | 1,0 |
| So 20.12. | 0,00 | 0 | – | – | – (0,0 h) | – (0,0 h) | 5,0 |
| Mo 21.12. | 0,00 | 0 | – | – | – (0,0 h) | – (0,0 h) | 5,0 |
| Di 22.12. | 0,00 | 0 | – | – | – (0,0 h) | – (0,0 h) | 0,9 |

## Betrieb nach Außentemperatur (seit Beginn des Protokolls)

Je Klasse von 2 K: Stunden, Anteil mit laufendem Verdichter, Takten, die gelebte Heizkurve (Rücklauf-Soll) und die Leistungszahl aus Heizleistung ÷ Strom.

| Außen | Stunden | Laufanteil | Starts je h | min je Start | RL-Soll Ø | RL Ø | VL Heizen im Lauf | Spreizung Heizen | Abtauungen je h | Leistungszahl |
|---|---|---|---|---|---|---|---|---|---|---|
| -4 bis -2 °C | 16,0 | 100 % | 0,00 | – | 34,0 | 33,0 | 38,5 | 5,5 | 0,00 | 3,18 |
| 2 bis 4 °C | 40,0 | 51 % | 1,20 | 26 | 31,0 | 34,1 | 35,0 | 5,0 | 0,60 | 2,94 |

## Stundenwerte (letzte 2 Tage)

Lagen in Minuten: H Heizen, W Warmwasser, A Abtauen, D Durchflussüberwachung, R Sperre Regenerativ, S andere Sperre, P Pause. Smart Grid: N normal, V verstärkt, V3 verstärkt Stufe 3, A abgesenkt, HW Hardware-Eingang. Energie aus den Leistungen (Wärme laut WPM, Strom von der Stromklemme oder laut WPM).

| Stunde | Außen | RL-Soll | RL | VL | Spreizung Heizen | WW | Speicher | Raum | Lauf min | Starts | Zirkulation min | Lagen min | Smart Grid | Wärme kWh | Strom kWh |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Sa 19.12. 19:00 | 2,5 | 31,0 | 28,7 | 29,8 | – | 47,1 | – | 21,4 | 4 | 1 | 0 | H4 S1 P25 | N | 0,47 | 0,15 |
| Sa 19.12. 20:00 | 2,5 | 31,0 | 35,6 | 39,5 | 5,0 | 48,4 | 61,0 | 21,4 | 40 | 1 | 0 | H14 W23 A3 R20 | N/V | 4,22 | 1,47 |
| Sa 19.12. 21:00 | -1,5 | 33,0 | 33,5 | 38,0 | 5,5 | 48,0 | – | 21,4 | 47 | 0 | 0 | H40 W7 P13 | N/V | 5,48 | 1,72 |
| Sa 19.12. 22:00 | 2,5 | 31,0 | 29,9 | 32,2 | 5,0 | 47,5 | 61,0 | 21,4 | 24 | 2 | 0 | H18 W3 A3 R20 S1 P15 | N/V | 2,35 | 0,88 |
| Sa 19.12. 23:00 | -0,8 | 32,6 | 38,9 | 44,6 | 5,5 | 48,9 | – | 21,4 | 60 | 0 | 0 | H33 W27 | N/V | 7,00 | 2,20 |
| So 20.12. 00:00 | 1,8 | 31,4 | 29,6 | 32,2 | 5,2 | 47,5 | 61,0 | 21,4 | 28 | 1 | 0 | H25 A3 R3 S1 P28 | N | 2,82 | 1,03 |
| So 20.12. 01:00 | 1,2 | 31,6 | 38,2 | 42,6 | 5,5 | 48,7 | 61,0 | 21,4 | 43 | 1 | 0 | H13 W30 R17 | N/V | 5,02 | 1,58 |
| So 20.12. 02:00 | -0,2 | 32,4 | 30,6 | 33,7 | 5,5 | 47,5 | – | 21,4 | 31 | 1 | 0 | H31 S1 P28 | N | 3,62 | 1,14 |
| So 20.12. 03:00 | 2,5 | 31,0 | 35,6 | 39,5 | 5,0 | 48,4 | 61,0 | 21,4 | 40 | 1 | 0 | H14 W23 A3 R20 | N/V | 4,22 | 1,47 |
| So 20.12. 04:00 | -1,5 | 33,0 | 33,5 | 38,0 | 5,5 | 48,0 | – | 21,4 | 47 | 0 | 0 | H40 W7 P13 | N/V | 5,48 | 1,72 |
| So 20.12. 05:00 | 2,5 | 31,0 | 29,9 | 32,2 | 5,0 | 47,5 | 61,0 | 21,4 | 24 | 2 | 0 | H18 W3 A3 R20 S1 P15 | N/V | 2,35 | 0,88 |
| So 20.12. 06:00 | -0,8 | 32,6 | 38,9 | 44,6 | 5,5 | 48,9 | – | 21,4 | 60 | 0 | 0 | H33 W27 | N/V | 7,00 | 2,20 |
| So 20.12. 07:00 | 1,8 | 31,4 | 29,6 | 32,2 | 5,2 | 47,5 | 61,0 | 21,4 | 28 | 1 | 0 | H25 A3 R3 S1 P28 | N | 2,82 | 1,03 |
| So 20.12. 08:00 | 1,2 | 31,6 | 38,2 | 42,6 | 5,5 | 48,7 | 61,0 | 21,4 | 43 | 1 | 0 | H13 W30 R17 | N/V | 5,02 | 1,58 |
| So 20.12. 09:00 | -0,2 | 32,4 | 30,6 | 33,7 | 5,5 | 47,5 | – | 21,4 | 31 | 1 | 0 | H31 S1 P28 | N | 3,62 | 1,14 |
| So 20.12. 10:00 | 2,5 | 31,0 | 35,6 | 39,5 | 5,0 | 48,4 | 61,0 | 21,4 | 40 | 1 | 0 | H14 W23 A3 R20 | N/V | 4,22 | 1,47 |
| So 20.12. 11:00 | -1,5 | 33,0 | 33,5 | 38,0 | 5,5 | 48,0 | – | 21,4 | 47 | 0 | 0 | H40 W7 P13 | N/V | 5,48 | 1,72 |
| So 20.12. 12:00 | 2,5 | 31,0 | 29,9 | 32,2 | 5,0 | 47,5 | 61,0 | 21,4 | 24 | 2 | 0 | H18 W3 A3 R20 S1 P15 | N/V | 2,35 | 0,88 |
| So 20.12. 13:00 | -0,8 | 32,6 | 38,9 | 44,6 | 5,5 | 48,9 | – | 21,4 | 60 | 0 | 0 | H33 W27 | N/V | 7,00 | 2,20 |
| So 20.12. 14:00 | 1,8 | 31,4 | 29,6 | 32,2 | 5,2 | 47,5 | 61,0 | 21,4 | 28 | 1 | 0 | H25 A3 R3 S1 P28 | N | 2,82 | 1,03 |
| So 20.12. 15:00 | 1,2 | 31,6 | 38,2 | 42,6 | 5,5 | 48,7 | 61,0 | 21,4 | 43 | 1 | 0 | H13 W30 R17 | N/V | 5,02 | 1,58 |
| So 20.12. 16:00 | -0,2 | 32,4 | 30,6 | 33,7 | 5,5 | 47,5 | – | 21,4 | 31 | 1 | 0 | H31 S1 P28 | N | 3,62 | 1,14 |
| So 20.12. 17:00 | 2,5 | 31,0 | 35,6 | 39,5 | 5,0 | 48,4 | 61,0 | 21,4 | 40 | 1 | 0 | H14 W23 A3 R20 | N/V | 4,22 | 1,47 |
| So 20.12. 18:00 | -1,5 | 33,0 | 33,5 | 38,0 | 5,5 | 48,0 | – | 21,4 | 47 | 0 | 0 | H40 W7 P13 | N/V | 5,48 | 1,72 |
| So 20.12. 19:00 | 2,5 | 31,0 | 29,9 | 32,2 | 5,0 | 47,5 | 61,0 | 21,4 | 24 | 2 | 0 | H18 W3 A3 R20 S1 P15 | N/V | 2,35 | 0,88 |
| So 20.12. 20:00 | -0,8 | 32,6 | 38,9 | 44,6 | 5,5 | 48,9 | – | 21,4 | 60 | 0 | 0 | H33 W27 | N/V | 7,00 | 2,20 |
| So 20.12. 21:00 | 1,8 | 31,4 | 29,6 | 32,2 | 5,2 | 47,5 | 61,0 | 21,4 | 28 | 1 | 0 | H25 A3 R3 S1 P28 | N | 2,82 | 1,03 |
| So 20.12. 22:00 | 1,2 | 31,6 | 38,2 | 42,6 | 5,5 | 48,7 | 61,0 | 21,4 | 43 | 1 | 0 | H13 W30 R17 | N/V | 5,02 | 1,58 |
| So 20.12. 23:00 | -0,2 | 32,4 | 30,6 | 33,7 | 5,5 | 47,5 | – | 21,4 | 31 | 1 | 0 | H31 S1 P28 | N | 3,62 | 1,14 |
| Mo 21.12. 00:00 | 2,5 | 31,0 | 35,6 | 39,5 | 5,0 | 48,4 | 61,0 | 21,4 | 40 | 1 | 0 | H14 W23 A3 R20 | N/V | 4,22 | 1,47 |
| Mo 21.12. 01:00 | -1,5 | 33,0 | 33,5 | 38,0 | 5,5 | 48,0 | – | 21,4 | 47 | 0 | 0 | H40 W7 P13 | N/V | 5,48 | 1,72 |
| Mo 21.12. 02:00 | 2,5 | 31,0 | 29,9 | 32,2 | 5,0 | 47,5 | 61,0 | 21,4 | 24 | 2 | 0 | H18 W3 A3 R20 S1 P15 | N/V | 2,35 | 0,88 |
| Mo 21.12. 03:00 | -0,8 | 32,6 | 38,9 | 44,6 | 5,5 | 48,9 | – | 21,4 | 60 | 0 | 0 | H33 W27 | N/V | 7,00 | 2,20 |
| Mo 21.12. 04:00 | 1,8 | 31,4 | 29,6 | 32,2 | 5,2 | 47,5 | 61,0 | 21,4 | 28 | 1 | 0 | H25 A3 R3 S1 P28 | N | 2,82 | 1,03 |
| Mo 21.12. 05:00 | 1,2 | 31,6 | 38,2 | 42,6 | 5,5 | 48,7 | 61,0 | 21,4 | 43 | 1 | 0 | H13 W30 R17 | N/V | 5,02 | 1,58 |
| Mo 21.12. 06:00 | -0,2 | 32,4 | 30,6 | 33,7 | 5,5 | 47,5 | – | 21,4 | 31 | 1 | 0 | H31 S1 P28 | N | 3,62 | 1,14 |
| Mo 21.12. 07:00 | 2,5 | 31,0 | 35,6 | 39,5 | 5,0 | 48,4 | 61,0 | 21,4 | 40 | 1 | 0 | H14 W23 A3 R20 | N/V | 4,22 | 1,47 |
| Mo 21.12. 08:00 | -1,5 | 33,0 | 33,5 | 38,0 | 5,5 | 48,0 | – | 21,4 | 47 | 0 | 0 | H40 W7 P13 | N/V | 5,48 | 1,72 |
| Mo 21.12. 09:00 | 2,5 | 31,0 | 29,9 | 32,2 | 5,0 | 47,5 | 61,0 | 21,4 | 24 | 2 | 0 | H18 W3 A3 R20 S1 P15 | N/V | 2,35 | 0,88 |
| Mo 21.12. 10:00 | -0,8 | 32,6 | 38,9 | 44,6 | 5,5 | 48,9 | – | 21,4 | 60 | 0 | 0 | H33 W27 | N/V | 7,00 | 2,20 |
| Mo 21.12. 11:00 | 1,8 | 31,4 | 29,6 | 32,2 | 5,2 | 47,5 | 61,0 | 21,4 | 28 | 1 | 0 | H25 A3 R3 S1 P28 | N | 2,82 | 1,03 |
| Mo 21.12. 12:00 | 1,2 | 31,6 | 38,2 | 42,6 | 5,5 | 48,7 | 61,0 | 21,4 | 43 | 1 | 0 | H13 W30 R17 | N/V | 5,02 | 1,58 |
| Mo 21.12. 13:00 | -0,2 | 32,4 | 30,6 | 33,7 | 5,5 | 47,5 | – | 21,4 | 31 | 1 | 0 | H31 S1 P28 | N | 3,62 | 1,14 |
| Mo 21.12. 14:00 | 2,5 | 31,0 | 35,6 | 39,5 | 5,0 | 48,4 | 61,0 | 21,4 | 40 | 1 | 0 | H14 W23 A3 R20 | N/V | 4,22 | 1,47 |
| Mo 21.12. 15:00 | -1,5 | 33,0 | 33,5 | 38,0 | 5,5 | 48,0 | – | 21,4 | 47 | 0 | 0 | H40 W7 P13 | N/V | 5,48 | 1,72 |
| Mo 21.12. 16:00 | 2,5 | 31,0 | 29,9 | 32,2 | 5,0 | 47,5 | 61,0 | 21,4 | 24 | 2 | 0 | H18 W3 A3 R20 S1 P15 | N/V | 2,35 | 0,88 |
| Mo 21.12. 17:00 | -0,8 | 32,6 | 38,9 | 44,6 | 5,5 | 48,9 | – | 21,4 | 60 | 0 | 0 | H33 W27 | N/V | 7,00 | 2,20 |
| Mo 21.12. 18:00 | 1,8 | 31,4 | 29,6 | 32,2 | 5,2 | 47,5 | 61,0 | 21,4 | 28 | 1 | 0 | H25 A3 R3 S1 P28 | N | 2,82 | 1,03 |
| Mo 21.12. 19:00 | 1,2 | 31,6 | 38,2 | 42,6 | 5,5 | 48,7 | 61,0 | 21,4 | 43 | 1 | 0 | H13 W30 R17 | N/V | 5,02 | 1,58 |
| Mo 21.12. 20:00 | -0,2 | 32,4 | 30,6 | 33,7 | 5,5 | 47,5 | – | 21,4 | 31 | 1 | 0 | H31 S1 P28 | N | 3,62 | 1,14 |
| Mo 21.12. 21:00 | 2,5 | 31,0 | 35,6 | 39,5 | 5,0 | 48,4 | 61,0 | 21,4 | 40 | 1 | 0 | H14 W23 A3 R20 | N/V | 4,22 | 1,47 |
| Mo 21.12. 22:00 | -1,5 | 33,0 | 33,5 | 38,0 | 5,5 | 48,0 | – | 21,4 | 47 | 0 | 0 | H40 W7 P13 | N/V | 5,48 | 1,72 |
| Mo 21.12. 23:00 | 2,5 | 31,0 | 29,9 | 32,2 | 5,0 | 47,5 | 61,0 | 21,4 | 24 | 2 | 0 | H18 W3 A3 R20 S1 P15 | N/V | 2,35 | 0,88 |
| Di 22.12. 00:00 | -0,8 | 32,6 | 38,9 | 44,6 | 5,5 | 48,9 | – | 21,4 | 60 | 0 | 0 | H33 W27 | N/V | 7,00 | 2,20 |
| Di 22.12. 01:00 | 1,8 | 31,4 | 29,6 | 32,2 | 5,2 | 47,5 | 61,0 | 21,4 | 28 | 1 | 0 | H25 A3 R3 S1 P28 | N | 2,82 | 1,03 |
| Di 22.12. 02:00 | 1,2 | 31,6 | 38,2 | 42,6 | 5,5 | 48,7 | 61,0 | 21,4 | 43 | 1 | 0 | H13 W30 R17 | N/V | 5,02 | 1,58 |
| Di 22.12. 03:00 | -3,0 | 33,7 | 32,6 | 37,7 | 5,5 | 47,9 | – | 21,4 | 27 | 0 | 0 | H27 P2 | N | 3,15 | 0,99 |

## Verdichterläufe (letzte 7 Tage, neueste zuerst)

Art = Minuten je Lage im Lauf. Pause = Stillstand vor dem Start. „unvollständig“: Beginn oder Ende nicht beobachtet (Neustart, Verbindung weg). RL-Soll ist das Mittel im Lauf.

| Start | Art | Lauf min | Pause davor min | Abtauen | Außen | RL Start → Ende (Soll) | VL max | Spreizung | WW Start → Ende | Wärme kWh | Strom kWh | Leistungszahl |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Mo 21.12. 18:17 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 21.12. 17:36 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 21.12. 15:57 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 21.12. 15:16 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 21.12. 13:37 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 21.12. 12:56 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 21.12. 11:17 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 21.12. 10:36 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 21.12. 08:57 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 21.12. 08:16 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 21.12. 06:37 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 21.12. 05:56 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 21.12. 04:17 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 21.12. 03:36 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 21.12. 01:57 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 21.12. 01:16 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 23:37 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| So 20.12. 22:56 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 21:17 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| So 20.12. 20:36 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 18:57 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| So 20.12. 18:16 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 16:37 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| So 20.12. 15:56 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 14:17 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| So 20.12. 13:36 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 11:57 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| So 20.12. 11:16 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 09:37 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| So 20.12. 08:56 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 07:17 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| So 20.12. 06:36 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 04:57 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| So 20.12. 04:16 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 02:37 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| So 20.12. 01:56 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 00:17 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Sa 19.12. 23:36 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Sa 19.12. 21:57 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Sa 19.12. 21:16 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Sa 19.12. 19:37 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Sa 19.12. 18:56 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Sa 19.12. 17:17 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Sa 19.12. 16:36 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Sa 19.12. 14:57 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Sa 19.12. 14:16 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Sa 19.12. 12:37 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Sa 19.12. 11:56 | Heizen 18, Abtauen 3 | 21 | – | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |

## Änderungen an Einstellungen

| Zeit | Einstellung | alt → neu | über |
|---|---|---|---|
| 21.12.2026 18:29 | Heizkreis 1 Hysterese | 2,0 K → 1,5 K | Home Assistant |
| 21.12.2026 17:29 | Smart Grid | Normalbetrieb (gelb) → Verstärkter Betrieb (grün) | am WPM oder unbekannt |

„Home Assistant“ umfasst auch Automationen und PV-Regelungen wie den Energy Hub.

## Auffälligkeiten

- Kühlpumpe M17 meldet „an“ beim Heizen (Bit vermutlich anders belegt).

## Datenqualität

- Abfrage alle 30 Sekunden; kürzere Ereignisse (Mischerimpulse) fehlen.
- Heizleistung (Register 375) und elektrische Leistung (Register 377) rechnet der WPM aus. Bei stehendem Verdichter gelten sie hier als 0. Register 377 lag im Lauf etwa 20 % unter einer Stromklemme.
- Wärmemengen und Stromverbrauch des WPM zählen ganze kWh; Tageswerte unter etwa 5 kWh sind grob.
- Die Zirkulationspumpe sieht die Integration nur alle 30 Sekunden: Läufe unter 30 Sekunden können fehlen, die Laufzeit ist auf etwa 30 Sekunden je Start genau.
- Die Stromklemme misst den ganzen Anschluss, also auch Steuerung, Pumpen im WPM und Flanschheizung.
- Ungeprüfte Datenpunkte: Heizleistung (Faktor 10 wie bei Dimplex („W/10“)); Heizungspumpe M13 (Dimplex dokumentiert die Ausgänge nur für Software J und L); Heizkreispumpe 2 M15 (Dimplex dokumentiert die Ausgänge nur für Software J und L); 4-Wege-Ventil (Nicht von Dimplex dokumentiert, zugeordnet nach dem Mitschnitt der Ein- und Ausgänge an einer HPL 12S-TUW mit Software M3.11); Ausgang 55 (Abtauen) (Nicht von Dimplex dokumentiert, zugeordnet nach dem Mitschnitt der Ein- und Ausgänge an einer HPL 12S-TUW mit Software M3.11); Zirkulationspumpe M24 (Nicht von Dimplex dokumentiert, zugeordnet nach dem Mitschnitt der Ein- und Ausgänge an einer HPL 12S-TUW mit Software M3.11); Mischer Regenerativ M27 zu (Nicht von Dimplex dokumentiert, zugeordnet nach dem Mitschnitt der Ein- und Ausgänge an einer HPL 12S-TUW mit Software M3.11); Mischer Regenerativ M27 auf (Nicht von Dimplex dokumentiert, zugeordnet nach dem Mitschnitt der Ein- und Ausgänge an einer HPL 12S-TUW mit Software M3.11).
- Nicht lesbar über Modbus: Heizgrenze, Absenk- und Anhebezeiten, Sperrzeiten, Einstellungen von Pumpen, Mischern und Flanschheizung, thermische Desinfektion.
