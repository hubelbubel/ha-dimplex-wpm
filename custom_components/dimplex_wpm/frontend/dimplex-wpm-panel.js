/*
 * Dimplex Wärmepumpe – Panel in der Seitenleiste.
 *
 * ES-Modul ohne Build-Schritt und ohne Abhängigkeiten. Rechen- und Textfunktionen
 * sind als `export function` herausgelöst und in tests/test_panel.mjs getestet.
 */

const DOMAIN = "dimplex_wpm";
const REFRESH_MS = 30000;
const RETRY_MS = [1000, 2000, 5000, 10000];

/* ------------------------------------------------------------ Reine Funktionen */

/**
 * Fehlertext aus einer Antwort von `hass.callWS`. Home Assistant liefert
 * `{code, message}`, bei abgerissener Verbindung `{error: {code: 3, message}}`.
 */
export function errorText(err) {
  if (err === null || err === undefined) return "unbekannter Fehler";
  if (typeof err === "string") return err;
  const inner = err.error && typeof err.error === "object" ? err.error : err;
  if (inner.code === 3 || inner.code === "connection_lost") return "Verbindung zu Home Assistant unterbrochen";
  if (typeof inner.message === "string" && inner.message) return inner.message;
  if (typeof inner.code === "string" && inner.code) return inner.code;
  try {
    return JSON.stringify(err);
  } catch {
    return String(err);
  }
}

/** Zahl deutsch formatiert, `null` als Gedankenstrich. */
/** Ein Bit als „an“ oder „aus“. */
export function onOff(value) {
  return value ? "an" : "aus";
}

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

/**
 * Strom der Wärmepumpe fürs Anlagenbild: die Klemme, wenn eine hinterlegt ist, sonst der
 * Rechenwert des WPM mit „≈“ (er liegt im Lauf rund 20 % unter dem echten Verbrauch).
 */
export function electricText(meterW, wpmW) {
  const m = Number(meterW);
  if (meterW !== null && meterW !== undefined && meterW !== "" && Number.isFinite(m)) return `Strom ${fmtPower(m)}`;
  if (wpmW === null || wpmW === undefined || Number.isNaN(Number(wpmW))) return "Strom –";
  return Number(wpmW) > 0 ? `Strom ≈ ${fmtPower(wpmW)}` : `Strom ${fmtPower(wpmW)}`;
}

/** Leistungszahl jetzt, nur wenn beide Leistungen positiv sind. */
export function cop(heatW, electricW) {
  const heat = Number(heatW);
  const el = Number(electricW);
  if (!(heat > 0) || !(el > 0)) return null;
  return Math.round((heat / el) * 10) / 10;
}

/** Entitäts-ID zu einem Schlüssel: Datenpunkt, gerechneter Sensor oder Stromklemme (`meter_power`). */
export function entityFor(info, key) {
  if (!info || !key) return null;
  if (key === "meter_power") return info.meter?.power ?? null;
  return info.points?.find((p) => p.key === key)?.entity_id ?? info.calculated?.[key] ?? null;
}

/** Spreizung Vorlauf − Rücklauf in K oder `null`. */
export function spread(v) {
  const flow = v?.flow_temperature;
  const ret = v?.return_temperature;
  if (typeof flow !== "number" || typeof ret !== "number") return null;
  return Math.round((flow - ret) * 10) / 10;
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
      return `Im laufenden Betrieb ergeben Heizleistung und ${d.measured ? "dein Stromzähler" : "elektrische Leistung"} eine Leistungszahl von ${fmt(d.cop)}. Plausibel ist etwa 2 bis 6, also stimmt vermutlich der Faktor der Heizleistung${d.measured ? "" : " oder der elektrischen Leistung"} nicht.`;
    case "environmental_like_electric":
      return `Wärmemenge geteilt durch „Umweltenergie“ ergibt ${fmt(d.ratio, 2)}. Das ist eine typische Jahresarbeitszahl: Der Zähler misst vermutlich den Stromverbrauch.`;
    case "environmental_low_ratio":
      return `Wärmemenge geteilt durch „Umweltenergie“ ergibt nur ${fmt(d.ratio, 2)}. Das ist unplausibel.`;
    case "cooling_pump_while_heating":
      return `${name} meldet „in Betrieb“, während die Wärmepumpe heizt. Bei Software M liegt auf diesem Bit vermutlich ein anderer Ausgang. Der Mitschnitt der Ein- und Ausgänge zeigt, in welchen Lagen es an ist.`;
    case "electrical_factor":
      return `Die elektrische Leistung zeigt ${fmtPower(d.value)}, dein Stromzähler misst ${fmtPower(d.meter)}. Mit Faktor ${fmt(d.suggest, 0)} statt ${fmt(d.scale, 0)} wären es ${fmtPower(d.value_suggest)}.`;
    case "electrical_unclear":
      return `Die elektrische Leistung (Rohwert ${d.raw}) passt mit keinem Faktor zu deinem Stromzähler (${fmtPower(d.meter)}). Vielleicht misst Register 377 etwas anderes.`;
    case "software_unsupported":
      return `Softwarestand ${d.software} wird nicht unterstützt (nur J, L und M).`;
    default:
      return `${name}: ${f.code}`;
  }
}

const SITUATION_TEXT = {
  heating: "Heizen",
  off: "Pause",
  hot_water: "Warm\u00adwasser",
  defrost: "Abtauen",
  flow_monitoring: "Durch\u00adfluss",
  cooling: "Kühlen",
  pool: "Schwimm\u00adbad",
  mode_switch_delay: "Umschalten",
  locked: "Gesperrt",
};
const SITUATION_ORDER = ["heating", "off", "hot_water", "defrost", "flow_monitoring", "cooling", "pool"];

/** Name einer Lage im Mitschnitt: Status, bei „Gesperrt“ mit dem Grund. */
export function situationLabel(situation, lockNames = {}) {
  if (SITUATION_TEXT[situation]) return SITUATION_TEXT[situation];
  if (situation.startsWith("locked_")) {
    const lock = situation.slice(7);
    return `Sperre ${lockNames[lock] ?? lock}`;
  }
  if (situation.startsWith("status_")) return `Status ${situation.slice(7)}`;
  return situation;
}

/** Spalten des Mitschnitts: Betriebsarten in fester Reihenfolge, Sperren und Rest nach Dauer. */
export function situationOrder(seconds = {}) {
  const keys = Object.keys(seconds).filter((k) => seconds[k] > 0);
  const fixed = SITUATION_ORDER.filter((k) => keys.includes(k));
  const rest = keys.filter((k) => !SITUATION_ORDER.includes(k)).sort((a, b) => seconds[b] - seconds[a]);
  return [...fixed, ...rest];
}

/** Anteil als ganze Prozent; sehr wenig als „<1“, unbekannt als „–“. */
export function sharePercent(share) {
  if (share === null || share === undefined) return "–";
  if (share <= 0) return "0";
  if (share < 0.01) return "<1";
  return String(Math.round(share * 100));
}

