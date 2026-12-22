# Wärmepumpe: Betriebsdaten für Vorschläge zur Optimierung

Erstellt am 22.12.2026 um 13:52 von der Home-Assistant-Integration „Dimplex Wärmepumpe“ 0.6.2. Protokoll seit 20.12.2026.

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
| Düsenringheizung | aus | Coil 55 | ungeprüft |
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
| Heute | 60 | 17,0 | WPM (Register 334–336) | 1 | 3,53 |
| 7 Tage | 390 | 113,0 | WPM (Register 334–336) | 3 | 3,45 |
| 30 Tage | 390 | 113,0 | WPM (Register 334–336) | 3 | 3,45 |
| Seit Einbau | 31228 | 8105 | WPM (beides gerechnet) | – | 3,85 |

## Betrieb je Tag

Lauf = Verdichter an. Lagen in Stunden: Heizen, Warmwasser (WW), Abtauen, Sperre Regenerativ, Pause (keine Anforderung). Heizstab = Flanschheizung E9.

| Tag | Außen Ø (min…max) °C | Starts | Lauf h | min je Start | Heizen h | WW h | Abtauen | Regenerativ h | Pause h | Heizstab h |
|---|---|---|---|---|---|---|---|---|---|---|
| So 20.12. | 0,9 (-3,5…2,5) | 9 | 6,4 | 43 | 4,2 | 2,0 | 5 / 15 min | 1,3 | 2,3 | 0,0 |
| Mo 21.12. | 0,8 (-3,5…2,5) | 21 | 15,5 | 44 | 9,7 | 5,3 | 10 / 30 min | 3,7 | 4,7 | 0,0 |
| Di 22.12. | 0,7 (-3,5…2,5) | 18 | 14,5 | 48 | 9,4 | 4,7 | 9 / 27 min | 3,0 | 4,2 | 0,0 |

## Einstellungen je Tag

Wie lange welcher Stand galt (Stunden) und die mittlere Heizkurve. Der WPM hebt bei Smart Grid „verstärkt“ das Rücklauf-Soll an und senkt es bei „abgesenkt“; das zeigt die Spalte RL-Soll Ø. Die Integration liest die Einstellungen alle 5 Minuten und sofort nach einer Änderung über Home Assistant; Wechsel am WPM oder über die Smart-Grid-Kontakte erscheinen also bis zu 5 Minuten später.

| Tag | Smart Grid h | Betriebsmodus h | Sperre extern h | Parallelverschiebung Ø K | Heizkurvenendpunkt Ø °C | RL-Soll Ø |
|---|---|---|---|---|---|---|
| So 20.12. | Normalbetrieb (gelb) 8,1, Verstärkter Betrieb (grün) 2,0 | – | – | – | – | 31,8 |
| Mo 21.12. | Normalbetrieb (gelb) 18,7, Verstärkter Betrieb (grün) 5,3 | – | – | – | – | 31,8 |
| Di 22.12. | Normalbetrieb (gelb) 17,2, Verstärkter Betrieb (grün) 4,7 | – | – | – | – | 31,9 |

## Temperaturen und Energie je Tag

RL = Rücklauf, VL = Vorlauf. „Im Lauf“ = Verdichter seit 5 min an, ohne Abtauen. Wärme und Strom aus den Zählern (wie die Arbeitszahl-Sensoren); fehlen sie, aus den Leistungen gerechnet (mit „≈“).

| Tag | RL-Soll Ø | RL Ø | RL − Soll Ø | VL Heizen im Lauf Ø | Spreizung Heizen | Spreizung WW | WW min…max | Speicher max | Raum Ø / kältester | Wärme kWh | Strom kWh | Arbeitszahl |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| So 20.12. | 31,8 | 33,4 | 1,6 | 37,5 | 5,4 | 6,0 | 47,0…50,0 | 61,0 | 21,4 / 21,4 | 180 | 52,0 | 3,46 |
| Mo 21.12. | 31,8 | 33,9 | 2,0 | 37,6 | 5,4 | 6,0 | 47,0…50,0 | 61,0 | 21,4 / 21,4 | 150 | 44,0 | 3,41 |
| Di 22.12. | 31,9 | 33,8 | 1,9 | 37,7 | 5,4 | 6,0 | 47,0…50,0 | 61,0 | 21,4 / 21,4 | 60 | 17,0 | 3,53 |

