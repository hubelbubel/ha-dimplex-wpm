// Tests der reinen Funktionen des Panels:  node --test tests/test_panel.mjs
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import assert from "node:assert/strict";

// Das Modul definiert am Ende ein Custom Element; ohne DOM genügen diese Platzhalter.
globalThis.HTMLElement ??= class {};
globalThis.customElements ??= { get: () => true, define() {} };
const panel = await import("../custom_components/dimplex_wpm/frontend/dimplex-wpm-panel.js");
const { fmt, fmtPower, cop, electricText, currentValues, headline, findingText, overrideFor, searchable, writeBlockText } = panel;

test("Zahlen deutsch formatiert", () => {
  assert.equal(fmt(2.5), "2,5");
  assert.equal(fmt(25198, 0, "kWh"), "25.198 kWh");
  assert.equal(fmt(null), "–");
  assert.equal(fmtPower(5700), "5,7 kW");
  assert.equal(fmtPower(800), "800 W");
});

test("Leistungszahl nur bei laufender Pumpe", () => {
  assert.equal(cop(5700, 800), 7.1);
  assert.equal(cop(0, 800), null);
  assert.equal(cop(5700, null), null);
});

test("Werte live aus den Entitäten, sonst aus der Lesung", () => {
  const points = [
    { key: "outdoor_temperature", entity_id: "sensor.a", platform: "sensor", kind: "number", value: 1 },
    { key: "compressor_1", entity_id: "binary_sensor.b", platform: "binary_sensor", kind: "bool", value: false },
    { key: "status", entity_id: "sensor.c", platform: "sensor", kind: "enum", value: "off" },
    { key: "room_temperature_1", entity_id: null, platform: "sensor", kind: "number", value: 0 },
  ];
  const states = { "sensor.a": { state: "2.5" }, "binary_sensor.b": { state: "on" }, "sensor.c": { state: "unavailable" } };
  assert.deepEqual(currentValues(points, states), { outdoor_temperature: 2.5, compressor_1: true, status: "off", room_temperature_1: 0 });
});

test("Kopfzeile erklärt Sperre und Störung", () => {
  assert.equal(headline({ status: "heating", compressor_1: true, lock: "none", fault: "none" }).text, "Die Wärmepumpe heizt.");
  const regen = headline({ status: "heating", compressor_1: false, lock: "regenerative", fault: "none" });
  assert.match(regen.detail, /Regenerativspeicher/);
  const fault = headline({ status: "off", fault: "high_pressure" }, { fault: { high_pressure: "Hochdruck" } });
  assert.equal(fault.text, "Störung: Hochdruck.");
  assert.equal(fault.tone, "warn");
});

test("Texte zu Auffälligkeiten", () => {
  const names = { regenerative_temperature: "Regenerativspeicher Temperatur" };
  assert.match(findingText({ code: "zero", key: "regenerative_temperature" }, names), /^Regenerativspeicher Temperatur zeigt dauerhaft 0,0/);
  assert.match(findingText({ code: "cop_implausible", data: { cop: 7.13 } }), /7,1/);
  assert.match(findingText({ code: "environmental_like_electric", data: { ratio: 3.85 } }), /3,85.*Stromverbrauch/);
  assert.equal(writeBlockText(null), null);
  assert.match(writeBlockText("outdoor_implausible"), /Außentemperatur/);
});

test("Zuordnen übernimmt den Faktor nur, wenn er abweicht", () => {
  const point = { key: "regenerative_temperature", base_scale: 0.1 };
  assert.deepEqual(overrideFor({ address: 23, scale: 0.1 }, point), { key: "regenerative_temperature", address: 23 });
  assert.deepEqual(overrideFor({ address: 201, scale: 1 }, point), { key: "regenerative_temperature", address: 201, scale: 1 });
});

test("Fühlersuche bietet Temperaturen und Feuchte an", () => {
  const pts = [{ key: "a", quantity: "temperature" }, { key: "b", quantity: "power" }, { key: "c", quantity: "humidity" }];
  assert.deepEqual(searchable(pts).map((p) => p.key), ["a", "c"]);
});

const { SETTING_GROUPS, SETTING_HELP, settingUnit, stepValue, confirmText, dailyRows, periodSum, runStats, seriesPoints, niceMax, stepPath } = panel;

