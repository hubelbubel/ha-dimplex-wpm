/*
 * Dimplex Wärmepumpe – Panel in der Seitenleiste.
 *
 * ES-Modul ohne Build-Schritt und ohne Abhängigkeiten. Rechen- und Textfunktionen
 * sind als `export function` herausgelöst und in tests/test_panel.mjs getestet.
 */

const DOMAIN = "dimplex_wpm";
const REFRESH_MS = 30000;

/* ------------------------------------------------------------ Reine Funktionen */

/** Zahl deutsch formatiert, `null` als Gedankenstrich. */
export function fmt(value, digits = 1, unit = "") {
  if (value === null || value === undefined || value === "" || Number.isNaN(Number(value))) return "–";
  const text = Number(value).toLocaleString("de-DE", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
  return unit ? `${text} ${unit}` : text;
}

/** Leistung in W oder kW, je nach Größe. */
export function fmtPower(watts) {
  if (watts === null || watts === undefined || Number.isNaN(Number(watts))) return "–";
  const w = Number(watts);
  return Math.abs(w) >= 1000 ? fmt(w / 1000, 1, "kW") : fmt(w, 0, "W");
}

/** Leistungszahl jetzt, nur wenn beide Leistungen positiv sind. */
export function cop(heatW, electricW) {
  const heat = Number(heatW);
  const el = Number(electricW);
  if (!(heat > 0) || !(el > 0)) return null;
  return Math.round((heat / el) * 10) / 10;
}

/** Werte je Schlüssel: live aus den Entitäten, sonst aus der letzten Lesung der Integration. */
export function currentValues(points, states) {
  const out = {};
  for (const p of points) {
    const st = p.entity_id && states ? states[p.entity_id] : undefined;
    if (st && st.state !== "unavailable" && st.state !== "unknown") {
      if (p.platform === "binary_sensor") out[p.key] = st.state === "on";
      else if (p.kind === "enum" || p.kind === "software") out[p.key] = st.state;
      else out[p.key] = Number(st.state);
    } else {
      out[p.key] = p.value ?? null;
    }
  }
  return out;
}

const LOCK_TEXT = {
  regenerative: "Der Regenerativspeicher (Kamin) liefert gerade die Wärme, die Wärmepumpe wartet.",
  utility_lock: "Der Netzbetreiber sperrt die Wärmepumpe gerade (EVU-Sperre).",
  minimum_standstill: "Der Verdichter muss nach dem letzten Lauf eine Mindestzeit stehen.",
  switching_cycle: "Schaltspielsperre: Der Verdichter darf nicht zu oft starten.",
  pump_prerun: "Die Pumpen laufen vor, gleich startet der Verdichter.",
  external_lock: "Die Sperre extern ist aktiv.",
  hot_water_reheating: "Das Warmwasser wird nacherwärmt.",
  limit_heat_source: "Die Wärmequelle ist außerhalb der Einsatzgrenze (zu kalt oder zu warm).",
};

/** Kopfzeile der Übersicht: was macht die Wärmepumpe gerade? */
export function headline(v, names = {}) {
  const lockName = names.lock?.[v.lock] ?? v.lock;
  if (v.fault && v.fault !== "none") {
    return { text: `Störung: ${names.fault?.[v.fault] ?? v.fault}.`, tone: "warn" };
  }
  const running = v.compressor_1 === true || v.compressor_2 === true;
  const statusText = {
    heating: running ? "Die Wärmepumpe heizt." : "Heizbetrieb, der Verdichter steht.",
    hot_water: running ? "Die Wärmepumpe macht Warmwasser." : "Warmwasserbetrieb, der Verdichter steht.",
    defrost: "Die Wärmepumpe taut ab.",
    cooling: "Die Wärmepumpe kühlt.",
    pool: "Die Wärmepumpe heizt das Schwimmbad.",
    off: "Die Wärmepumpe hat gerade nichts zu tun.",
    locked: "Die Wärmepumpe ist gesperrt.",
    flow_monitoring: "Durchflussüberwachung läuft.",
    mode_switch_delay: "Der Betriebsmodus wird gerade umgeschaltet.",
  }[v.status];
  const text = statusText ?? "Der Zustand ist noch nicht bekannt.";
  if (v.lock && v.lock !== "none") {
    return { text, detail: LOCK_TEXT[v.lock] ?? `Sperre: ${lockName}.`, tone: "lock" };
  }
  return { text, tone: running ? "run" : "idle" };
}

/** Text zu einer Auffälligkeit aus der Analyse. */
export function findingText(f, names = {}) {
  const name = names[f.key] ?? f.key ?? "";
  const d = f.data ?? {};
  switch (f.code) {
    case "zero":
      return `${name} zeigt dauerhaft 0,0. Entweder ist kein Fühler angeschlossen oder die Adresse stimmt nicht.`;
    case "not_written":
      return `${name} zeigt −99,9: Das Register ist nicht beschrieben oder der Fühler fehlt.`;
    case "invalid_raw":
      return `${name} liefert einen ungültigen Rohwert (${d.raw}).`;
    case "unknown_code":
      return `${name}: Der WPM meldet den unbekannten Code ${d.code}.`;
    case "outdoor_implausible":
      return `Die Außentemperatur von ${fmt(d.value)} °C ist unplausibel. Vermutlich passen die Adressen nicht, deshalb ist Schreiben gesperrt.`;
    case "cop_implausible":
      return `Heizleistung und elektrische Leistung ergeben eine Leistungszahl von ${fmt(d.cop)}. Plausibel ist etwa 2 bis 6, also stimmt vermutlich einer der beiden Faktoren nicht.`;
    case "power_without_compressor":
      return `Die Heizleistung zeigt ${fmtPower(d.value)}, obwohl der Verdichter steht.`;
    case "environmental_like_electric":
      return `Wärmemenge geteilt durch „Umweltenergie“ ergibt ${fmt(d.ratio, 2)}. Das ist eine typische Jahresarbeitszahl: Der Zähler misst vermutlich den Stromverbrauch.`;
    case "environmental_low_ratio":
      return `Wärmemenge geteilt durch „Umweltenergie“ ergibt nur ${fmt(d.ratio, 2)}. Das ist unplausibel.`;
    case "cooling_pump_while_heating":
      return `${name} meldet „in Betrieb“, während die Wärmepumpe heizt. Bei Software M sind die Ausgänge vermutlich verschoben.`;
    case "software_unsupported":
      return `Softwarestand ${d.software} wird nicht unterstützt (nur J, L und M).`;
    default:
      return `${name}: ${f.code}`;
  }
}

const WRITE_BLOCK_TEXT = {
  software_unknown: "Der Softwarestand ist noch nicht gelesen.",
  software_unsupported: "Dieser Softwarestand wird nicht unterstützt.",
  outdoor_implausible: "Die Außentemperatur ist unplausibel, die Adressen passen vermutlich nicht.",
};

export function writeBlockText(reason) {
  return reason ? WRITE_BLOCK_TEXT[reason] ?? reason : null;
}

/** Was „Zuordnen“ für einen Treffer der Fühlersuche speichert. */
export function overrideFor(candidate, point) {
  const out = { key: point.key, address: candidate.address };
  if (Math.abs(candidate.scale - point.base_scale) > 1e-9) out.scale = candidate.scale;
  return out;
}

/** Schlüssel, die die Fühlersuche anbietet: Temperaturen und Feuchte. */
export function searchable(points) {
  return points.filter((p) => p.quantity === "temperature" || p.quantity === "humidity");
}

/* ------------------------------------------------------------ DOM-Helfer */

function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === false || v === null || v === undefined) continue;
    if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else if (k === "hidden") el.hidden = Boolean(v);
    else if (k in el && typeof v !== "string") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}

