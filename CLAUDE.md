# CLAUDE.md

Home-Assistant-Integration „Dimplex Wärmepumpe“ (Domain `dimplex_wpm`, per HACS installierbar). Sie liest und schreibt den Dimplex-Wärmepumpenmanager über Modbus und bringt das Panel „Wärmepumpe“ mit. Beschreibung für Nutzer: `README.md`.

## Sprache und Stil

- Alles ist deutsch: Panel, README, Kommentare, Docstrings, Testnamen, Commit-Messages. Nur Bezeichner im Code und die Zustands-Schlüssel der Entitäten (`heating`, `none`) sind englisch.
- Commit-Messages kurz und ergebnisbezogen.
- README sachlich, Schwellen und Register als Tabellen mit echten Zahlen. Ändert sich ein Register, Faktor oder Bereich, README im selben Commit anpassen, auch die Testanzahl unter „Stand“.

## Aufbau

```
custom_components/dimplex_wpm/
  wpm/points.py      Registerliste (Adresse, Faktor, Bereich, alte YAML-IDs, geprüft/ungeprüft) – ohne HA
  wpm/device.py      Lesen in Blöcken mit Rückfall, Dekodieren, Schreiben, Fühlersuche – ohne HA
  wpm/counters.py    Zählerschutz: nur glaubwürdige Stände, letzter guter bleibt (in efficiency gespeichert) – ohne HA
  wpm/analysis.py    Fühlersuche, Vorher/Nachher, Auffälligkeiten, Schreibsperre – ohne HA
  coordinator.py     alle 30 s lesen, jede 10. Runde auch Einstellungen/Zähler
  config_flow.py     Menü TCP / RTU über TCP / seriell, reconfigure
  entity.py, sensor.py, binary_sensor.py, number.py, select.py
  meter_migration.py Umzug der Template-Sensoren des Stromzählers (wpm/meter.py rechnet den Verbrauch)
  migration.py, repairs.py   Umzug vom YAML-Package (alte Entitäts-IDs übernehmen)
  websocket_api.py   Panel ↔ Integration (info, search, snapshot, compare, set_override)
  diagnostics.py     Rohwerte für den Diagnose-Download
  frontend/dimplex-wpm-panel.js   Panel, ES-Modul ohne Build und Abhängigkeiten
  strings.json, translations/     GENERIERT aus dev/build_translations.py
dev/   setup.sh (Sitzungsstart), build_translations.py, brand.py (Icon), preview.html + preview-data.json,
       screenshot.py (Vorschau), ha_sandbox.py + sandbox.json + wpm_simulator.py (echtes HA mit Simulator)
.claude/settings.json   SessionStart-Hook → dev/setup.sh
tests/ pytest mit echtem HA (pytest-homeassistant-custom-component) und MockModbusUnit, node --test
```

## Regeln

