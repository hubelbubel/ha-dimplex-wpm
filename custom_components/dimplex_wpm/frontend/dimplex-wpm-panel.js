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
  if (key === "flue_gas") return info.flue_gas ?? null;
  if (key === "fireplace_status") return info.fireplace_status ?? null;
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
    heating: running ? "Die Wärmepumpe heizt." : "Heizen, Verdichter steht.",
    hot_water: running ? "Macht Warmwasser." : "Warmwasser, Verdichter steht.",
    defrost: "Die Wärmepumpe taut ab.",
    cooling: "Die Wärmepumpe kühlt.",
    pool: "Heizt das Schwimmbad.",
    off: "Pause, nichts zu tun.",
    locked: "Wärmepumpe gesperrt.",
    flow_monitoring: "Durchfluss wird geprüft.",
    mode_switch_delay: "Modus wird umgeschaltet.",
  }[v.status];
  const text = statusText ?? "Zustand noch unbekannt.";
  if (v.lock && v.lock !== "none") {
    return { text, detail: LOCK_TEXT[v.lock] ?? `Sperre: ${lockName}.`, tone: "lock" };
  }
  return { text, tone: running ? "run" : "idle" };
}

/** Kurzer Stand von Smart Grid für das Schild in der Übersicht (SG = Smart Grid). */
export function sgShort(value, fallback = "–") {
  return { hardware_input: "Hardware", normal: "normal", boost: "verstärkt", strong_boost: "Stufe 3", setback: "abgesenkt" }[value] ?? fallback;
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
 * passt der Rechenwert des WPM zum Stromzähler (`electric`), sonst nicht (`other`).
 */
export function compareCounter(rows) {
  const ratios = rows.filter((r) => r.meter >= 2 && r.counter > 0).map((r) => r.counter / r.meter).sort((a, b) => a - b);
  if (ratios.length < 3) return { days: ratios.length, median: null, verdict: null };
  const mid = Math.floor(ratios.length / 2);
  const median = ratios.length % 2 ? ratios[mid] : (ratios[mid - 1] + ratios[mid]) / 2;
  const rounded = Math.round(median * 100) / 100;
  return { days: ratios.length, median: rounded, verdict: rounded >= 0.85 && rounded <= 1.15 ? "electric" : "other" };
}

/**
 * Hinweis zur „Arbeitszahl gesamt“: Sie teilt durch den Strom, den der WPM ausrechnet.
 * Weicht er vom eigenen Stromzähler ab, steht dabei, in welche Richtung sie falsch liegt.
 */
export function totalFactorHint(cmp) {
  const base = "Die „Arbeitszahl gesamt“ (seit Einbau) nutzt dagegen den Strom, den die Wärmepumpe selbst ausrechnet (Register 334–336).";
  if (cmp?.verdict !== "other") return base;
  const side = cmp.median < 1 ? "zu gut" : "zu schlecht";
  return `${base} Er lag im Mittel bei ${fmt(cmp.median * 100, 0)}\u00a0% deines Stromzählers, deshalb sieht sie vermutlich ${side} aus.`;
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

/** Wert einer Treppe zur Zeit `t`: gilt bis zur nächsten Änderung; davor null. */
export function valueAt(points, t) {
  let value = null;
  for (const [at, v] of points ?? []) {
    if (at > t) break;
    value = v;
  }
  return value;
}

/** Ablesung unter „Wärme je Tag“ für einen Tag. */
export function barText(row) {
  const day = new Date(row.day).toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "numeric" });
  return `${day}: Heizen ${fmt(row.heat, 1)} kWh, Warmwasser ${fmt(row.dhw, 1)} kWh, Arbeitszahl ${row.ratio === null ? "–" : fmt(row.ratio, 1)}`;
}