function svg(tag, attrs = {}, ...children) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) if (v !== null && v !== undefined) el.setAttribute(k, v);
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}

/* ------------------------------------------------------------ Stile */

const STYLE = `
:host {
  --ink: var(--primary-text-color, #1c1c1c);
  --ink-2: var(--secondary-text-color, #6b6b6b);
  --plane: var(--primary-background-color, #f6f6f4);
  --surface: var(--card-background-color, #ffffff);
  --rule: var(--divider-color, rgba(0, 0, 0, 0.12));
  --accent: var(--primary-color, #03a9f4);
  --radius: var(--ha-card-border-radius, 12px);
  --c-flow: #eb6834;
  --c-return: #2a78d6;
  --c-dhw: #1baf7a;
  --c-store: #c4562b;
  --c-air: #5b8fb9;
  --c-warn: #d03b3b;
  --c-ok: #1baf7a;
  display: flex; flex-direction: column; min-height: 100vh;
  background: var(--plane); color: var(--ink);
  font-family: var(--ha-font-family-body, Roboto, system-ui, sans-serif);
  font-size: 15px; line-height: 1.45; -webkit-font-smoothing: antialiased;
}
:host([dark]) { --c-flow: #d95926; --c-return: #3987e5; --c-dhw: #199e70; --c-store: #e07a4f; --c-air: #7aa7cc; --c-warn: #e66767; }
* { box-sizing: border-box; }
[hidden] { display: none !important; }
button, input, select { font: inherit; color: inherit; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }

.bar { position: sticky; top: 0; z-index: 5; display: flex; flex-wrap: wrap; align-items: center; gap: 4px;
  min-height: var(--header-height, 56px); padding: 0 12px;
  background: var(--app-header-background-color, var(--surface)); color: var(--app-header-text-color, var(--ink));
  border-bottom: 1px solid var(--rule); }
.bar h1 { flex: 1; margin: 0 0 0 8px; font-size: 20px; font-weight: 400; }
.bar .tabs { flex-basis: 100%; display: flex; gap: 4px; margin: -6px 0 0 4px; }
.bar .tabs button { padding: 8px 12px 9px; border: 0; border-bottom: 2px solid transparent; background: transparent; cursor: pointer; font-size: 15px; opacity: 0.65; }
.bar .tabs button[aria-selected="true"] { border-bottom-color: currentColor; opacity: 1; }

main { width: 100%; max-width: 1100px; margin: 0 auto; padding: 24px 20px 64px; }
section { background: var(--surface); border-radius: var(--radius); padding: 18px 20px; border: 1px solid var(--rule); }
section + section { margin-top: 18px; }
h2 { margin: 0 0 12px; font-size: 16px; font-weight: 500; display: flex; align-items: center; gap: 8px; }
.headline { margin: 0 0 4px; font-size: 28px; line-height: 1.2; font-weight: 400; letter-spacing: -0.01em; }
.detail { margin: 0; color: var(--ink-2); font-size: 16px; max-width: 40em; }
.pill { display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px; border-radius: 999px; font-size: 13px; background: color-mix(in srgb, var(--ink) 7%, transparent); }
.pill.run { background: color-mix(in srgb, var(--c-ok) 18%, transparent); }
.pill.warn { background: color-mix(in srgb, var(--c-warn) 18%, transparent); }
.pills { display: flex; flex-wrap: wrap; gap: 6px; margin: 12px 0 0; }
.note { margin: 12px 0 0; padding: 10px 12px; border-left: 3px solid var(--c-warn); background: color-mix(in srgb, var(--c-warn) 8%, transparent); font-size: 14px; }
.note.info { border-left-color: var(--accent); background: color-mix(in srgb, var(--accent) 8%, transparent); }
.note a { color: inherit; }

.schema { width: 100%; height: auto; display: block; margin-top: 8px; }
.schema text { fill: var(--ink); font-size: 13px; }
.schema .cap { fill: var(--ink-2); font-size: 12px; }
.schema .val { font-size: 18px; font-weight: 500; }
.schema .box { fill: var(--surface); stroke: var(--rule); stroke-width: 1.5; }
.schema .pipe { fill: none; stroke-width: 5; stroke-linecap: round; opacity: 0.85; }
.schema .flow { stroke-dasharray: 2 12; stroke-width: 5; stroke-linecap: round; fill: none; stroke: var(--surface); opacity: 0.9; }
.schema.on .flow { animation: move 1.2s linear infinite; }
@keyframes move { to { stroke-dashoffset: -28; } }
@media (prefers-reduced-motion: reduce) { .schema.on .flow { animation: none; } }
.schema .fan { transform-origin: center; transform-box: fill-box; }
.schema.on .fan { animation: spin 2.4s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .schema.on .fan { animation: none; } }

.facts { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 16px 20px; margin: 0; }
.facts div { min-width: 0; }
.facts dt { color: var(--ink-2); font-size: 13px; }
.facts dd { margin: 2px 0 0; font-size: 20px; font-weight: 500; }
.facts small { display: block; color: var(--ink-2); font-size: 12px; font-weight: 400; }

.row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; margin: 10px 0; }
.row label { color: var(--ink-2); font-size: 14px; }
input[type=number], input[type=text], select { padding: 7px 8px; border: 1px solid var(--rule); border-radius: 8px; background: var(--surface); font-size: 14px; }
input[type=number] { width: 7.5em; }
.plain, .solid { padding: 7px 14px; border-radius: 8px; cursor: pointer; font-size: 14px; }
.plain { border: 1px solid var(--rule); background: transparent; }
.solid { border: 1px solid var(--ink); background: var(--ink); color: var(--surface); }
.plain:disabled, .solid:disabled { opacity: 0.45; cursor: default; }
.muted { color: var(--ink-2); font-size: 14px; }
.intro { margin: 0 0 8px; color: var(--ink-2); font-size: 14px; max-width: 52em; }

.findings { list-style: none; margin: 0; padding: 0; }
.findings li { display: flex; gap: 10px; padding: 10px 0; border-top: 1px solid var(--rule); font-size: 14px; }
.findings li:first-child { border-top: 0; }
.findings .mark { flex: none; width: 22px; height: 22px; border-radius: 50%; display: grid; place-items: center; font-size: 13px; font-weight: 600;
  background: color-mix(in srgb, #eda100 30%, transparent); }
.findings .act { margin-left: auto; flex: none; align-self: flex-start; white-space: nowrap; }

.table-wrap { overflow-x: auto; margin: 6px -4px 0; }
table { width: 100%; border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; }
th, td { padding: 7px 6px; text-align: left; border-top: 1px solid var(--rule); vertical-align: top; }
th { color: var(--ink-2); font-weight: 400; border-top: 0; }
td.num, th.num { text-align: right; }
tr.changed td { background: color-mix(in srgb, var(--accent) 7%, transparent); }
.tag { display: inline-block; padding: 1px 7px; border-radius: 999px; font-size: 12px; background: color-mix(in srgb, var(--ink) 7%, transparent); white-space: nowrap; }
.tag.unverified { background: color-mix(in srgb, #eda100 26%, transparent); }
.tag.changed { background: color-mix(in srgb, var(--accent) 22%, transparent); }
.tag.ok { background: color-mix(in srgb, var(--c-ok) 18%, transparent); }
button.info { width: 22px; height: 22px; padding: 0; border: 1px solid var(--rule); border-radius: 50%; background: transparent; cursor: pointer; font-size: 12px; font-style: italic; font-family: Georgia, serif; vertical-align: middle; }
button.info[aria-expanded="true"] { background: var(--ink); color: var(--surface); }
.notebox { margin: 4px 0 0; color: var(--ink-2); font-size: 12px; max-width: 46em; }
.edit { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-top: 6px; }
.edit input { width: 6em; }
.small { padding: 4px 10px; font-size: 13px; }

@media (max-width: 600px) {
  main { padding: 14px 10px 48px; }
  section { padding: 14px; }
  .headline { font-size: 23px; }
  .facts { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
  .facts dd { font-size: 17px; }
  .hide-narrow { display: none; }
}
`;

