"""Betriebsprotokoll: Verdichterläufe, Stunden- und Tageswerte, Betrieb nach Außentemperatur
und Änderungen an den Einstellungen.

Aus jeder Leserunde (alle 30 s) wird eine ``Sample``. Die Zeit bis zur nächsten Runde gehört,
wie im Mitschnitt der Bits, zur Lage und zu den Werten der früheren Runde. Daraus entstehen

- Stundenwerte der letzten 7 Tage und Tageswerte der letzten 60 Tage: zeitgewichtete Mittel,
  Laufzeit, Starts, Abtauungen, Zeit je Lage und Energie aus den Leistungen,
- dieselben Summen je Außentemperatur-Klasse (2 K) seit Beginn, also die gelebte Heizkurve,
  das Takten und die Leistungszahl nach Außentemperatur,
- je Verdichterlauf eine Zeile (Dauer, Pause davor, Art, Abtauungen, Temperaturen, Energie),
- eine Liste der Änderungen an den Einstellungen, über Home Assistant oder am WPM.

Grundlage für die Sensoren Spreizung, Starts und Laufzeiten und für den Export für eine KI.
Dieses Modul kennt Home Assistant nicht.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
import math
from typing import Any

from .device import WpmDevice
from .points import POINTS
from .recorder import situation_of

TRACKED: dict[str, str] = {
    "outdoor": "outdoor_temperature",
    "flow": "flow_temperature",
    "return": "return_temperature",
    "return_target": "return_target_temperature",
    "hot_water": "hot_water_temperature",
    "hot_water_target": "hot_water_target_current",
    "regenerative": "regenerative_temperature",
    "parallel_shift": "parallel_shift",
    "curve_end": "heating_curve_end",
}
"""Kurzname im Protokoll → Datenpunkt."""
MODES: tuple[str, ...] = ("smart_grid", "operating_mode", "external_lock")
"""Auswahl-Einstellungen, deren Zeitanteile das Protokoll mitschreibt."""
SETTING_KEYS: tuple[str, ...] = tuple(p.key for p in POINTS if p.writable)
EXTREMES = frozenset({"outdoor", "flow", "hot_water", "regenerative", "room_min"})
"""Nur für diese Werte merkt sich ein Abschnitt Minimum und Maximum."""
PRODUCTIVE = ("heating", "hot_water", "pool", "cooling")
"""Lagen, nach denen ein Verdichterlauf benannt wird (Abtauen gehört zum Lauf dazu)."""

MAX_STEP = 120.0
"""Mehr Sekunden zwischen zwei Runden zählen nicht (Neustart, Verbindung weg)."""
STEADY_MIN = 5.0
"""Spreizung und Vorlauf im Lauf erst nach so vielen Minuten (Anlaufen)."""
KEEP_HOURS = 8 * 24
KEEP_DAYS = 60
MAX_CYCLES = 250
MAX_CHANGES = 300
BIN_WIDTH = 2
MIN_COP_KWH = 0.2
"""Darunter keine Leistungszahl für einen Abschnitt oder Lauf."""
METER_COVERAGE = 0.9
"""Die Stromklemme zählt für einen Abschnitt, wenn sie so viel der Zeit Werte lieferte."""


def _rounded(values: Mapping[str, float]) -> dict[str, float]:
    return {k: round(v, 1) for k, v in values.items()}


def _round(value: float | None, digits: int = 1) -> float | None:
    return None if value is None else round(value, digits)


@dataclass(frozen=True, kw_only=True)
class Sample:
    """Eine Leserunde, wie das Protokoll sie braucht."""

    time: float
    """Unix-Sekunden."""
    hour: str
    """Stunde in Ortszeit, ``2026-12-09 14``."""
    running: bool | None
    situation: str | None
    run_minutes: float | None = None
    values: Mapping[str, float | None] = field(default_factory=dict)
    """Kurzname aus ``TRACKED`` → Wert."""
    heat_w: float | None = None
    electric_w: float | None = None
    """Elektrische Leistung laut WPM (Register 377, 0 bei stehendem Verdichter)."""
    meter_w: float | None = None
    """Leistung der Stromklemme, falls hinterlegt."""
    flange_heater: bool | None = None
    second_generator: bool | None = None
    rooms: Mapping[str, float | None] = field(default_factory=dict)
    """Raumtemperaturen aus Home Assistant: Entität → °C."""
    modes: Mapping[str, str | None] = field(default_factory=dict)
    """Stand der Auswahl-Einstellungen aus ``MODES``: ``smart_grid`` → ``boost``."""
    circulation: bool | None = None
    """Zirkulationspumpe an (Schalter aus Home Assistant), ``None`` ohne Schalter."""
    circulation_w: float | None = None
    """Leistung der Zirkulationspumpe, falls die Steckdose misst."""

    @property
    def day(self) -> str:
        return self.hour[:10]

    @property
    def steady(self) -> bool:
        return bool(self.running) and (self.run_minutes or 0) >= STEADY_MIN

    def measures(self, *, rooms: bool = True) -> dict[str, float]:
        """Alle Werte dieser Runde, die gemittelt werden, samt abgeleiteten."""
        out = {k: float(v) for k, v in self.values.items() if v is not None}
        flow, ret = out.get("flow"), out.get("return")
        if flow is not None and ret is not None:
            spread = round(flow - ret, 2)
            out["spread"] = spread
            if self.steady and self.situation != "defrost":
                out["spread_run"] = spread
                if self.situation in ("heating", "hot_water"):
                    out[f"spread_{self.situation}"] = spread
                    out[f"flow_{self.situation}"] = flow
        if ret is not None and (target := out.get("return_target")) is not None:
            out["return_deviation"] = round(ret - target, 2)
        known = {k: float(v) for k, v in self.rooms.items() if v is not None}
        if known:
            out["room_mean"] = sum(known.values()) / len(known)
            out["room_min"] = min(known.values())
            if rooms:
                out.update({f"room:{k}": v for k, v in known.items()})
        return out


def sample_from(
    device: WpmDevice,
    *,
    time: float,
    hour: str,
    meter_w: float | None = None,
    rooms: Mapping[str, float | None] | None = None,
    circulation: bool | None = None,
    circulation_w: float | None = None,
) -> Sample:
    """Die Runde aus dem zuletzt gelesenen Zustand des Geräts."""

    def number(key: str) -> float | None:
        value = device.value(key)
        return float(value) if isinstance(value, int | float) else None

    def text(key: str) -> str | None:
        value = device.value(key)
        return value if isinstance(value, str) else None

    def flag(key: str) -> bool | None:
        value = device.value(key)
        return value if isinstance(value, bool) else None

    return Sample(
        time=time,
        hour=hour,
        running=flag("compressor_1"),
        situation=situation_of(device),
        run_minutes=device.run_minutes(),
        values={short: number(key) for short, key in TRACKED.items()},
        modes={key: text(key) for key in MODES},
        heat_w=number("heating_power"),
        electric_w=number("electrical_power"),
        meter_w=meter_w,
        flange_heater=flag("flange_heater_e9"),
        second_generator=flag("second_heat_generator"),
        rooms=dict(rooms or {}),
        circulation=circulation,
        circulation_w=circulation_w,
    )


def bin_key(outdoor: float) -> str:
    """Außentemperatur-Klasse als Untergrenze: 2,5 °C → ``2``, −0,1 °C → ``-2``."""
    return str(int(math.floor(outdoor / BIN_WIDTH) * BIN_WIDTH))


def ratio(heat: float | None, electric: float | None) -> float | None:
    if heat is None or electric is None or electric < MIN_COP_KWH or heat <= 0:
        return None
    return round(heat / electric, 2)


@dataclass
class Bucket:
    """Summen eines Abschnitts (Stunde, Tag, Außentemperatur-Klasse oder Lauf)."""

    seconds: float = 0.0
    run: float = 0.0
    """Sekunden mit laufendem Verdichter."""
    starts: int = 0
    defrosts: int = 0
    situations: dict[str, float] = field(default_factory=dict)
    on: dict[str, float] = field(default_factory=dict)
    """Sekunden an: Flanschheizung, 2. Wärmeerzeuger, Zirkulationspumpe (``circulation``)."""
    switches: dict[str, int] = field(default_factory=dict)
    """Einschaltvorgänge: ``circulation``."""
    modes: dict[str, float] = field(default_factory=dict)
    """Sekunden je Stand einer Auswahl-Einstellung: ``smart_grid:boost``."""
    sums: dict[str, float] = field(default_factory=dict)
    weights: dict[str, float] = field(default_factory=dict)
    low: dict[str, float] = field(default_factory=dict)
    high: dict[str, float] = field(default_factory=dict)
    energy: dict[str, float] = field(default_factory=dict)
    """kWh aus den Leistungen: ``heat`` (WPM), ``electric_wpm``, ``electric_meter``."""
    covered: dict[str, float] = field(default_factory=dict)
    """Sekunden, in denen die jeweilige Leistung bekannt war."""

    def add(self, sample: Sample, measures: Mapping[str, float], dt: float) -> None:
        self.seconds += dt
        if sample.running:
            self.run += dt
        if sample.situation:
            self.situations[sample.situation] = self.situations.get(sample.situation, 0.0) + dt
        for key, mode in sample.modes.items():
            if mode is not None:
                name = f"{key}:{mode}"
                self.modes[name] = self.modes.get(name, 0.0) + dt
        for name, flag in (
            ("flange_heater", sample.flange_heater),
            ("second_generator", sample.second_generator),
            ("circulation", sample.circulation),
        ):
            if flag:
                self.on[name] = self.on.get(name, 0.0) + dt
        for key, value in measures.items():
            self.sums[key] = self.sums.get(key, 0.0) + value * dt
            self.weights[key] = self.weights.get(key, 0.0) + dt
            if key in EXTREMES:
                self.low[key] = min(self.low.get(key, value), value)
                self.high[key] = max(self.high.get(key, value), value)
        for name, watts in (
            ("heat", sample.heat_w),
            ("electric_wpm", sample.electric_w),
            ("electric_meter", sample.meter_w),
            ("circulation", sample.circulation_w),
        ):
            if watts is None:
                continue
            self.energy[name] = self.energy.get(name, 0.0) + watts * dt / 3_600_000
            self.covered[name] = self.covered.get(name, 0.0) + dt

    def mean(self, key: str) -> float | None:
        weight = self.weights.get(key, 0.0)
        return self.sums[key] / weight if weight > 0 else None

    def electric(self) -> tuple[float | None, str | None]:
        """Strom in kWh: von der Stromklemme, wenn sie fast die ganze Zeit Werte hatte."""
        if self.seconds <= 0:
            return None, None
        if self.covered.get("electric_meter", 0.0) >= METER_COVERAGE * self.seconds:
            return self.energy.get("electric_meter", 0.0), "meter"
        if "electric_wpm" in self.energy:
            return self.energy["electric_wpm"], "wpm"
        return None, None

    def heat(self) -> float | None:
        return self.energy.get("heat")

    def cop(self) -> float | None:
        return ratio(self.heat(), self.electric()[0])

    def cooling(self, circulation: bool) -> float | None:
        """Abkühlung des Warmwassers in K/h ohne Laden, mit oder ohne laufende Zirkulation."""
        return _round(self.mean(COOLING_KEYS[circulation]), 2)

    def mode_hours(self, key: str) -> dict[str, float]:
        """Stunden je Stand einer Auswahl-Einstellung, der längste zuerst."""
        prefix = f"{key}:"
        found = {
            k.removeprefix(prefix): v / 3600 for k, v in self.modes.items() if k.startswith(prefix)
        }
        return {k: round(v, 2) for k, v in sorted(found.items(), key=lambda kv: -kv[1])}

    def minutes_per_start(self) -> float | None:
        return round(self.run / 60 / self.starts, 1) if self.starts else None

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "seconds": round(self.seconds, 1),
            "run": round(self.run, 1),
            "starts": self.starts,
            "defrosts": self.defrosts,
            "situations": _rounded(self.situations),
            "on": _rounded(self.on),
            "switches": dict(self.switches),
            "modes": _rounded(self.modes),
            "sums": _rounded(self.sums),
            "weights": _rounded(self.weights),
            "low": dict(self.low),
            "high": dict(self.high),
            "energy": {k: round(v, 4) for k, v in self.energy.items()},
            "covered": _rounded(self.covered),
        }
        return out

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Bucket:
        def f(name: str) -> dict[str, float]:
            return {str(k): float(v) for k, v in (data.get(name) or {}).items()}

        return cls(
            seconds=float(data.get("seconds", 0.0)),
            run=float(data.get("run", 0.0)),
            starts=int(data.get("starts", 0)),
            defrosts=int(data.get("defrosts", 0)),
            situations=f("situations"),
            on=f("on"),
            switches={str(k): int(v) for k, v in (data.get("switches") or {}).items()},
            modes=f("modes"),
            sums=f("sums"),
            weights=f("weights"),
            low=f("low"),
            high=f("high"),
            energy=f("energy"),
            covered=f("covered"),
        )


CYCLE_VALUES = ("return", "flow", "hot_water", "outdoor")
COOLING_KEYS = {True: "hot_water_cooling_circulation", False: "hot_water_cooling_idle"}
MIN_COOLING_STEP = 15.0
"""Kürzere Abstände zweier Runden zählen nicht für die Abkühlung (Doppellesung nach Schreiben)."""


@dataclass
class Cycle:
    """Ein laufender Verdichterlauf."""

    start: float
    partial: bool = False
    """Beginn nicht beobachtet (Neustart, Lücke): Dauer unbekannt, zählt nicht als Start."""
    pause_before: float | None = None
    """Minuten seit dem Ende des vorigen Laufs."""
    bucket: Bucket = field(default_factory=Bucket)
    first: dict[str, float] = field(default_factory=dict)
    last: dict[str, float] = field(default_factory=dict)

    def add(self, sample: Sample, measures: Mapping[str, float], dt: float) -> None:
        self.bucket.add(sample, measures, dt)
        picked = {k: measures[k] for k in CYCLE_VALUES if k in measures}
        if not self.first:
            self.first = picked
        self.last = picked

    def summary(self, end: float, *, cut: bool = False) -> dict[str, Any]:
        """Die Zeile im Protokoll. ``cut``: Ende nicht beobachtet (Lücke)."""
        b = self.bucket
        productive = {k: v for k, v in b.situations.items() if k in PRODUCTIVE}
        pool = productive or b.situations
        mode = max(pool, key=lambda k: pool[k]) if pool else None
        electric, source = b.electric()
        return {
            "start": round(self.start),
            "end": round(end),
            "minutes": round((end - self.start) / 60, 1),
            "pause_before": _round(self.pause_before),
            "partial": self.partial or cut,
            "mode": mode,
            "situations": {k: round(v / 60, 1) for k, v in b.situations.items()},
            "defrosts": b.defrosts,
            "outdoor": _round(b.mean("outdoor")),
            "return_target": _round(b.mean("return_target")),
            "return_start": _round(self.first.get("return")),
            "return_end": _round(self.last.get("return")),
            "flow_end": _round(self.last.get("flow")),
            "flow_max": _round(b.high.get("flow")),
            "spread": _round(b.mean("spread_run")),
            "hot_water_start": _round(self.first.get("hot_water")),
            "hot_water_end": _round(self.last.get("hot_water")),
            "heat_kwh": _round(b.heat(), 2),
            "electric_kwh": _round(electric, 2),
            "electric_source": source,
            "cop": b.cop(),
        }

    def as_dict(self) -> dict[str, Any]:
        return {
            "start": self.start,
            "partial": self.partial,
            "pause_before": self.pause_before,
            "bucket": self.bucket.as_dict(),
            "first": self.first,
            "last": self.last,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Cycle:
        return cls(
            start=float(data["start"]),
            partial=bool(data.get("partial", False)),
            pause_before=data.get("pause_before"),
            bucket=Bucket.from_dict(data.get("bucket") or {}),
            first={str(k): float(v) for k, v in (data.get("first") or {}).items()},
            last={str(k): float(v) for k, v in (data.get("last") or {}).items()},
        )


@dataclass
class OperationLog:
    """Sammelt Leserunden zu Stunden, Tagen, Außentemperatur-Klassen und Läufen."""

    since: float | None = None
    hours: dict[str, Bucket] = field(default_factory=dict)
    days: dict[str, Bucket] = field(default_factory=dict)
    bins: dict[str, Bucket] = field(default_factory=dict)
    cycles: list[dict[str, Any]] = field(default_factory=list)
    changes: list[list[Any]] = field(default_factory=list)
    """``[Zeit, Schlüssel, alt, neu, Quelle]``; Quelle ``ha`` (über Home Assistant) oder ``wpm``."""
    settings: dict[str, Any] = field(default_factory=dict)
    cycle: Cycle | None = None
    last_time: float | None = None
    last_stop: float | None = None
    """Ende des letzten Laufs; ``None`` nach einer Lücke, weil dann ein Lauf fehlen kann."""
    last: Sample | None = None
    """Die letzte Runde (nicht gespeichert)."""

    # Runden -----------------------------------------------------------------

    def add(self, sample: Sample) -> None:
        """Eine Leserunde verbuchen."""
        prev = self.last
        if self.since is None:
            self.since = sample.time
        before = prev.time if prev is not None else self.last_time
        gap = prev is None or not 0 <= sample.time - prev.time <= MAX_STEP
        if prev is not None and not gap and sample.time > prev.time:
            dt = sample.time - prev.time
            measures = prev.measures()
            plain = prev.measures(rooms=False)
            self._bucket(self.hours, prev.hour).add(prev, plain, dt)
            self._bucket(self.days, prev.day).add(prev, measures, dt)
            if (outdoor := prev.values.get("outdoor")) is not None:
                self._bucket(self.bins, bin_key(outdoor)).add(prev, plain, dt)
            if prev.running and self.cycle is not None:
                self.cycle.add(prev, measures, dt)
            self._cooling(prev, sample, dt)

        if gap:
            # Was in der Lücke geschah, ist unbekannt: offenen Lauf abschließen, Pause vergessen.
            if self.cycle is not None:
                self._finish(before if before is not None else sample.time, cut=True)
            self.last_stop = None
            if sample.running:
                self.cycle = Cycle(start=sample.time, partial=True)
        elif prev is not None:
            if sample.running is True and prev.running is False:
                pause = (sample.time - self.last_stop) / 60 if self.last_stop is not None else None
                self.cycle = Cycle(start=sample.time, pause_before=pause)
                for bucket in self._buckets_of(sample):
                    bucket.starts += 1
            elif sample.running is False and prev.running is True and self.cycle is not None:
                self._finish(sample.time)
                self.last_stop = sample.time
            if sample.circulation is True and prev.circulation is False:
                for bucket in self._buckets_of(sample):
                    bucket.switches["circulation"] = bucket.switches.get("circulation", 0) + 1
            if sample.situation == "defrost" and prev.situation != "defrost":
                for bucket in self._buckets_of(sample):
                    bucket.defrosts += 1
                if self.cycle is not None:
                    self.cycle.bucket.defrosts += 1
        self.last = sample
        self.last_time = sample.time
        self._prune()

    def _cooling(self, prev: Sample, sample: Sample, dt: float) -> None:
        """Wie schnell das Warmwasser fällt, solange nichts lädt: getrennt nach Zirkulation.

        Gezapftes Wasser fällt mit hinein; Zapfen und Zirkulation hängen oft zusammen
        (Bewegungsmelder), das sagt der Export der KI.
        """
        if prev.circulation is None or dt < MIN_COOLING_STEP:
            return
        if "hot_water" in (prev.situation, sample.situation) or prev.flange_heater:
            return
        before, after = prev.values.get("hot_water"), sample.values.get("hot_water")
        if before is None or after is None:
            return
        rate = (before - after) * 3600 / dt
        key = COOLING_KEYS[bool(prev.circulation)]
        for bucket in self._buckets_of(prev):
            bucket.sums[key] = bucket.sums.get(key, 0.0) + rate * dt
            bucket.weights[key] = bucket.weights.get(key, 0.0) + dt

    def _bucket(self, store: dict[str, Bucket], key: str) -> Bucket:
        bucket = store.get(key)
        if bucket is None:
            bucket = store[key] = Bucket()
        return bucket

    def _buckets_of(self, sample: Sample) -> list[Bucket]:
        out = [self._bucket(self.hours, sample.hour), self._bucket(self.days, sample.day)]
        if (outdoor := sample.values.get("outdoor")) is not None:
            out.append(self._bucket(self.bins, bin_key(outdoor)))
        return out

    def _finish(self, end: float, *, cut: bool = False) -> None:
        assert self.cycle is not None
        self.cycles.append(self.cycle.summary(end, cut=cut))
        del self.cycles[:-MAX_CYCLES]
        self.cycle = None

    def _prune(self) -> None:
        for store, keep in ((self.hours, KEEP_HOURS), (self.days, KEEP_DAYS)):
            for key in sorted(store)[:-keep]:
                del store[key]

    # Einstellungen ----------------------------------------------------------

    def observe_settings(self, now: float, values: Mapping[str, Any]) -> None:
        """Gelesene Einstellungen vergleichen; eine Abweichung kam nicht über Home Assistant."""
        for key, value in values.items():
            if value is None:
                continue
            old = self.settings.get(key)
            if old is not None and old != value:
                self._change(now, key, old, value, "wpm")
            self.settings[key] = value

    def note_write(self, now: float, key: str, value: Any) -> None:
        """Über Home Assistant geschrieben (auch durch Automationen oder den Energy Hub)."""
        old = self.settings.get(key)
        if old is not None and old != value:
            self._change(now, key, old, value, "ha")
        self.settings[key] = value

    def _change(self, now: float, key: str, old: Any, new: Any, source: str) -> None:
        self.changes.append([round(now), key, old, new, source])
        del self.changes[:-MAX_CHANGES]

    # Auswertung -------------------------------------------------------------

    @property
    def today(self) -> str | None:
        return self.last.day if self.last is not None else None

    def day(self, key: str | None) -> Bucket | None:
        return self.days.get(key) if key else None

    def last_cycle(self) -> dict[str, Any] | None:
        complete = [c for c in self.cycles if not c["partial"]]
        return complete[-1] if complete else None

    def last_pause(self) -> float | None:
        """Minuten der letzten vollständigen Pause (vor dem letzten Start)."""
        if self.cycle is not None and not self.cycle.partial:
            return _round(self.cycle.pause_before)
        last = self.last_cycle()
        return last["pause_before"] if last is not None else None

    def running_minutes(self) -> float | None:
        if self.cycle is None or self.cycle.partial or self.last is None:
            return None
        return round((self.last.time - self.cycle.start) / 60, 1)

    # Speichern -------------------------------------------------------------

    def as_dict(self) -> dict[str, Any]:
        return {
            "since": self.since,
            "hours": {k: v.as_dict() for k, v in self.hours.items()},
            "days": {k: v.as_dict() for k, v in self.days.items()},
            "bins": {k: v.as_dict() for k, v in self.bins.items()},
            "cycles": self.cycles,
            "changes": self.changes,
            "settings": self.settings,
            "cycle": self.cycle.as_dict() if self.cycle is not None else None,
            "last_time": self.last_time,
            "last_stop": self.last_stop,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> OperationLog:
        """Liest ein gespeichertes Protokoll; Unlesbares fällt weg."""
        if not data:
            return cls()
        try:
            return cls(
                since=_number(data.get("since")),
                hours={str(k): Bucket.from_dict(v) for k, v in (data.get("hours") or {}).items()},
                days={str(k): Bucket.from_dict(v) for k, v in (data.get("days") or {}).items()},
                bins={str(k): Bucket.from_dict(v) for k, v in (data.get("bins") or {}).items()},
                cycles=[dict(c) for c in (data.get("cycles") or []) if isinstance(c, dict)][
                    -MAX_CYCLES:
                ],
                changes=[list(c) for c in (data.get("changes") or []) if isinstance(c, list)][
                    -MAX_CHANGES:
                ],
                settings=dict(data.get("settings") or {}),
                cycle=Cycle.from_dict(data["cycle"]) if data.get("cycle") else None,
                last_time=_number(data.get("last_time")),
                last_stop=_number(data.get("last_stop")),
            )
        except (TypeError, ValueError, AttributeError, KeyError):
            return cls()


def _number(value: Any) -> float | None:
    return float(value) if isinstance(value, int | float) else None
