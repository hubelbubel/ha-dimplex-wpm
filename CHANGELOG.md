# Änderungen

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