/* ------------------------------------------------------------ Panel */

class DimplexWpmPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._tab = new URLSearchParams(location.search).get("tab") || "overview";
    this._info = null;
    this._error = null;
    this._search = { key: "regenerative_temperature", target: "", result: null, first: null, busy: false };
    this._compare = { before: null, at: null, changes: null, busy: false };
    this._open = new Set();
    this._editing = null;
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    this.toggleAttribute("dark", Boolean(hass?.themes?.darkMode));
    if (!this._built) this._build();
    if (this._menu) this._menu.hass = hass;
    if (first) this._load();
    // Nur neu zeichnen, wenn sich ein Wert der Wärmepumpe geändert hat; auf der
    // Diagnose-Seite gar nicht, damit Eingaben nicht verloren gehen.
    const sig = this._signature();
    if (sig !== this._lastSig && this._tab !== "diagnose") {
      this._lastSig = sig;
      this._queue();
    }
  }

  _signature() {
    if (!this._info || !this._hass) return "";
    const states = this._hass.states;
    return this._info.points.map((p) => (p.entity_id ? states[p.entity_id]?.state : "")).join("|");
  }

  set narrow(value) {
    this._narrow = value;
    if (this._menu) this._menu.narrow = value;
  }

  connectedCallback() {
    this._timer = setInterval(() => this._load(), REFRESH_MS);
  }

  disconnectedCallback() {
    clearInterval(this._timer);
  }

  get _isAdmin() {
    return Boolean(this._hass?.user?.is_admin);
  }

  async _load() {
    if (!this._hass) return;
    try {
      this._info = await this._hass.callWS({ type: `${DOMAIN}/info` });
      this._error = null;
    } catch (err) {
      this._error = err?.message || String(err);
    }
    const active = this.shadowRoot.activeElement;
    if (active && ["INPUT", "SELECT"].includes(active.tagName)) return; // Eingabe nicht stören
    this._queue();
  }

  _queue() {
    if (this._pending) return;
    this._pending = true;
    requestAnimationFrame(() => {
      this._pending = false;
      this._render();
    });
  }

  _build() {
    this._built = true;
    const style = h("style", {}, STYLE);
    this._menu = document.createElement("ha-menu-button");
    this._tabs = {};
    const tabs = h("div", { class: "tabs", role: "tablist" });
    for (const [id, label] of [["overview", "Übersicht"], ["diagnose", "Diagnose"]]) {
      const b = h("button", { role: "tab", onclick: () => this._setTab(id) }, label);
      this._tabs[id] = b;
      tabs.append(b);
    }
    this._main = h("main");
    this.shadowRoot.append(style, h("div", { class: "bar" }, this._menu, h("h1", {}, "Wärmepumpe"), tabs), this._main);
  }

  _setTab(id) {
    this._tab = id;
    this._render();
  }

  /* ---------------------------------------------------------- Darstellung */

  _render() {
    if (!this._main) return;
    for (const [id, b] of Object.entries(this._tabs)) b.setAttribute("aria-selected", String(id === this._tab));
    const main = this._main;
    main.replaceChildren();
    if (!this._info) {
      main.append(
        h("section", {}, h("p", { class: "detail" }, this._error ? `Die Integration antwortet nicht: ${this._error}` : "Die Wärmepumpe wird geladen."))
      );
      return;
    }
    const info = this._info;
    this._values = currentValues(info.points, this._hass?.states);
    this._byKey = Object.fromEntries(info.points.map((p) => [p.key, p]));
    this._names = Object.fromEntries(info.points.map((p) => [p.key, p.name]));
    this._stateNames = Object.fromEntries(info.points.filter((p) => p.state_names).map((p) => [p.key, p.state_names]));
    if (this._tab === "diagnose") this._renderDiagnose(main);
    else this._renderOverview(main);
  }

  _stateName(key) {
    const v = this._values[key];
    if (v === null || v === undefined) return "–";
    return this._stateNames[key]?.[v] ?? v;
  }

  _renderOverview(main) {
    const v = this._values;
    const info = this._info;
    const head = headline(v, this._stateNames);
    const running = v.compressor_1 === true || v.compressor_2 === true;
    const pills = h(
      "div",
      { class: "pills" },
      h("span", { class: `pill ${running ? "run" : ""}` }, running ? "Verdichter läuft" : "Verdichter steht"),
      h("span", { class: "pill" }, `Modus ${this._stateName("operating_mode")}`),
      h("span", { class: "pill" }, `Smart Grid: ${this._stateName("smart_grid")}`),
      v.fault && v.fault !== "none" ? h("span", { class: "pill warn" }, this._stateName("fault")) : null,
      v.flange_heater_e9 ? h("span", { class: "pill warn" }, "Heizstab an") : null,
      v.second_heat_generator ? h("span", { class: "pill warn" }, "2. Wärmeerzeuger an") : null
    );
    const top = h(
      "section",
      {},
      h("p", { class: "headline", role: "status" }, head.text),
      head.detail ? h("p", { class: "detail" }, head.detail) : null,
      pills,
      this._notes()
    );
    main.append(top, h("section", {}, h("h2", {}, "Anlage"), this._schema(v, running)), this._facts(v));
  }

  _notes() {
    const info = this._info;
    const out = [];
    const goDiag = h("a", { href: "#", onclick: (e) => { e.preventDefault(); this._setTab("diagnose"); } }, "Zur Diagnose");
    if (info.yaml_active) {
      out.push(h("p", { class: "note" }, "Das YAML-Package fragt den WPM noch parallel ab. Bitte die Datei entfernen und Home Assistant neu starten."));
    } else if (info.legacy_count > 0) {
      out.push(h("p", { class: "note info" }, `Es gibt noch ${info.legacy_count} Einträge aus dem YAML-Package. Unter Einstellungen → Reparaturen lassen sich ihre IDs übernehmen.`));
    }
    if (info.write_block) out.push(h("p", { class: "note" }, `Schreiben ist gesperrt: ${writeBlockText(info.write_block)} `, goDiag.cloneNode(true)));
    if (!info.last_update_success) out.push(h("p", { class: "note" }, "Die letzte Abfrage des WPM ist fehlgeschlagen. Die Werte können veraltet sein."));
    const n = info.findings.length;
    if (n) {
      const a = h("a", { href: "#", onclick: (e) => { e.preventDefault(); this._setTab("diagnose"); } }, n === 1 ? "1 Auffälligkeit ansehen" : `${n} Auffälligkeiten ansehen`);
      out.push(h("p", { class: "note info" }, "Die Analyse hat etwas gefunden. ", a));
    }
    return out;
  }

  _schema(v, running) {
    if (this.clientWidth && this.clientWidth < 600) return this._schemaTall(v, running);
    const W = 760;
    const H = 300;
    const t = (x, y, text, cls = "", anchor = "middle") => svg("text", { x, y, class: cls, "text-anchor": anchor }, text);
    const temp = (key) => fmt(v[key], 1, "°C");
    const pipe = (d, color) => [svg("path", { d, class: "pipe", stroke: color }), svg("path", { d, class: "flow" })];
    const regen = this._byKey.regenerative_temperature;
    const regenWeird = regen && !regen.verified && (v.regenerative_temperature === 0 || v.regenerative_temperature === null);
    const box = (x, y, w, hh) => svg("rect", { x, y, width: w, height: hh, rx: 12, class: "box" });
    const dhw = v.status === "hot_water";
    const flowColor = "var(--c-flow)";
    const g = svg(
      "svg",
      { viewBox: `0 0 ${W} ${H}`, class: `schema ${running ? "on" : ""}`, role: "img", "aria-label": "Anlagenbild" },
      // Außenluft
      box(10, 90, 150, 120),
      svg("g", { class: "fan", transform: "translate(85 130)" },
        svg("circle", { cx: 0, cy: 0, r: 16, fill: "none", stroke: "var(--c-air)", "stroke-width": 2 }),
        svg("path", { d: "M0 -14 Q6 -6 0 0 Q-6 -6 0 -14 M14 0 Q6 6 0 0 Q6 -6 14 0 M0 14 Q-6 6 0 0 Q6 6 0 14 M-14 0 Q-6 -6 0 0 Q-6 6 -14 0", fill: "var(--c-air)" })),
      t(85, 172, "Außenluft", "cap"),
      t(85, 196, temp("outdoor_temperature"), "val"),
      // Wärmepumpe
      box(230, 70, 170, 160),
      t(315, 98, "Wärmepumpe", "cap"),
      t(315, 132, running ? "Verdichter an" : "Verdichter aus", "val"),
      t(315, 160, `Wärme ${fmtPower(v.heating_power)}`, "cap"),
      t(315, 180, `Strom ${fmtPower(v.electrical_power)}`, "cap"),
      t(315, 210, this._stateName("status"), "cap"),
      ...pipe("M160 150 L230 150", "var(--c-air)"),
      // Heizung
      box(500, 14, 250, 92),
      t(625, 36, "Heizung", "cap"),
      t(560, 70, temp("flow_temperature"), "val"),
      t(560, 90, "Vorlauf", "cap"),
      t(690, 70, temp("return_temperature"), "val"),
      t(690, 90, `Rücklauf, Soll ${fmt(v.return_target_temperature, 1)}`, "cap"),
      ...pipe(`M400 ${dhw ? 140 : 110} C450 ${dhw ? 140 : 110} 450 60 500 60`, dhw ? "var(--rule)" : flowColor),
      // Warmwasser
      box(500, 118, 250, 76),
      t(625, 140, "Warmwasser", "cap"),
      t(570, 174, temp("hot_water_temperature"), "val"),
      t(690, 166, `Soll ${fmt(v.hot_water_target_current, 1)} °C`, "cap"),
      t(690, 184, `Hysterese ${fmt(v.hot_water_hysteresis, 0)} K`, "cap"),
      ...pipe("M400 160 L500 160", dhw ? "var(--c-dhw)" : "var(--rule)"),
      // Regenerativspeicher (Kamin)
      box(500, 206, 250, 80),
      t(625, 228, "Speicher regenerativ (Kamin)", "cap"),
      t(625, 260, regenWeird ? "Adresse prüfen" : temp("regenerative_temperature"), "val"),
      v.lock === "regenerative" ? t(625, 278, "liefert gerade die Wärme", "cap") : regenWeird ? t(625, 278, "zeigt 0 °C – siehe Diagnose", "cap") : null,
      ...pipe("M400 200 C450 200 450 246 500 246", v.lock === "regenerative" ? "var(--c-store)" : "var(--rule)")
    );
    if (!running) g.classList.remove("on");
    return g;
  }

  /** Hochkant fürs Handy: oben Außenluft und Wärmepumpe, darunter die drei Abnehmer. */
  _schemaTall(v, running) {
    const t = (x, y, text, cls = "", anchor = "middle") => svg("text", { x, y, class: cls, "text-anchor": anchor }, text);
    const temp = (key) => fmt(v[key], 1, "°C");
    const box = (x, y, w, hh) => svg("rect", { x, y, width: w, height: hh, rx: 12, class: "box" });
    const pipe = (d, color) => [svg("path", { d, class: "pipe", stroke: color }), svg("path", { d, class: "flow" })];
    const regen = this._byKey.regenerative_temperature;
    const regenWeird = regen && !regen.verified && (v.regenerative_temperature === 0 || v.regenerative_temperature === null);
    const dhw = v.status === "hot_water";
    const regenOn = v.lock === "regenerative";
    const rows = [
      { y: 178, active: !dhw && running, color: "var(--c-flow)" },
      { y: 278, active: dhw, color: "var(--c-dhw)" },
      { y: 378, active: regenOn, color: "var(--c-store)" },
    ];
    const pipes = rows
      .slice()
      .sort((a, b) => Number(a.active) - Number(b.active))
      .flatMap((r) => pipe(`M330 150 L345 150 L345 ${r.y + 42} L330 ${r.y + 42}`, r.active ? r.color : "var(--rule)"));
    return svg(
      "svg",
      { viewBox: "0 0 360 470", class: `schema ${running ? "on" : ""}`, role: "img", "aria-label": "Anlagenbild" },
      ...pipes,
      box(10, 30, 120, 110),
      svg("g", { class: "fan", transform: "translate(70 62)" },
        svg("circle", { cx: 0, cy: 0, r: 15, fill: "none", stroke: "var(--c-air)", "stroke-width": 2 }),
        svg("path", { d: "M0 -13 Q6 -6 0 0 Q-6 -6 0 -13 M13 0 Q6 6 0 0 Q6 -6 13 0 M0 13 Q-6 6 0 0 Q6 6 0 13 M-13 0 Q-6 -6 0 0 Q-6 6 -13 0", fill: "var(--c-air)" })),
      t(70, 100, "Außenluft", "cap"),
      t(70, 124, temp("outdoor_temperature"), "val"),
      ...pipe("M130 85 L170 85", "var(--c-air)"),
      box(170, 10, 160, 150),
      t(250, 34, "Wärmepumpe", "cap"),
      t(250, 66, running ? "Verdichter an" : "Verdichter aus", "val"),
      t(250, 94, `Wärme ${fmtPower(v.heating_power)}`, "cap"),
      t(250, 114, `Strom ${fmtPower(v.electrical_power)}`, "cap"),
      t(250, 142, this._stateName("status"), "cap"),
      box(10, 178, 320, 84),
      t(26, 200, "Heizung", "cap", "start"),
      t(26, 236, temp("flow_temperature"), "val", "start"),
      t(26, 254, "Vorlauf", "cap", "start"),
      t(314, 236, temp("return_temperature"), "val", "end"),
      t(314, 254, `Rücklauf · Soll ${fmt(v.return_target_temperature, 1)}`, "cap", "end"),
      box(10, 278, 320, 84),
      t(26, 300, "Warmwasser", "cap", "start"),
      t(26, 340, temp("hot_water_temperature"), "val", "start"),
      t(314, 330, `Soll ${fmt(v.hot_water_target_current, 1)} °C`, "cap", "end"),
      t(314, 350, `Hysterese ${fmt(v.hot_water_hysteresis, 0)} K`, "cap", "end"),
      box(10, 378, 320, 84),
      t(26, 400, "Speicher regenerativ (Kamin)", "cap", "start"),
      t(26, 438, regenWeird ? "Adresse prüfen" : temp("regenerative_temperature"), "val", "start"),
      regenOn ? t(314, 438, "liefert gerade die Wärme", "cap", "end") : regenWeird ? t(314, 438, "zeigt 0 °C, siehe Diagnose", "cap", "end") : null
    );
  }

  _facts(v) {
    const fact = (label, value, small) => h("div", {}, h("dt", {}, label), h("dd", {}, value, small ? h("small", {}, small) : null));
    const c = cop(v.heating_power, v.electrical_power);
    const heatTotal = (v.heat_energy_heating ?? 0) + (v.heat_energy_hot_water ?? 0);
    return h(
      "section",
      {},
      h("h2", {}, "Kennwerte"),
      h(
        "dl",
        { class: "facts" },
        fact("Sperre", this._stateName("lock")),
        fact("Störung", this._stateName("fault")),
        fact("Leistungszahl jetzt", c === null ? "–" : fmt(c, 1), c !== null && (c < 1 || c > 7) ? "unplausibel, siehe Diagnose" : "Wärme ÷ Strom"),
        fact("Wärmemenge Heizen", fmt(v.heat_energy_heating, 0, "kWh")),
        fact("Wärmemenge Warmwasser", fmt(v.heat_energy_hot_water, 0, "kWh")),
        fact("Zähler „Umweltenergie“", fmt(v.environmental_energy, 0, "kWh"),
          v.environmental_energy ? `Wärme ÷ Zähler = ${fmt(heatTotal / v.environmental_energy, 2)}` : null),
        fact("Verdichter", fmt(v.runtime_compressor_1, 0, "h"), "Laufzeit gesamt"),
        fact("Parallelverschiebung", fmt(v.parallel_shift, 0, "K")),
        fact("Warmwasser-Soll", fmt(v.hot_water_target, 0, "°C"), `Max. ${fmt(v.hot_water_maximum, 0)} · Min. ${fmt(v.hot_water_minimum, 0)} °C`),
        fact("Softwarestand", v.software ?? this._info.software ?? "–")
      )
    );
  }

  /* ---------------------------------------------------------- Diagnose */

  _renderDiagnose(main) {
    main.append(this._connection(), this._findings(), this._searchSection(), this._compareSection(), this._pointsSection());
  }

  _connection() {
    const info = this._info;
    const c = info.connection;
    const how = { tcp: "Modbus TCP", rtu_over_tcp: "RTU über TCP", serial: "Seriell" }[c.type] ?? c.type;
    const where = c.type === "serial" ? "" : ` · ${c.host}:${c.port}`;
    return h(
      "section",
      {},
      h("h2", {}, "Verbindung"),
      h(
        "dl",
        { class: "facts" },
        h("div", {}, h("dt", {}, "Anschluss"), h("dd", {}, how, h("small", {}, `Adresse ${c.unit_id}${where}`))),
        h("div", {}, h("dt", {}, "Softwarestand"), h("dd", {}, info.software ?? "–")),
        h("div", {}, h("dt", {}, "Letzte Abfrage"), h("dd", {}, info.last_update_success ? "erfolgreich" : "fehlgeschlagen")),
        h("div", {}, h("dt", {}, "Schreiben"), h("dd", {}, info.write_block ? "gesperrt" : "freigegeben", info.write_block ? h("small", {}, writeBlockText(info.write_block)) : h("small", {}, "Grundprüfung bestanden")))
      ),
      info.rejected.length ? h("p", { class: "muted" }, `Der WPM lehnt diese Register ab: ${info.rejected.join(", ")}`) : null
    );
  }

  _findings() {
    const list = this._info.findings;
    const items = list.map((f) => {
      const p = this._byKey[f.key];
      const canSearch = p && (p.quantity === "temperature" || p.quantity === "humidity") && ["zero", "not_written", "invalid_raw"].includes(f.code);
      return h(
        "li",
        {},
        h("span", { class: "mark", "aria-hidden": "true" }, "!"),
        h("span", {}, findingText(f, this._names)),
        canSearch && this._isAdmin
          ? h("button", { class: "plain small act", onclick: () => { this._search.key = f.key; this._search.result = null; this._search.first = null; this._render(); this.shadowRoot.querySelector("#search")?.scrollIntoView({ behavior: "smooth" }); } }, "Fühler suchen")
          : null
      );
    });
    return h(
      "section",
      {},
      h("h2", {}, "Auffälligkeiten"),
      items.length ? h("ul", { class: "findings" }, items) : h("p", { class: "muted" }, "Nichts Auffälliges in der letzten Lesung.")
    );
  }

  _searchSection() {
    const s = this._search;
    const points = searchable(this._info.points);
    const point = this._byKey[s.key] ?? points[0];
    const select = h("select", { id: "key", onchange: (e) => { s.key = e.target.value; s.result = null; s.first = null; this._render(); } },
      points.map((p) => h("option", { value: p.key, selected: p.key === point.key }, p.name)));
    const input = h("input", { type: "text", inputmode: "decimal", id: "target", size: 8, value: s.target, placeholder: "z. B. 58,5", oninput: (e) => { s.target = e.target.value; } });
    const run = async (narrowDown) => {
      const target = Number(String(s.target).replace(",", "."));
      if (!Number.isFinite(target)) return;
      s.busy = true;
      this._render();
      try {
        const msg = { type: `${DOMAIN}/search`, target };
        if (narrowDown && s.first) msg.previous = s.first.map((c) => [c.address, c.scale]);
        const res = await this._hass.callWS(msg);
        if (!narrowDown) s.first = res.candidates;
        s.result = { ...res, narrowed: narrowDown };
      } catch (err) {
        s.result = { error: err?.message || String(err) };
      }
      s.busy = false;
      this._render();
    };
    const admin = this._isAdmin;
    const body = [
      h("p", { class: "intro" },
        "Lies den Wert am Display des WPM ab und trag ihn hier ein. Die Integration liest alle Register (1 bis 400) und zeigt die, deren Wert passt. ",
        "Ein paar Minuten später, wenn sich die Temperatur bewegt hat, ein zweites Mal suchen: Dann bleiben nur die Register übrig, die beide Male passten."),
      h("div", { class: "row" },
        h("label", { for: "key" }, "Fühler"), select,
        h("label", { for: "target" }, "Wert am Display"), input,
        h("button", { class: "solid", disabled: s.busy || !admin, onclick: () => run(false) }, s.busy ? "Liest …" : "Suchen"),
        s.first ? h("button", { class: "plain", disabled: s.busy || !admin, onclick: () => run(true) }, "Zweite Messung: eingrenzen") : null),
      !admin ? h("p", { class: "muted" }, "Die Suche ist nur für Administratoren.") : null,
      point ? h("p", { class: "muted" }, `Aktuell liest „${point.name}“ Register ${point.address}${point.address !== point.base_address ? ` (geändert, Standard ${point.base_address})` : ""}: ${fmt(this._values[point.key], 1)}.`) : null,
    ];
    if (s.result?.error) body.push(h("p", { class: "note" }, `Die Suche ist fehlgeschlagen: ${s.result.error}`));
    else if (s.result) body.push(this._candidates(s.result, point));
    return h("section", { id: "search" }, h("h2", {}, "Fühlersuche"), body);
  }

  _candidates(res, point) {
    const list = res.candidates;
    if (!list.length) {
      return h("p", { class: "muted" }, res.narrowed ? "Kein Register passte beide Male. Noch einmal mit einer neuen ersten Messung beginnen." : `Kein Register von ${res.registers} passt auf ±0,5.`);
    }
    const rows = list.map((c) =>
      h(
        "tr",
        {},
        h("td", { class: "num" }, String(c.address)),
        h("td", { class: "num" }, fmt(c.value, c.scale < 1 ? 1 : 0)),
        h("td", { class: "num hide-narrow" }, String(c.raw)),
        h("td", { class: "num" }, c.scale === 1 ? "1" : fmt(c.scale, 1)),
        h("td", { class: "num" }, fmt(c.deviation, 1)),
        h("td", {}, c.used_by ? h("span", { class: "tag" }, this._names[c.used_by] ?? c.used_by) : h("span", { class: "muted" }, "frei")),
        h("td", {}, c.address === point.address ? h("span", { class: "tag ok" }, "aktuell") :
          h("button", { class: "plain small", onclick: () => this._assign(overrideFor(c, point)) }, "Zuordnen"))
      )
    );
    return h(
      "div",
      {},
      h("p", { class: "muted" }, res.narrowed ? `${list.length} Register passten beide Male.` : `${list.length} Treffer von ${res.registers} Registern, sortiert nach Abweichung.`),
      h("div", { class: "table-wrap" },
        h("table", {},
          h("thead", {}, h("tr", {}, h("th", { class: "num" }, "Register"), h("th", { class: "num" }, "Wert"), h("th", { class: "num hide-narrow" }, "Rohwert"), h("th", { class: "num" }, "Faktor"), h("th", { class: "num" }, "Abw."), h("th", {}, "Belegt durch"), h("th", {}, ""))),
          h("tbody", {}, rows)))
    );
  }

  async _assign(override) {
    const point = this._byKey[override.key];
    const text = override.address === null
      ? `„${point.name}“ wieder aus Register ${point.base_address} mit Faktor ${point.base_scale} lesen?`
      : `„${point.name}“ ab jetzt aus Register ${override.address}${override.scale ? ` mit Faktor ${override.scale}` : ""} lesen?`;
    if (!window.confirm(text)) return;
    try {
      this._info = await this._hass.callWS({ type: `${DOMAIN}/set_override`, ...override });
    } catch (err) {
      this._error = err?.message || String(err);
    }
    this._editing = null;
    this._render();
  }

  _compareSection() {
    const c = this._compare;
    const admin = this._isAdmin;
    const before = async () => {
      c.busy = true; this._render();
      try {
        c.before = (await this._hass.callWS({ type: `${DOMAIN}/snapshot` })).raw;
        c.at = new Date();
        c.changes = null;
      } catch (err) { c.changes = { error: err?.message || String(err) }; }
      c.busy = false; this._render();
    };
    const compare = async () => {
      c.busy = true; this._render();
      try {
        c.changes = (await this._hass.callWS({ type: `${DOMAIN}/compare`, before: c.before })).changes;
      } catch (err) { c.changes = { error: err?.message || String(err) }; }
      c.busy = false; this._render();
    };
    const body = [
      h("p", { class: "intro" }, "So findest du ein Einstellregister: „Vorher merken“, dann am Display einen Wert verstellen (etwa die Warmwasser-Hysterese von 7 auf 8 K), dann „Vergleichen“. Die Liste zeigt, welche Register sich geändert haben."),
      h("div", { class: "row" },
        h("button", { class: "solid", disabled: c.busy || !admin, onclick: before }, c.before ? "Neu merken" : "Vorher merken"),
        h("button", { class: "plain", disabled: c.busy || !admin || !c.before, onclick: compare }, "Vergleichen"),
        c.at ? h("span", { class: "muted" }, `gemerkt um ${c.at.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" })}`) : null),
    ];
    if (c.changes?.error) body.push(h("p", { class: "note" }, `Fehlgeschlagen: ${c.changes.error}`));
    else if (Array.isArray(c.changes)) {
      body.push(
        c.changes.length
          ? h("div", { class: "table-wrap" }, h("table", {},
              h("thead", {}, h("tr", {}, h("th", { class: "num" }, "Register"), h("th", { class: "num" }, "Vorher"), h("th", { class: "num" }, "Nachher"), h("th", {}, "Belegt durch"))),
              h("tbody", {}, c.changes.map((x) => h("tr", {}, h("td", { class: "num" }, String(x.address)), h("td", { class: "num" }, String(x.before)), h("td", { class: "num" }, String(x.after)), h("td", {}, x.used_by ? this._names[x.used_by] ?? x.used_by : h("span", { class: "muted" }, "frei")))))))
          : h("p", { class: "muted" }, "Kein Register hat sich geändert.")
      );
    }
    return h("section", {}, h("h2", {}, "Vorher / Nachher"), body);
  }

  _pointsSection() {
    const admin = this._isAdmin;
    const groups = [
      ["Temperaturen", (p) => p.quantity === "temperature" || p.quantity === "humidity"],
      ["Leistung und Zähler", (p) => ["power", "energy", "duration"].includes(p.quantity)],
      ["Zustand", (p) => p.space === "holding" && (p.quantity === "state" || p.kind === "software")],
      ["Einstellungen", (p) => p.quantity === "setting"],
      ["Ein- und Ausgänge", (p) => p.space === "coil"],
    ];
    const rows = [];
    for (const [title, test] of groups) {
      rows.push(h("tr", {}, h("th", { colspan: 5 }, h("b", {}, title))));
      for (const p of this._info.points.filter(test)) rows.push(...this._pointRows(p, admin));
    }
    return h(
      "section",
      {},
      h("h2", {}, "Datenpunkte"),
      h("p", { class: "intro" }, "Alle Werte, die die Integration liest, mit Register und Faktor. „Ungeprüft“ heißt: Die Adresse oder der Faktor ist an der Anlage noch nicht bestätigt. Über „Ändern“ lässt sich beides anpassen; das gilt sofort und bleibt bei Updates erhalten."),
      h("div", { class: "table-wrap" }, h("table", {},
        h("thead", {}, h("tr", {}, h("th", {}, "Datenpunkt"), h("th", { class: "num" }, "Register"), h("th", { class: "num hide-narrow" }, "Rohwert"), h("th", { class: "num" }, "Wert"), h("th", {}, ""))),
        h("tbody", {}, rows)))
    );
  }

  _pointRows(p, admin) {
    const changed = p.address !== p.base_address || Math.abs(p.scale - p.base_scale) > 1e-9;
    const raw = Array.isArray(p.raw) ? p.raw.map((r) => (r === null ? "–" : r)).join(" · ") : p.raw === null || p.raw === undefined ? "–" : p.raw ? "1" : "0";
    let value;
    const live = this._values[p.key];
    if (p.space === "coil") value = live === null ? "–" : live ? "an" : "aus";
    else if (p.kind === "enum") value = this._stateName(p.key);
    else if (p.kind === "software") value = live ?? "–";
    else value = fmt(live, p.scale < 1 || p.quantity === "temperature" ? 1 : 0);
    const tag = changed ? h("span", { class: "tag changed" }, "geändert") : !p.verified ? h("span", { class: "tag unverified" }, "ungeprüft") : null;
    const open = this._open.has(p.key);
    const info = p.note ? h("button", { class: "info", "aria-expanded": String(open), title: "Hinweis", onclick: () => { open ? this._open.delete(p.key) : this._open.add(p.key); this._render(); } }, "i") : null;
    const editable = admin && p.space === "holding";
    const edit = editable ? h("button", { class: "plain small", onclick: () => { this._editing = this._editing === p.key ? null : p.key; this._render(); } }, "Ändern") : null;
    const rows = [
      h("tr", { class: changed ? "changed" : "" },
        h("td", {}, p.name, " ", tag, " ", info, p.enabled_default ? null : h("div", { class: "notebox" }, "Entität anfangs ausgeschaltet"), open ? h("div", { class: "notebox" }, p.note) : null),
        h("td", { class: "num" }, String(p.address), p.kind === "number" && p.space === "holding" ? h("div", { class: "notebox" }, `× ${String(p.scale).replace(".", ",")}`) : null),
        h("td", { class: "num hide-narrow" }, raw),
        h("td", { class: "num" }, value),
        h("td", {}, edit)),
    ];
    if (this._editing === p.key) rows.push(this._editRow(p, changed));
    return rows;
  }

  _editRow(p, changed) {
    const address = h("input", { type: "number", min: "0", max: "65535", value: String(p.address), "aria-label": "Register" });
    const scale = h("input", { type: "number", step: "any", value: String(p.scale), "aria-label": "Faktor", disabled: p.kind !== "number" });
    const save = () => this._assign({ key: p.key, address: Number(address.value), ...(p.kind === "number" ? { scale: Number(scale.value) } : {}) });
    const reset = () => this._assign({ key: p.key, address: null, scale: null });
    return h("tr", { class: "changed" }, h("td", { colspan: 5 },
      h("div", { class: "edit" },
        h("label", {}, "Register"), address,
        p.kind === "number" ? [h("label", {}, "Faktor"), scale] : null,
        h("button", { class: "solid small", onclick: save }, "Speichern"),
        changed ? h("button", { class: "plain small", onclick: reset }, `Zurück auf Register ${p.base_address}, Faktor ${p.base_scale}`) : null,
        h("button", { class: "plain small", onclick: () => { this._editing = null; this._render(); } }, "Abbrechen"))));
  }
}

if (!customElements.get("dimplex-wpm-panel")) customElements.define("dimplex-wpm-panel", DimplexWpmPanel);