- **Modbus nur über die gemeinsame Verbindung von HA** (`homeassistant.components.modbus.async_get_unit` / `async_get_temporary_unit`). Keine eigene Verbindung, keine Zusatzbibliotheken in `requirements`; `modbus-connection` bringt HA mit.
- **`wpm/` bleibt frei von Home-Assistant-Importen.**
- **Neue oder geänderte Datenpunkte nur in `wpm/points.py`.** Was nicht an der Anlage bestätigt ist, bekommt `verified=False` und einen `note`. Alte YAML-IDs stehen in `legacy`.
- **Texte** in `dev/build_translations.py` ändern, dann `python3 dev/build_translations.py` und alle erzeugten Dateien committen.
- **Panel:** Rechnungen und Texte als `export function`, getestet in `tests/test_panel.mjs`. Nach Panel-Änderungen `DIMPLEX_PREVIEW=1 pytest tests/test_websocket.py` und `python3 dev/screenshot.py /tmp/shots`; **der Nutzer will zu jeder Panel-Änderung Screenshots** (Handy 390×844, Tablet 820×1180).
- **Testbibliotheken:** CI und `dev/setup.sh` installieren die `.lock`-Datei. Änderungen nur in der `.txt`, dann `bash dev/sperren.sh` und beide committen; das setzt auch die Version von hassfest in der CI.
- **Anlagenbild:** Der Abschnitt zwischen `>>> gemeinsam: anlage.js` und `<<< gemeinsam` in `dimplex-wpm-panel.js` kommt aus `ha-integration-vorlage` (`gemeinsam/anlage.js`, `python dev/gemeinsam.py`). Nie hier ändern, ein Test prüft die Prüfsumme. Der Energy Hub zeigt dasselbe Bild.
- **Gemeinsamer Test:** Die CI startet alle eigenen Integrationen zusammen (`ha-zuhause/tests_gemeinsam`), vor dem Release. Lokal: `cd ../ha-zuhause && pytest tests_gemeinsam -q -n auto`. Schlüssel, Attribute und Zustände, die andere Integrationen lesen, nicht einfach umbenennen.
- **Diagnose:** `diagnose.py` ist der gemeinsame Teil aller Integrationen (Abschrift aus `ha-integration-vorlage`, dort getestet, gemeinsam ändern), `diagnostics.py` ergänzt die eigenen Teile. Der Nutzer schickt nur diese Datei: Neue Zustände und Quellen dort aufnehmen. Teile als `lambda`, weil sie erst bei geladenem Eintrag gerechnet werden.
- **Icon:** Zeichnung in `dev/brand.py`, danach `python dev/brand.py` und `brand/` committen.
- **Version an vier Stellen:** `const.py` (`VERSION`), `manifest.json`, `dev/preview.html`, README „Stand“. Dazu ein Abschnitt in `CHANGELOG.md` („## 0.1.1 – Datum“). Die CI legt zur Version in `manifest.json` ein Release an.
- **Gemessen vor gerechnet:** Heizleistung (375), elektrische Leistung (377), Stromverbrauch (334–336) und Wärmemengen rechnet der WPM aus, er misst sie nicht. 375/377 fallen bei stehendem Verdichter nicht auf 0 (an der Anlage 820 W Strom bei 50 W an der Klemme) und klingen nach dem Abschalten 30 min nach; im Lauf liegt 377 etwa 20 % unter der Klemme. Deshalb `only_running` in `points.py` (Wert 0 bei stehendem Verdichter, Rohwert in `raw`), Laufen nur aus dem Bit „Verdichter 1“, Prüfungen und Leistungszahl erst im ruhigen Lauf (`device.run_minutes()`), und wo eine Stromklemme hinterlegt ist, rechnet alles mit ihr. Die Klemme des Nutzers erfasst auch die Flanschheizung und setzt ihren kWh-Zähler monatlich zurück (nur Zuwächse verwenden). Details im README unter „Gemessen oder gerechnet“.
- **Sicherheit:** Schreiben nur mit bestandener Grundprüfung (`write_block_reason`). Grenzen der Einstellungen nicht weiter öffnen als in `points.py`.
- Keine Pull Requests: Änderungen direkt auf `main`, Push erst nach ausdrücklichem „pushen“ des Nutzers.

## Arbeitsweise (Claude Code in der Cloud, Nutzer am Handy)

- Beim Sitzungsstart richtet `dev/setup.sh` die `.venv` ein und aktiviert sie. Fehlt sie, `bash dev/setup.sh` von Hand.
- Neue Version zum Testen an der Anlage zuerst als Beta (`0.2.0b1`); die CI macht daraus eine Vorabversion. Erst nach Rückmeldung des Nutzers die stabile Version.
- Rückmeldungen von der Anlage kommen als Diagnose-Datei oder Screenshot im Chat. Rohwerte aus der Diagnose in `tests/sample.py` oder einen eigenen Test übernehmen.
- Die Cloud-Sitzung erreicht weder das HA des Nutzers noch den Waveshare.

## Prüfen (vor jedem Commit)

```bash
pytest tests -q
node --test tests/test_panel.mjs
ruff check custom_components tests dev && ruff format --check custom_components && mypy
python dev/screenshot.py /tmp/shots        # bei Panel-Änderungen, Bilder an den Nutzer
python dev/ha_sandbox.py /tmp/ha-shots     # bei Änderungen an Einrichtung, Entitäten oder Panel
```

Die Integration lief noch nie an der echten Anlage. Grüne Tests heißen nicht „funktioniert“; sag, was der Nutzer an der Anlage prüfen soll.

## Anlage des Nutzers

Dimplex HPL 12S-TUW, WPM pCO5 mit Software M3.11, LWPM 410, Waveshare RS485 TO ETH (B) im Modus „Modbus TCP to RTU“, 9600 8N1, Adresse 1. Wasserführender Kamin mit Speicher (Bivalent-Regenerativ, Fühler R13). Nur ein Heizkreis, obwohl das Display „Heizkreispumpe 2 M15“ und „Mischer 2. Heizkreis M22“ zeigt. Die Zirkulationspumpe M24 ist vom WPM abgeklemmt und läuft über eine smarte Steckdose; die Zeitfenster der Zirkulation im WPM (06:00–06:30, 16:00–16:30) schalten Bit 58 trotzdem. Der Energy Hub (`hubelbubel/ha-energy-hub`) nutzt die Entitäten dieser Integration.
