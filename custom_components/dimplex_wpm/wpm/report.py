"""Export für eine KI: alle Daten, die für Vorschläge zur Optimierung nötig sind, als Markdown.

Der Text erklärt der KI die Anlage und die Regelung, nennt die änderbaren Einstellungen mit
ihren Grenzen und enthält Tageswerte, Stundenwerte, Betrieb nach Außentemperatur, die letzten
Verdichterläufe, Änderungen an den Einstellungen und Hinweise zur Datenqualität. Dieselben
Zahlen gibt es als ``data`` für Automationen.

Dieses Modul kennt Home Assistant nicht.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, tzinfo
from typing import Any

from .analysis import Finding
from .efficiency import EnergyLedger, Period, ratio as energy_ratio
from .operation import COOLING_KEYS, Bucket, OperationLog
from .points import Point

WEEKDAYS = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
CYCLE_DAYS = 7
MAX_CYCLE_ROWS = 150
DAY_ROWS = 60

KELVIN_KEYS = frozenset({"parallel_shift", "heating_hysteresis", "hot_water_hysteresis"})

SETTING_CONTEXT: dict[str, str] = {
    "hot_water_target": "Ziel beim Laden des Warmwassers im Normalbetrieb.",
    "hot_water_hysteresis": (
        "Nachgeladen wird, wenn das Warmwasser um diesen Wert unter dem Soll liegt. "
        "Größer: seltener, dafür länger laden."
    ),
    "hot_water_maximum": "Ziel im verstärkten Betrieb (Smart Grid grün, etwa bei PV-Überschuss).",
    "hot_water_minimum": "Ziel im abgesenkten Betrieb (Smart Grid rot).",
    "parallel_shift": (
        "Verschiebt die Heizkurve: +1 K heißt etwa 1 K mehr Rücklauf-Soll bei jeder "
        "Außentemperatur."
    ),
    "heating_curve_end": (
        "Rücklauf-Soll bei −20 °C außen, bestimmt die Steigung der Heizkurve. "
        "Kleine Schritte (1–2 K), dann einige Tage beobachten."
    ),
    "heating_hysteresis": (
        "Wie weit der Rücklauf um das Rücklauf-Soll schwanken darf, bevor der Verdichter "
        "startet oder stoppt. Größer: weniger Starts, längere Läufe, stärkere Schwankung."
    ),
    "room_target_temperature": "Nur wirksam mit Raumfühler am WPM (Raumregelung).",
    "fixed_target_temperature": (
        "Nur wirksam, wenn der Heizkreis auf Festwert statt Heizkurve steht."
    ),
    "operating_mode": (
        "Sommer: nur Warmwasser. Winter: Heizen und Warmwasser. Urlaub und Party nutzen "
        "Urlaubstage bzw. Partystunden. 2. Wärmeerzeuger: ohne Wärmepumpe."
    ),
    "smart_grid": (
        "Normal, verstärkt (Warmwasser bis Maximum, Heizung angehoben), stark verstärkt, "
        "abgesenkt; „Hardware-Eingang“: die Kontakte am WPM entscheiden. Wird oft von einer "
        "PV-Regelung gestellt, die eine Änderung wieder überschreibt."
    ),
    "external_lock": "Wirkt wie der Kontakt „Sperre extern“.",
    "party_hours": "Stunden ohne Absenkung im Betriebsmodus Party.",
    "vacation_days": "Tage mit Absenkung im Betriebsmodus Urlaub.",
}

SMART_GRID_SHORT = {
    "hardware_input": "HW",
    "normal": "N",
    "boost": "V",
    "strong_boost": "V3",
    "setback": "A",
}
"""Kürzel für die Stundenwerte."""

SITUATION_SHORT = {
    "heating": "H",
    "hot_water": "W",
    "defrost": "A",
    "locked_regenerative": "R",
    "flow_monitoring": "D",
    "off": "P",
}
SITUATION_TEXT = {
    "heating": "Heizen",
    "hot_water": "Warmwasser",
    "defrost": "Abtauen",
    "flow_monitoring": "Durchflussüberwachung",
    "off": "Aus (keine Anforderung)",
    "pool": "Schwimmbad",
    "cooling": "Kühlen",
    "locked": "Sperre",
    "mode_switch_delay": "Verzögerung Umschaltung",
}
MODE_SHORT = {"heating": "Heizen", "hot_water": "WW", "defrost": "Abtauen"}

FINDING_TEXT = {
    "zero": "{name} zeigt dauerhaft 0,0 (kein Fühler oder falsche Adresse).",
    "not_written": "{name} zeigt −99,9: Register nicht beschrieben oder Fühler fehlt.",
    "invalid_raw": "{name} liefert einen ungültigen Rohwert ({raw}).",
    "unknown_code": "{name}: unbekannter Code {code}.",
    "outdoor_implausible": "Außentemperatur unplausibel ({value} °C); Schreiben gesperrt.",
    "cop_implausible": "Leistungszahl im ruhigen Lauf unplausibel ({cop}).",
    "environmental_like_electric": "Wärme ÷ Register 334–336 = {ratio}: misst den Strom.",
    "environmental_low_ratio": "Wärme ÷ Register 334–336 = {ratio}: unplausibel.",
    "cooling_pump_while_heating": "{name} meldet „an“ beim Heizen (Bit vermutlich anders belegt).",
    "electrical_factor": "Register 377 passt besser mit Faktor {suggest} (Stromklemme {meter} W).",
    "electrical_unclear": "Register 377 passt mit keinem Faktor zur Stromklemme ({meter} W).",
    "software_unsupported": "Softwarestand {software} wird nicht unterstützt.",
}

WRITE_BLOCK_TEXT = {
    "software_unknown": "Softwarestand noch nicht gelesen",
    "software_unsupported": "Softwarestand nicht unterstützt",
    "outdoor_implausible": "Außentemperatur unplausibel",
}


@dataclass(frozen=True, kw_only=True)
class PointInfo:
    """Ein Datenpunkt mit Namen und Wert, wie ihn der Bericht braucht."""

    point: Point
    name: str
    value: Any
    state_names: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, kw_only=True)
class ReportInput:
    """Alles, was der Bericht braucht; die Integration sammelt es ein."""

    created: datetime
    tz: tzinfo
    version: str
    software: str | None
    points: Sequence[PointInfo]
    log: OperationLog
    ledger: EnergyLedger
    periods: Mapping[str, Period]
    """``today``, ``7``, ``30``."""
    total: tuple[float | None, float | None]
    """Wärme und Strom seit Einbau laut WPM (kWh)."""
    situation: str | None = None
    """Lage jetzt: Status, bei Sperre mit Grund (``locked_regenerative``)."""
    cop_now: float | None = None
    cop_source: str | None = None
    run_minutes: float | None = None
    meter_energy: str | None = None
    meter_power: str | None = None
    meter_w: float | None = None
    rooms: Mapping[str, str] = field(default_factory=dict)
    """Entität → Name der hinterlegten Raumfühler."""
    room_values: Mapping[str, float | None] = field(default_factory=dict)
    notes: str | None = None
    circulation: str | None = None
    """Name des Schalters der Zirkulationspumpe, ``None`` ohne."""
    circulation_on: bool | None = None
    circulation_power: str | None = None
    """Name des Leistungssensors der Zirkulationspumpe."""
    findings: Sequence[Finding] = ()
    write_block: str | None = None


# Formatierung ---------------------------------------------------------------


def num(value: float | None, digits: int = 1, unit: str = "") -> str:
    """Zahl mit Komma; ``–`` für unbekannt."""
    if value is None:
        return "–"
    text = f"{value:.{digits}f}".replace(".", ",")
    if text.startswith("-") and float(value) > -(0.5 * 10**-digits):
        text = text[1:]  # keine −0,0
    return f"{text} {unit}" if unit else text


def unit_of(point: Point) -> str:
    if point.key in KELVIN_KEYS:
        return "K"
    if point.key == "party_hours":
        return "h"
    if point.key == "vacation_days":
        return "d"
    return {
        "temperature": "°C",
        "power": "W",
        "energy": "kWh",
        "duration": "h",
        "humidity": "%",
        "setting": "°C",
    }.get(point.quantity, "")


def _value_text(info: PointInfo) -> str:
    value = info.value
    if value is None:
        return "–"
    if isinstance(value, bool):
        return "an" if value else "aus"
    if isinstance(value, str):
        return info.state_names.get(value, value)
    point = info.point
    digits = 1 if point.scale < 1 or point.step < 1 else 0
    if point.quantity in ("temperature", "humidity"):
        digits = 1
    return num(float(value), digits, unit_of(point))


def _day_label(key: str) -> str:
    d = date.fromisoformat(key)
    return f"{WEEKDAYS[d.weekday()]} {d:%d.%m.}"


def _hour_label(key: str) -> str:
    d = datetime.strptime(key, "%Y-%m-%d %H")
    return f"{WEEKDAYS[d.weekday()]} {d:%d.%m. %H}:00"


def _situations_short(bucket: Bucket) -> str:
    """Lagen eines Abschnitts in Minuten, etwa ``H42 W12 A3 P3``."""
    parts: list[tuple[str, float]] = []
    other = 0.0
    for name, seconds in bucket.situations.items():
        short = SITUATION_SHORT.get(name)
        if short is None:
            other += seconds
        else:
            parts.append((short, seconds))
    if other:
        parts.append(("S", other))
    order = "HWADRSP"
    parts.sort(key=lambda p: order.index(p[0]))
    return " ".join(f"{s}{round(v / 60)}" for s, v in parts if round(v / 60) > 0) or "–"


def situation_text(code: str | None, lock_names: Mapping[str, str]) -> str:
    if code is None:
        return "–"
    if code.startswith("locked_"):
        lock = code.removeprefix("locked_")
        return f"Sperre {lock_names.get(lock, lock)}"
    return SITUATION_TEXT.get(code, code)


def _table(head: Sequence[str], rows: Sequence[Sequence[str]]) -> list[str]:
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return out


# Zeilen ----------------------------------------------------------------------


def _mean(bucket: Bucket, key: str, digits: int = 1) -> float | None:
    value = bucket.mean(key)
    return None if value is None else round(value, digits)


def _energy(bucket: Bucket, key: str) -> float | None:
    value = bucket.energy.get(key)
    return None if value is None else round(value, 3)


def _hours(bucket: Bucket, key: str) -> float:
    return round(bucket.weights.get(key, 0.0) / 3600, 2)


def _cooling_text(rate: float | None, hours: float) -> str:
    return f"{num(rate, 2)} ({num(hours, 1)} h)"


def _smart_grid_short(bucket: Bucket) -> str:
    """Stände von Smart Grid in einer Stunde, der längste zuerst: ``N`` oder ``N/V``."""
    return "/".join(SMART_GRID_SHORT.get(k, k) for k in bucket.mode_hours("smart_grid")) or "–"


def bucket_row(bucket: Bucket) -> dict[str, Any]:
    """Die Zahlen eines Abschnitts für ``data`` und die Tabellen."""
    electric, source = bucket.electric()
    hours = bucket.seconds / 3600
    return {
        "hours": round(hours, 2),
        "run_hours": round(bucket.run / 3600, 2),
        "run_share": round(bucket.run / bucket.seconds, 3) if bucket.seconds else None,
        "starts": bucket.starts,
        "starts_per_hour": round(bucket.starts / hours, 2) if hours else None,
        "minutes_per_start": bucket.minutes_per_start(),
        "defrosts": bucket.defrosts,
        "situation_hours": {k: round(v / 3600, 2) for k, v in bucket.situations.items()},
        "flange_heater_hours": round(bucket.on.get("flange_heater", 0.0) / 3600, 2),
        "second_generator_hours": round(bucket.on.get("second_generator", 0.0) / 3600, 2),
        "smart_grid_hours": bucket.mode_hours("smart_grid"),
        "operating_mode_hours": bucket.mode_hours("operating_mode"),
        "external_lock_hours": bucket.mode_hours("external_lock"),
        "parallel_shift": _mean(bucket, "parallel_shift"),
        "curve_end": _mean(bucket, "curve_end"),
        "circulation_hours": round(bucket.on.get("circulation", 0.0) / 3600, 2),
        "circulation_starts": bucket.switches.get("circulation", 0),
        "circulation_kwh": _energy(bucket, "circulation"),
        "hot_water_cooling_circulation": bucket.cooling(True),
        "hot_water_cooling_idle": bucket.cooling(False),
        "hot_water_cooling_hours": {
            "circulation": _hours(bucket, COOLING_KEYS[True]),
            "idle": _hours(bucket, COOLING_KEYS[False]),
        },
        "outdoor": _mean(bucket, "outdoor"),
        "outdoor_min": bucket.low.get("outdoor"),
        "outdoor_max": bucket.high.get("outdoor"),
        "return_target": _mean(bucket, "return_target"),
        "return": _mean(bucket, "return"),
        "return_deviation": _mean(bucket, "return_deviation"),
        "flow": _mean(bucket, "flow"),
        "flow_max": bucket.high.get("flow"),
        "flow_heating": _mean(bucket, "flow_heating"),
        "flow_hot_water": _mean(bucket, "flow_hot_water"),
        "spread_heating": _mean(bucket, "spread_heating"),
        "spread_hot_water": _mean(bucket, "spread_hot_water"),
        "hot_water": _mean(bucket, "hot_water"),
        "hot_water_min": bucket.low.get("hot_water"),
        "hot_water_max": bucket.high.get("hot_water"),
        "hot_water_target": _mean(bucket, "hot_water_target"),
        "regenerative": _mean(bucket, "regenerative"),
        "regenerative_max": bucket.high.get("regenerative"),
        "room_mean": _mean(bucket, "room_mean"),
        "room_min": _mean(bucket, "room_min"),
        "rooms": {
            k.removeprefix("room:"): _mean(bucket, k) for k in bucket.sums if k.startswith("room:")
        },
        "heat_kwh": None if bucket.heat() is None else round(bucket.heat() or 0.0, 2),
        "electric_kwh": None if electric is None else round(electric, 2),
        "electric_source": source,
        "cop": bucket.cop(),
    }


def _ledger_day(ledger: EnergyLedger, key: str) -> dict[str, Any]:
    """Wärme und Strom eines Tages aus den Zählerständen (wie die Arbeitszahl-Sensoren)."""
    entry = ledger.days.get(key)
    if not entry:
        return {}
    heat = entry.get("heat")
    if "meter" in entry and not entry.get("meter_partial"):
        electric, source, minimum = entry["meter"], "meter", 0.5
    elif "counter" in entry:
        electric, source, minimum = entry["counter"], "counter", 2.0
    else:
        return {"heat_counter_kwh": heat}
    return {
        "heat_counter_kwh": heat,
        "electric_counter_kwh": round(electric, 2),
        "electric_counter_source": source,
        "performance_factor": energy_ratio(heat, electric, minimum),
    }


def build(data: ReportInput) -> tuple[str, dict[str, Any]]:
    """Markdown für die KI und dieselben Zahlen als ``data``."""
    log = data.log
    by_key = {i.point.key: i for i in data.points}
    lock_names = dict(by_key["lock"].state_names) if "lock" in by_key else {}

    def local(ts: float | None, fmt: str = "%d.%m.%Y %H:%M") -> str:
        if ts is None:
            return "–"
        return datetime.fromtimestamp(ts, data.tz).strftime(fmt)

    def value(key: str) -> Any:
        return by_key[key].value if key in by_key else None

    # Rohdaten für ``data``
    days = sorted(log.days)[-DAY_ROWS:]
    day_rows = [{"day": k, **bucket_row(log.days[k]), **_ledger_day(data.ledger, k)} for k in days]
    hour_rows = [{"hour": k, **bucket_row(log.hours[k])} for k in sorted(log.hours)]
    bin_rows = [
        {"outdoor_from": int(k), "outdoor_to": int(k) + 2, **bucket_row(log.bins[k])}
        for k in sorted(log.bins, key=int)
    ]
    newest = log.last_time or data.created.timestamp()
    cycles = [c for c in log.cycles if c["start"] >= newest - CYCLE_DAYS * 86400][-MAX_CYCLE_ROWS:]
    changes = [
        {"time": c[0], "key": c[1], "old": c[2], "new": c[3], "source": c[4]} for c in log.changes
    ]
    settings = [i for i in data.points if i.point.writable]
    flow, ret = value("flow_temperature"), value("return_temperature")
    spread_now = round(flow - ret, 1) if flow is not None and ret is not None else None
    payload: dict[str, Any] = {
        "created": data.created.isoformat(),
        "version": data.version,
        "software": data.software,
        "since": log.since,
        "notes": data.notes,
        "rooms": dict(data.rooms),
        "meter": {"energy": data.meter_energy, "power": data.meter_power, "power_w": data.meter_w},
        "settings": {
            i.point.key: {
                "name": i.name,
                "value": i.value,
                "unit": unit_of(i.point) if i.point.kind == "number" else None,
                "min": i.point.minimum,
                "max": i.point.maximum,
                "step": i.point.step,
                "options": list(dict.fromkeys(i.point.options.values()))
                if i.point.options
                else None,
            }
            for i in settings
        },
        "values": {i.point.key: i.value for i in data.points if not i.point.writable},
        "derived": {
            "temperature_spread": spread_now,
            "run_minutes": data.run_minutes,
            "cop_now": data.cop_now,
            "cop_source": data.cop_source,
        },
        "efficiency": {
            key: {
                "heat_kwh": p.heat,
                "electric_kwh": p.electric,
                "source": p.source,
                "days": p.days,
                "performance_factor": p.ratio(),
            }
            for key, p in data.periods.items()
        },
        "days": day_rows,
        "hours": hour_rows,
        "outdoor_bins": bin_rows,
        "cycles": cycles,
        "changes": changes,
        "findings": [f.as_dict() for f in data.findings],
        "write_block": data.write_block,
    }

    md: list[str] = []
    add = md.append
    since = local(log.since, "%d.%m.%Y") if log.since else "–"
    add("# Wärmepumpe: Betriebsdaten für Vorschläge zur Optimierung")
    add("")
    add(
        f"Erstellt am {data.created.astimezone(data.tz):%d.%m.%Y um %H:%M} von der "
        f"Home-Assistant-Integration „Dimplex Wärmepumpe“ {data.version}. "
        f"Protokoll seit {since}."
    )
    add("")
    add("## Auftrag an dich")
    add("")
    add(
        "Du bist Fachberater für Wärmepumpen. Unten stehen die Betriebsdaten einer "
        "Luft/Wasser-Wärmepumpe von Dimplex. Home Assistant liest sie alle 30 Sekunden über "
        "Modbus aus dem Wärmepumpenmanager (WPM). Bitte:"
    )
    add("")
    add(
        "1. Bewerte den Betrieb: Arbeitszahl, Takten (Starts, Laufzeit je Start, Pausen), "
        "Spreizung, Heizkurve (Rücklauf-Soll nach Außentemperatur), Warmwasser, Abtauen, "
        "Heizstab und Sperren."
    )
    add(
        "2. Schlage konkrete Änderungen vor: Einstellung, alter und neuer Wert, Begründung, "
        "erwartete Wirkung und woran man den Erfolg in diesen Daten erkennt."
    )
    add(
        "3. Ändere nur eine Sache auf einmal. Rate, danach 3 bis 7 Tage zu beobachten und "
        "dann einen neuen Export zu schicken."
    )
    add("4. Sag, welche Daten für eine sichere Aussage fehlen.")
    add("")
    add("Regeln:")
    add("")
    add(
        "- Über Home Assistant änderbar sind nur die Einstellungen im Abschnitt "
        "„Einstellungen“, und nur innerhalb der Bereiche dort. Alles andere (Heizgrenze, "
        "Absenkzeiten, Sperrzeiten, Pumpen, Mischer, hydraulischer Abgleich, Thermostate) "
        "als „am WPM-Display, an der Anlage oder durch den Fachbetrieb“ kennzeichnen."
    )
    add(
        "- Wärmemengen, Heizleistung und der Stromverbrauch des WPM sind Rechenwerte des WPM, "
        "keine Messungen (Abschnitt „Datenqualität“). Eine Stromklemme misst dagegen."
    )
    add(
        "- Komfort geht vor: Die Räume dürfen nicht auskühlen. Beim Warmwasser die Hygiene "
        "beachten."
    )
    add("")

    # Anlage
    add("## Anlage")
    add("")
    rows = [
        ["Wärmepumpenmanager", f"Dimplex WPM, Software {data.software or '–'}"],
        ["Beschreibung des Nutzers", (data.notes or "keine (unter Konfigurieren ergänzen)")],
        [
            "Stromzähler",
            ", ".join(
                x
                for x in (
                    f"Energie {data.meter_energy}" if data.meter_energy else "",
                    f"Leistung {data.meter_power}" if data.meter_power else "",
                )
                if x
            )
            or "keiner; Strom nur laut WPM (gerechnet)",
        ],
        [
            "Raumtemperaturen",
            ", ".join(
                f"{name} {num(data.room_values.get(eid), 1, '°C')}"
                for eid, name in data.rooms.items()
            )
            or "keine hinterlegt; ob die Räume warm genug sind, ist unbekannt",
        ],
    ]
    if data.circulation:
        rows.append(
            [
                "Zirkulationspumpe",
                f"geschaltet über {data.circulation}"
                + (f", Leistung {data.circulation_power}" if data.circulation_power else "")
                + " (aus Home Assistant, nicht vom WPM)",
            ]
        )
    if value("regenerative_temperature"):
        rows.append(
            [
                "Regenerativspeicher (R13)",
                f"{num(value('regenerative_temperature'), 1, '°C')}; bei „Sperre Regenerativ“ "
                "liefert er die Wärme und der Verdichter steht (etwa wasserführender Kamin)",
            ]
        )
    md += _table(["", ""], [[a, b.replace("\n", " ")] for a, b in rows])
    add("")

    # Regelung
    add("## So regelt der WPM")
    add("")
    add(
        "- Heizen: Der WPM regelt den Rücklauf. Das Rücklauf-Soll folgt der Heizkurve aus "
        "Außentemperatur, Heizkurvenendpunkt (Rücklauf-Soll bei −20 °C) und "
        "Parallelverschiebung. Die Hysterese legt fest, wie weit der Rücklauf um das Soll "
        "schwanken darf, bevor der Verdichter startet oder stoppt."
    )
    add(
        "- Warmwasser: Nachgeladen wird, wenn der Speicher um die Warmwasser-Hysterese unter "
        "dem Soll liegt. Smart Grid „verstärkt“ lädt bis zum Maximum, „abgesenkt“ nur bis zum "
        "Minimum."
    )
    add(
        "- Sperren wie Pumpenvorlauf, Mindeststandzeit, Schaltspielsperre oder EVU-Sperre "
        "verzögern Starts. Bei „Sperre Regenerativ“ liefert der Regenerativspeicher die Wärme."
    )
    add(
        "- Spreizung = Vorlauf − Rücklauf. Mittelwerte „im Lauf“ zählen erst ab 5 Minuten nach "
        "dem Start und ohne Abtauen."
    )
    add("")

    # Einstellungen
    add("## Einstellungen (über Home Assistant änderbar)")
    add("")
    if data.write_block:
        add(
            "Achtung: Schreiben ist gerade gesperrt "
            f"({WRITE_BLOCK_TEXT.get(data.write_block, data.write_block)})."
        )
        add("")
    srows = []
    for info in settings:
        p = info.point
        if p.kind == "enum":
            options = dict.fromkeys((p.options or {}).values())
            span = ", ".join(f"{info.state_names.get(o, o)} (`{o}`)" for o in options)
            step = "–"
        else:
            digits = 1 if p.step < 1 else 0
            span = f"{num(p.minimum, digits)} bis {num(p.maximum, digits)} {unit_of(p)}"
            step = num(p.step, digits)
        srows.append(
            [info.name, f"`{p.key}`", _value_text(info), span, step, SETTING_CONTEXT.get(p.key, "")]
        )
    md += _table(["Einstellung", "Schlüssel", "Jetzt", "Bereich", "Schritt", "Wirkung"], srows)
    add("")

    # Jetzt
    add("## Jetzt")
    add("")
    nrows = []
    for info in data.points:
        p = info.point
        if p.writable:
            continue
        if not p.enabled_default and not info.value:
            continue
        where = f"Coil {p.address}" if p.space == "coil" else f"Register {p.address}"
        hint = "" if p.verified else "ungeprüft"
        if p.only_running:
            hint = (hint + ", " if hint else "") + "Rechenwert, 0 bei stehendem Verdichter"
        nrows.append([info.name, _value_text(info), where, hint])
    if data.situation is not None:
        nrows.insert(0, ["Lage", situation_text(data.situation, lock_names), "Status", ""])
    nrows.append(["Spreizung (Vorlauf − Rücklauf)", num(spread_now, 1, "K"), "gerechnet", ""])
    if data.run_minutes is not None:
        nrows.append(["Verdichter läuft seit", num(data.run_minutes, 0, "min"), "gerechnet", ""])
    if data.meter_w is not None:
        nrows.append(["Stromklemme", num(data.meter_w, 0, "W"), "gemessen", ""])
    if data.circulation:
        state = (
            "unbekannt" if data.circulation_on is None else ("an" if data.circulation_on else "aus")
        )
        nrows.append(
            ["Zirkulationspumpe (Schalter in Home Assistant)", state, "Home Assistant", ""]
        )
    nrows.append(
        [
            "Leistungszahl jetzt",
            num(data.cop_now, 2),
            "gerechnet",
            "Heizleistung ÷ " + ("Stromklemme" if data.cop_source == "meter" else "Register 377"),
        ]
    )
    md += _table(["Wert", "Jetzt", "Quelle", "Hinweis"], nrows)
    add("")

    # Effizienz
    add("## Arbeitszahl")
    add("")
    labels = {"today": "Heute", "7": "7 Tage", "30": "30 Tage"}
    erows = []
    for key, period in data.periods.items():
        erows.append(
            [
                labels.get(key, key),
                num(period.heat, 0),
                num(period.electric, 1),
                "Stromklemme" if period.source == "meter" else "WPM (Register 334–336)",
                str(period.days),
                num(period.ratio(), 2),
            ]
        )
    heat_total, electric_total = data.total
    erows.append(
        [
            "Seit Einbau",
            num(heat_total, 0),
            num(electric_total, 0),
            "WPM (beides gerechnet)",
            "–",
            num(energy_ratio(heat_total, electric_total, 2.0), 2),
        ]
    )
    md += _table(["Zeitraum", "Wärme kWh", "Strom kWh", "Strom aus", "Tage", "Arbeitszahl"], erows)
    add("")

    # Tage
    if day_rows:
        add("## Betrieb je Tag")
        add("")
        add(
            "Lauf = Verdichter an. Lagen in Stunden: Heizen, Warmwasser (WW), Abtauen, "
            "Sperre Regenerativ, Pause (keine Anforderung). Heizstab = Flanschheizung E9."
        )
        add("")
        drows = []
        for r in day_rows:
            sit = r["situation_hours"]
            drows.append(
                [
                    _day_label(r["day"]),
                    f"{num(r['outdoor'])} ({num(r['outdoor_min'])}…{num(r['outdoor_max'])})",
                    str(r["starts"]),
                    num(r["run_hours"]),
                    num(r["minutes_per_start"], 0),
                    num(sit.get("heating"), 1),
                    num(sit.get("hot_water"), 1),
                    f"{r['defrosts']} / {num((sit.get('defrost') or 0) * 60, 0)} min",
                    num(sit.get("locked_regenerative"), 1),
                    num(sit.get("off"), 1),
                    num(r["flange_heater_hours"], 1),
                ]
            )
        md += _table(
            [
                "Tag",
                "Außen Ø (min…max) °C",
                "Starts",
                "Lauf h",
                "min je Start",
                "Heizen h",
                "WW h",
                "Abtauen",
                "Regenerativ h",
                "Pause h",
                "Heizstab h",
            ],
            drows,
        )
        add("")
        add("## Einstellungen je Tag")
        add("")
        add(
            "Wie lange welcher Stand galt (Stunden) und die mittlere Heizkurve. Der WPM hebt bei "
            "Smart Grid „verstärkt“ das Rücklauf-Soll an und senkt es bei „abgesenkt“; das zeigt "
            "die Spalte RL-Soll Ø. Die Integration liest die Einstellungen alle 5 Minuten und "
            "sofort nach einer Änderung über Home Assistant; Wechsel am WPM oder über die "
            "Smart-Grid-Kontakte erscheinen also bis zu 5 Minuten später."
        )
        add("")
        mode_names = {
            key: dict(by_key[key].state_names) if key in by_key else {}
            for key in ("smart_grid", "operating_mode", "external_lock")
        }

        def modes(row: Mapping[str, Any], key: str) -> str:
            hours = row[f"{key}_hours"]
            return (
                ", ".join(f"{mode_names[key].get(k, k)} {num(v, 1)}" for k, v in hours.items())
                or "–"
            )

        md += _table(
            [
                "Tag",
                "Smart Grid h",
                "Betriebsmodus h",
                "Sperre extern h",
                "Parallelverschiebung Ø K",
                "Heizkurvenendpunkt Ø °C",
                "RL-Soll Ø",
            ],
            [
                [
                    _day_label(r["day"]),
                    modes(r, "smart_grid"),
                    modes(r, "operating_mode"),
                    modes(r, "external_lock"),
                    num(r["parallel_shift"]),
                    num(r["curve_end"]),
                    num(r["return_target"]),
                ]
                for r in day_rows
            ],
        )
        add("")
        add("## Temperaturen und Energie je Tag")
        add("")
        add(
            "RL = Rücklauf, VL = Vorlauf. „Im Lauf“ = Verdichter seit 5 min an, ohne Abtauen. "
            "Wärme und Strom aus den Zählern (wie die Arbeitszahl-Sensoren); fehlen sie, "
            "aus den Leistungen gerechnet (mit „≈“)."
        )
        add("")
        trows = []
        for r in day_rows:
            heat = r.get("heat_counter_kwh")
            electric = r.get("electric_counter_kwh")
            pf = r.get("performance_factor")
            approx = ""
            if heat is None or electric is None:
                heat, electric, pf, approx = r["heat_kwh"], r["electric_kwh"], r["cop"], "≈"
            trows.append(
                [
                    _day_label(r["day"]),
                    num(r["return_target"]),
                    num(r["return"]),
                    num(r["return_deviation"]),
                    num(r["flow_heating"]),
                    num(r["spread_heating"]),
                    num(r["spread_hot_water"]),
                    f"{num(r['hot_water_min'])}…{num(r['hot_water_max'])}",
                    num(r["regenerative_max"]),
                    f"{num(r['room_mean'])} / {num(r['room_min'])}",
                    approx + num(heat, 0),
                    approx + num(electric, 1),
                    approx + num(pf, 2),
                ]
            )
        md += _table(
            [
                "Tag",
                "RL-Soll Ø",
                "RL Ø",
                "RL − Soll Ø",
                "VL Heizen im Lauf Ø",
                "Spreizung Heizen",
                "Spreizung WW",
                "WW min…max",
                "Speicher max",
                "Raum Ø / kältester",
                "Wärme kWh",
                "Strom kWh",
                "Arbeitszahl",
            ],
            trows,
        )
        add("")
        if data.rooms and any(r["rooms"] for r in day_rows):
            add("### Räume je Tag (Ø °C)")
            add("")
            ids = list(data.rooms)
            md += _table(
                ["Tag", *(data.rooms[i] for i in ids)],
                [[_day_label(r["day"]), *(num(r["rooms"].get(i)) for i in ids)] for r in day_rows],
            )
            add("")

    # Zirkulation
    if data.circulation and day_rows:
        add("## Zirkulation je Tag")
        add("")
        add(
            "Die Zirkulationspumpe hält warmes Wasser in der Leitung bis zu den Zapfstellen und "
            "kühlt dabei den Speicher aus. Abkühlung = wie schnell das Warmwasser im Speicher "
            "fällt, solange weder die Wärmepumpe noch der Heizstab lädt, getrennt nach "
            "„Zirkulation an“ und „aus“ (K je Stunde, Stunden in Klammern). In „an“ steckt oft "
            "auch gezapftes Wasser, wenn die Pumpe etwa über einen Bewegungsmelder mit dem "
            "Zapfen zusammen läuft. WW laden = Stunden in der Lage Warmwasser."
        )
        add("")
        crows = []
        for r in day_rows:
            hours = r["hot_water_cooling_hours"]
            crows.append(
                [
                    _day_label(r["day"]),
                    num(r["circulation_hours"], 2),
                    str(r["circulation_starts"]),
                    num(
                        r["circulation_hours"] * 60 / r["circulation_starts"]
                        if r["circulation_starts"]
                        else None,
                        1,
                    ),
                    num(r["circulation_kwh"], 2),
                    _cooling_text(r["hot_water_cooling_circulation"], hours["circulation"]),
                    _cooling_text(r["hot_water_cooling_idle"], hours["idle"]),
                    num(r["situation_hours"].get("hot_water"), 1),
                ]
            )
        md += _table(
            [
                "Tag",
                "an h",
                "Starts",
                "min je Start",
                "Strom kWh",
                "Abkühlung an K/h",
                "Abkühlung aus K/h",
                "WW laden h",
            ],
            crows,
        )
        add("")

    # Außentemperatur
    if bin_rows:
        add("## Betrieb nach Außentemperatur (seit Beginn des Protokolls)")
        add("")
        add(
            "Je Klasse von 2 K: Stunden, Anteil mit laufendem Verdichter, Takten, die gelebte "
            "Heizkurve (Rücklauf-Soll) und die Leistungszahl aus Heizleistung ÷ Strom."
        )
        add("")
        brows = [
            [
                f"{r['outdoor_from']} bis {r['outdoor_to']} °C",
                num(r["hours"], 1),
                num((r["run_share"] or 0) * 100, 0, "%") if r["run_share"] is not None else "–",
                num(r["starts_per_hour"], 2),
                num(r["minutes_per_start"], 0),
                num(r["return_target"]),
                num(r["return"]),
                num(r["flow_heating"]),
                num(r["spread_heating"]),
                num(r["defrosts"] / r["hours"], 2) if r["hours"] else "–",
                num(r["cop"], 2),
            ]
            for r in bin_rows
        ]
        md += _table(
            [
                "Außen",
                "Stunden",
                "Laufanteil",
                "Starts je h",
                "min je Start",
                "RL-Soll Ø",
                "RL Ø",
                "VL Heizen im Lauf",
                "Spreizung Heizen",
                "Abtauungen je h",
                "Leistungszahl",
            ],
            brows,
        )
        add("")

    # Stunden
    if hour_rows:
        add(f"## Stundenwerte (letzte {round(len(hour_rows) / 24)} Tage)")
        add("")
        add(
            "Lagen in Minuten: H Heizen, W Warmwasser, A Abtauen, D Durchflussüberwachung, "
            "R Sperre Regenerativ, S andere Sperre, P Pause. Smart Grid: N normal, V verstärkt, "
            "V3 verstärkt Stufe 3, A abgesenkt, HW Hardware-Eingang. Energie aus den Leistungen "
            "(Wärme laut WPM, Strom von der Stromklemme oder laut WPM)."
        )
        add("")
        hrows = [
            [
                _hour_label(r["hour"]),
                num(r["outdoor"]),
                num(r["return_target"]),
                num(r["return"]),
                num(r["flow"]),
                num(r["spread_heating"]),
                num(r["hot_water"]),
                num(r["regenerative"]),
                num(r["room_mean"]),
                num(r["run_hours"] * 60, 0),
                str(r["starts"]),
                *([num(r["circulation_hours"] * 60, 0)] if data.circulation else []),
                _situations_short(log.hours[r["hour"]]),
                _smart_grid_short(log.hours[r["hour"]]),
                num(r["heat_kwh"], 2),
                num(r["electric_kwh"], 2),
            ]
            for r in hour_rows
        ]
        md += _table(
            [
                "Stunde",
                "Außen",
                "RL-Soll",
                "RL",
                "VL",
                "Spreizung Heizen",
                "WW",
                "Speicher",
                "Raum",
                "Lauf min",
                "Starts",
                *(["Zirkulation min"] if data.circulation else []),
                "Lagen min",
                "Smart Grid",
                "Wärme kWh",
                "Strom kWh",
            ],
            hrows,
        )
        add("")

    # Läufe
    if cycles or log.cycle is not None:
        add(f"## Verdichterläufe (letzte {CYCLE_DAYS} Tage, neueste zuerst)")
        add("")
        add(
            "Art = Minuten je Lage im Lauf. Pause = Stillstand vor dem Start. „unvollständig“: "
            "Beginn oder Ende nicht beobachtet (Neustart, Verbindung weg). RL-Soll ist das "
            "Mittel im Lauf."
        )
        add("")
        if log.cycle is not None and log.running_minutes() is not None:
            add(
                f"Gerade läuft der Verdichter seit {num(log.running_minutes(), 0)} min "
                f"(Start {local(log.cycle.start, '%d.%m. %H:%M')})."
            )
            add("")
        crows = []
        for c in reversed(cycles):
            mode = _cycle_mode(c)
            if c["partial"]:
                mode += ", unvollständig"
            crows.append(
                [
                    _time_label(c["start"], data.tz),
                    mode,
                    num(c["minutes"], 0),
                    num(c["pause_before"], 0),
                    str(c["defrosts"]),
                    num(c["outdoor"]),
                    f"{num(c['return_start'])} → {num(c['return_end'])} "
                    f"({num(c['return_target'])})",
                    num(c["flow_max"]),
                    num(c["spread"]),
                    f"{num(c['hot_water_start'])} → {num(c['hot_water_end'])}",
                    num(c["heat_kwh"], 2),
                    num(c["electric_kwh"], 2),
                    num(c["cop"], 2),
                ]
            )
        md += _table(
            [
                "Start",
                "Art",
                "Lauf min",
                "Pause davor min",
                "Abtauen",
                "Außen",
                "RL Start → Ende (Soll)",
                "VL max",
                "Spreizung",
                "WW Start → Ende",
                "Wärme kWh",
                "Strom kWh",
                "Leistungszahl",
            ],
            crows,
        )
        add("")

    # Änderungen
    add("## Änderungen an Einstellungen")
    add("")
    if changes:
        names = {i.point.key: i for i in data.points}

        def show(key: str, v: Any) -> str:
            info = names.get(key)
            if info is None:
                return str(v)
            return _value_text(
                PointInfo(point=info.point, name=info.name, value=v, state_names=info.state_names)
            )

        md += _table(
            ["Zeit", "Einstellung", "alt → neu", "über"],
            [
                [
                    local(c["time"], "%d.%m.%Y %H:%M"),
                    names[c["key"]].name if c["key"] in names else c["key"],
                    f"{show(c['key'], c['old'])} → {show(c['key'], c['new'])}",
                    "Home Assistant" if c["source"] == "ha" else "am WPM oder unbekannt",
                ]
                for c in reversed(changes[-50:])
            ],
        )
        add("")
        add("„Home Assistant“ umfasst auch Automationen und PV-Regelungen wie den Energy Hub.")
    else:
        add("Seit Beginn des Protokolls keine.")
    add("")

    # Auffälligkeiten und Datenqualität
    add("## Auffälligkeiten")
    add("")
    if data.findings:
        for f in data.findings:
            template = FINDING_TEXT.get(f.code, f.code)
            name = by_key[f.key].name if f.key in by_key else (f.key or "")
            try:
                add("- " + template.format(name=name, **dict(f.data or {})))
            except (KeyError, ValueError):
                add(f"- {f.code}")
    else:
        add("Keine.")
    add("")
    add("## Datenqualität")
    add("")
    add("- Abfrage alle 30 Sekunden; kürzere Ereignisse (Mischerimpulse) fehlen.")
    add(
        "- Heizleistung (Register 375) und elektrische Leistung (Register 377) rechnet der WPM "
        "aus. Bei stehendem Verdichter gelten sie hier als 0. Register 377 lag im Lauf etwa "
        "20 % unter einer Stromklemme."
    )
    add(
        "- Wärmemengen und Stromverbrauch des WPM zählen ganze kWh; Tageswerte unter etwa "
        "5 kWh sind grob."
    )
    if data.circulation:
        add(
            "- Die Zirkulationspumpe sieht die Integration nur alle 30 Sekunden: Läufe unter "
            "30 Sekunden können fehlen, die Laufzeit ist auf etwa 30 Sekunden je Start genau."
        )
    if data.meter_power or data.meter_energy:
        add(
            "- Die Stromklemme misst den ganzen Anschluss, also auch Steuerung, Pumpen im WPM "
            "und Flanschheizung."
        )
    unverified = [i for i in data.points if not i.point.verified and i.point.enabled_default]
    if unverified:
        add(
            "- Ungeprüfte Datenpunkte: "
            + "; ".join(f"{i.name} ({i.point.note.split('. ')[0].rstrip('.')})" for i in unverified)
            + "."
        )
    add(
        "- Nicht lesbar über Modbus: Heizgrenze, Absenk- und Anhebezeiten, Sperrzeiten, "
        "Einstellungen von Pumpen, Mischern und Flanschheizung, thermische Desinfektion."
    )
    add("")
    return "\n".join(md), payload


def _cycle_mode(cycle: Mapping[str, Any]) -> str:
    """Art eines Laufs mit Minuten je Lage, die meiste zuerst: ``Heizen 40, WW 30``."""
    parts = sorted(
        ((MODE_SHORT.get(k, situation_text(k, {})), v) for k, v in cycle["situations"].items()),
        key=lambda p: -p[1],
    )
    shown = [f"{name} {round(minutes)}" for name, minutes in parts if round(minutes) > 0]
    return ", ".join(shown) or MODE_SHORT.get(cycle["mode"] or "", cycle["mode"] or "–")


def _time_label(ts: float, tz: tzinfo) -> str:
    d = datetime.fromtimestamp(ts, tz)
    return f"{WEEKDAYS[d.weekday()]} {d:%d.%m. %H:%M}"
