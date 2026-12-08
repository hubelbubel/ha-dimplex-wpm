# Änderungen

## 0.2.0b2 – 08.12.2026

- Eigener Stromzähler der Wärmepumpe: unter Konfigurieren Energie (kWh) und Leistung (W) hinterlegen.
- Mit Zähler rechnet die Effizienz die Arbeitszahl mit gemessenem Strom.
- Die Diagnose gleicht ab: Register 377 (elektrische Leistung) gegen die gemessene Leistung, mit Vorschlag für den richtigen Faktor zum Übernehmen, und den Zähler „Umweltenergie“ Tag für Tag gegen den Stromzähler.
- Die Leistungszahl in der Übersicht nutzt die gemessene Leistung.

## 0.2.0b1 – 08.12.2026

- Beta zum Testen an der Anlage.
- Neuer Reiter „Einstellungen“: Warmwasser, Heizung, Betrieb sowie Party und Urlaub mit aktuellem Wert, erlaubtem Bereich und Erklärung hinter dem „i“. Jede Änderung geht erst nach einer Rückfrage an die Wärmepumpe. Darunter die letzten Änderungen aus dem Logbuch.
- Neuer Reiter „Effizienz“: Wärme und Arbeitszahl für heute, 7 und 30 Tage, Wärme je Tag als Balken mit Arbeitszahl, Starts und Laufzeit des Verdichters, Temperaturen der letzten 24 Stunden mit den Laufzeiten des Verdichters.

## 0.1.1 – 08.12.2026

- Eigenes Zeichen (Icon) für Integration und Gerät.
- Das Gerät heißt jetzt „Wärmepumpe“ (aus der Übersetzung). Neue Entitäten heißen deshalb etwa `sensor.warmepumpe_aussentemperatur`; beim Umzug vom YAML-Package bekommen sie weiterhin die alten IDs.
- Optionen: Geänderte Adressen und Faktoren lassen sich unter Einstellungen → Geräte & Dienste → Dimplex Wärmepumpe → Konfigurieren ansehen und zurücksetzen.
- Versionen mit „b“ erscheinen als Beta-Version (in HACS „Beta-Versionen anzeigen“ einschalten).

## 0.1.0 – 08.12.2026

- Erste Version: Dimplex-WPM über Modbus mit Einrichtung in der Oberfläche (Modbus TCP, RTU über TCP, seriell).
- Entitäten für Temperaturen, Leistung, Wärmemengen, Laufzeiten, Status, Sperre, Störung, Ein- und Ausgänge sowie Einstellungen.
- Panel „Wärmepumpe“ mit Übersicht und Diagnose.
- Registeranalyse: Fühlersuche, Vorher/Nachher, Adresse und Faktor je Datenpunkt ändern.
- Umzug vom YAML-Package: alte Entitäts-IDs werden übernommen.
- Schreiben erst nach bestandener Grundprüfung (Softwarestand, Außentemperatur).