test("Jede Einstellung hat eine Erklärung und eine Gruppe", () => {
  const keys = SETTING_GROUPS.flatMap((g) => g.keys);
  assert.equal(new Set(keys).size, keys.length);
  for (const k of keys) assert.ok(SETTING_HELP[k]?.text, k);
  assert.match(SETTING_HELP.smart_grid.hub, /Energy Hub/);
});

test("Schritte bleiben in den Grenzen", () => {
  const hyst = { min: 0.5, max: 5, step: 0.1 };
  assert.equal(stepValue(hyst, 2.0, 1), 2.1);
  assert.equal(stepValue(hyst, 5, 1), 5);
  assert.equal(stepValue(hyst, 0.5, -1), 0.5);
  assert.equal(stepValue({ min: -19, max: 19, step: 1 }, null, 1), -18);
  assert.equal(settingUnit("parallel_shift"), "K");
  assert.equal(settingUnit("hot_water_target"), "°C");
  assert.equal(confirmText("Warmwasser Hysterese", 7, 8, "K"), "Warmwasser Hysterese von 7 K auf 8 K ändern?");
  assert.equal(confirmText("Smart Grid", "Hardware-Eingang", "Verstärkter Betrieb (grün)"), "Smart Grid von Hardware-Eingang auf Verstärkter Betrieb (grün) ändern?");
});

test("Tageswerte und Arbeitszahl aus der Statistik", () => {
  const day = (d) => new Date(2026, 11, d).getTime();
  const stats = {
    "sensor.h": [{ start: day(6), change: 80 }, { start: day(7), change: 60 }],
    "sensor.w": [{ start: day(6), change: 10 }, { start: day(7), change: -1 }],
    "sensor.z": [{ start: day(6), change: 25 }],
  };
  const rows = dailyRows(stats, { heat: "sensor.h", dhw: "sensor.w", counter: "sensor.z" });
  assert.deepEqual(rows.map((r) => [r.heat, r.dhw, r.counter, r.ratio]), [[80, 10, 25, 3.6], [60, 0, 0, null]]);
  const sum = periodSum(rows, 7, new Date(2026, 11, 8, 12).getTime());
  assert.equal(sum.heat, 140);
  assert.equal(sum.ratio, 6);
  assert.equal(periodSum(rows, 1, new Date(2026, 11, 8, 12).getTime()).days, 0);
});

test("Starts und Laufzeit aus dem Verlauf", () => {
  const h = 3600;
  const states = [{ s: "on", lu: 0 }, { s: "off", lu: 2 * h }, { s: "on", lu: 3 * h }, { s: "off", lu: 4 * h }, { s: "on", lu: 5 * h }];
  // Zeitraum ab Stunde 1: der erste Lauf zählt nicht als Start, läuft aber 1 h im Zeitraum
  const r = runStats(states, 1 * h * 1000, 6 * h * 1000);
  assert.deepEqual(r, { starts: 2, hours: 3 });
  assert.deepEqual(seriesPoints([{ s: "21.5", lu: 10 }, { s: "unavailable", lu: 20 }]), [[10000, 21.5]]);
});

test("Achsen und Treppenlinie", () => {
  assert.equal(niceMax(111), 200);
  assert.equal(niceMax(48), 50);
  assert.equal(niceMax(9), 10);
  assert.equal(stepPath([[0, 1], [10, 2]], (t) => t, (v) => v, 20), "M0.0 1.0 H10.0 V2.0 H20.0");
});

const { compareCounter } = panel;

test("Mit eigenem Stromzähler rechnet die Arbeitszahl mit ihm", () => {
  const day = (d) => new Date(2026, 11, d).getTime();
  const stats = {
    h: [{ start: day(6), change: 80 }],
    w: [{ start: day(6), change: 10 }],
    z: [{ start: day(6), change: 25 }],
    m: [{ start: day(6), change: 30 }],
  };
  const rows = dailyRows(stats, { heat: "h", dhw: "w", counter: "z", meter: "m" });
  assert.equal(rows[0].ratio, 3);
  const sum = periodSum(rows, 7, new Date(2026, 11, 8).getTime(), true);
  assert.equal(sum.electric, 30);
  assert.equal(sum.ratio, 3);
});

test("Abgleich Zähler „Umweltenergie“ mit dem Stromzähler", () => {
  const rows = (pairs) => pairs.map(([counter, meter], i) => ({ day: i, counter, meter }));
  assert.deepEqual(compareCounter(rows([[20, 21], [18, 19]])), { days: 2, median: null, verdict: null });
  assert.deepEqual(compareCounter(rows([[20, 21], [18, 19], [22, 21], [1, 0.5]])), { days: 3, median: 0.95, verdict: "electric" });
  assert.equal(compareCounter(rows([[60, 21], [55, 19], [70, 22]])).verdict, "other");
});