/** Dauer kurz: unter einer Stunde in Minuten, sonst in Stunden. */
export function fmtDuration(seconds) {
  if (!seconds) return "0 min";
  if (seconds < 3600) return `${Math.max(1, Math.round(seconds / 60))} min`;
  return fmt(seconds / 3600, 1, "h");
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

/* ---------------------------------------------------------- Einstellungen */

/** Gruppen im Reiter Einstellungen, in dieser Reihenfolge. */
export const SETTING_GROUPS = [
  { title: "Warmwasser", keys: ["hot_water_target", "hot_water_hysteresis", "hot_water_maximum", "hot_water_minimum"] },
  { title: "Heizung", keys: ["parallel_shift", "heating_curve_end", "heating_hysteresis", "room_target_temperature", "fixed_target_temperature"] },
  { title: "Betrieb", keys: ["operating_mode", "smart_grid", "external_lock"] },
  { title: "Party und Urlaub", keys: ["party_hours", "vacation_days"] },
];

/** Was eine Einstellung bewirkt. `hub`: wird oft von einer Regelung wie dem Energy Hub gestellt. */
export const SETTING_HELP = {
  hot_water_target: {
    text: "Auf diese Temperatur lädt die Wärmepumpe das Warmwasser im Normalbetrieb. Jedes Grad mehr kostet etwas Effizienz; 45 bis 50 °C reichen meist.",
  },
  hot_water_hysteresis: {
    text: "So weit darf das Warmwasser unter den Sollwert fallen, bevor nachgeladen wird. Bei 7 K und 50 °C Soll startet die Wärmepumpe bei 43 °C. Größer heißt seltener, aber länger laden.",
    hub: "Der Energy Hub senkt die Hysterese nachmittags kurz, um mit PV-Strom nachzuladen, und stellt sie danach zurück.",
  },
  hot_water_maximum: {
    text: "Ziel beim verstärkten Betrieb (Smart Grid grün): So weit lädt die Wärmepumpe das Warmwasser, wenn Strom übrig ist. Darf nicht unter dem Sollwert liegen.",
  },
  hot_water_minimum: {
    text: "Ziel im abgesenkten Betrieb (Smart Grid rot). Darf nicht über dem Sollwert liegen.",
  },
  parallel_shift: {
    text: "Verschiebt die ganze Heizkurve nach oben oder unten. +1 K heißt etwa 1 K wärmeres Heizwasser bei jeder Außentemperatur. Gut, wenn es überall gleich zu kalt oder zu warm ist.",
    hub: "Wählt der Energy Hub die Parallelverschiebung als Eingriff, stellt er sie beim Anheben selbst und danach zurück.",
  },
  heating_curve_end: {
    text: "Rücklauftemperatur bei −20 °C draußen. Bestimmt, wie steil die Heizkurve ist: höher heißt mehr Wärme an kalten Tagen. Kleine Schritte (1 bis 2 °C) und ein paar Tage abwarten.",
  },
  heating_hysteresis: {
    text: "So weit darf der Rücklauf um den Sollwert schwanken, bevor die Wärmepumpe startet oder stoppt. Größer heißt weniger Starts, aber stärkere Schwankung.",
  },
  room_target_temperature: {
    text: "Nur wirksam mit Raumregelung über einen Raumfühler. Ohne Raumfühler ändert der Wert nichts.",
  },
  fixed_target_temperature: {
    text: "Nur wirksam, wenn der Heizkreis am WPM auf Festwert statt Heizkurve steht.",
  },
  operating_mode: {
    text: "Sommer: nur Warmwasser. Winter: Heizung und Warmwasser. Urlaub und Party nutzen die Tage bzw. Stunden unten. 2. Wärmeerzeuger heizt ohne Wärmepumpe. Kühlen nur bei Geräten mit Kühlfunktion.",
  },
  smart_grid: {
    text: "Gelb: normal. Grün: verstärkt (Warmwasser bis zum Maximum, Heizung angehoben). Dunkelgrün: noch stärker. Rot: abgesenkt. „Hardware-Eingang“ heißt, die Kontakte am WPM entscheiden. Nach einem Stromausfall steht der WPM wieder auf Hardware-Eingang.",
    hub: "Der Energy Hub stellt Smart Grid nach PV-Überschuss. Eine Änderung hier überschreibt er beim nächsten Durchlauf wieder.",
  },
  external_lock: {
    text: "Wirkt wie der Kontakt „Sperre extern“. Was die Sperre bewirkt (etwa Frostschutz oder nur Warmwasser), wird am WPM eingestellt.",
  },
  party_hours: { text: "So viele Stunden läuft die Heizung ohne Absenkung (Betriebsmodus Party)." },
  vacation_days: { text: "So viele Tage heizt die Wärmepumpe abgesenkt (Betriebsmodus Urlaub)." },
};

/** Einheit eines Einstellwerts für Anzeige und Rückfrage. */
export function settingUnit(key) {
  if (["parallel_shift", "heating_hysteresis", "hot_water_hysteresis"].includes(key)) return "K";
  if (key === "party_hours") return "h";
  if (key === "vacation_days") return "d";
  return "°C";
}

/** Neuer Wert nach einem Schritt nach oben (+1) oder unten (−1), innerhalb der Grenzen. */
export function stepValue(point, value, dir) {
  const step = point.step || 1;
  const base = value !== null && value !== undefined && value !== "" && Number.isFinite(Number(value)) ? Number(value) : point.min;
  const next = Math.round((base + dir * step) / step) * step;
  return Math.round(Math.min(point.max, Math.max(point.min, next)) * 1000) / 1000;
}

/** Text der Rückfrage vor dem Schreiben. */
export function confirmText(name, from, to, unit = "") {
  const f = typeof from === "number" ? fmt(from, Number.isInteger(from) ? 0 : 1, unit) : from ?? "–";
  const t = typeof to === "number" ? fmt(to, Number.isInteger(to) ? 0 : 1, unit) : to;
  return `${name} von ${f} auf ${t} ändern?`;
}

/** Kurzer Tag für Tabellen: „Mi 9.12.“ */
export function dayLabel(day) {
  const d = new Date(`${day}T12:00:00`);
  if (Number.isNaN(d.getTime())) return String(day ?? "–");
  const weekday = d.toLocaleDateString("de-DE", { weekday: "short" }).replace(".", "");
  return `${weekday} ${d.getDate()}.${d.getMonth() + 1}.`;
}

/* ---------------------------------------------------------- Export für KI */

/** Fragen, mit denen man den Export einer KI gibt. */
export const AI_QUESTIONS = [
  "Wie verbessere ich die Arbeitszahl, ohne dass es in den Räumen kälter wird?",
  "Taktet die Wärmepumpe zu oft? Welche Hysterese schlägst du vor?",
  "Ist die Heizkurve zu hoch? Wie weit kann ich Heizkurvenendpunkt oder Parallelverschiebung senken?",
  "Wie stelle ich das Warmwasser sparsam ein (Soll, Hysterese, Maximum bei PV-Überschuss)?",
  "Passt die Spreizung, oder läuft zu viel oder zu wenig Wasser durch die Heizung?",
];

/** Umfang des Exports, etwa „6.200 Wörter, 48 kB“. */
export function exportSize(summary) {
  if (!summary) return "–";
  return `${fmt(summary.words, 0)} Wörter, ${fmt(summary.characters / 1000, 0)} kB`;
}

/** Was dem Export noch fehlt, damit die KI gute Vorschläge machen kann. */
export function exportHints(summary, nowSec = Date.now() / 1000) {
  if (!summary) return [];
  const out = [];
  if (!summary.notes) out.push("Beschreibe deine Anlage unter Konfigurieren (Heizkörper oder Fußbodenheizung, Wohnfläche, Baujahr, Speicher, Kamin). Sonst muss die KI raten.");
  if (!summary.rooms) out.push("Hinterlege unter Konfigurieren Raumtemperaturen. Erst damit sieht die KI, ob die Heizkurve tiefer darf, ohne dass es zu kalt wird.");
  const days = summary.since ? (nowSec - summary.since) / 86400 : 0;
  if (days < 3) out.push(`Das Protokoll läuft erst seit ${days < 1 ? "heute" : `${Math.floor(days)} Tagen`}. Für belastbare Vorschläge besser eine Woche sammeln.`);
  return out;
}

/** Dateiname zum Herunterladen, ohne Zeichen, die Dateisysteme nicht mögen. */
export function safeFilename(name) {
  const clean = String(name || "waermepumpe.md").replace(/[^A-Za-z0-9._-]+/g, "-");
  return clean.endsWith(".md") ? clean : `${clean}.md`;
}

/* ---------------------------------------------------------- Effizienz */

const DAY_MS = 86400000;
const PERIOD_KEYS = { 1: "performance_factor_today", 7: "performance_factor_7_days", 30: "performance_factor_30_days" };

function toMs(t) {
  if (typeof t === "number") return t > 1e12 ? t : t * 1000;
  return Date.parse(t);
}

/**
 * Tageswerte aus der Statistik (period "day", type "change").
 * `ids`: { heat, dhw, counter, meter? } → Statistik-IDs. Mit eigenem Stromzähler (`meter`)
 * rechnet die Arbeitszahl mit ihm, sonst mit dem Zähler „Umweltenergie“ (`counter`).
 */
export function dailyRows(stats, ids) {
  const useMeter = Boolean(ids.meter);
  const days = new Map();
  for (const [field, id] of Object.entries(ids)) {
    if (!id) continue;
    for (const row of stats?.[id] ?? []) {
      const day = toMs(row.start);
      const entry = days.get(day) ?? { day, heat: 0, dhw: 0, counter: 0, meter: 0 };
      entry[field] += Math.max(0, Number(row.change) || 0);
      days.set(day, entry);
    }
  }
  return [...days.values()]
    .sort((a, b) => a.day - b.day)
    .map((r) => {
      const el = useMeter ? r.meter : r.counter;
      return { ...r, ratio: el > 0 ? Math.round(((r.heat + r.dhw) / el) * 100) / 100 : null };
    });
}

/** Summe der letzten `n` Tage (inklusive heute) mit Arbeitszahl (mit Stromzähler, wenn `useMeter`). */
export function periodSum(rows, n, now = Date.now(), useMeter = false) {
  const from = new Date(now);
  from.setHours(0, 0, 0, 0);
  const start = from.getTime() - (n - 1) * DAY_MS;
  const sel = rows.filter((r) => r.day >= start);
  const sum = (f) => sel.reduce((s, r) => s + (r[f] ?? 0), 0);
  const heat = sum("heat");
  const dhw = sum("dhw");
  const counter = sum("counter");
  const meter = sum("meter");
  const el = useMeter ? meter : counter;
  return { heat, dhw, counter, meter, electric: el, ratio: el > 0 ? Math.round(((heat + dhw) / el) * 100) / 100 : null, days: sel.length };
}

/**
 * Vergleicht den Zähler „Umweltenergie“ Tag für Tag mit dem eigenen Stromzähler.
 * Ab 3 Tagen mit mindestens 2 kWh: Liegt der Median des Verhältnisses zwischen 0,85 und 1,15,
 * misst das Register den Stromverbrauch (`electric`), sonst etwas anderes (`other`).
 */
export function compareCounter(rows) {
  const ratios = rows.filter((r) => r.meter >= 2 && r.counter > 0).map((r) => r.counter / r.meter).sort((a, b) => a - b);
  if (ratios.length < 3) return { days: ratios.length, median: null, verdict: null };
  const mid = Math.floor(ratios.length / 2);
  const median = ratios.length % 2 ? ratios[mid] : (ratios[mid - 1] + ratios[mid]) / 2;
  const rounded = Math.round(median * 100) / 100;
  return { days: ratios.length, median: rounded, verdict: rounded >= 0.85 && rounded <= 1.15 ? "electric" : "other" };
}

/** Verlauf eines Ein/Aus-Sensors → Starts und Laufzeit (h) im Zeitraum. */
export function runStats(states, start, end) {
  let starts = 0;
  let onMs = 0;
  let prevOn = null;
  let since = start;
  for (const s of states ?? []) {
    const t = Math.min(end, Math.max(start, toMs(s.lu ?? s.last_changed ?? s.lc)));
    const on = (s.s ?? s.state) === "on";
    if (prevOn === true) onMs += t - since;
    if (on && prevOn === false) starts += 1;
    prevOn = on;
    since = t;
  }
  if (prevOn === true) onMs += end - since;
  return { starts, hours: Math.round((onMs / 3600000) * 10) / 10 };
}

/** Verlauf eines Zahlensensors → Punkte [ms, Wert] ohne ungültige Werte. */
export function seriesPoints(states) {
  return (states ?? [])
    .map((s) => [toMs(s.lu ?? s.last_changed), Number(s.s ?? s.state)])
    .filter(([t, v]) => Number.isFinite(t) && Number.isFinite(v));
}

/** Obere Achsgrenze, aufgerundet auf 10, 20, 50, 100 … */
export function niceMax(value) {
  const exp = 10 ** Math.floor(Math.log10(Math.max(value, 1)));
  for (const f of [1, 2, 2.5, 5, 10]) if (value <= f * exp) return f * exp;
  return 10 * exp;
}

/** SVG-Pfad als Treppe (Werte gelten bis zur nächsten Änderung), bis `end`. */
export function stepPath(points, x, y, end) {
  let d = "";
  points.forEach(([t, v], i) => {
    d += i === 0 ? `M${x(t).toFixed(1)} ${y(v).toFixed(1)}` : ` H${x(t).toFixed(1)} V${y(v).toFixed(1)}`;
  });
  if (points.length) d += ` H${x(end).toFixed(1)}`;
  return d;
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
h3 { margin: 16px 0 8px; font-size: 14px; font-weight: 500; }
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
/* Drehung auf eigener Gruppe: die CSS-Animation ersetzt sonst das translate der Lage. */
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

table.bits th.sit { min-width: 4.2em; line-height: 1.25; padding-left: 4px; padding-right: 4px; }
table.bits th.sit small { display: block; font-size: 11px; }
table.bits td.share { min-width: 3em; padding-left: 4px; padding-right: 6px; }
table.bits .bit { position: sticky; left: 0; z-index: 1; background: var(--surface); width: 8.5em; min-width: 8.5em; }
table.bits td.bit b { display: block; font-weight: 500; }
table.bits td.bit small { display: block; color: var(--ink-2); font-size: 12px; line-height: 1.3; }
.only-narrow { display: none; }

.settings { display: grid; gap: 4px; }
.setting { padding: 12px 0; border-top: 1px solid var(--rule); }
.setting:first-child { border-top: 0; padding-top: 2px; }
.set-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
.set-name { font-size: 15px; font-weight: 500; }
.set-value { font-size: 20px; font-weight: 500; white-space: nowrap; font-variant-numeric: tabular-nums; }
.small-text { font-size: 12px; margin: 2px 0 0; }
.help { margin: 8px 0 0; padding: 8px 10px; border-radius: 8px; background: color-mix(in srgb, var(--accent) 7%, transparent); font-size: 14px; max-width: 46em; }
.help .hub { color: var(--ink-2); }
.stepper { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 8px; }
.stepper input { width: 5.5em; text-align: center; }
.round { width: 36px; height: 36px; padding: 0; border-radius: 50%; font-size: 18px; line-height: 1; }
.seg { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
.seg button { padding: 7px 12px; border: 1px solid var(--rule); border-radius: 999px; background: transparent; cursor: pointer; font-size: 14px; }
.seg button.on { background: var(--ink); color: var(--surface); border-color: var(--ink); opacity: 1; }
.seg button:disabled:not(.on) { opacity: 0.45; cursor: default; }
dialog.confirm { border: 0; border-radius: var(--radius); padding: 20px; max-width: min(420px, 92vw); background: var(--surface); color: var(--ink); box-shadow: 0 10px 40px rgba(0,0,0,0.25); }
dialog.confirm::backdrop { background: rgba(0, 0, 0, 0.35); }
dialog.confirm h2 { font-size: 18px; font-weight: 400; line-height: 1.35; }
.row.end { justify-content: flex-end; margin-bottom: 0; }
.changes { list-style: none; margin: 0; padding: 0; font-size: 14px; }
.changes li { display: flex; gap: 12px; padding: 7px 0; border-top: 1px solid var(--rule); }
.changes li:first-child { border-top: 0; }
.changes .when { color: var(--ink-2); flex: none; font-variant-numeric: tabular-nums; }
.chart { width: 100%; height: auto; display: block; }
.chart .grid { stroke: var(--rule); stroke-width: 1; }
.chart .tick { fill: var(--ink-2); font-size: 11px; font-variant-numeric: tabular-nums; }
.chart .line { fill: none; stroke-width: 2; }
.chart .band { fill: color-mix(in srgb, var(--c-ok) 14%, transparent); }
.chart .ratio { fill: none; stroke: var(--ink); stroke-width: 1.5; }
.chart .ratio-dot { fill: var(--surface); stroke: var(--ink); stroke-width: 1.5; }
.legend { display: flex; flex-wrap: wrap; gap: 4px 16px; margin-top: 6px; color: var(--ink-2); font-size: 13px; }
.legend i { display: inline-block; width: 12px; height: 12px; border-radius: 3px; margin-right: 6px; vertical-align: -1px; }
.legend i.dot { border-radius: 50%; border: 1.5px solid var(--ink); background: var(--surface); }
.legend i.bandkey { background: color-mix(in srgb, var(--c-ok) 22%, transparent); }

.link { cursor: pointer; }
svg text.link:hover, svg rect.link:hover { opacity: 0.75; }
.pill.link:hover { filter: brightness(0.95); }
dl.facts div.link:hover dd, span.link:hover { text-decoration: underline; text-underline-offset: 3px; }
.link:focus-visible { outline: 2px solid var(--c-flow); outline-offset: 2px; border-radius: 4px; }
pre.export { margin: 0; max-height: 55vh; overflow: auto; padding: 12px; border-radius: 8px; background: color-mix(in srgb, var(--ink) 5%, transparent);
  font: 12px/1.45 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; white-space: pre-wrap; overflow-wrap: anywhere; }
pre.export + p { margin-top: 8px; }
table.days th small { display: block; font-size: 11px; }
table.days td { white-space: nowrap; }
table.days th, table.days td { padding-left: 3px; padding-right: 3px; }
table.days th:first-child, table.days td:first-child { padding-left: 0; }
ul.questions { margin: 0 0 8px; padding-left: 20px; font-size: 14px; }
ul.questions li { margin: 4px 0; }

@media (max-width: 600px) {
  main { padding: 14px 10px 48px; }
  section { padding: 14px; }
  .headline { font-size: 23px; }
  .facts { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
  .facts dd { font-size: 17px; }
  .hide-narrow { display: none; }
  .bar .tabs button { padding: 8px 6px 9px; font-size: 14px; }
  .set-value { font-size: 17px; }
  .only-narrow { display: block; }
  table.bits .bit { width: 7em; min-width: 7em; }
  table.bits th.sit { min-width: 3.4em; }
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
    this._drafts = {};
    this._confirm = null;
    this._changes = null;
    this._eff = null;
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    this.toggleAttribute("dark", Boolean(hass?.themes?.darkMode));
    if (!this._built) this._build();
    if (this._menu) this._menu.hass = hass;
    if (first) {
      this._load();
      hass.connection?.addEventListener?.("ready", () => this._load());
    } else if (!this._info && !this._loading && !this._retry) {
      this._load(); // nach einem Fehler beim Start: sobald HA wieder etwas schickt
    }
    // Nur neu zeichnen, wenn sich ein Wert der Wärmepumpe geändert hat; auf der
    // Diagnose-Seite gar nicht, damit Eingaben nicht verloren gehen.
    const sig = this._signature();
    if (sig !== this._lastSig && this._tab !== "diagnose" && !this._confirm && !this._editingInput()) {
      this._lastSig = sig;
      this._queue();
    }
  }

  _editingInput() {
    const active = this.shadowRoot.activeElement;
    return Boolean(active && ["INPUT", "SELECT"].includes(active.tagName));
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
    this._onVisible = () => { if (document.visibilityState === "visible") this._load(); };
    document.addEventListener("visibilitychange", this._onVisible);
    if (this._hass && !this._info) this._load();
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    clearTimeout(this._retry);
    this._retry = null;
    document.removeEventListener("visibilitychange", this._onVisible);
  }

  get _isAdmin() {
    return Boolean(this._hass?.user?.is_admin);
  }

  async _load() {
    if (!this._hass || this._loading) return;
    clearTimeout(this._retry);
    this._retry = null;
    this._loading = true;
    try {
      this._info = await this._hass.callWS({ type: `${DOMAIN}/info` });
      this._error = null;
      this._fails = 0;
    } catch (err) {
      this._error = errorText(err);
      // Nach dem Zurückkehren in die App ist die Verbindung oft kurz weg: bald neu
      // versuchen statt erst in 30 s. Der Fehler erscheint erst nach mehreren Versuchen.
      this._fails = (this._fails || 0) + 1;
      if (this.isConnected) {
        this._retry = setTimeout(() => { this._retry = null; this._load(); }, RETRY_MS[Math.min(this._fails, RETRY_MS.length) - 1]);
      }
    } finally {
      this._loading = false;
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
    for (const [id, label] of [["overview", "Übersicht"], ["settings", "Einstellungen"], ["efficiency", "Effizienz"], ["diagnose", "Diagnose"], ["ai", "KI"]]) {
      const b = h("button", { role: "tab", onclick: () => this._setTab(id) }, label);
      this._tabs[id] = b;
      tabs.append(b);
    }
    this._main = h("main");
    this.shadowRoot.append(style, h("div", { class: "bar" }, this._menu, h("h1", {}, "Wärmepumpe"), tabs), this._main);
  }

  _setTab(id) {
    this._tab = id;
    this._flash = null;
    this._render();
  }

  /* ---------------------------------------------------------- Darstellung */

  _render() {
    if (!this._main) return;
    for (const [id, b] of Object.entries(this._tabs)) b.setAttribute("aria-selected", String(id === this._tab));
    // Erst neu aufbauen, dann in einem Schritt tauschen. Würde <main> vorher geleert,
    // erzwingt das Messen der Breite ein Layout mit leerer Seite, und der Browser
    // springt nach oben.
    const main = document.createDocumentFragment();
    this._renderInto(main);
    this._main.replaceChildren(main);
  }

  _renderInto(main) {
    if (!this._info) {
      const text = this._error && this._fails > 2 ? `Die Integration antwortet nicht: ${this._error}` : "Die Wärmepumpe wird geladen.";
      main.append(h("section", {}, h("p", { class: "detail" }, text)));
      return;
    }
    const info = this._info;
    this._values = currentValues(info.points, this._hass?.states);
    this._byKey = Object.fromEntries(info.points.map((p) => [p.key, p]));
    this._names = Object.fromEntries(info.points.map((p) => [p.key, p.name]));
    this._stateNames = Object.fromEntries(info.points.filter((p) => p.state_names).map((p) => [p.key, p.state_names]));
    if (this._tab === "diagnose") this._renderDiagnose(main);
    else if (this._tab === "settings") this._renderSettings(main);
    else if (this._tab === "efficiency") this._renderEfficiency(main);
    else if (this._tab === "ai") this._renderAi(main);
    else this._renderOverview(main);
  }

  /** Öffnet den Dialog von Home Assistant mit Verlauf der Entität zu `key`. */
  _more(key) {
    const entityId = entityFor(this._info, key);
    if (!entityId) return;
    this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true }));
  }

  /** Antippbar, wenn es zu `key` eine Entität gibt. */
  _linkAttrs(key, attrs = {}) {
    if (!entityFor(this._info, key)) return attrs;
    return {
      ...attrs,
      class: `${attrs.class ?? ""} link`.trim(),
      role: "button",
      tabindex: "0",
      title: "Verlauf anzeigen",
      onclick: () => this._more(key),
      onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); this._more(key); } },
    };
  }

  _fact(label, value, small, key) {
    return h("div", this._linkAttrs(key), h("dt", {}, label), h("dd", {}, value, small ? h("small", {}, small) : null));
  }

  /** Klicks im Anlagenbild: Elemente mit `data-key` öffnen den Verlauf. */
  _schemaClicks(el) {
    el.addEventListener("click", (e) => {
      const key = e.target.closest?.("[data-key]")?.dataset.key;
      if (key) this._more(key);
    });
    return el;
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
      h("span", this._linkAttrs("compressor_1", { class: `pill ${running ? "run" : ""}` }), running ? "Verdichter läuft" : "Verdichter steht"),
      h("span", this._linkAttrs("operating_mode", { class: "pill" }), `Modus ${this._stateName("operating_mode")}`),
      h("span", this._linkAttrs("smart_grid", { class: "pill" }), `Smart Grid: ${this._stateName("smart_grid")}`),
      v.fault && v.fault !== "none" ? h("span", this._linkAttrs("fault", { class: "pill warn" }), this._stateName("fault")) : null,
      v.flange_heater_e9 ? h("span", this._linkAttrs("flange_heater_e9", { class: "pill warn" }), "Heizstab an") : null,
      v.second_heat_generator ? h("span", this._linkAttrs("second_heat_generator", { class: "pill warn" }), "2. Wärmeerzeuger an") : null
    );
    const top = h(
      "section",
      {},
      h("p", { class: "headline", role: "status" }, head.text),
      head.detail ? h("p", { class: "detail" }, head.detail) : null,
      pills,
      this._notes()
    );
    main.append(top, h("section", {}, h("h2", {}, "Anlage"), this._schemaClicks(this._schema(v, running)),
      h("p", { class: "muted small-text" }, "Werte antippen für den Verlauf.")), this._facts(v));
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
    const t = (x, y, text, cls = "", anchor = "middle", key = null) => this._svgText(x, y, text, cls, anchor, key);
    const temp = (key) => fmt(v[key], 1, "°C");
    const pipe = (d, color) => [svg("path", { d, class: "pipe", stroke: color }), svg("path", { d, class: "flow" })];
    const regen = this._byKey.regenerative_temperature;
    const regenWeird = regen && !regen.verified && (v.regenerative_temperature === 0 || v.regenerative_temperature === null);
    const box = (x, y, w, hh, key = null) => this._svgBox(x, y, w, hh, key);
    const dhw = v.status === "hot_water";
    const flowColor = "var(--c-flow)";
    const g = svg(
      "svg",
      { viewBox: `0 0 ${W} ${H}`, class: `schema ${running ? "on" : ""}`, role: "img", "aria-label": "Anlagenbild" },
      // Außenluft
      box(10, 90, 150, 120, "outdoor_temperature"),
      svg("g", { transform: "translate(85 130)" },
        svg("g", { class: "fan" },
        svg("circle", { cx: 0, cy: 0, r: 16, fill: "none", stroke: "var(--c-air)", "stroke-width": 2 }),
        svg("path", { d: "M0 -14 Q6 -6 0 0 Q-6 -6 0 -14 M14 0 Q6 6 0 0 Q6 -6 14 0 M0 14 Q-6 6 0 0 Q6 6 0 14 M-14 0 Q-6 -6 0 0 Q-6 6 -14 0", fill: "var(--c-air)" }))),
      t(85, 172, "Außenluft", "cap"),
      t(85, 196, temp("outdoor_temperature"), "val", "middle", "outdoor_temperature"),
      // Wärmepumpe
      box(230, 70, 170, 160, "compressor_1"),
      t(315, 98, "Wärmepumpe", "cap"),
      t(315, 132, running ? "Verdichter an" : "Verdichter aus", "val", "middle", "compressor_1"),
      t(315, 160, `Wärme ${fmtPower(v.heating_power)}`, "cap", "middle", "heating_power"),
      t(315, 180, electricText(this._meterW(), v.electrical_power), "cap", "middle", this._meterW() === null ? "electrical_power" : "meter_power"),
      t(315, 210, this._stateName("status"), "cap", "middle", "status"),
      ...pipe("M160 150 L230 150", "var(--c-air)"),
      // Heizung
      box(500, 14, 250, 92),
      t(625, 36, spread(v) === null ? "Heizung" : `Heizung · Spreizung ${fmt(spread(v), 1)} K`, "cap", "middle", spread(v) === null ? null : "temperature_spread"),
      t(560, 70, temp("flow_temperature"), "val", "middle", "flow_temperature"),
      t(560, 90, "Vorlauf", "cap", "middle", "flow_temperature"),
      t(690, 70, temp("return_temperature"), "val", "middle", "return_temperature"),
      t(690, 90, `Rücklauf, Soll ${fmt(v.return_target_temperature, 1)}`, "cap", "middle", "return_target_temperature"),
      ...pipe(`M400 ${dhw ? 140 : 110} C450 ${dhw ? 140 : 110} 450 60 500 60`, dhw ? "var(--rule)" : flowColor),
      // Warmwasser
      box(500, 118, 250, 76, "hot_water_temperature"),
      t(625, 140, "Warmwasser", "cap"),
      t(570, 174, temp("hot_water_temperature"), "val"),
      t(690, 166, `Soll ${fmt(v.hot_water_target_current, 1)} °C`, "cap", "middle", "hot_water_target_current"),
      t(690, 184, `Hysterese ${fmt(v.hot_water_hysteresis, 0)} K`, "cap", "middle", "hot_water_hysteresis"),
      ...pipe("M400 160 L500 160", dhw ? "var(--c-dhw)" : "var(--rule)"),
      // Regenerativspeicher (Kamin)
      box(500, 206, 250, 80, "regenerative_temperature"),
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
    const t = (x, y, text, cls = "", anchor = "middle", key = null) => this._svgText(x, y, text, cls, anchor, key);
    const temp = (key) => fmt(v[key], 1, "°C");
    const box = (x, y, w, hh, key = null) => this._svgBox(x, y, w, hh, key);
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
      box(10, 30, 120, 110, "outdoor_temperature"),
      svg("g", { transform: "translate(70 62)" },
        svg("g", { class: "fan" },
        svg("circle", { cx: 0, cy: 0, r: 15, fill: "none", stroke: "var(--c-air)", "stroke-width": 2 }),
        svg("path", { d: "M0 -13 Q6 -6 0 0 Q-6 -6 0 -13 M13 0 Q6 6 0 0 Q6 -6 13 0 M0 13 Q-6 6 0 0 Q6 6 0 13 M-13 0 Q-6 -6 0 0 Q-6 6 -13 0", fill: "var(--c-air)" }))),
      t(70, 100, "Außenluft", "cap"),
      t(70, 124, temp("outdoor_temperature"), "val", "middle", "outdoor_temperature"),
      ...pipe("M130 85 L170 85", "var(--c-air)"),
      box(170, 10, 160, 150, "compressor_1"),
      t(250, 34, "Wärmepumpe", "cap"),
      t(250, 66, running ? "Verdichter an" : "Verdichter aus", "val", "middle", "compressor_1"),
      t(250, 94, `Wärme ${fmtPower(v.heating_power)}`, "cap", "middle", "heating_power"),
      t(250, 114, electricText(this._meterW(), v.electrical_power), "cap", "middle", this._meterW() === null ? "electrical_power" : "meter_power"),
      t(250, 142, this._stateName("status"), "cap", "middle", "status"),
      box(10, 178, 320, 84),
      t(26, 200, "Heizung", "cap", "start"),
      spread(v) === null ? null : t(314, 200, `Spreizung ${fmt(spread(v), 1)} K`, "cap", "end", "temperature_spread"),
      t(26, 236, temp("flow_temperature"), "val", "start", "flow_temperature"),
      t(26, 254, "Vorlauf", "cap", "start", "flow_temperature"),
      t(314, 236, temp("return_temperature"), "val", "end", "return_temperature"),
      t(314, 254, `Rücklauf · Soll ${fmt(v.return_target_temperature, 1)}`, "cap", "end", "return_target_temperature"),
      box(10, 278, 320, 84, "hot_water_temperature"),
      t(26, 300, "Warmwasser", "cap", "start"),
      t(26, 340, temp("hot_water_temperature"), "val", "start"),
      t(314, 330, `Soll ${fmt(v.hot_water_target_current, 1)} °C`, "cap", "end", "hot_water_target_current"),
      t(314, 350, `Hysterese ${fmt(v.hot_water_hysteresis, 0)} K`, "cap", "end", "hot_water_hysteresis"),
      box(10, 378, 320, 84, "regenerative_temperature"),
      t(26, 400, "Speicher regenerativ (Kamin)", "cap", "start"),
      t(26, 438, regenWeird ? "Adresse prüfen" : temp("regenerative_temperature"), "val", "start"),
      regenOn ? t(314, 438, "liefert gerade die Wärme", "cap", "end") : regenWeird ? t(314, 438, "zeigt 0 °C, siehe Diagnose", "cap", "end") : null
    );
  }

  _svgText(x, y, text, cls, anchor, key) {
    const link = key && entityFor(this._info, key);
    return svg("text", { x, y, class: link ? `${cls} link` : cls, "text-anchor": anchor, "data-key": link ? key : null }, text);
  }

  _svgBox(x, y, w, hh, key) {
    const link = key && entityFor(this._info, key);
    return svg("rect", { x, y, width: w, height: hh, rx: 12, class: link ? "box link" : "box", "data-key": link ? key : null });
  }

  /** Leistung der Stromklemme in W oder null (kW wird umgerechnet). */
  _meterW() {
    const id = this._info?.meter?.power;
    const st = id ? this._hass?.states?.[id] : null;
    const value = st ? Number(st.state) : NaN;
    if (!Number.isFinite(value)) return null;
    return st.attributes?.unit_of_measurement === "kW" ? value * 1000 : value;
  }

  _facts(v) {
    const fact = (label, value, small, key) => this._fact(label, value, small, key);
    const now = this._info.cop_now ?? {};
    const c = typeof now.value === "number" ? now.value : null;
    const measured = now.source === "meter";
    const copNote = c !== null
      ? (c < 1 || c > 7 ? "unplausibel, siehe Diagnose" : measured ? "Wärme (WPM) ÷ gemessener Strom" : "Wärme ÷ Strom, beides vom WPM geschätzt")
      : v.compressor_1 ? "erst nach 10 min Lauf" : "nur bei laufendem Verdichter";
    const heatTotal = (v.heat_energy_heating ?? 0) + (v.heat_energy_hot_water ?? 0);
    const op = this._info.operation ?? {};
    const today = (op.days ?? []).find((d) => d.day === op.today);
    const yesterday = (op.days ?? []).filter((d) => d.day < op.today).slice(-1)[0];
    return h(
      "section",
      {},
      h("h2", {}, "Kennwerte"),
      h(
        "dl",
        { class: "facts" },
        fact("Sperre", this._stateName("lock"), null, "lock"),
        fact("Störung", this._stateName("fault"), null, "fault"),
        fact("Leistungszahl jetzt", c === null ? "–" : fmt(c, 1), copNote, "coefficient_of_performance"),
        fact("Spreizung", fmt(spread(v), 1, "K"),
          today?.spread_heating != null ? `Vorlauf − Rücklauf, heute im Heizbetrieb Ø ${fmt(today.spread_heating, 1)} K` : "Vorlauf − Rücklauf", "temperature_spread"),
        fact("Starts heute", today ? String(today.starts) : "–",
          [today?.minutes_per_start != null ? `Ø ${fmt(today.minutes_per_start, 0)} min je Lauf` : null,
            yesterday ? `gestern ${yesterday.starts}` : null].filter(Boolean).join(" · ") || null, "compressor_starts_today"),
        fact("Letzter Lauf", op.last_run ? fmt(op.last_run.minutes, 0, "min") : "–",
          op.running_minutes != null ? `läuft gerade seit ${fmt(op.running_minutes, 0)} min` : op.last_pause != null ? `Pause davor ${fmt(op.last_pause, 0)} min` : null, "last_run_time"),
        fact("Wärmemenge Heizen", fmt(v.heat_energy_heating, 0, "kWh"), null, "heat_energy_heating"),
        fact("Wärmemenge Warmwasser", fmt(v.heat_energy_hot_water, 0, "kWh"), null, "heat_energy_hot_water"),
        fact("Stromverbrauch gesamt", fmt(v.environmental_energy, 0, "kWh"),
          v.environmental_energy ? `Jahresarbeitszahl seit Einbau ${fmt(heatTotal / v.environmental_energy, 2)}, laut WPM (beides gerechnet)` : null, "environmental_energy"),
        fact("Verdichter", fmt(v.runtime_compressor_1, 0, "h"), "Laufzeit gesamt", "runtime_compressor_1"),
        fact("Parallelverschiebung", fmt(v.parallel_shift, 0, "K"), null, "parallel_shift"),
        fact("Warmwasser-Soll", fmt(v.hot_water_target, 0, "°C"), `Max. ${fmt(v.hot_water_maximum, 0)} · Min. ${fmt(v.hot_water_minimum, 0)} °C`, "hot_water_target"),
        fact("Softwarestand", v.software ?? this._info.software ?? "–", null, "software")
      )
    );
  }

  /* ---------------------------------------------------------- Einstellungen */

  _renderSettings(main) {
    const info = this._info;
    const admin = this._isAdmin;
    if (info.write_block) {
      main.append(h("section", {}, h("p", { class: "note" }, `Schreiben ist gesperrt: ${writeBlockText(info.write_block)} Erst in der Diagnose klären.`)));
    }
    main.append(
      h("section", {}, h("p", { class: "intro" },
        "Jede Änderung geht direkt an den Wärmepumpenmanager, nach einer Rückfrage. Über das „i“ steht, was eine Einstellung bewirkt. ",
        "Die Grenzen sind enger als am WPM, damit nichts Unsinniges ankommt."))
    );
    for (const group of SETTING_GROUPS) {
      const rows = group.keys.map((k) => this._byKey[k]).filter(Boolean).map((p) => this._settingRow(p, admin));
      if (rows.length) main.append(h("section", {}, h("h2", {}, group.title), h("div", { class: "settings" }, rows)));
    }
    main.append(this._changesSection());
    if (this._confirm) main.append(this._confirmDialog());
  }

  _settingRow(p, admin) {
    const st = p.entity_id ? this._hass?.states?.[p.entity_id] : undefined;
    const usable = st && st.state !== "unavailable" && st.state !== "unknown";
    const blocked = Boolean(this._info.write_block) || !usable;
    const open = this._open.has(`set:${p.key}`);
    const help = SETTING_HELP[p.key];
    const unit = settingUnit(p.key);
    const info = help
      ? h("button", { class: "info", "aria-expanded": String(open), title: "Was bewirkt das?",
          onclick: () => { open ? this._open.delete(`set:${p.key}`) : this._open.add(`set:${p.key}`); this._render(); } }, "i")
      : null;
    let current;
    let control;
    if (p.kind === "enum") {
      current = this._stateName(p.key);
      control = h("div", { class: "seg", role: "group", "aria-label": p.name },
        (p.options ?? []).map((o) =>
          h("button", {
            class: o === this._values[p.key] ? "on" : "",
            "aria-pressed": String(o === this._values[p.key]),
            disabled: blocked || o === this._values[p.key],
            onclick: () => this._ask(p, o),
          }, p.state_names?.[o] ?? o)));
    } else {
      const value = this._values[p.key];
      current = fmt(value, p.step < 1 ? 1 : 0, unit);
      const draft = this._drafts[p.key] ?? (value ?? "");
      const input = h("input", { type: "text", inputmode: "decimal", value: String(draft).replace(".", ","), size: 5,
        "aria-label": `${p.name} neu`, disabled: blocked,
        oninput: (e) => { this._drafts[p.key] = e.target.value.replace(",", "."); } });
      const bump = (dir) => {
        this._drafts[p.key] = stepValue(p, Number(this._drafts[p.key] ?? value), dir);
        this._render();
      };
      control = h("div", { class: "stepper" },
        h("button", { class: "plain round", disabled: blocked, "aria-label": "weniger", onclick: () => bump(-1) }, "−"),
        input,
        h("button", { class: "plain round", disabled: blocked, "aria-label": "mehr", onclick: () => bump(1) }, "+"),
        h("button", { class: "solid small", disabled: blocked, onclick: () => {
          const v = Number(String(this._drafts[p.key] ?? value).replace(",", "."));
          if (Number.isFinite(v)) this._ask(p, Math.min(p.max, Math.max(p.min, v)));
        } }, "Übernehmen"));
    }
    return h("div", { class: "setting" },
      h("div", { class: "set-head" },
        h("div", {}, h("div", { class: "set-name" }, h("span", this._linkAttrs(p.key), p.name), " ", info),
          h("div", { class: "muted small-text" }, p.kind === "enum" ? "Auswahl" : `${fmt(p.min, p.step < 1 ? 1 : 0)} bis ${fmt(p.max, p.step < 1 ? 1 : 0)} ${unit}, Schritt ${fmt(p.step, p.step < 1 ? 1 : 0)}`)),
        h("div", { class: "set-value" }, current)),
      open && help ? h("p", { class: "help" }, help.text, help.hub ? h("span", { class: "hub" }, ` ${help.hub}`) : null) : null,
      !usable ? h("p", { class: "muted small-text" }, st ? "Die Entität ist gerade nicht verfügbar." : "Die Entität ist ausgeschaltet. Einschalten unter Einstellungen → Geräte & Dienste → Wärmepumpe → Entitäten.") : control,
      !admin && usable ? h("p", { class: "muted small-text" }, "Ändern dürfen alle Benutzer; Home Assistant protokolliert jede Änderung im Logbuch.") : null);
  }

  _ask(point, value) {
    this._confirm = { point, value, error: null, busy: false };
    this._render();
  }

  _confirmDialog() {
    const c = this._confirm;
    const p = c.point;
    const unit = p.kind === "enum" ? "" : settingUnit(p.key);
    const from = p.kind === "enum" ? this._stateName(p.key) : this._values[p.key];
    const to = p.kind === "enum" ? p.state_names?.[c.value] ?? c.value : c.value;
    const close = () => { this._confirm = null; this._render(); };
    const send = async () => {
      c.busy = true; this._render();
      try {
        if (p.kind === "enum") await this._hass.callService("select", "select_option", { entity_id: p.entity_id, option: c.value });
        else await this._hass.callService("number", "set_value", { entity_id: p.entity_id, value: c.value });
        delete this._drafts[p.key];
        this._confirm = null;
        this._flash = `${p.name}: ${p.kind === "enum" ? to : fmt(to, Number.isInteger(to) ? 0 : 1, unit)} gesendet.`;
        this._changes = null;
        setTimeout(() => this._load(), 1500);
      } catch (err) {
        c.error = errorText(err);
        c.busy = false;
      }
      this._render();
    };
    const help = SETTING_HELP[p.key];
    const dlg = h("dialog", { class: "confirm", oncancel: (e) => { e.preventDefault(); close(); } },
      h("h2", {}, confirmText(p.name, from, to, unit)),
      help?.hub ? h("p", { class: "muted" }, help.hub) : null,
      c.error ? h("p", { class: "note" }, `Nicht gesendet: ${c.error}`) : null,
      h("div", { class: "row end" },
        h("button", { class: "plain", onclick: close }, "Abbrechen"),
        h("button", { class: "solid", disabled: c.busy, onclick: send }, c.busy ? "Sendet …" : "Ändern")));
    requestAnimationFrame(() => { if (dlg.isConnected && !dlg.open) dlg.showModal?.(); });
    return dlg;
  }

  _changesSection() {
    const ids = this._info.points.filter((p) => p.writable && p.entity_id).map((p) => p.entity_id);
    if (this._changes === null || this._changes === undefined) {
      if (!this._changesBusy && ids.length) this._loadChanges(ids);
      return h("section", {}, h("h2", {}, "Letzte Änderungen"), h("p", { class: "muted" }, "Wird geladen …"));
    }
    const byEntity = Object.fromEntries(this._info.points.map((p) => [p.entity_id, p]));
    const items = this._changes.slice(0, 12).map((e) => {
      const p = byEntity[e.entity_id];
      const value = p?.kind === "enum" ? p.state_names?.[e.state] ?? e.state : fmt(Number(e.state), Number(e.state) % 1 ? 1 : 0, settingUnit(p?.key));
      const when = new Date(toMs(e.when));
      return h("li", {}, h("span", { class: "when" }, when.toLocaleString("de-DE", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })),
        h("span", {}, `${p?.name ?? e.entity_id}: ${value}`));
    });
    return h("section", {}, h("h2", {}, "Letzte Änderungen"),
      this._flash ? h("p", { class: "note info" }, this._flash) : null,
      items.length ? h("ul", { class: "changes" }, items) : h("p", { class: "muted" }, "In den letzten 14 Tagen wurde nichts geändert."),
      h("p", { class: "muted small-text" }, "Aus dem Logbuch von Home Assistant, auch Änderungen durch Automationen und den Energy Hub."));
  }

  async _loadChanges(ids) {
    this._changesBusy = true;
    try {
      const start = new Date(Date.now() - 14 * DAY_MS).toISOString();
      const events = await this._hass.callWS({ type: "logbook/get_events", start_time: start, entity_ids: ids });
      this._changes = (events ?? []).filter((e) => e.state !== undefined && e.state !== "unavailable" && e.state !== "unknown").reverse();
    } catch {
      this._changes = [];
    }
    this._changesBusy = false;
    this._render();
  }

  /* ---------------------------------------------------------- Effizienz */

  _renderEfficiency(main) {
    const e = this._eff;
    if (!e || Date.now() - e.at > 5 * 60000) {
      if (!this._effBusy) this._loadEfficiency();
      if (!e) { main.append(h("section", {}, h("p", { class: "detail" }, "Die Auswertung wird geladen."))); return; }
    }
    const fact = (label, value, small, key) => this._fact(label, value, small, key);
    const useMeter = Boolean(this._info.meter?.energy);
    const periods = [["Heute", 1], ["7 Tage", 7], ["30 Tage", 30]].map(([label, n]) => [label, periodSum(e.rows, n, Date.now(), useMeter), n]);
    const counterUnverified = !useMeter && this._byKey.environmental_energy && !this._byKey.environmental_energy.verified;
    main.append(...[
      h("section", {}, h("h2", {}, "Arbeitszahl"),
        e.rows.length
          ? h("dl", { class: "facts" }, periods.flatMap(([label, s, n]) => [
              fact(`${label}: Wärme`, fmt(s.heat + s.dhw, 0, "kWh"), `Heizen ${fmt(s.heat, 0)} · Warmwasser ${fmt(s.dhw, 0)}`),
              fact(`${label}: Arbeitszahl`, s.ratio === null ? "–" : fmt(s.ratio, 2), `${useMeter ? "Strom gemessen" : "Zähler"} ${fmt(s.electric, 0)} kWh`, PERIOD_KEYS[n]),
            ]))
          : h("p", { class: "muted" }, "Noch keine Tageswerte. Home Assistant sammelt sie ab der Einrichtung, die ersten erscheinen morgen."),
        counterUnverified ? h("p", { class: "muted small-text" }, "Die Arbeitszahl teilt die Wärme durch den Zähler „Umweltenergie“ (Register 334–336). An deiner Anlage passt er zum Stromverbrauch; bestätigt ist das nicht. Mit einem eigenen Stromzähler (unter Konfigurieren) wird sie gemessen.") : null,
        !useMeter && !counterUnverified ? h("p", { class: "muted small-text" }, "Die Arbeitszahl teilt die Wärme durch den Stromverbrauch, den die Wärmepumpe selbst zählt (Register 334–336).") : null,
        useMeter ? h("p", { class: "muted small-text" }, "Die Arbeitszahl teilt die Wärme der Wärmepumpe durch deinen eigenen Stromzähler. Eine Stromklemme ist nicht ganz genau; über mehrere Tage gleicht sich das aus.") : null),
      useMeter ? this._meterSection() : null,
      h("section", {}, h("h2", {}, "Wärme je Tag"), e.rows.length ? this._barChart(e.rows.slice(-30)) : h("p", { class: "muted" }, "Noch keine Tageswerte.")),
      h("section", {}, h("h2", {}, "Verdichter"),
        h("dl", { class: "facts" },
          fact("Starts heute", String(e.run.today.starts), `gestern ${e.run.yesterday.starts}`, "compressor_starts_today"),
          fact("Laufzeit heute", fmt(e.run.today.hours, 1, "h"), `gestern ${fmt(e.run.yesterday.hours, 1)} h`, "compressor_1"),
          fact("Je Start", e.run.today.starts ? fmt((e.run.today.hours * 60) / e.run.today.starts, 0, "min") : "–", "mehr als 3 Starts je Stunde gilt als Takten"))),
      this._operationSection(),
      h("section", {}, h("h2", {}, "Temperaturen, letzte 24 Stunden"), this._lineChart(e.series, e.compressor, e.from, e.to))
    ].filter(Boolean));
  }

  /** Tageswerte aus dem Betriebsprotokoll der Integration (Starts, Laufzeit, Spreizung). */
  _operationSection() {
    const op = this._info.operation;
    const days = (op?.days ?? []).slice().reverse();
    if (!days.length) {
      return h("section", {}, h("h2", {}, "Betrieb je Tag"),
        h("p", { class: "muted" }, "Die Integration führt ab diesem Update ein Betriebsprotokoll. Die ersten Werte erscheinen nach ein paar Minuten."));
    }
    const head = [["Tag"], ["Außen", "°C"], ["Starts"], ["Lauf", "h"], ["je Start", "min"], ["Spreizung", "K"], ["Abtauen"]];
    return h("section", {}, h("h2", {}, "Betrieb je Tag"),
      h("div", { class: "table-wrap" }, h("table", { class: "days" },
        h("thead", {}, h("tr", {}, head.map(([x, unit], i) => h("th", { class: i ? "num" : "" }, x, unit ? h("small", {}, unit) : null)))),
        h("tbody", {}, days.map((d) => h("tr", {},
          h("td", {}, dayLabel(d.day)),
          h("td", { class: "num" }, fmt(d.outdoor, 1)),
          h("td", { class: "num" }, String(d.starts)),
          h("td", { class: "num" }, fmt(d.run_hours, 1)),
          h("td", { class: "num" }, fmt(d.minutes_per_start, 0)),
          h("td", { class: "num" }, fmt(d.spread_heating, 1)),
          h("td", { class: "num" }, String(d.defrosts))))))),
      h("p", { class: "muted small-text" }, "Aus dem Betriebsprotokoll der Integration: Starts und Laufzeit aus dem Bit „Verdichter 1“, Spreizung im Heizbetrieb ab 5 Minuten Lauf und ohne Abtauen. Alles davon steht auch im Export für KI."));
  }

  async _loadEfficiency() {
    this._effBusy = true;
    const id = (k) => this._byKey[k]?.entity_id;
    const now = Date.now();
    const midnight = new Date(now); midnight.setHours(0, 0, 0, 0);
    const start30 = new Date(midnight.getTime() - 29 * DAY_MS);
    const from = now - DAY_MS;
    const yStart = midnight.getTime() - DAY_MS;
    const statIds = { heat: id("heat_energy_heating"), dhw: id("heat_energy_hot_water"), counter: id("environmental_energy"), meter: this._info.meter?.energy };
    const lines = ["flow_temperature", "return_temperature", "hot_water_temperature", "outdoor_temperature"].map(id).filter(Boolean);
    const comp = id("compressor_1");
    let stats = {};
    let hist = {};
    try {
      const ids = Object.values(statIds).filter(Boolean);
      if (ids.length) {
        stats = await this._hass.callWS({ type: "recorder/statistics_during_period", start_time: start30.toISOString(),
          end_time: new Date(now).toISOString(), statistic_ids: ids, period: "day", types: ["change"] });
      }
    } catch { stats = {}; }
    try {
      hist = await this._hass.callWS({ type: "history/history_during_period", start_time: new Date(yStart).toISOString(),
        end_time: new Date(now).toISOString(), entity_ids: [...lines, comp].filter(Boolean), minimal_response: true,
        no_attributes: true, significant_changes_only: false });
    } catch { hist = {}; }
    const clean = Object.fromEntries(Object.entries(statIds).filter(([, v]) => v));
    const compStates = comp ? hist[comp] ?? [] : [];
    this._eff = {
      at: Date.now(), from, to: now,
      rows: dailyRows(stats, clean),
      run: { today: runStats(compStates, midnight.getTime(), now), yesterday: runStats(compStates, yStart, midnight.getTime()) },
      compressor: compStates,
      series: Object.fromEntries(["flow_temperature", "return_temperature", "hot_water_temperature", "outdoor_temperature"]
        .filter((k) => id(k)).map((k) => [k, seriesPoints(hist[id(k)]).filter(([t]) => t >= from)])),
    };
    this._effBusy = false;
    this._render();
  }

  _chartWidth() {
    return Math.max(300, Math.min(1040, (this._main?.clientWidth || 360) - 44));
  }

  _barChart(rows) {
    const W = this._chartWidth();
    const H = 200;
    const M = { l: 36, r: 34, t: 12, b: 26 };
    const max = niceMax(Math.max(10, ...rows.map((r) => r.heat + r.dhw)));
    const n = rows.length;
    const bw = (W - M.l - M.r) / Math.max(n, 7);
    const y = (v) => M.t + (H - M.t - M.b) * (1 - v / max);
    const yr = (v) => M.t + (H - M.t - M.b) * (1 - Math.min(v, 6) / 6);
    const parts = [];
    for (const tick of [0, max / 2, max]) {
      parts.push(svg("line", { x1: M.l, x2: W - M.r, y1: y(tick), y2: y(tick), class: "grid" }),
        svg("text", { x: M.l - 6, y: y(tick) + 4, class: "tick", "text-anchor": "end" }, fmt(tick, 0)));
    }
    parts.push(svg("text", { x: W - M.r + 6, y: yr(6) + 4, class: "tick" }, "6"), svg("text", { x: W - M.r + 6, y: yr(3) + 4, class: "tick" }, "3"));
    const pts = [];
    rows.forEach((r, i) => {
      const x = M.l + i * bw + bw * 0.15;
      const w = bw * 0.7;
      parts.push(svg("rect", { x, y: y(r.heat), width: w, height: y(0) - y(r.heat), fill: "var(--c-flow)" }),
        svg("rect", { x, y: y(r.heat + r.dhw), width: w, height: y(r.heat) - y(r.heat + r.dhw), fill: "var(--c-dhw)" }));
      if (r.ratio !== null) pts.push([x + w / 2, yr(r.ratio)]);
      if (i % Math.ceil(n / 6) === 0 || i === n - 1) {
        parts.push(svg("text", { x: x + w / 2, y: H - 8, class: "tick", "text-anchor": "middle" },
          new Date(r.day).toLocaleDateString("de-DE", { day: "numeric", month: "numeric" })));
      }
    });
    if (pts.length > 1) parts.push(svg("polyline", { points: pts.map((p) => p.join(",")).join(" "), class: "ratio" }));
    for (const [px, py] of pts) parts.push(svg("circle", { cx: px, cy: py, r: 3, class: "ratio-dot" }));
    return h("div", {},
      svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart", role: "img", "aria-label": "Wärme je Tag" }, parts),
      h("div", { class: "legend" },
        h("span", {}, h("i", { style: "background:var(--c-flow)" }), "Heizen (kWh)"),
        h("span", {}, h("i", { style: "background:var(--c-dhw)" }), "Warmwasser (kWh)"),
        h("span", {}, h("i", { class: "dot" }), "Arbeitszahl (rechte Achse)")));
  }

  _lineChart(series, compressor, from, to) {
    const W = this._chartWidth();
    const H = 220;
    const M = { l: 36, r: 10, t: 12, b: 26 };
    const all = Object.values(series).flat().map(([, v]) => v);
    if (!all.length) return h("p", { class: "muted" }, "Noch kein Verlauf.");
    const lo = Math.floor(Math.min(...all, 0) / 10) * 10;
    const hi = Math.ceil(Math.max(...all, 30) / 10) * 10;
    const x = (t) => M.l + ((t - from) / (to - from)) * (W - M.l - M.r);
    const y = (v) => M.t + (H - M.t - M.b) * (1 - (v - lo) / (hi - lo));
    const parts = [];
    // Laufzeiten des Verdichters als Bänder
    let onSince = null;
    for (const s of compressor ?? []) {
      const t = Math.max(from, toMs(s.lu ?? s.last_changed));
      const on = (s.s ?? s.state) === "on";
      if (on && onSince === null) onSince = t;
      if (!on && onSince !== null) {
        if (t > onSince) parts.push(svg("rect", { x: x(onSince), y: M.t, width: x(t) - x(onSince), height: H - M.t - M.b, class: "band" }));
        onSince = null;
      }
    }
    if (onSince !== null) parts.push(svg("rect", { x: x(onSince), y: M.t, width: x(to) - x(onSince), height: H - M.t - M.b, class: "band" }));
    for (let v = lo; v <= hi; v += 10) {
      parts.push(svg("line", { x1: M.l, x2: W - M.r, y1: y(v), y2: y(v), class: "grid" }),
        svg("text", { x: M.l - 6, y: y(v) + 4, class: "tick", "text-anchor": "end" }, String(v)));
    }
    for (let i = 0; i <= 4; i++) {
      const t = from + ((to - from) * i) / 4;
      parts.push(svg("text", { x: x(t), y: H - 8, class: "tick", "text-anchor": i === 0 ? "start" : i === 4 ? "end" : "middle" },
        new Date(t).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" })));
    }
    const colors = { flow_temperature: "var(--c-flow)", return_temperature: "var(--c-return)", hot_water_temperature: "var(--c-dhw)", outdoor_temperature: "var(--c-air)" };
    for (const [key, pts] of Object.entries(series)) {
      if (pts.length < 2) continue;
      parts.push(svg("path", { d: stepPath(pts, x, y, to), class: "line", stroke: colors[key] }));
    }
    return h("div", {},
      svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart", role: "img", "aria-label": "Temperaturen der letzten 24 Stunden" }, parts),
      h("div", { class: "legend" },
        Object.keys(series).map((k) => h("span", {}, h("i", { style: `background:${colors[k]}` }), this._names[k])),
        h("span", {}, h("i", { class: "bandkey" }), "Verdichter läuft")));
  }

  _meterSection() {
    const meter = this._info.meter ?? {};
    if (!meter.energy && !meter.power) {
      return h("section", {}, h("h2", {}, "Abgleich mit dem Stromzähler"),
        h("p", { class: "muted" }, "Mit einem eigenen Stromzähler an der Wärmepumpe lassen sich die Leistung (Register 377) und der Stromverbrauch-Zähler (Register 334–336) prüfen. Hinterlegen unter Einstellungen → Geräte & Dienste → Dimplex Wärmepumpe → Konfigurieren."));
    }
    const out = [];
    const check = meter.check;
    if (meter.power) {
      const text = !check
        ? `Leistung: Verglichen wird, wenn der Verdichter läuft und dein Zähler über 300 W misst (gerade ${fmtPower(meter.power_value)}).`
        : check.code === "electrical_confirmed"
          ? `Leistung bestätigt: Register 377 mit Faktor ${fmt(check.data.scale, 0)} zeigt ${fmtPower(check.data.value)}, dein Zähler ${fmtPower(check.data.meter)}.`
          : findingText(check, this._names);
      out.push(h("p", {}, text));
    }
    if (meter.energy) {
      const e = this._eff;
      if (!e) {
        if (!this._effBusy) this._loadEfficiency();
        out.push(h("p", { class: "muted" }, "Tageswerte werden geladen …"));
      } else {
        const cmp = compareCounter(e.rows);
        const verdict = cmp.verdict === "electric"
          ? `Der Stromverbrauch-Zähler der Wärmepumpe (Register 334–336) passt zu deinem Zähler: An ${cmp.days} Tagen lag er im Mittel bei ${fmt(cmp.median * 100, 0)}\u00a0% deines Zählers.`
          : cmp.verdict === "other"
            ? `Der Stromverbrauch-Zähler der Wärmepumpe (Register 334–336) weicht von deinem Zähler ab: An ${cmp.days} Tagen lag er im Mittel bei ${fmt(cmp.median * 100, 0)}\u00a0% deines Zählers.`
            : `Für den Vergleich mit dem Stromverbrauch-Zähler der Wärmepumpe braucht es 3 Tage mit Werten (bisher ${cmp.days}).`;
        out.push(h("p", {}, verdict));
        const last = e.rows.filter((r) => r.meter > 0).slice(-7).reverse();
        if (last.length) {
          out.push(h("div", { class: "table-wrap" }, h("table", {},
            h("thead", {}, h("tr", {}, h("th", {}, "Tag"), h("th", { class: "num" }, "Stromzähler"), h("th", { class: "num" }, "Register 334–336"), h("th", { class: "num" }, "Verhältnis"))),
            h("tbody", {}, last.map((r) => h("tr", {},
              h("td", {}, new Date(r.day).toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "numeric" })),
              h("td", { class: "num" }, fmt(r.meter, 1, "kWh")),
              h("td", { class: "num" }, fmt(r.counter, 1, "kWh")),
              h("td", { class: "num" }, r.meter > 0 ? `${fmt((r.counter / r.meter) * 100, 0)} %` : "–")))))));
        }
      }
    }
    return h("section", {}, h("h2", {}, "Abgleich mit dem Stromzähler"), out,
      h("p", { class: "muted small-text" }, "Eine Stromklemme misst nicht ganz genau; bis etwa 15 % (Tageswerte) bzw. 35 % (Leistung) Abweichung gelten als passend."));
  }

  /* ---------------------------------------------------------- KI */

  _renderAi(main) {
    const x = this._export;
    if ((!x || Date.now() - x.at > 5 * 60000) && !this._exportBusy) this._loadExport();
    const summary = x?.result?.summary;
    const fact = (label, value, small, key) => this._fact(label, value, small, key);
    const canShare = typeof navigator !== "undefined" && typeof navigator.share === "function";
    const busy = !x?.result;
    main.append(
      h("section", {}, h("h2", {}, "Export für KI"),
        h("p", { class: "intro" },
          "Ein Text mit allem, was eine KI für Vorschläge zur Optimierung braucht: deine Anlage, alle Einstellungen mit ihren Grenzen, ",
          "Tages- und Stundenwerte, jeder Verdichterlauf, Arbeitszahl, Spreizung, Abtauen, Änderungen an den Einstellungen und eine Anleitung für die KI. ",
          "Kopieren oder teilen und in ChatGPT, Claude, Gemini oder eine andere KI einfügen."),
        summary
          ? h("dl", { class: "facts" },
              fact("Protokoll seit", summary.since ? new Date(summary.since * 1000).toLocaleDateString("de-DE") : "–", `${fmt(summary.hours, 0)} ${summary.hours === 1 ? "Stunde" : "Stunden"} mit Werten`),
              fact("Verdichterläufe", String(summary.cycles), `${summary.changes} Änderungen an Einstellungen`),
              fact("Umfang", exportSize(summary), "einfügen oder als Datei anhängen"))
          : h("p", { class: "muted" }, x?.error ? `Der Export ging nicht: ${x.error}` : "Der Export wird erstellt …"),
        h("div", { class: "row" },
          h("button", { class: "solid", disabled: busy, onclick: () => this._copyExport() }, "Kopieren"),
          canShare ? h("button", { class: "plain", disabled: busy, onclick: () => this._shareExport() }, "Teilen") : null,
          h("button", { class: "plain", disabled: busy, onclick: () => this._downloadExport() }, "Herunterladen"),
          h("button", { class: "plain", disabled: this._exportBusy, onclick: () => { this._export = null; this._exportFlash = null; this._render(); } }, "Neu erstellen")),
        this._exportFlash ? h("p", { class: "note info", role: "status" }, this._exportFlash) : null,
        exportHints(summary).map((t) => h("p", { class: "note info" }, t))),
      h("section", {}, h("h2", {}, "Gute Fragen dazu"),
        h("ul", { class: "questions" }, AI_QUESTIONS.map((q) => h("li", {}, q))),
        h("p", { class: "muted small-text" }, "Die KI sieht nur diese Daten. Prüfe jeden Vorschlag, bevor du ihn übernimmst, und ändere eine Sache nach der anderen. Die Grenzen im Reiter Einstellungen gelten auch für ihre Vorschläge.")),
      h("section", {}, h("h2", {}, "Vorschau"),
        x?.result ? h("pre", { class: "export", tabindex: "0" }, x.result.markdown) : h("p", { class: "muted" }, "…"),
        h("p", { class: "muted small-text" }, "Dasselbe liefert die Aktion „dimplex_wpm.export_for_ai“ für Automationen, etwa um den Text regelmäßig an eine KI zu schicken.")));
  }

  async _loadExport() {
    this._exportBusy = true;
    try {
      const result = await this._hass.callWS({ type: `${DOMAIN}/export` });
      this._export = { at: Date.now(), result };
    } catch (err) {
      this._export = { at: Date.now(), error: errorText(err) };
    }
    this._exportBusy = false;
    this._render();
  }

  async _copyExport() {
    const text = this._export?.result?.markdown;
    if (!text) return;
    let ok = false;
    try {
      await navigator.clipboard.writeText(text);
      ok = true;
    } catch {
      // Ohne HTTPS gibt es keine Zwischenablage-API: über ein verstecktes Textfeld kopieren.
      const area = h("textarea", { readonly: "", style: "position:fixed;top:0;left:0;opacity:0" });
      area.value = text;
      this.shadowRoot.append(area);
      area.select();
      try { ok = document.execCommand("copy"); } catch { ok = false; }
      area.remove();
    }
    this._exportFlash = ok ? "Kopiert. Jetzt in der KI einfügen und eine Frage dazuschreiben." : "Kopieren ging nicht. „Herunterladen“ oder den Text in der Vorschau markieren.";
    this._render();
  }

  async _shareExport() {
    const r = this._export?.result;
    if (!r) return;
    const name = safeFilename(r.filename);
    try {
      const file = typeof File === "function" ? new File([r.markdown], name, { type: "text/markdown" }) : null;
      if (file && navigator.canShare?.({ files: [file] })) await navigator.share({ files: [file], title: "Wärmepumpe" });
      else await navigator.share({ title: "Wärmepumpe", text: r.markdown });
    } catch (err) {
      if (err?.name !== "AbortError") { this._exportFlash = `Teilen ging nicht: ${errorText(err)}`; this._render(); }
    }
  }

  _downloadExport() {
    const r = this._export?.result;
    if (!r) return;
    const url = URL.createObjectURL(new Blob([r.markdown], { type: "text/markdown;charset=utf-8" }));
    const a = h("a", { href: url, download: safeFilename(r.filename) });
    this.shadowRoot.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  }

  /* ---------------------------------------------------------- Diagnose */

  _renderDiagnose(main) {
    main.append(this._connection(), this._findings(), this._meterSection(), this._bitsSection(), this._searchSection(), this._compareSection(), this._pointsSection());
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
        f.code === "electrical_factor" && this._isAdmin
          ? h("button", { class: "plain small act", onclick: () => this._assign({ key: "electrical_power", address: this._byKey.electrical_power.address, scale: f.data.suggest }) }, `Faktor ${fmt(f.data.suggest, 0)} übernehmen`)
          : null,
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

  _bitsSection() {
    const rec = this._info.bits;
    const title = h("h2", {}, "Mitschnitt der Ein- und Ausgänge");
    const intro = h("p", { class: "intro" },
      "Die Integration liest bei jeder Abfrage alle Bits 1 bis 128 und merkt sich, in welcher Lage welches Bit an ist. ",
      "Nach ein paar Tagen mit Heizen, Warmwasser, Abtauen und Kamin zeigt jeder Ausgang ein eigenes Muster, ohne Blick aufs Display. ",
      "Die Zahlen sind Prozent der Zeit, die das Bit in der Lage an war. Den ganzen Mitschnitt mit Zeitleiste enthält der Diagnose-Download.");
    const cols = situationOrder(rec?.seconds);
    if (!rec || !cols.length) {
      return h("section", { id: "bits" }, title, intro, h("p", { class: "muted" }, "Noch nichts mitgeschnitten. Nach ein paar Minuten stehen hier die ersten Werte."));
    }
    const lockNames = this._stateNames.lock ?? {};
    const names = {};
    for (const p of this._info.points) if (p.space === "coil") names[p.address] = p.name;
    const since = rec.since
      ? new Date(rec.since * 1000).toLocaleString("de-DE", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })
      : "–";
    // Die erste Spalte (Bit und Name) bleibt beim seitlichen Wischen stehen.
    const head = h("tr", {},
      h("th", { class: "bit" }, "Bit"),
      h("th", { class: "num hide-narrow" }, "Wechsel"),
      cols.map((c) => h("th", { class: "num sit" }, situationLabel(c, lockNames), h("small", {}, fmtDuration(rec.seconds[c])))));
    const rows = rec.bits.map((b) => h("tr", {},
      h("td", { class: "bit" }, h("b", {}, String(b.address)), h("small", {}, names[b.address] ?? "frei")),
      h("td", { class: "num hide-narrow" }, String(b.switches)),
      cols.map((c) => {
        const share = b.shares[c];
        const tint = share ? Math.round(6 + share * 22) : 0;
        return h("td", { class: "num share", style: tint ? `background: color-mix(in srgb, var(--accent) ${tint}%, var(--surface))` : null }, sharePercent(share));
      })));
    return h("section", { id: "bits" }, title, intro,
      h("p", { class: "muted" }, `Seit ${since}, ${rec.events} Schaltvorgänge gespeichert.`),
      cols.length > 3 ? h("p", { class: "muted only-narrow" }, "Für alle Lagen die Tabelle seitlich wischen.") : null,
      rows.length
        ? h("div", { class: "table-wrap" }, h("table", { class: "bits" }, h("thead", {}, head), h("tbody", {}, rows)))
        : h("p", { class: "muted" }, "Bisher war kein Bit an."),
      rec.always_off ? h("p", { class: "muted" }, `Nie an: Bit ${rec.always_off}.`) : null,
      this._isAdmin ? h("div", { class: "row" }, h("button", { class: "plain small", onclick: () => this._resetBits() }, "Neu beginnen")) : null);
  }

  async _resetBits() {
    if (!window.confirm("Den Mitschnitt löschen und von vorn beginnen?")) return;
    try {
      this._info = await this._hass.callWS({ type: `${DOMAIN}/bits_reset` });
    } catch (err) {
      this._error = errorText(err);
    }
    this._render();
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
        s.result = { error: errorText(err) };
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
      this._error = errorText(err);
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
        const snap = await this._hass.callWS({ type: `${DOMAIN}/snapshot` });
        c.before = snap.raw;
        c.beforeCoils = snap.coils ?? null;
        c.at = new Date();
        c.changes = null;
        c.coilChanges = null;
      } catch (err) { c.changes = { error: errorText(err) }; }
      c.busy = false; this._render();
    };
    const compare = async () => {
      c.busy = true; this._render();
      try {
        const msg = { type: `${DOMAIN}/compare`, before: c.before };
        if (c.beforeCoils) msg.before_coils = c.beforeCoils;
        const res = await this._hass.callWS(msg);
        c.changes = res.changes;
        c.coilChanges = res.coil_changes ?? null;
      } catch (err) { c.changes = { error: errorText(err) }; }
      c.busy = false; this._render();
    };
    const body = [
      h("p", { class: "intro" }, "So findest du ein Register oder einen Ausgang: „Vorher merken“, dann am Display einen Wert verstellen (etwa die Warmwasser-Hysterese von 7 auf 8 K) oder warten, bis sich der Betrieb ändert, dann „Vergleichen“. Die Listen zeigen, welche Register und welche Ein- und Ausgänge sich geändert haben."),
      h("p", { class: "intro" }, "Für die Ausgänge: beim Heizen merken und vergleichen, sobald Warmwasser bereitet wird, die Wärmepumpe abtaut oder der Kamin-Mischer fährt. Was dann umschaltet, gehört zu diesem Vorgang. Schreib dir dazu auf, was das Display unter „Ausgänge“ zeigt."),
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
      if (Array.isArray(c.coilChanges)) body.push(this._coilChangesTable(c.coilChanges));
    }
    return h("section", {}, h("h2", {}, "Vorher / Nachher"), body);
  }

  _coilChangesTable(list) {
    const title = h("h3", {}, "Ein- und Ausgänge");
    if (!list.length) return h("div", {}, title, h("p", { class: "muted" }, "Kein Ein- oder Ausgang hat umgeschaltet."));
    return h("div", {}, title, h("div", { class: "table-wrap" }, h("table", {},
      h("thead", {}, h("tr", {}, h("th", { class: "num" }, "Bit"), h("th", {}, "Vorher"), h("th", {}, "Nachher"), h("th", {}, "Belegt durch"))),
      h("tbody", {}, list.map((x) => h("tr", {},
        h("td", { class: "num" }, String(x.address)),
        h("td", {}, onOff(x.before)),
        h("td", {}, h("b", {}, onOff(x.after))),
        h("td", {}, x.used_by ? this._names[x.used_by] ?? x.used_by : h("span", { class: "muted" }, "frei"))))))));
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
        h("td", {}, h("span", this._linkAttrs(p.key), p.name), " ", tag, " ", info, p.enabled_default ? null : h("div", { class: "notebox" }, "Entität anfangs ausgeschaltet"), open ? h("div", { class: "notebox" }, p.note) : null),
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