### Räume je Tag (Ø °C)

| Tag | Wohnzimmer |
|---|---|
| So 20.12. | 21,4 |
| Mo 21.12. | 21,4 |
| Di 22.12. | 21,4 |

## Zirkulation je Tag

Die Zirkulationspumpe hält warmes Wasser in der Leitung bis zu den Zapfstellen und kühlt dabei den Speicher aus. Abkühlung = wie schnell das Warmwasser im Speicher fällt, solange weder die Wärmepumpe noch der Heizstab lädt, getrennt nach „Zirkulation an“ und „aus“ (K je Stunde, Stunden in Klammern). In „an“ steckt oft auch gezapftes Wasser, wenn die Pumpe etwa über einen Bewegungsmelder mit dem Zapfen zusammen läuft. WW laden = Stunden in der Lage Warmwasser.

| Tag | an h | Starts | min je Start | Strom kWh | Abkühlung an K/h | Abkühlung aus K/h | WW laden h |
|---|---|---|---|---|---|---|---|
| So 20.12. | 0,00 | 0 | – | – | – (0,0 h) | – (0,0 h) | 2,0 |
| Mo 21.12. | 0,00 | 0 | – | – | – (0,0 h) | – (0,0 h) | 5,3 |
| Di 22.12. | 0,00 | 0 | – | – | – (0,0 h) | – (0,0 h) | 4,7 |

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
| So 20.12. 13:00 | 2,5 | 31,0 | 28,5 | 29,0 | – | 47,0 | – | 21,4 | 0 | 0 | 0 | P8 | N | – | – |
| So 20.12. 14:00 | 2,5 | 31,0 | 29,2 | 31,3 | 5,0 | 47,4 | 61,0 | 21,4 | 22 | 2 | 0 | H18 A3 R20 S1 P18 | N/V | 2,06 | 0,79 |
| So 20.12. 15:00 | -0,6 | 32,5 | 39,4 | 45,1 | 5,5 | 49,0 | – | 21,4 | 60 | 0 | 0 | H30 W30 | N/V | 7,00 | 2,20 |
| So 20.12. 16:00 | 1,6 | 31,5 | 29,7 | 32,6 | 5,2 | 47,5 | 61,0 | 21,4 | 31 | 1 | 0 | H28 A3 S1 P28 | N | 3,11 | 1,12 |
| So 20.12. 17:00 | 1,4 | 31,5 | 38,0 | 42,2 | 5,5 | 48,7 | 61,0 | 21,4 | 41 | 1 | 0 | H10 W30 R20 | N/V | 4,72 | 1,48 |
| So 20.12. 18:00 | -0,5 | 32,5 | 30,8 | 33,8 | 5,5 | 47,5 | – | 21,4 | 31 | 1 | 0 | H31 S1 P28 | N | 3,62 | 1,14 |
| So 20.12. 19:00 | 2,5 | 31,0 | 35,0 | 38,8 | 5,0 | 48,4 | 61,0 | 21,4 | 40 | 1 | 0 | H16 W20 A3 R20 | N/V | 4,22 | 1,47 |
| So 20.12. 20:00 | -1,5 | 33,0 | 34,3 | 39,0 | 5,5 | 48,1 | – | 21,4 | 49 | 0 | 0 | H40 W10 P10 | N/V | 5,78 | 1,81 |
| So 20.12. 21:00 | 2,5 | 31,0 | 29,2 | 31,3 | 5,0 | 47,4 | 61,0 | 21,4 | 22 | 2 | 0 | H18 A3 R20 S1 P18 | N/V | 2,06 | 0,79 |
| So 20.12. 22:00 | -0,6 | 32,5 | 39,4 | 45,1 | 5,5 | 49,0 | – | 21,4 | 60 | 0 | 0 | H30 W30 | N/V | 7,00 | 2,20 |
| So 20.12. 23:00 | 1,6 | 31,5 | 29,7 | 32,6 | 5,2 | 47,5 | 61,0 | 21,4 | 31 | 1 | 0 | H28 A3 S1 P28 | N | 3,11 | 1,12 |
| Mo 21.12. 00:00 | 1,4 | 31,5 | 38,0 | 42,2 | 5,5 | 48,7 | 61,0 | 21,4 | 41 | 1 | 0 | H10 W30 R20 | N/V | 4,72 | 1,48 |
| Mo 21.12. 01:00 | -0,5 | 32,5 | 30,8 | 33,8 | 5,5 | 47,5 | – | 21,4 | 31 | 1 | 0 | H31 S1 P28 | N | 3,62 | 1,14 |
| Mo 21.12. 02:00 | 2,5 | 31,0 | 35,0 | 38,8 | 5,0 | 48,4 | 61,0 | 21,4 | 40 | 1 | 0 | H16 W20 A3 R20 | N/V | 4,22 | 1,47 |
| Mo 21.12. 03:00 | -1,5 | 33,0 | 34,3 | 39,0 | 5,5 | 48,1 | – | 21,4 | 49 | 0 | 0 | H40 W10 P10 | N/V | 5,78 | 1,81 |
| Mo 21.12. 04:00 | 2,5 | 31,0 | 29,2 | 31,3 | 5,0 | 47,4 | 61,0 | 21,4 | 22 | 2 | 0 | H18 A3 R20 S1 P18 | N/V | 2,06 | 0,79 |
| Mo 21.12. 05:00 | -0,6 | 32,5 | 39,4 | 45,1 | 5,5 | 49,0 | – | 21,4 | 60 | 0 | 0 | H30 W30 | N/V | 7,00 | 2,20 |
| Mo 21.12. 06:00 | 1,6 | 31,5 | 29,7 | 32,6 | 5,2 | 47,5 | 61,0 | 21,4 | 31 | 1 | 0 | H28 A3 S1 P28 | N | 3,11 | 1,12 |
| Mo 21.12. 07:00 | 1,4 | 31,5 | 38,0 | 42,2 | 5,5 | 48,7 | 61,0 | 21,4 | 41 | 1 | 0 | H10 W30 R20 | N/V | 4,72 | 1,48 |
| Mo 21.12. 08:00 | -0,5 | 32,5 | 30,8 | 33,8 | 5,5 | 47,5 | – | 21,4 | 31 | 1 | 0 | H31 S1 P28 | N | 3,62 | 1,14 |
| Mo 21.12. 09:00 | 2,5 | 31,0 | 35,0 | 38,8 | 5,0 | 48,4 | 61,0 | 21,4 | 40 | 1 | 0 | H16 W20 A3 R20 | N/V | 4,22 | 1,47 |
| Mo 21.12. 10:00 | -1,5 | 33,0 | 34,3 | 39,0 | 5,5 | 48,1 | – | 21,4 | 49 | 0 | 0 | H40 W10 P10 | N/V | 5,78 | 1,81 |
| Mo 21.12. 11:00 | 2,5 | 31,0 | 29,2 | 31,3 | 5,0 | 47,4 | 61,0 | 21,4 | 22 | 2 | 0 | H18 A3 R20 S1 P18 | N/V | 2,06 | 0,79 |
| Mo 21.12. 12:00 | -0,6 | 32,5 | 39,4 | 45,1 | 5,5 | 49,0 | – | 21,4 | 60 | 0 | 0 | H30 W30 | N/V | 7,00 | 2,20 |
| Mo 21.12. 13:00 | 1,6 | 31,5 | 29,7 | 32,6 | 5,2 | 47,5 | 61,0 | 21,4 | 31 | 1 | 0 | H28 A3 S1 P28 | N | 3,11 | 1,12 |
| Mo 21.12. 14:00 | 1,4 | 31,5 | 38,0 | 42,2 | 5,5 | 48,7 | 61,0 | 21,4 | 41 | 1 | 0 | H10 W30 R20 | N/V | 4,72 | 1,48 |
| Mo 21.12. 15:00 | -0,5 | 32,5 | 30,8 | 33,8 | 5,5 | 47,5 | – | 21,4 | 31 | 1 | 0 | H31 S1 P28 | N | 3,62 | 1,14 |
| Mo 21.12. 16:00 | 2,5 | 31,0 | 35,0 | 38,8 | 5,0 | 48,4 | 61,0 | 21,4 | 40 | 1 | 0 | H16 W20 A3 R20 | N/V | 4,22 | 1,47 |
| Mo 21.12. 17:00 | -1,5 | 33,0 | 34,3 | 39,0 | 5,5 | 48,1 | – | 21,4 | 49 | 0 | 0 | H40 W10 P10 | N/V | 5,78 | 1,81 |
| Mo 21.12. 18:00 | 2,5 | 31,0 | 29,2 | 31,3 | 5,0 | 47,4 | 61,0 | 21,4 | 22 | 2 | 0 | H18 A3 R20 S1 P18 | N/V | 2,06 | 0,79 |
| Mo 21.12. 19:00 | -0,6 | 32,5 | 39,4 | 45,1 | 5,5 | 49,0 | – | 21,4 | 60 | 0 | 0 | H30 W30 | N/V | 7,00 | 2,20 |
| Mo 21.12. 20:00 | 1,6 | 31,5 | 29,7 | 32,6 | 5,2 | 47,5 | 61,0 | 21,4 | 31 | 1 | 0 | H28 A3 S1 P28 | N | 3,11 | 1,12 |
| Mo 21.12. 21:00 | 1,4 | 31,5 | 38,0 | 42,2 | 5,5 | 48,7 | 61,0 | 21,4 | 41 | 1 | 0 | H10 W30 R20 | N/V | 4,72 | 1,48 |
| Mo 21.12. 22:00 | -0,5 | 32,5 | 30,8 | 33,8 | 5,5 | 47,5 | – | 21,4 | 31 | 1 | 0 | H31 S1 P28 | N | 3,62 | 1,14 |
| Mo 21.12. 23:00 | 2,5 | 31,0 | 35,0 | 38,8 | 5,0 | 48,4 | 61,0 | 21,4 | 40 | 1 | 0 | H16 W20 A3 R20 | N/V | 4,22 | 1,47 |
| Di 22.12. 00:00 | -1,5 | 33,0 | 34,3 | 39,0 | 5,5 | 48,1 | – | 21,4 | 49 | 0 | 0 | H40 W10 P10 | N/V | 5,78 | 1,81 |
| Di 22.12. 01:00 | 2,5 | 31,0 | 29,2 | 31,3 | 5,0 | 47,4 | 61,0 | 21,4 | 22 | 2 | 0 | H18 A3 R20 S1 P18 | N/V | 2,06 | 0,79 |
| Di 22.12. 02:00 | -0,6 | 32,5 | 39,4 | 45,1 | 5,5 | 49,0 | – | 21,4 | 60 | 0 | 0 | H30 W30 | N/V | 7,00 | 2,20 |
| Di 22.12. 03:00 | 1,6 | 31,5 | 29,7 | 32,6 | 5,2 | 47,5 | 61,0 | 21,4 | 31 | 1 | 0 | H28 A3 S1 P28 | N | 3,11 | 1,12 |
| Di 22.12. 04:00 | 1,4 | 31,5 | 38,0 | 42,2 | 5,5 | 48,7 | 61,0 | 21,4 | 41 | 1 | 0 | H10 W30 R20 | N/V | 4,72 | 1,48 |
| Di 22.12. 05:00 | -0,5 | 32,5 | 30,8 | 33,8 | 5,5 | 47,5 | – | 21,4 | 31 | 1 | 0 | H31 S1 P28 | N | 3,62 | 1,14 |
| Di 22.12. 06:00 | 2,5 | 31,0 | 35,0 | 38,8 | 5,0 | 48,4 | 61,0 | 21,4 | 40 | 1 | 0 | H16 W20 A3 R20 | N/V | 4,22 | 1,47 |
| Di 22.12. 07:00 | -1,5 | 33,0 | 34,3 | 39,0 | 5,5 | 48,1 | – | 21,4 | 49 | 0 | 0 | H40 W10 P10 | N/V | 5,78 | 1,81 |
| Di 22.12. 08:00 | 2,5 | 31,0 | 29,2 | 31,3 | 5,0 | 47,4 | 61,0 | 21,4 | 22 | 2 | 0 | H18 A3 R20 S1 P18 | N/V | 2,06 | 0,79 |
| Di 22.12. 09:00 | -0,6 | 32,5 | 39,4 | 45,1 | 5,5 | 49,0 | – | 21,4 | 60 | 0 | 0 | H30 W30 | N/V | 7,00 | 2,20 |
| Di 22.12. 10:00 | 1,6 | 31,5 | 29,7 | 32,6 | 5,2 | 47,5 | 61,0 | 21,4 | 31 | 1 | 0 | H28 A3 S1 P28 | N | 3,11 | 1,12 |
| Di 22.12. 11:00 | 1,4 | 31,5 | 38,0 | 42,2 | 5,5 | 48,7 | 61,0 | 21,4 | 41 | 1 | 0 | H10 W30 R20 | N/V | 4,72 | 1,48 |
| Di 22.12. 12:00 | -0,5 | 32,5 | 30,8 | 33,8 | 5,5 | 47,5 | – | 21,4 | 31 | 1 | 0 | H31 S1 P28 | N | 3,62 | 1,14 |
| Di 22.12. 13:00 | 2,5 | 31,0 | 35,0 | 38,8 | 5,0 | 48,4 | 61,0 | 21,4 | 40 | 1 | 0 | H16 W20 A3 R20 | N/V | 4,22 | 1,47 |
| Di 22.12. 14:00 | -1,5 | 33,0 | 34,3 | 39,0 | 5,5 | 48,1 | – | 21,4 | 49 | 0 | 0 | H40 W10 P10 | N/V | 5,78 | 1,81 |
| Di 22.12. 15:00 | 2,5 | 31,0 | 29,2 | 31,3 | 5,0 | 47,4 | 61,0 | 21,4 | 22 | 2 | 0 | H18 A3 R20 S1 P18 | N/V | 2,06 | 0,79 |
| Di 22.12. 16:00 | -0,6 | 32,5 | 39,4 | 45,1 | 5,5 | 49,0 | – | 21,4 | 60 | 0 | 0 | H30 W30 | N/V | 7,00 | 2,20 |
| Di 22.12. 17:00 | 1,6 | 31,5 | 29,7 | 32,6 | 5,2 | 47,5 | 61,0 | 21,4 | 31 | 1 | 0 | H28 A3 S1 P28 | N | 3,11 | 1,12 |
| Di 22.12. 18:00 | 1,4 | 31,5 | 38,0 | 42,2 | 5,5 | 48,7 | 61,0 | 21,4 | 41 | 1 | 0 | H10 W30 R20 | N/V | 4,72 | 1,48 |
| Di 22.12. 19:00 | -0,5 | 32,5 | 30,8 | 33,8 | 5,5 | 47,5 | – | 21,4 | 31 | 1 | 0 | H31 S1 P28 | N | 3,62 | 1,14 |
| Di 22.12. 20:00 | 2,5 | 31,0 | 35,0 | 38,8 | 5,0 | 48,4 | 61,0 | 21,4 | 40 | 1 | 0 | H16 W20 A3 R20 | N/V | 4,22 | 1,47 |
| Di 22.12. 21:00 | -2,1 | 33,3 | 35,2 | 40,5 | 5,5 | 48,3 | – | 21,4 | 49 | 0 | 0 | H40 W10 P2 | N/V | 5,78 | 1,81 |