test("Hinweis zur Arbeitszahl gesamt nennt die Richtung der Abweichung", () => {
  const { totalFactorHint } = panel;
  assert.match(totalFactorHint({ days: 22, median: 0.57, verdict: "other" }), /57\u00a0% deines Stromzählers.*zu gut/);
  assert.match(totalFactorHint({ days: 5, median: 1.4, verdict: "other" }), /zu schlecht/);
  assert.doesNotMatch(totalFactorHint({ days: 5, median: 0.95, verdict: "electric" }), /vermutlich/);
  assert.doesNotMatch(totalFactorHint({ days: 1, median: null, verdict: null }), /vermutlich/);
});

test("Strom im Anlagenbild: Klemme vor Rechenwert des WPM", () => {
  assert.equal(electricText(2780, 2150), "Strom 2,8 kW");
  assert.equal(electricText(null, 2150), "Strom ≈ 2,2 kW");
  assert.equal(electricText(undefined, 0), "Strom 0 W");
  assert.equal(electricText(null, null), "Strom –");
});

test("Leistungszahl-Hinweis nennt die Quelle", () => {
  assert.match(findingText({ code: "cop_implausible", data: { cop: 0.7, measured: true } }), /dein Stromzähler/);
  assert.match(findingText({ code: "cop_implausible", data: { cop: 0.7, measured: false } }), /oder der elektrischen Leistung/);
});

test("Fehlertext auch bei abgerissener Verbindung lesbar", () => {
  const { errorText } = panel;
  assert.equal(errorText({ code: "not_found", message: "Integration nicht eingerichtet" }), "Integration nicht eingerichtet");
  assert.equal(errorText({ type: "result", success: false, error: { code: 3, message: "Connection lost" } }), "Verbindung zu Home Assistant unterbrochen");
  assert.equal(errorText({ code: "unknown_error" }), "unknown_error");
  assert.equal(errorText("kaputt"), "kaputt");
  assert.equal(errorText(new Error("weg")), "weg");
  assert.notEqual(errorText({ foo: 1 }), "[object Object]");
});

test("Mitschnitt: Lagen benannt und sortiert", () => {
  const { situationLabel, situationOrder } = panel;
  assert.equal(situationLabel("heating"), "Heizen");
  assert.equal(situationLabel("off"), "Pause");
  assert.equal(situationLabel("hot_water"), "Warm\u00adwasser"); // trennt auf dem Handy
  assert.equal(situationLabel("locked_regenerative", { regenerative: "Regenerativ" }), "Sperre Regenerativ");
  assert.equal(situationLabel("locked_flow"), "Sperre flow");
  assert.equal(situationLabel("status_99"), "Status 99");
  assert.deepEqual(
    situationOrder({ locked_pump_prerun: 240, defrost: 600, heating: 3000, locked_regenerative: 1440, off: 9000, hot_water: 0 }),
    ["heating", "off", "defrost", "locked_regenerative", "locked_pump_prerun"],
  );
  assert.deepEqual(situationOrder(undefined), []);
});

test("Mitschnitt: Prozent und Dauer", () => {
  const { sharePercent, fmtDuration } = panel;
  assert.equal(sharePercent(1), "100");
  assert.equal(sharePercent(0.746), "75");
  assert.equal(sharePercent(0), "0");
  assert.equal(sharePercent(0.004), "<1");
  assert.equal(sharePercent(undefined), "–");
  assert.equal(fmtDuration(0), "0 min");
  assert.equal(fmtDuration(20), "1 min");
  assert.equal(fmtDuration(1440), "24 min");
  assert.equal(fmtDuration(9090), "2,5 h");
});

test("Spreizung aus Vor- und Rücklauf", () => {
  const { spread } = panel;
  assert.equal(spread({ flow_temperature: 35.2, return_temperature: 31.1 }), 4.1);
  assert.equal(spread({ flow_temperature: 30, return_temperature: 30.4 }), -0.4);
  assert.equal(spread({ flow_temperature: 35 }), null);
  assert.equal(spread(undefined), null);
});

