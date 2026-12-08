// Tests der reinen Funktionen des Panels:  node --test tests/test_panel.mjs
import { test } from "node:test";
import assert from "node:assert/strict";

// Das Modul definiert am Ende ein Custom Element; ohne DOM genügen diese Platzhalter.
globalThis.HTMLElement ??= class {};
globalThis.customElements ??= { get: () => true, define() {} };
const panel = await import("../custom_components/dimplex_wpm/frontend/dimplex-wpm-panel.js");
const { fmt, fmtPower, cop, currentValues, headline, findingText, overrideFor, searchable, writeBlockText } = panel;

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