## Verdichterläufe (letzte 7 Tage, neueste zuerst)

Art = Minuten je Lage im Lauf. Pause = Stillstand vor dem Start. „unvollständig“: Beginn oder Ende nicht beobachtet (Neustart, Verbindung weg). RL-Soll ist das Mittel im Lauf.

| Start | Art | Lauf min | Pause davor min | Abtauen | Außen | RL Start → Ende (Soll) | VL max | Spreizung | WW Start → Ende | Wärme kWh | Strom kWh | Leistungszahl |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Di 22.12. 12:39 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Di 22.12. 11:58 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Di 22.12. 10:19 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Di 22.12. 09:38 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Di 22.12. 07:59 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Di 22.12. 07:18 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Di 22.12. 05:39 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Di 22.12. 04:58 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Di 22.12. 03:19 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Di 22.12. 02:38 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Di 22.12. 00:59 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Di 22.12. 00:18 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 21.12. 22:39 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 21.12. 21:58 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 21.12. 20:19 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 21.12. 19:38 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 21.12. 17:59 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 21.12. 17:18 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 21.12. 15:39 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 21.12. 14:58 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 21.12. 13:19 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 21.12. 12:38 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 21.12. 10:59 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 21.12. 10:18 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 21.12. 08:39 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 21.12. 07:58 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 21.12. 06:19 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 21.12. 05:38 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 21.12. 03:59 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 21.12. 03:18 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| Mo 21.12. 01:39 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| Mo 21.12. 00:58 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 23:19 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| So 20.12. 22:38 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 20:59 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| So 20.12. 20:18 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 18:39 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| So 20.12. 17:58 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 16:19 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| So 20.12. 15:38 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 13:59 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| So 20.12. 13:18 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 11:39 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| So 20.12. 10:58 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 09:19 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| So 20.12. 08:38 | Heizen 18, Abtauen 3 | 21 | 29 | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |
| So 20.12. 06:59 | Heizen 40, WW 30 | 70 | 20 | 0 | -0,9 | 46,0 → 33,0 (32,7) | 52,0 | 5,7 | 50,0 → 48,0 | 8,17 | 2,57 | 3,18 |
| So 20.12. 06:18 | Heizen 18, Abtauen 3 | 21 | – | 1 | 2,5 | 30,0 → 30,0 (31,0) | 35,0 | 5,0 | 48,0 → 48,0 | 2,00 | 0,77 | 2,60 |