test("Export für KI: Umfang, Hinweise, Dateiname", () => {
  const { exportSize, exportHints, safeFilename, AI_QUESTIONS } = panel;
  assert.equal(exportSize({ words: 6234, characters: 48300 }), "6.234 Wörter, 48 kB");
  assert.equal(exportSize(null), "–");
  const now = 1_765_000_000;
  const fertig = { notes: true, rooms: 2, since: now - 8 * 86400 };
  assert.deepEqual(exportHints(fertig, now), []);
  const neu = exportHints({ notes: false, rooms: 0, since: now - 3600 }, now);
  assert.equal(neu.length, 3);
  assert.match(neu[0], /Beschreibe deine Anlage/);
  assert.match(neu[1], /Raumtemperaturen/);
  assert.match(neu[2], /erst seit heute/);
  assert.match(exportHints({ ...fertig, since: now - 2.5 * 86400 }, now)[0], /seit 2 Tagen/);
  assert.deepEqual(exportHints(undefined), []);
  assert.equal(safeFilename("waermepumpe-2026-12-09-1830.md"), "waermepumpe-2026-12-09-1830.md");
  assert.equal(safeFilename("a b/c"), "a-b-c.md");
  assert.equal(safeFilename(undefined), "waermepumpe.md");
  assert.ok(AI_QUESTIONS.length >= 4 && AI_QUESTIONS.every((q) => q.endsWith("?")));
});

test("Tage kurz für Tabellen", () => {
  const { dayLabel } = panel;
  assert.equal(dayLabel("2026-12-09"), "Mi 9.12.");
  assert.equal(dayLabel("2026-11-30"), "Mo 30.11.");
  assert.equal(dayLabel("kaputt"), "kaputt");
});

test("Entität zu einem Schlüssel für den Verlauf", () => {
  const { entityFor } = panel;
  const info = {
    points: [{ key: "flow_temperature", entity_id: "sensor.wp_vorlauf" }, { key: "fan", entity_id: null }],
    calculated: { temperature_spread: "sensor.warmepumpe_spreizung" },
    meter: { power: "sensor.klemme" },
  };
  assert.equal(entityFor(info, "flow_temperature"), "sensor.wp_vorlauf");
  assert.equal(entityFor(info, "temperature_spread"), "sensor.warmepumpe_spreizung");
  assert.equal(entityFor(info, "meter_power"), "sensor.klemme");
  assert.equal(entityFor(info, "fan"), null);
  assert.equal(entityFor(info, "gibt_es_nicht"), null);
  assert.equal(entityFor({ points: [] }, "meter_power"), null);
  assert.equal(entityFor(null, "x"), null);
});