/** Ablesung unter den Temperaturen: Uhrzeit und jeder Wert, der damals galt. */
export function lineText(series, names, t) {
  const time = new Date(t).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
  return `${time} Uhr: ${Object.entries(series).map(([k, pts]) => `${names[k] ?? k} ${fmt(valueAt(pts, t), 1)} °C`).join(", ")}`;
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

function tappable(chart, onTap) {
  chart.addEventListener("click", onTap);
  return chart;
}

/* ------------------------------------------------------------ Design */

/**
 * Design-System „Anthrazit & Gold“, gemeinsam mit den anderen Integrationen des Nutzers
 * (Quelle: MOVA Cockpit, `frontend/src/design.ts`). Hier als CSS-Text im Panel selbst, weil das
 * Panel ohne Build-Schritt auskommt und Nebendateien nicht über `?v=VERSION` neu geladen würden.
 *
 * Dunkel ist der Normalfall, hell folgt dem Design von Home Assistant (Attribut `hell` am Panel,
 * gesetzt aus `hass.themes.darkMode`). Gold nur als Signal (aktiv, gewählt, wichtige Zahl),
 * Zustände in gedämpftem Grün, Bernstein und Rot. Text auf Flächen mindestens 4,5:1.
 */

/* >>> gemeinsam: anlage.js e1308101fb23 */
/*
 * Anlagenbild der Wärmepumpe und die Farben von „Anthrazit & Gold“: eine Quelle für alle Panels und
 * Karten. Gepflegt wird nur gemeinsam/anlage.js in ha-integration-vorlage; `python dev/gemeinsam.py`
 * schreibt den Text in die Integrationen (als Abschnitt, weil jede einzeln installiert wird).
 */

/** Tokens für dunkel (Normalfall) und hell. */
export const TOKENS = `
:host {
  --ds-bg: #151412; --ds-surface: #1f1e1b; --ds-surface-2: #2a2925; --ds-surface-3: #353430;
  --ds-line: rgba(255, 248, 235, 0.08); --ds-glass: rgba(42, 41, 37, 0.72);
  --ds-text: #f5f2eb; --ds-text-2: #bdb7ab; --ds-text-3: #8d887e;
  --ds-gold: #edc96e; --ds-gold-soft: rgba(237, 201, 110, 0.16); --ds-gold-text: #edc96e; --ds-on-gold: #1d1b16;
  --ds-ok: #7cc59a; --ds-warn: #e9a95a; --ds-error: #e8735f; --ds-info: #8bb8dc;
  --ds-radius-l: 24px; --ds-radius-m: 16px; --ds-radius-s: 12px; --ds-pill: 999px; --ds-gap: 12px;
  --ds-shadow: 0 8px 24px rgba(0, 0, 0, 0.35); --ds-blur: blur(18px) saturate(140%);
  --ds-ease: cubic-bezier(0.2, 0.8, 0.2, 1);
  --ds-img-shadow: rgba(0, 0, 0, 0.55); --ds-img-floor: rgba(237, 201, 110, 0.1);
}
:host([hell]) {
  --ds-bg: #f3efe6; --ds-surface: #fffdf8; --ds-surface-2: #ece6da; --ds-surface-3: #e0d9cb;
  --ds-line: rgba(40, 34, 20, 0.1); --ds-glass: rgba(255, 253, 248, 0.78);
  --ds-text: #1f1d19; --ds-text-2: #5c574d; --ds-text-3: #7a7468;
  --ds-gold: #e2b54d; --ds-gold-soft: rgba(201, 150, 40, 0.16); --ds-gold-text: #8a6410; --ds-on-gold: #1f1d19;
  --ds-ok: #2f8a57; --ds-warn: #b86a12; --ds-error: #c2412d; --ds-info: #2f6f9f;
  --ds-shadow: 0 6px 20px rgba(60, 45, 15, 0.12);
  --ds-img-shadow: rgba(60, 45, 15, 0.28); --ds-img-floor: rgba(201, 150, 40, 0.12);
}
`;

/** Ab dieser Abgastemperatur gilt der Kamin als an (kalt liegt sie bei Raumtemperatur). */
export const KAMIN_AN_AB = 50;

/**
 * Zustände der Kaminsteuerung Spartherm S-Thermatik NEO (Text-Sensor „Status“ aus esphome-thermatik):
 * deutscher Name und Größe des Feuers im Bild (aus, glut, klein, mittel, gross).
 */
export const KAMIN_STATUS = {
  standby: ["Bereit", "aus"],
  ignition: ["Anzünden", "klein"],
  rising: ["Anheizen", "gross"],
  falling: ["Abbrand", "mittel"],
  glowing: ["Glut", "glut"],
  "chamber flush": ["Brennraum spülen", "mittel"],
  "no ignition": ["Nicht gezündet", "aus"],
  overheated: ["Überhitzt", "gross"],
  "reducing glow": ["Glut geht aus", "glut"],
};

/** Feuergröße allein aus der Abgastemperatur: [ab °C, Größe], aufsteigend. */
export const KAMIN_ABGAS_STUFEN = [[KAMIN_AN_AB, "glut"], [100, "klein"], [160, "mittel"], [250, "gross"]];

/**
 * Feuer im Kamin: { stufe, text }. Die Stufe kommt aus dem Status der Kaminsteuerung, sonst aus
 * der Abgastemperatur (`KAMIN_ABGAS_STUFEN`), ohne beides aus der „Sperre Regenerativ“ des WPM
 * (dann „mittel“). `text` ist der deutsche Status oder null.
 */
export function kaminFeuer({ status, abgas, regen, mitStatus, mitFuehler } = {}) {
  const bekannt = mitStatus && typeof status === "string" ? KAMIN_STATUS[status.trim().toLowerCase()] : undefined;
  if (bekannt) return { stufe: bekannt[1], text: bekannt[0] };
  if (mitFuehler) {
    let stufe = "aus";
    if (typeof abgas === "number" && Number.isFinite(abgas)) for (const [ab, s] of KAMIN_ABGAS_STUFEN) if (abgas >= ab) stufe = s;
    return { stufe, text: null };
  }
  if (mitStatus) return { stufe: "aus", text: null }; // Steuerung nicht erreichbar
  return { stufe: regen ? "mittel" : "aus", text: null };
}

/**
 * Plastisches Bild der Wärmepumpe: ein Außengerät (Luft/Wasser) wie ein kleines Modell.
 *
 * Gezeichnet, nicht fotografiert: weiche Verläufe, Licht von oben links, ein Schatten am Boden
 * (Stil wie die Gerätebilder in MOVA Cockpit). Das Bild zeigt den Zustand: Lüfter dreht im Lauf,
 * Reif am Gitter beim Abtauen, rote Leuchte bei Störung, blass ohne Daten.
 */

/** Bildarten. */
export const BILD_ARTEN = ["laeuft", "steht", "abtauen", "stoerung", "blass"];

/** Bildart aus den aktuellen Werten. */
export function bildArt(v = {}) {
  if (v.fault && v.fault !== "none") return "stoerung";
  if (v.status === "defrost") return "abtauen";
  if (v.compressor_1 === true || v.compressor_2 === true) return "laeuft";
  if (v.status === null || v.status === undefined) return "blass";
  return "steht";
}

/** SVG-Text des Außengeräts; `p` macht die Verlaufs-IDs eindeutig. */
export function waermepumpeBild(art = "steht", p = "wp") {
  const stop = (o, c, a = 1) => `<stop offset="${o}" stop-color="${c}" stop-opacity="${a}"/>`;
  const lin = (id, x2, y2, stops) => `<linearGradient id="${p}-${id}" x1="0" y1="0" x2="${x2}" y2="${y2}">${stops}</linearGradient>`;
  const rad = (id, stops, r = 0.5) => `<radialGradient id="${p}-${id}" cx=".5" cy=".5" r="${r}">${stops}</radialGradient>`;
  const tok = (id, name, fallback) => `<radialGradient id="${p}-${id}" cx=".5" cy=".5" r=".5">
    <stop offset="0" style="stop-color:var(${name},${fallback})"/><stop offset="1" style="stop-color:var(${name},${fallback})" stop-opacity="0"/></radialGradient>`;
  const cx = 80;
  const cy = 88;
  const lamelle = [];
  for (let y = 48; y <= 126; y += 8) {
    lamelle.push(`<rect x="140" y="${y}" width="38" height="3.2" rx="1.6" fill="url(#${p}-lamelle)"/>`);
  }
  const fluegel = [0, 120, 240]
    .map((w) => `<path transform="rotate(${w} ${cx} ${cy})" d="M${cx} ${cy}c4-10 16-22 28-24c3 8-4 22-24 27z" fill="url(#${p}-fluegel)"/>`)
    .join("");
  const ringe = [14, 22, 30, 37]
    .map((r) => `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="#2c2b28" stroke-width="1.4" opacity=".75"/>`)
    .join("");
  const leuchte = { laeuft: "var(--ds-gold,#edc96e)", stoerung: "var(--ds-error,#e8735f)", abtauen: "var(--ds-info,#8bb8dc)" }[art] ?? "#8d887e";
  const waerme = art === "laeuft"
    ? `<g fill="none" stroke-linecap="round" style="stroke:var(--ds-gold,#edc96e)" stroke-width="2.4" opacity=".75">
        <path d="M212 50c-5 7 5 12 0 19s5 12 0 19"/><path d="M224 58c-5 7 5 12 0 19s5 12 0 19" opacity=".6"/></g>`
    : "";
  const reif = art === "abtauen"
    ? `<circle cx="${cx}" cy="${cy}" r="40" fill="none" stroke="#e9f3fa" stroke-width="5" opacity=".85" stroke-dasharray="3 4"/>
       <circle cx="${cx}" cy="${cy}" r="38" fill="#cfe4f2" opacity=".28"/>
       <g fill="#a9cbe3"><path d="M60 149q2 6 0 9q-2-3 0-9z"/><path d="M96 149q2 7 0 11q-2-4 0-11z"/><path d="M128 149q2 5 0 8q-2-3 0-8z"/></g>`
    : "";
  const glanz = art === "stoerung"
    ? `<circle cx="176" cy="135" r="9" style="fill:var(--ds-error,#e8735f)" opacity=".25"/>`
    : "";
  return `<svg class="wp ${art}" viewBox="0 0 240 176" role="img" aria-hidden="true">
  <defs>
    ${lin("front", 1, 1, stop(0, "#fbfaf6") + stop(0.55, "#e9e5dc") + stop(1, "#d3cdc1"))}
    ${lin("oben", 0, 1, stop(0, "#ffffff") + stop(1, "#efebe3"))}
    ${lin("seite", 1, 0, stop(0, "#c6c0b4") + stop(1, "#a7a195"))}
    ${lin("lamelle", 0, 1, stop(0, "#b9b3a7") + stop(1, "#efebe3"))}
    ${lin("fuss", 0, 1, stop(0, "#4a4843") + stop(1, "#2a2926"))}
    ${lin("fluegel", 1, 1, stop(0, "#8a877f") + stop(1, "#4b4944"))}
    ${rad("mulde", stop(0, "#2a2926") + stop(0.8, "#1c1b19") + stop(1, "#55524c"))}
    ${rad("nabe", stop(0, "#d9d5cc") + stop(1, "#7d7a72"))}
    ${lin("glanz", 1, 1, stop(0, "#ffffff", 0.55) + stop(0.5, "#ffffff", 0))}
    ${tok("schatten", "--ds-img-shadow", "rgba(0,0,0,.5)")}
    ${tok("boden", "--ds-img-floor", "rgba(237,201,110,.1)")}
  </defs>
  <ellipse cx="114" cy="156" rx="112" ry="16" fill="url(#${p}-boden)"/>
  <ellipse cx="112" cy="151" rx="96" ry="8" fill="url(#${p}-schatten)"/>
  <rect x="34" y="138" width="16" height="13" rx="2" fill="url(#${p}-fuss)"/>
  <rect x="162" y="138" width="16" height="13" rx="2" fill="url(#${p}-fuss)"/>
  <path d="M190 34l14-12v108l-14 12z" fill="url(#${p}-seite)"/>
  <path d="M20 34l14-12h170l-14 12z" fill="url(#${p}-oben)"/>
  <rect x="20" y="34" width="170" height="110" rx="6" fill="url(#${p}-front)"/>
  <path d="M26 38h120l-120 60z" fill="url(#${p}-glanz)" opacity=".5"/>
  <circle cx="${cx}" cy="${cy}" r="44" fill="#bdb7ab"/>
  <circle cx="${cx}" cy="${cy}" r="41" fill="url(#${p}-mulde)"/>
  <g class="rotor">${fluegel}<circle cx="${cx}" cy="${cy}" r="7" fill="url(#${p}-nabe)"/></g>
  ${ringe}
  <path d="M${cx - 41} ${cy}h82M${cx} ${cy - 41}v82" stroke="#2c2b28" stroke-width="1.4" opacity=".75"/>
  ${reif}
  ${lamelle.join("")}
  <rect x="140" y="129" width="40" height="11" rx="5.5" fill="#d8d3c9"/>
  ${glanz}
  <circle cx="176" cy="135" r="3.4" style="fill:${leuchte}"/>
  ${waerme}
  ${art === "blass" ? `<rect x="0" y="0" width="240" height="176" style="fill:var(--ds-bg,#151412)" opacity=".4"/>` : ""}
</svg>`;
}

/**
 * Plastisches Modell der ganzen Anlage für die Übersicht: Außengerät, Hauswand, Warmwasserspeicher,
 * Kamin-Speicher mit Kamin und Heizkörper, verbunden mit Leitungen. Aktive Leitungen sind farbig
 * und fließen, ruhende grau. Werte stehen als Schilder an den Geräten; Elemente mit `data-key`
 * öffnen im Panel den Verlauf.
 *
 * `d` enthält fertige Texte und Schalter, damit die Zeichnung rein bleibt: art, running, dhw, heating, regen, outdoor, flow, ret, retTarget, spread, dhwTemp,
 * dhwTarget, store, storeNote, rod, wpTitle, wpHeat, wpPower, wpStatus, links (Schlüssel mit Verlauf),
 * fire (Größe des Feuers: aus, glut, klein, mittel, gross), fireText (Status der Kaminsteuerung),
 * fireWarn (Status ist eine Warnung), flue (Abgastemperatur als Text).
 *
 * Für Anlagen, bei denen nicht alles bekannt ist: `null` lässt einen Text weg, noDhw, noStore und
 * noStove lassen Warmwasserspeicher, Kamin-Speicher und Kamin weg. Dazu storeName (sonst „Kamin“),
 * storeState (Zeile im Speicher), stoveLoads (Kamin lädt den Speicher, sonst wie regen) und
 * flueName (sonst „Abgas“).
 */
export function anlageSzene(d, p = "sz") {
  const links = new Set(d.links ?? []);
  const e = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const key = (k) => (k && links.has(k) ? ` data-key="${k}" class="link"` : "");
  const txt = (x, y, t, cls, k, anchor = "middle") =>
    t === null || t === undefined ? "" : `<text x="${x}" y="${y}" text-anchor="${anchor}" class="${cls}${k && links.has(k) ? " link" : ""}"${k && links.has(k) ? ` data-key="${k}"` : ""}>${e(t)}</text>`;
  const stop = (o, c, a = 1) => `<stop offset="${o}" stop-color="${c}" stop-opacity="${a}"/>`;
  const lin = (id, x2, y2, stops) => `<linearGradient id="${p}-${id}" x1="0" y1="0" x2="${x2}" y2="${y2}">${stops}</linearGradient>`;
  const tok = (id, name, fallback) => `<radialGradient id="${p}-${id}" cx=".5" cy=".5" r=".5">
    <stop offset="0" style="stop-color:var(${name},${fallback})"/><stop offset="1" style="stop-color:var(${name},${fallback})" stop-opacity="0"/></radialGradient>`;
  const schatten = (cx, cy, rx, ry = 7) => `<ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${ry}" fill="url(#${p}-schatten)"/>`;
  // Leitung: dunkler Mantel, farbiger Kern, bei Fluss wandernde Punkte
  const rohr = (d_, an, farbe) => `<path d="${d_}" class="mantel"/><path d="${d_}" class="kern" style="stroke:${an ? farbe : "var(--ds-surface-3,#353430)"}"/>${an ? `<path d="${d_}" class="fluss"/>` : ""}`;
  // Zylinder (Speicher): Körper mit Verlauf von links nach rechts, Deckel als Ellipse
  const zylinder = (cx, top, w, hgt, koerper, deckel, k) => {
    const x = cx - w / 2;
    const ry = w * 0.16;
    return `<g${key(k)}>${schatten(cx, top + hgt + 4, w * 0.75, 8)}
      <path d="M${x} ${top}v${hgt}a${w / 2} ${ry} 0 0 0 ${w} 0v-${hgt}z" fill="url(#${p}-${koerper})"/>
      <ellipse cx="${cx}" cy="${top}" rx="${w / 2}" ry="${ry}" fill="url(#${p}-${deckel})"/>
      <path d="M${x + 6} ${top + 10}v${hgt - 16}" stroke="#fff" stroke-opacity=".35" stroke-width="5" stroke-linecap="round"/></g>`;
  };
  const rippen = [];
  for (let i = 0; i < 9; i += 1) rippen.push(`<rect x="${222 + i * 9}" y="246" width="7" height="58" rx="3.5" fill="url(#${p}-rippe)"/>`);
  // Feuer im Brennraum (333–377 × 262–296): Flammen lodern versetzt, ihre Höhe folgt der Stufe;
  // bei Glut nur das glühende Bett mit kleinen Flämmchen.
  const stufe = d.fire && d.fire !== "aus" ? d.fire : null;
  const faktor = { glut: 0.28, klein: 0.55, mittel: 0.8, gross: 1.08 }[stufe] ?? 0;
  const flamme = (x, w, hgt, farbe, verz) => {
    const hh = Math.round(hgt * faktor * 10) / 10;
    return `<path class="flamme" style="animation-delay:${verz}s;transform-origin:${x}px 296px" d="M${x - w / 2} 296C${x - w * 0.62} ${296 - hh * 0.45} ${x - w * 0.05} ${296 - hh * 0.55} ${x + w * 0.04} ${296 - hh}C${x + w * 0.2} ${296 - hh * 0.6} ${x + w * 0.66} ${296 - hh * 0.42} ${x + w / 2} 296Q${x} ${299} ${x - w / 2} 296z" fill="${farbe}"/>`;
  };
  const bett = stufe === "glut" ? 7 : 5;
  const feuer = stufe
    ? `<g class="feuer ${stufe}"><rect x="333" y="262" width="44" height="34" rx="4" fill="url(#${p}-feuer)"/>
       <g clip-path="url(#${p}-brennraum)">
       ${flamme(344, 16, 26, "#e8742c", 0)}${flamme(366, 16, 24, "#e8742c", -0.5)}${flamme(355, 20, 31, "#f29a3a", -0.25)}
       ${flamme(348, 9, 16, "#ffd27a", -0.7)}${flamme(361, 10, 19, "#ffd27a", -0.35)}${flamme(355, 7, 12, "#fff3c4", -0.15)}
       <rect class="bett" x="336" y="${296 - bett}" width="38" height="${bett}" rx="2.5" fill="#ff8a3a"/></g></g>`
    : `<rect x="333" y="262" width="44" height="34" rx="4" fill="#141312"/><path d="M336 265h18l-18 16z" fill="#fff" opacity=".08"/>`;
  const glut = stufe
    ? `<ellipse class="glut" cx="355" cy="279" rx="${stufe === "gross" ? 54 : 44}" ry="${stufe === "gross" ? 38 : 30}" fill="url(#${p}-glut)"${stufe === "glut" ? ' opacity=".6"' : ""}/>`
    : "";
  const kaminText = [d.fireText, stufe && d.flue ? (d.fireText ? d.flue : `${d.flueName ?? "Abgas"} ${d.flue}`) : null].filter(Boolean).join(" · ");
  const waerme = d.heating ? `<ellipse cx="262" cy="276" rx="66" ry="44" fill="url(#${p}-boden)"/>` : "";
  const wp = waermepumpeBild(d.art, `${p}-wp`).replace('<svg class="wp', '<svg x="-6" y="58" width="168" height="123" class="wp');
  // Zeilen unter dem Außengerät rücken auf, wenn eine fehlt
  const zeilen = [[d.wpHeat, "heating_power"], [d.wpPower, d.wpPowerKey], [d.wpStatus, "status"]].filter(([t]) => t !== null && t !== undefined);
  const breite = d.noStore && d.noStove ? 345 : 420;
  return `<svg class="szene" viewBox="0 0 ${breite} 400" role="img" aria-label="Anlage">
  <defs>
    ${lin("tank", 1, 0, stop(0, "#d9d4ca") + stop(0.35, "#fbfaf6") + stop(1, "#b8b2a6"))}
    ${lin("tankdeckel", 1, 1, stop(0, "#ffffff") + stop(1, "#dcd7cd"))}
    ${lin("puffer", 1, 0, stop(0, "#7a5a3e") + stop(0.35, "#b9875c") + stop(1, "#5d4430"))}
    ${lin("pufferdeckel", 1, 1, stop(0, "#c99a70") + stop(1, "#8a6546"))}
    ${lin("wand", 1, 0, stop(0, "#cfc9bd") + stop(1, "#a9a397"))}
    ${lin("wandoben", 0, 1, stop(0, "#f2efe8") + stop(1, "#dcd7cd"))}
    ${lin("rippe", 1, 0, stop(0, "#f7f5f0") + stop(0.6, "#e6e1d8") + stop(1, "#c2bcb0"))}
    ${lin("ofen", 1, 0, stop(0, "#4a4844") + stop(0.4, "#34332f") + stop(1, "#1f1e1c"))}
    ${lin("ofenoben", 0, 1, stop(0, "#5c5a55") + stop(1, "#3a3936"))}
    ${lin("feuer", 0, 1, stop(0, "#1a0d07") + stop(0.6, "#4a1e0c") + stop(1, "#9a3f17"))}
    <clipPath id="${p}-brennraum"><rect x="333" y="262" width="44" height="34" rx="4"/></clipPath>
    <radialGradient id="${p}-glut" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#f0a040" stop-opacity=".35"/><stop offset="1" stop-color="#f0a040" stop-opacity="0"/></radialGradient>
    ${tok("schatten", "--ds-img-shadow", "rgba(0,0,0,.5)")}
    ${tok("boden", "--ds-img-floor", "rgba(237,201,110,.1)")}
  </defs>
  ${waerme}${glut}
  <g${key("compressor_1")}>${wp}</g>
  <path d="M170 28l12-10v282l-12 10z" fill="url(#${p}-wand)"/>
  <path d="M158 28l12-10h12l-12 10z" fill="url(#${p}-wandoben)"/>
  <rect x="158" y="28" width="12" height="282" fill="url(#${p}-wand)" opacity=".85"/>
  ${[
    !d.noDhw && ["M204 134V150H217", d.running && d.dhw, "var(--c-dhw)"],
    ["M204 134V210", d.running && !d.dhw, "var(--c-flow)"],
    ["M204 210V272H218", (d.running && !d.dhw) || d.regen, d.regen && !d.running ? "var(--c-store)" : "var(--c-flow)"],
    !d.noStore && ["M338 186V210H204", d.regen, "var(--c-store)"],
    !d.noStore && !d.noStove && ["M358 226V188", d.stoveLoads ?? d.regen, "var(--c-store)"],
    ["M150 134H204", d.running, d.dhw ? "var(--c-dhw)" : "var(--c-flow)"],
  ].filter(Boolean).sort((a, b) => Number(a[1]) - Number(b[1])).map(([pfad, an, farbe]) => rohr(pfad, an, farbe)).join("")}
  ${d.noDhw ? "" : `${zylinder(252, 44, 70, 130, "tank", "tankdeckel", "hot_water_temperature")}
  ${d.rod ? `<rect x="226" y="150" width="30" height="5" rx="2.5" fill="#e8735f"/><ellipse cx="241" cy="152" rx="26" ry="10" fill="#e8735f" opacity=".25"/>` : ""}
  ${txt(252, 104, d.dhwTemp, "auf-hell gross", "hot_water_temperature")}
  ${txt(252, 122, "Warmwasser", "auf-hell klein")}
  ${d.rod ? txt(252, 140, "Heizstab an", "auf-hell klein warn", "flange_heater_e9") : ""}`}
  ${d.noStore ? "" : `${zylinder(358, 44, 70, 130, "puffer", "pufferdeckel", "regenerative_temperature")}
  ${txt(358, 108, d.store, "auf-dunkel gross", "regenerative_temperature")}
  ${txt(358, 126, d.storeName ?? "Kamin", "auf-dunkel klein")}
  ${txt(358, 143, d.storeState, "auf-dunkel klein", "store_state")}`}
  <g${key("flow_temperature")}>${schatten(261, 312, 50)}
    <rect x="218" y="240" width="88" height="70" rx="6" fill="#cfc9bd"/>${rippen.join("")}
    <rect x="216" y="236" width="92" height="8" rx="4" fill="url(#${p}-rippe)"/></g>
  ${d.noStove ? "" : `<g${key("fireplace")}>${schatten(355, 322, 42)}
    <rect x="322" y="230" width="66" height="88" rx="8" fill="url(#${p}-ofen)"/>
    <rect x="318" y="226" width="74" height="10" rx="4" fill="url(#${p}-ofenoben)"/>
    ${feuer}</g>`}
  ${txt(80, 206, d.outdoor, "wert", "outdoor_temperature")}
  ${txt(80, 224, d.outdoor === null ? null : "Außenluft", "cap")}
  ${txt(12, 268, d.wpTitle, "wert", "compressor_1", "start")}
  ${zeilen.map(([t, k], i) => txt(12, 288 + 17 * i, t, "cap", k, "start")).join("\n  ")}
  ${txt(252, 196, d.dhwTarget === null || d.noDhw ? null : `Soll ${d.dhwTarget}`, "cap", "hot_water_target_current")}
  ${txt(358, 212, d.storeNote, "cap")}
  ${txt(262, 338, "Heizung", "cap")}
  ${kaminText ? txt(355, 338, kaminText, d.fireWarn ? "cap warn" : "cap feuer-text", d.flue && stufe ? "flue_gas" : "fireplace_status") : ""}
  ${txt(196, 362, d.flow, "wert", "flow_temperature", "start")}
  ${txt(334, 362, d.ret, "wert", "return_temperature", "end")}
  ${txt(196, 379, d.flow === null ? null : "Vorlauf", "cap", "flow_temperature", "start")}
  ${txt(334, 379, d.ret === null ? null : "Rücklauf", "cap", "return_temperature", "end")}
  ${txt(262, 396, [d.retTarget === null ? null : `Soll Rücklauf ${d.retTarget}`, d.spread ? `Spreizung ${d.spread}` : null].filter(Boolean).join(" · "), "cap", "return_target_temperature")}
</svg>`;
}

/** Aussehen und Bewegung des Anlagenbilds; braucht TOKENS am selben Element. */
export const SZENE_CSS = `
.wp .rotor { transform-box: view-box; transform-origin: 80px 88px; }
.wp.laeuft .rotor { animation: szene-dreht 1.8s linear infinite; }
@media (prefers-reduced-motion: reduce) { .wp.laeuft .rotor { animation: none; } }

.szene-box { width: 100%; max-width: 640px; margin: 0 auto; }
.szene { --c-flow: var(--ds-warn); --c-dhw: var(--ds-ok); --c-store: #d9894f; width: 100%; height: auto; display: block; overflow: visible; }
.szene text { fill: var(--ds-text); font-size: 13px; }
.szene .wert { font-size: 16px; font-weight: 600; }
.szene .cap { fill: var(--ds-text-2); font-size: 12px; }
.szene .gross { font-size: 15px; font-weight: 700; }
.szene .klein { font-size: 9.5px; font-weight: 600; letter-spacing: .02em; }
.szene .auf-hell { fill: #2a2925; }
.szene .auf-dunkel { fill: #fff6ea; }
.szene .warn { fill: #c2412d; }
.szene .mantel { fill: none; stroke: rgba(0, 0, 0, .28); stroke-width: 9; stroke-linecap: round; stroke-linejoin: round; }
.szene .kern { fill: none; stroke-width: 5.5; stroke-linecap: round; stroke-linejoin: round; }
.szene .fluss { fill: none; stroke: rgba(255, 255, 255, .8); stroke-width: 5.5; stroke-dasharray: 2 12; stroke-linecap: round; stroke-linejoin: round; animation: szene-fliesst 1.2s linear infinite; }
@media (prefers-reduced-motion: reduce) { .szene .fluss { animation: none; } }
/* Kaminfeuer: Flammen strecken und neigen sich versetzt, die Glut atmet */
.szene .flamme { transform-box: view-box; animation: szene-lodert 1.1s ease-in-out infinite alternate; }
.szene .glut { animation: szene-glimmt 2.4s ease-in-out infinite alternate; }
.szene .feuer-text { fill: #f0a040; }
:host([hell]) .szene .feuer-text { fill: #b5612a; }
@keyframes szene-lodert {
  0% { transform: scale(1, 1) skewX(0deg); opacity: .95; }
  35% { transform: scale(.92, 1.12) skewX(-4deg); opacity: 1; }
  70% { transform: scale(1.06, .9) skewX(3deg); opacity: .85; }
  100% { transform: scale(.97, 1.06) skewX(-2deg); opacity: 1; }
}
@keyframes szene-glimmt { from { opacity: .7; } to { opacity: 1; } }
@media (prefers-reduced-motion: reduce) { .szene .flamme, .szene .glut { animation: none; } }
:host([hell]) .szene { --c-store: #b5612a; }
.szene .link { cursor: pointer; }
.szene .link:focus-visible { outline: 2px solid var(--ds-gold); outline-offset: 2px; }
@keyframes szene-dreht { to { transform: rotate(360deg); } }
@keyframes szene-fliesst { to { stroke-dashoffset: -28; } }
`;
/* <<< gemeinsam: anlage.js */

/** Legt die Variablen von Home Assistant auf die Tokens, damit eingebettete Bausteine mitziehen. */
export const HA_BRIDGE = `
:host {
  --primary-color: var(--ds-gold); --text-primary-color: var(--ds-on-gold);
  --primary-background-color: var(--ds-bg); --secondary-background-color: var(--ds-surface-2);
  --card-background-color: var(--ds-surface); --ha-card-background: var(--ds-surface);
  --ha-card-border-radius: var(--ds-radius-l); --primary-text-color: var(--ds-text);
  --secondary-text-color: var(--ds-text-2); --disabled-text-color: var(--ds-text-3);
  --divider-color: var(--ds-line); --error-color: var(--ds-error); --warning-color: var(--ds-warn);
  --success-color: var(--ds-ok); --info-color: var(--ds-info); --mdc-theme-primary: var(--ds-gold);
  color: var(--ds-text); -webkit-font-smoothing: antialiased;
}
`;

/** Reiter der Navigation: Schlüssel und Name. */
export const TABS = [["overview", "Übersicht"], ["settings", "Einstellungen"], ["efficiency", "Effizienz"], ["diagnose", "Diagnose"], ["ai", "KI"]];

const NAV_ICON = {
  overview: '<path d="M4 10.5 12 4l8 6.5V20H4z"/><path d="M9.5 20v-5.5h5V20"/>',
  settings: '<path d="M5 7h9M18 7h1M5 17h1M10 17h9"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>',
  efficiency: '<path d="M4 19h16"/><path d="M7 15v-3M12 15V8M17 15v-5"/>',
  diagnose: '<circle cx="10.5" cy="10.5" r="5.5"/><path d="m15 15 5 5"/>',
  ai: '<path d="M12 4l1.6 4.4L18 10l-4.4 1.6L12 16l-1.6-4.4L6 10l4.4-1.6z"/><path d="M18.5 15.5l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7z"/>',
};

/** Linien-Icon eines Reiters (24×24, Strichstärke wie in Portier). */
export function navIcon(id) {
  return `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${NAV_ICON[id] ?? ""}</svg>`;
}

/* ------------------------------------------------------------ Stile */

const STYLE = `
:host {
  /* Panel-Namen auf die Tokens von „Anthrazit & Gold“ */
  --ink: var(--ds-text); --ink-2: var(--ds-text-2); --ink-3: var(--ds-text-3);
  --plane: var(--ds-bg); --surface: var(--ds-surface); --surface-2: var(--ds-surface-2);
  --rule: var(--ds-line); --accent: var(--ds-gold); --radius: var(--ds-radius-l);
  /* Leitungen im Anlagenbild: warm für Vorlauf, kühl für Luft, Grün für Warmwasser, Kupfer für den Kamin */
  --c-flow: var(--ds-warn); --c-return: var(--ds-info); --c-dhw: var(--ds-ok); --c-store: #d9894f;
  --c-air: var(--ds-text-3); --c-warn: var(--ds-error); --c-ok: var(--ds-ok);
  display: flex; flex-direction: column; min-height: 100vh;
  background: var(--plane); color: var(--ink);
  font-family: var(--ha-font-family-body, Roboto, system-ui, sans-serif);
  font-size: 15px; line-height: 1.45; -webkit-font-smoothing: antialiased;
}
:host([hell]) { --c-store: #b5612a; }
* { box-sizing: border-box; }
[hidden] { display: none !important; }
button, input, select { font: inherit; color: inherit; -webkit-tap-highlight-color: transparent; }
:focus-visible { outline: 2px solid var(--ds-gold); outline-offset: 2px; }
a { color: var(--ds-gold-text); }

/* Home Assistant rückt das Panel um die Statusleiste des Handys ein (--oben). Der Kopf reicht bis unter sie,
   sonst schöbe er sich beim Scrollen hinter Uhr und Notch. */
.bar { --oben: var(--safe-area-inset-top, 0px); position: sticky; top: 0; z-index: 5; display: flex; flex-wrap: wrap; align-items: center; gap: 4px;
  min-height: calc(var(--header-height, 56px) + var(--oben)); margin-top: calc(-1 * var(--oben)); padding: var(--oben) 12px 0;
  background: var(--ds-glass); -webkit-backdrop-filter: var(--ds-blur); backdrop-filter: var(--ds-blur); color: var(--ink); }

.bar h1 { flex: 1; margin: 0 0 0 8px; font-size: 20px; font-weight: 600; letter-spacing: -0.01em; }
/* Reiterleiste: schwebende Glasleiste unten wie in MOVA Cockpit und Portier, der gewählte Reiter
   als goldene Pille mit Namen. Unten 12px ohne Sicherheitsabstand, den hält die App schon frei. */
.nav { position: sticky; bottom: 12px; z-index: 5; display: flex; gap: 4px; width: calc(100% - 24px); max-width: 560px; margin: 0 auto 12px; padding: 6px;
  border: 1px solid var(--ds-line); border-radius: var(--ds-pill); background: var(--ds-glass);
  -webkit-backdrop-filter: var(--ds-blur); backdrop-filter: var(--ds-blur); box-shadow: var(--ds-shadow); }
.nav button { flex: 1 1 0; min-width: 0; min-height: 48px; display: flex; align-items: center; justify-content: center; gap: 6px; padding: 0 8px;
  border: 0; border-radius: var(--ds-pill); background: none; color: var(--ink-2); cursor: pointer; font-size: 14px; font-weight: 600; white-space: nowrap;
  transition: background .25s var(--ds-ease), color .2s, flex-grow .25s var(--ds-ease); }
.nav button svg { flex: none; }
.nav button span { overflow: hidden; text-overflow: ellipsis; }
.nav button:not([aria-selected="true"]) span { display: none; }
.nav button[aria-selected="true"] { flex-grow: 4.6; background: var(--ds-gold); color: var(--ds-on-gold); }

main { flex: 1; width: 100%; max-width: 1140px; margin: 0 auto; padding: 16px 24px 24px; }
section { background: var(--surface); border-radius: var(--radius); padding: 20px 22px; }
section + section { margin-top: 16px; }
h2 { margin: 0 0 14px; font-size: 17px; font-weight: 600; letter-spacing: -0.005em; display: flex; align-items: center; gap: 8px; }
h3 { margin: 18px 0 8px; font-size: 14px; font-weight: 600; }
.hero { display: grid; grid-template-columns: minmax(0, 1fr) 230px; gap: 8px 24px; align-items: center; }
.hero .bild svg { width: 100%; height: auto; display: block; }
.headline { margin: 4px 0 8px; font-size: 30px; line-height: 1.16; font-weight: 600; letter-spacing: -0.02em; text-wrap: balance; }
.detail { margin: 0; color: var(--ink-2); font-size: 16px; max-width: 40em; }
.pill { --tone: var(--ink-2); display: inline-flex; align-items: center; gap: 6px; padding: 5px 11px; border-radius: var(--ds-pill); font-size: 13px; font-weight: 600; white-space: nowrap;
  background: color-mix(in srgb, var(--tone) 16%, transparent); color: var(--ink); }
.pill::before { content: ""; width: 7px; height: 7px; border-radius: 50%; background: var(--tone); }
.pill.run { --tone: var(--ds-gold); }
.pill.warn { --tone: var(--ds-error); }
.pills { display: flex; flex-wrap: wrap; gap: 6px; margin: 12px 0 0; }
.hero .pills { grid-column: 1 / -1; margin: 0; }
.note { margin: 12px 0 0; padding: 12px 14px; border-radius: var(--ds-radius-s); background: color-mix(in srgb, var(--ds-error) 13%, transparent); font-size: 14px; }
.note.info { background: color-mix(in srgb, var(--ds-info) 13%, transparent); }
.note a { color: inherit; font-weight: 600; }

${SZENE_CSS}
.subtabs { display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 14px; }
.subtabs button { min-height: 38px; padding: 0 14px; border: 1px solid var(--rule); border-radius: var(--ds-pill); background: var(--surface); color: var(--ink-2); cursor: pointer; font-size: 14px; font-weight: 600;
  transition: background .25s var(--ds-ease), color .2s; }
.subtabs button[aria-selected="true"] { border-color: transparent; background: var(--ds-gold-soft); color: var(--ds-gold-text); }
.schema { width: 100%; height: auto; display: block; margin-top: 4px; }
.schema text { fill: var(--ink); font-size: 13px; }
.schema .cap { fill: var(--ink-2); font-size: 12px; }
.schema .val { font-size: 19px; font-weight: 600; }
.schema .box { fill: var(--surface-2); stroke: none; }
.schema .pipe { fill: none; stroke-width: 5; stroke-linecap: round; opacity: 0.9; }
.schema .flow { stroke-dasharray: 2 12; stroke-width: 5; stroke-linecap: round; fill: none; stroke: var(--surface); opacity: 0.9; }
.schema.on .flow { animation: move 1.2s linear infinite; }
@keyframes move { to { stroke-dashoffset: -28; } }
@media (prefers-reduced-motion: reduce) { .schema.on .flow { animation: none; } }
/* Drehung auf eigener Gruppe: die CSS-Animation ersetzt sonst das translate der Lage. */
.schema .fan { transform-origin: center; transform-box: fill-box; }
.schema.on .fan { animation: spin 2.4s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .schema.on .fan { animation: none; } }

.facts { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: var(--ds-gap); margin: 0; }
.facts > div { min-width: 0; padding: 14px 16px; border-radius: var(--ds-radius-m); background: var(--surface-2); }
.facts dt { color: var(--ink-2); font-size: 13px; }
.facts dd { margin: 2px 0 0; font-size: 22px; font-weight: 600; letter-spacing: -0.015em; }
.facts small { display: block; color: var(--ink-2); font-size: 12px; font-weight: 400; letter-spacing: 0; }

.row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; margin: 10px 0; }
.row label { color: var(--ink-2); font-size: 14px; }
input[type=number], input[type=text], select { min-height: 40px; padding: 7px 12px; border: 1px solid var(--rule); border-radius: var(--ds-radius-s); background: var(--surface-2); font-size: 14px; }
input[type=number] { width: 7.5em; }
.plain, .solid { min-height: 40px; padding: 0 16px; border-radius: var(--ds-pill); cursor: pointer; font-size: 14px; font-weight: 600;
  transition: background .2s var(--ds-ease), transform .2s var(--ds-ease); }
.plain { border: 1px solid var(--rule); background: var(--surface-2); }
.solid { border: 0; background: var(--ds-gold); color: var(--ds-on-gold); }
/* Kleine Knöpfe in Listen nur gold getönt, damit nicht die ganze Seite gold ist. */
.solid.small { background: var(--ds-gold-soft); color: var(--ds-gold-text); }
.plain:active:not(:disabled), .solid:active:not(:disabled) { transform: scale(.97); }
.plain:disabled, .solid:disabled { opacity: 0.45; cursor: default; }
.muted { color: var(--ink-2); font-size: 14px; }
.intro { margin: 0 0 10px; color: var(--ink-2); font-size: 14px; max-width: 52em; }

.findings { list-style: none; margin: 0; padding: 0; }
.findings li { display: flex; gap: 12px; padding: 12px 0; border-top: 1px solid var(--rule); font-size: 14px; }
.findings li:first-child { border-top: 0; }
.findings .mark { flex: none; width: 24px; height: 24px; border-radius: 50%; display: grid; place-items: center; font-size: 13px; font-weight: 700;
  background: var(--ds-gold-soft); color: var(--ds-gold-text); }
.findings .act { margin-left: auto; flex: none; align-self: flex-start; white-space: nowrap; }

.table-wrap { overflow-x: auto; margin: 6px -4px 0; }
table { width: 100%; border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; }
th, td { padding: 8px 6px; text-align: left; border-top: 1px solid var(--rule); vertical-align: top; }
th { color: var(--ink-2); font-weight: 400; border-top: 0; }
td.num, th.num { text-align: right; }
tr.changed td { background: var(--ds-gold-soft); }
.tag { display: inline-block; padding: 2px 8px; border-radius: var(--ds-pill); font-size: 12px; font-weight: 600; background: var(--surface-3, var(--ds-surface-3)); white-space: nowrap; }
.tag.unverified { background: color-mix(in srgb, var(--ds-warn) 22%, transparent); }
.tag.changed { background: var(--ds-gold-soft); color: var(--ds-gold-text); }
.tag.ok { background: color-mix(in srgb, var(--ds-ok) 18%, transparent); }
button.info { width: 24px; height: 24px; padding: 0; border: 1px solid var(--rule); border-radius: 50%; background: var(--surface-2); cursor: pointer; font-size: 12px; font-style: italic; font-family: Georgia, serif; vertical-align: middle; }
button.info[aria-expanded="true"] { background: var(--ds-gold); border-color: var(--ds-gold); color: var(--ds-on-gold); }
.notebox { margin: 4px 0 0; color: var(--ink-2); font-size: 12px; max-width: 46em; }
.edit { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-top: 6px; }
.edit input { width: 6em; }
.small { min-height: 32px; padding: 0 12px; font-size: 13px; }

table.bits th.sit { min-width: 4.2em; line-height: 1.25; padding-left: 4px; padding-right: 4px; }
table.bits th.sit small { display: block; font-size: 11px; }
table.bits td.share { min-width: 3em; padding-left: 4px; padding-right: 6px; }
table.bits .bit { position: sticky; left: 0; z-index: 1; background: var(--surface); width: 8.5em; min-width: 8.5em; }
table.bits td.bit b { display: block; font-weight: 600; }
table.bits td.bit small { display: block; color: var(--ink-2); font-size: 12px; line-height: 1.3; }
.only-narrow { display: none; }

.settings { display: grid; gap: 4px; }
.setting { padding: 14px 0; border-top: 1px solid var(--rule); }
.setting:first-child { border-top: 0; padding-top: 2px; }
.set-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
.set-name { font-size: 15px; font-weight: 600; }
.set-value { font-size: 22px; font-weight: 600; letter-spacing: -0.015em; white-space: nowrap; font-variant-numeric: tabular-nums; }
.small-text { font-size: 12px; margin: 2px 0 0; }
.help { margin: 8px 0 0; padding: 10px 12px; border-radius: var(--ds-radius-s); background: var(--surface-2); font-size: 14px; max-width: 46em; }
.help .hub { color: var(--ink-2); }
.stepper { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 8px; }
.stepper input { width: 5.5em; text-align: center; }
.round { width: 40px; height: 40px; min-height: 40px; padding: 0; border-radius: 50%; font-size: 18px; line-height: 1; }
.seg { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
.seg button { min-height: 36px; padding: 0 14px; border: 0; border-radius: var(--ds-pill); background: var(--surface-2); color: var(--ink-2); cursor: pointer; font-size: 14px; font-weight: 600;
  transition: background .25s var(--ds-ease), color .2s; }
.seg button.on { background: var(--ds-gold); color: var(--ds-on-gold); opacity: 1; }
.seg button:disabled:not(.on) { opacity: 0.45; cursor: default; }
dialog.confirm { border: 1px solid var(--rule); border-radius: var(--radius); padding: 22px; max-width: min(420px, 92vw); background: var(--surface); color: var(--ink); box-shadow: var(--ds-shadow); }
dialog.confirm::backdrop { background: rgba(0, 0, 0, 0.45); -webkit-backdrop-filter: blur(4px); backdrop-filter: blur(4px); }
dialog.confirm h2 { font-size: 18px; font-weight: 600; line-height: 1.35; }
.row.end { justify-content: flex-end; margin-bottom: 0; }
.changes { list-style: none; margin: 0; padding: 0; font-size: 14px; }
.changes li { display: flex; gap: 12px; padding: 8px 0; border-top: 1px solid var(--rule); }
.changes li:first-child { border-top: 0; }
.changes .when { color: var(--ink-2); flex: none; font-variant-numeric: tabular-nums; }
.chart { width: 100%; height: auto; display: block; }
.chart .grid { stroke: var(--rule); stroke-width: 1; }
.chart .tick { fill: var(--ink-3); font-size: 11px; font-variant-numeric: tabular-nums; }
.chart .line { fill: none; stroke-width: 2.2; stroke-linejoin: round; stroke-linecap: round; }
.chart .band { fill: color-mix(in srgb, var(--ds-ok) 14%, transparent); }
.chart .ratio { fill: none; stroke: var(--ds-gold); stroke-width: 2; }
.chart .ratio-dot { fill: var(--surface); stroke: var(--ds-gold); stroke-width: 2; }
.chart.tappable { cursor: pointer; touch-action: pan-y; }
.chart .picked { fill: var(--ink); opacity: 0.1; }
.chart .cursor { stroke: var(--ink-2); stroke-width: 1.5; }
.readout { margin: 8px 0 0; font-size: 14px; font-weight: 600; }
.legend { display: flex; flex-wrap: wrap; gap: 4px 16px; margin-top: 8px; color: var(--ink-2); font-size: 13px; }
.legend i { display: inline-block; width: 12px; height: 12px; border-radius: 4px; margin-right: 6px; vertical-align: -1px; }
.legend i.dot { border-radius: 50%; border: 2px solid var(--ds-gold); background: var(--surface); }
.legend i.bandkey { background: color-mix(in srgb, var(--ds-ok) 22%, transparent); }

.link { cursor: pointer; }
svg text.link:hover, svg rect.link:hover { opacity: 0.75; }
.pill.link:hover { filter: brightness(1.08); }
dl.facts div.link { transition: background .2s var(--ds-ease); }
dl.facts div.link:hover { background: var(--ds-surface-3); }
span.link:hover { text-decoration: underline; text-underline-offset: 3px; }
.link:focus-visible { outline: 2px solid var(--ds-gold); outline-offset: 2px; border-radius: 4px; }
dl.facts div.link:focus-visible { border-radius: var(--ds-radius-m); }
pre.export { margin: 0; max-height: 55vh; overflow: auto; padding: 14px; border-radius: var(--ds-radius-s); background: var(--surface-2);
  font: 12px/1.45 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; white-space: pre-wrap; overflow-wrap: anywhere; }
pre.export + p { margin-top: 8px; }
table.days th small { display: block; font-size: 11px; }
table.days td { white-space: nowrap; }
table.days th, table.days td { padding-left: 3px; padding-right: 3px; }
table.days th:first-child, table.days td:first-child { padding-left: 0; }
ul.questions { margin: 0 0 8px; padding-left: 20px; font-size: 14px; }
ul.questions li { margin: 4px 0; }

@media (max-width: 600px) {
  main { padding: 12px 12px 20px; }
  section { padding: 16px 14px; }
  .hero { grid-template-columns: minmax(0, 1fr) 112px; gap: 4px 12px; }
  .headline { font-size: 23px; }
  .pill { padding: 5px 10px; gap: 5px; font-size: 12.5px; }
  .facts { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .facts > div { padding: 12px 14px; }
  .facts dd { font-size: 19px; }
  .hide-narrow { display: none; }
  .set-value { font-size: 18px; }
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
    const hell = hass?.themes?.darkMode === false;
    if (hell !== this.hasAttribute("hell")) this.toggleAttribute("hell", hell);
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
    const kamin = [this._info.flue_gas, this._info.fireplace_status].map((id) => (id ? states[id]?.state : ""));
    return [...this._info.points.map((p) => (p.entity_id ? states[p.entity_id]?.state : "")), ...kamin].join("|");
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
    const style = h("style", {}, TOKENS + HA_BRIDGE + STYLE);
    this._menu = document.createElement("ha-menu-button");
    this._tabs = {};
    const nav = h("nav", { class: "nav", role: "tablist", "aria-label": "Bereiche" });
    for (const [id, label] of TABS) {
      const b = h("button", { role: "tab", "aria-label": label, title: label, onclick: () => this._setTab(id) });
      b.innerHTML = `${navIcon(id)}<span>${label}</span>`;
      this._tabs[id] = b;
      nav.append(b);
    }
    this._main = h("main");
    this.shadowRoot.append(style, h("div", { class: "bar" }, this._menu, h("h1", {}, "Wärmepumpe")), this._main, nav);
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
      h("span", this._linkAttrs("compressor_1", { class: `pill ${running ? "run" : ""}` }), running ? "Verdichter an" : "Verdichter aus"),
      h("span", this._linkAttrs("operating_mode", { class: "pill", title: `Betriebsmodus ${this._stateName("operating_mode")}` }), this._stateName("operating_mode")),
      h("span", this._linkAttrs("smart_grid", { class: "pill", title: `Smart Grid: ${this._stateName("smart_grid")}` }), `SG ${sgShort(v.smart_grid, this._stateName("smart_grid"))}`),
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

  /** Plastisches Modell der Anlage (siehe `anlageSzene`). */
  _schema(v, running) {
    const temp = (key) => fmt(v[key], 1, "°C");
    const regen = this._byKey.regenerative_temperature;
    const regenWeird = regen && !regen.verified && (v.regenerative_temperature === 0 || v.regenerative_temperature === null);
    const regenOn = v.lock === "regenerative";
    const meter = this._meterW();
    const links = this._info.points.map((p) => p.key).filter((k) => entityFor(this._info, k));
    for (const k of ["temperature_spread", "meter_power", "flue_gas", "fireplace_status"]) if (entityFor(this._info, k)) links.push(k);
    const abgas = this._abgas();
    const box = h("div", { class: "szene-box" });
    box.innerHTML = anlageSzene({
      art: bildArt(v),
      running,
      dhw: v.status === "hot_water",
      heating: running && v.status !== "hot_water",
      regen: regenOn,
      ...this._kamin(abgas, regenOn),
      flue: abgas === null ? null : fmt(abgas, 0, "°C"),
      outdoor: temp("outdoor_temperature"),
      flow: temp("flow_temperature"),
      ret: temp("return_temperature"),
      retTarget: fmt(v.return_target_temperature, 1, "°C"),
      spread: spread(v) === null ? null : fmt(spread(v), 1, "K"),
      dhwTemp: temp("hot_water_temperature"),
      dhwTarget: fmt(v.hot_water_target_current, 1, "°C"),
      store: regenWeird ? "prüfen" : temp("regenerative_temperature"),
      storeNote: regenWeird ? "siehe Diagnose" : "",
      rod: Boolean(v.flange_heater_e9),
      wpTitle: running ? "Verdichter an" : "Verdichter aus",
      wpHeat: `Wärme ${fmtPower(v.heating_power)}`,
      wpPower: electricText(meter, v.electrical_power),
      wpPowerKey: meter === null ? "electrical_power" : "meter_power",
      wpStatus: this._stateName("status"),
      links,
    });
    return box;
  }

  _svgText(x, y, text, cls, anchor, key) {
    const link = key && entityFor(this._info, key);
    return svg("text", { x, y, class: link ? `${cls} link` : cls, "text-anchor": anchor, "data-key": link ? key : null }, text);
  }

  _svgBox(x, y, w, hh, key) {
    const link = key && entityFor(this._info, key);
    return svg("rect", { x, y, width: w, height: hh, rx: 12, class: link ? "box link" : "box", "data-key": link ? key : null });
  }

  /** Feuer im Anlagenbild: Stufe, Statustext, Warnung (siehe `kaminFeuer`). */
  _kamin(abgas, regen) {
    const id = this._info.fireplace_status;
    const status = id ? this._hass?.states?.[id]?.state : null;
    const k = kaminFeuer({ status, abgas, regen, mitStatus: Boolean(id), mitFuehler: Boolean(this._info.flue_gas) });
    const warn = ["overheated", "no ignition"].includes(String(status ?? "").toLowerCase());
    return { fire: k.stufe, fireText: k.text === "Bereit" ? null : k.text, fireWarn: warn };
  }

  /** Abgastemperatur des Kamins in °C oder null (nur mit eingerichtetem Fühler). */
  _abgas() {
    const id = this._info?.flue_gas;
    const value = id ? Number(this._hass?.states?.[id]?.state) : NaN;
    return Number.isFinite(value) ? value : null;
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
          v.environmental_energy ? `Jahresarbeitszahl seit Einbau ${fmt(heatTotal / v.environmental_energy, 2)}, beides vom WPM gerechnet, nicht gemessen` : null, "environmental_energy"),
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
    const groups = SETTING_GROUPS.filter((g) => g.keys.some((k) => this._byKey[k]));
    const ids = [...groups.map((g) => g.title), "Verlauf"];
    if (!ids.includes(this._setGroup)) this._setGroup = ids[0];
    const sub = h("div", { class: "subtabs", role: "tablist", "aria-label": "Themen" },
      ids.map((id) => h("button", { role: "tab", "aria-selected": String(id === this._setGroup),
        onclick: () => { this._setGroup = id; this._render(); } }, id)));
    main.append(sub);
    const group = groups.find((g) => g.title === this._setGroup);
    if (group) {
      const rows = group.keys.map((k) => this._byKey[k]).filter(Boolean).map((p) => this._settingRow(p, admin));
      main.append(h("section", {},
        h("div", { class: "settings" }, rows),
        h("p", { class: "muted small-text", style: "margin-top:12px" },
          "Jede Änderung geht nach einer Rückfrage direkt an den Wärmepumpenmanager. Über das „i“ steht, was eine Einstellung bewirkt. ",
          "Die Grenzen sind enger als am WPM, damit nichts Unsinniges ankommt.")));
    } else {
      main.append(this._changesSection());
    }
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
        !useMeter && !counterUnverified ? h("p", { class: "muted small-text" }, "Die Arbeitszahl teilt die Wärme durch den Stromverbrauch, den die Wärmepumpe selbst ausrechnet, nicht misst (Register 334–336). Er kann deutlich vom echten Verbrauch abweichen.") : null,
        useMeter ? h("p", { class: "muted small-text" }, "Die Arbeitszahl teilt die Wärme der Wärmepumpe durch deinen eigenen Stromzähler. Eine Stromklemme ist nicht ganz genau; über mehrere Tage gleicht sich das aus.") : null,
        useMeter ? h("p", { class: "muted small-text" }, totalFactorHint(compareCounter(e.rows))) : null),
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

  /** Tipp ins Diagramm: Stelle in Einheiten der Zeichnung. */
  _chartX(ev, W) {
    const rect = ev.currentTarget.getBoundingClientRect();
    return ((ev.clientX - rect.left) / rect.width) * W;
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
    const picked = rows.findIndex((r) => r.day === this._pickedDay);
    if (picked >= 0) parts.push(svg("rect", { x: M.l + picked * bw, y: M.t, width: bw, height: H - M.t - M.b, class: "picked" }));
    const pick = (ev) => {
      const i = Math.floor((this._chartX(ev, W) - M.l) / bw);
      this._pickedDay = rows[i] && i !== picked ? rows[i].day : null;
      this._render();
    };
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
      tappable(svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart tappable", role: "img", "aria-label": "Wärme je Tag" }, parts), pick),
      h("p", { class: "readout", role: "status" }, picked >= 0 ? barText(rows[picked]) : "Tippe auf einen Tag, um die Werte zu lesen."),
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
    const shown = this._pickedTime >= from && this._pickedTime <= to;
    if (shown) parts.push(svg("line", { x1: x(this._pickedTime), x2: x(this._pickedTime), y1: M.t, y2: H - M.b, class: "cursor" }));
    const pick = (ev) => {
      const px = this._chartX(ev, W);
      const again = shown && Math.abs(px - x(this._pickedTime)) <= 14;
      const inside = px >= M.l - 12 && px <= W - M.r + 12;
      this._pickedTime = again || !inside ? null : Math.max(from, Math.min(to, from + ((px - M.l) / (W - M.l - M.r)) * (to - from)));
      this._render();
    };
    return h("div", {},
      tappable(svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart tappable", role: "img", "aria-label": "Temperaturen der letzten 24 Stunden" }, parts), pick),
      h("p", { class: "readout", role: "status" }, shown ? lineText(series, this._names, this._pickedTime) : "Tippe ins Diagramm, um die Werte zu lesen."),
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
            ? `Der Stromverbrauch-Zähler der Wärmepumpe (Register 334–336) weicht von deinem Zähler ab: An ${cmp.days} Tagen lag er im Mittel bei ${fmt(cmp.median * 100, 0)}\u00a0% deines Zählers. Die Wärmepumpe rechnet diesen Wert nur aus, sie misst ihn nicht. Die Arbeitszahlen für heute, 7 und 30 Tage nehmen deshalb deinen Zähler.`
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