## Änderungen an Einstellungen

| Zeit | Einstellung | alt → neu | über |
|---|---|---|---|
| 22.12.2026 12:52 | Heizkreis 1 Hysterese | 2,0 K → 1,5 K | Home Assistant |
| 22.12.2026 11:52 | Smart Grid | Normalbetrieb (gelb) → Verstärkter Betrieb (grün) | am WPM oder unbekannt |

„Home Assistant“ umfasst auch Automationen und PV-Regelungen wie den Energy Hub.

## Auffälligkeiten

- Kühlpumpe M17 meldet „an“ beim Heizen (Bit vermutlich anders belegt).

## Datenqualität

- Abfrage alle 30 Sekunden; kürzere Ereignisse (Mischerimpulse) fehlen.
- Heizleistung (Register 375) und elektrische Leistung (Register 377) rechnet der WPM aus. Bei stehendem Verdichter gelten sie hier als 0. Register 377 lag im Lauf etwa 20 % unter einer Stromklemme.
- Wärmemengen und Stromverbrauch des WPM zählen ganze kWh; Tageswerte unter etwa 5 kWh sind grob.
- Die Zirkulationspumpe sieht die Integration nur alle 30 Sekunden: Läufe unter 30 Sekunden können fehlen, die Laufzeit ist auf etwa 30 Sekunden je Start genau.
- Die Stromklemme misst den ganzen Anschluss, also auch Steuerung, Pumpen im WPM und Flanschheizung.
- Ungeprüfte Datenpunkte: Heizleistung (Faktor 10 wie bei Dimplex („W/10“)); Heizungspumpe M13 (Dimplex dokumentiert die Ausgänge nur für Software J und L); Heizkreispumpe 2 M15 (Dimplex dokumentiert die Ausgänge nur für Software J und L); 4-Wege-Ventil (Nicht von Dimplex dokumentiert, zugeordnet nach dem Mitschnitt der Ein- und Ausgänge an einer HPL 12S-TUW mit Software M3.11); Düsenringheizung (Nicht von Dimplex dokumentiert, zugeordnet nach dem Mitschnitt der Ein- und Ausgänge an einer HPL 12S-TUW mit Software M3.11); Zirkulationspumpe M24 (Nicht von Dimplex dokumentiert, zugeordnet nach dem Mitschnitt der Ein- und Ausgänge an einer HPL 12S-TUW mit Software M3.11); Mischer Regenerativ M27 zu (Nicht von Dimplex dokumentiert, zugeordnet nach dem Mitschnitt der Ein- und Ausgänge an einer HPL 12S-TUW mit Software M3.11); Mischer Regenerativ M27 auf (Nicht von Dimplex dokumentiert, zugeordnet nach dem Mitschnitt der Ein- und Ausgänge an einer HPL 12S-TUW mit Software M3.11).
- Nicht lesbar über Modbus: Heizgrenze, Absenk- und Anhebezeiten, Sperrzeiten, Einstellungen von Pumpen, Mischern und Flanschheizung, thermische Desinfektion.