test("Design: Tokens für dunkel und hell, Brücke auf die Variablen von HA", () => {
  assert.match(panel.TOKENS, /:host \{[^}]*--ds-gold: #edc96e/);
  assert.match(panel.TOKENS, /:host\(\[hell\]\) \{[^}]*--ds-bg: #f3efe6/);
  assert.match(panel.HA_BRIDGE, /--primary-color: var\(--ds-gold\)/);
});

test("Bild der Wärmepumpe folgt dem Zustand", () => {
  const { bildArt, waermepumpeBild, BILD_ARTEN } = panel;
  assert.equal(bildArt({ status: "heating", compressor_1: true, fault: "none" }), "laeuft");
  assert.equal(bildArt({ status: "heating", compressor_1: false }), "steht");
  assert.equal(bildArt({ status: "defrost", compressor_1: true }), "abtauen");
  assert.equal(bildArt({ status: "heating", compressor_1: true, fault: "high_pressure" }), "stoerung");
  assert.equal(bildArt({}), "blass");
  for (const art of BILD_ARTEN) {
    const s = waermepumpeBild(art, "t");
    assert.match(s, new RegExp(`<svg class="wp ${art}"`));
    assert.ok(!s.includes("undefined"));
  }
  assert.match(waermepumpeBild("laeuft"), /class="rotor"/);
  assert.match(waermepumpeBild("abtauen"), /#e9f3fa/);
  assert.match(waermepumpeBild("stoerung"), /--ds-error/);
});

test("Navigation: fünf Reiter mit Icon", () => {
  assert.deepEqual(panel.TABS.map(([id]) => id), ["overview", "settings", "efficiency", "diagnose", "ai"]);
  for (const [id] of panel.TABS) assert.match(panel.navIcon(id), /<svg[^>]*viewBox="0 0 24 24"[^>]*>.*<path/);
});

test("Anlagenmodell: alle Geräte, aktive Leitungen fließen, Werte antippbar", () => {
  const basis = { art: "laeuft", running: true, dhw: false, heating: true, regen: false, outdoor: "2,5 °C", flow: "28,4 °C", ret: "25,4 °C",
    retTarget: "26,2 °C", spread: "3,0 K", dhwTemp: "50,4 °C", dhwTarget: "50,0 °C", store: "58,3 °C", storeNote: "", rod: false,
    wpTitle: "Verdichter an", wpHeat: "Wärme 5,7 kW", wpPower: "Strom 1,2 kW", wpPowerKey: "electrical_power", wpStatus: "Heizen", links: ["flow_temperature"] };
  const heizen = panel.anlageSzene(basis);
  for (const teil of ["Warmwasser", ">Kamin<", "Heizung", "Außenluft", 'class="wp laeuft"']) assert.ok(heizen.includes(teil), teil);
  assert.equal((heizen.match(/class="fluss"/g) ?? []).length, 3); // Außengerät → Verteiler → Heizkörper
  assert.match(heizen, /data-key="flow_temperature"/);
  assert.ok(!heizen.includes('data-key="return_temperature"'));
  const kamin = panel.anlageSzene({ ...basis, running: false, heating: false, regen: true, fire: "mittel", art: "steht", rod: true });
  assert.equal((kamin.match(/class="fluss"/g) ?? []).length, 3); // Kamin → Speicher → Vorlauf → Heizkörper
  assert.ok(!kamin.includes("H306"), "Speicher hängt am Vorlauf, nicht am Rücklauf des Heizkörpers");
  assert.ok(kamin.includes("#ffd27a") && kamin.includes("Heizstab an"));
  assert.ok(!panel.anlageSzene({ ...basis, wpTitle: "<b>" }).includes("<b>"));
});

test("Kaminfeuer: Größe aus dem Status der Thermatik, sonst Abgas, sonst Sperre Regenerativ", () => {
  const f = (x) => panel.kaminFeuer(x).stufe;
  assert.equal(f({ status: "Rising", mitStatus: true }), "gross");
  assert.equal(f({ status: "Overheated", mitStatus: true }), "gross");
  assert.equal(f({ status: "Falling", mitStatus: true }), "mittel");
  assert.equal(f({ status: "Ignition", mitStatus: true }), "klein");
  assert.equal(f({ status: "Glowing", mitStatus: true }), "glut");
  assert.equal(f({ status: "Reducing glow", mitStatus: true }), "glut");
  assert.equal(f({ status: "Standby", mitStatus: true, abgas: 300, mitFuehler: true }), "aus", "Status geht vor Abgas");
  assert.equal(panel.kaminFeuer({ status: "Chamber flush", mitStatus: true }).text, "Brennraum spülen");
  // Status unbekannt oder nicht erreichbar: Abgas entscheidet
  assert.equal(f({ status: "unavailable", mitStatus: true, abgas: 184, mitFuehler: true }), "mittel");
  assert.equal(f({ abgas: 49, mitFuehler: true }), "aus");
  assert.equal(f({ abgas: 50, mitFuehler: true }), "glut");
  assert.equal(f({ abgas: 120, mitFuehler: true }), "klein");
  assert.equal(f({ abgas: 260, mitFuehler: true }), "gross");
  assert.equal(f({ abgas: null, regen: true, mitFuehler: true }), "aus", "warmer Speicher allein heißt nicht Feuer");
  assert.equal(f({ status: "unavailable", regen: true, mitStatus: true }), "aus");
  // ohne Kaminsteuerung wie bisher
  assert.equal(f({ regen: true }), "mittel");
  assert.equal(f({ regen: false }), "aus");
  for (const [, stufe] of Object.values(panel.KAMIN_STATUS)) assert.ok(["aus", "glut", "klein", "mittel", "gross"].includes(stufe));
});

test("Kaminfeuer lodert, Abgastemperatur nur bei Feuer", () => {
  const basis = { art: "steht", running: false, dhw: false, heating: false, regen: true, outdoor: "2,5 °C", flow: "–", ret: "–",
    retTarget: "–", spread: null, dhwTemp: "50,4 °C", dhwTarget: "50,0 °C", store: "68,0 °C", storeNote: "", rod: false,
    wpTitle: "Verdichter aus", wpHeat: "Wärme –", wpPower: "Strom –", wpPowerKey: "electrical_power", wpStatus: "Sperre", links: ["flue_gas"] };
  const an = panel.anlageSzene({ ...basis, fire: "gross", flue: "184 °C" });
  assert.ok((an.match(/class="flamme"/g) ?? []).length >= 3);
  assert.match(an, /Abgas 184 °C/);
  assert.match(an, /data-key="flue_gas"/);
  const aus = panel.anlageSzene({ ...basis, fire: "aus", flue: "31 °C" });
  assert.ok(!aus.includes('class="flamme"') && !aus.includes("Abgas"));
  assert.ok(!panel.anlageSzene({ ...basis, fire: "mittel", flue: null }).includes("Abgas"));
  const hoehe = (svg) => Math.min(...[...svg.matchAll(/class="flamme"[^>]*d="M[\d.]+ 296C[\d.]+ [\d.]+ [\d.]+ [\d.]+ [\d.]+ ([\d.]+)/g)].map((m) => Number(m[1])));
  const gross = hoehe(an);
  const glut = hoehe(panel.anlageSzene({ ...basis, fire: "glut", flue: "80 °C" }));
  assert.ok(gross < glut, `große Flammen reichen höher (${gross} < ${glut})`);
  const status = panel.anlageSzene({ ...basis, fire: "mittel", fireText: "Abbrand", flue: "184 °C" });
  assert.match(status, /Abbrand · 184 °C/);
  const warn = panel.anlageSzene({ ...basis, fire: "aus", fireText: "Nicht gezündet", fireWarn: true, links: ["fireplace_status"] });
  assert.match(warn, /class="cap warn link" data-key="fireplace_status">Nicht gezündet</);
  assert.equal(panel.entityFor({ flue_gas: "sensor.kamin_abgas", points: [] }, "flue_gas"), "sensor.kamin_abgas");
});

test("Kopfzeile passt in eine Zeile, Smart Grid kurz", () => {
  for (const status of ["heating", "hot_water", "defrost", "cooling", "pool", "off", "locked", "flow_monitoring", "mode_switch_delay", "unbekannt"]) {
    for (const compressor_1 of [true, false]) assert.ok(headline({ status, compressor_1 }).text.length <= 29, status);
  }
  assert.equal(headline({ status: "off" }).text, "Pause, nichts zu tun.");
  assert.equal(panel.sgShort("hardware_input"), "Hardware");
  assert.equal(panel.sgShort("boost"), "verstärkt");
  assert.equal(panel.sgShort(null, "–"), "–");
});

test("Ablesung per Tipp: Tag und Uhrzeit", () => {
  const { barText, lineText, valueAt } = panel;
  const pts = [[1000, 30], [2000, 35]];
  assert.deepEqual([500, 1000, 1999, 5000].map((t) => valueAt(pts, t)), [null, 30, 30, 35]);
  const day = new Date(2026, 11, 16).getTime();
  assert.equal(barText({ day, heat: 24, dhw: 6.25, ratio: null }), "Mi., 16.12.: Heizen 24,0 kWh, Warmwasser 6,3 kWh, Arbeitszahl –");
  const t = new Date(2026, 11, 16, 14, 5).getTime();
  assert.equal(lineText({ a: [[t - 1, 34.5]], b: [] }, { a: "Vorlauf" }, t), "14:05 Uhr: Vorlauf 34,5 °C, b – °C");
});

test("Anlagenbild: Abschrift stimmt mit der Quelle in ha-integration-vorlage überein", () => {
  const text = readFileSync(new URL("../custom_components/dimplex_wpm/frontend/dimplex-wpm-panel.js", import.meta.url), "utf8");
  const [, summe, inhalt] = text.match(/\/\* >>> gemeinsam: anlage\.js (\w+) \*\/\n([\s\S]*?)\/\* <<< gemeinsam: anlage\.js \*\//);
  assert.equal(createHash("sha256").update(inhalt).digest("hex").slice(0, 12), summe, "nur in gemeinsam/anlage.js ändern, dann dev/gemeinsam.py");
});

test("Kopf: reicht unter die Statusleiste und bleibt beim Scrollen darunter", () => {
  const css = readFileSync(new URL("../custom_components/dimplex_wpm/frontend/dimplex-wpm-panel.js", import.meta.url), "utf8");
  const kopf = css.match(/^\.bar \{[^}]*\}/m)[0];
  assert.match(kopf, /--oben: var\(--safe-area-inset-top, 0px\)/);
  assert.match(kopf, /margin-top: calc\(-1 \* var\(--oben\)\); padding: var\(--oben\) /);
});
