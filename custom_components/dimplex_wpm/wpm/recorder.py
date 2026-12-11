"""Mitschnitt aller Ein- und Ausgänge (Bits 1–128) über die Zeit.

Zu jeder Leserunde gehört eine Lage: der Status des WPM, bei „Gesperrt“ mit dem Grund
(etwa ``locked_regenerative``). Je Bit zählt der Mitschnitt, wie lange es in welcher Lage
an war, und merkt sich die Schaltvorgänge. So lassen sich die Ausgänge ohne Blick aufs
Display zuordnen: Ein Bit, das nur beim Abtauen an ist, gehört zum Abtauen, eines, das
nur bei Warmwasser an ist, zur Warmwasserbereitung.

Dieses Modul kennt Home Assistant nicht.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from .device import WpmDevice

RECORDED_BITS = range(1, 129)
"""Diese Bits liest der Mitschnitt in jeder Runde mit."""
MAX_STEP = 120.0
"""Mehr Sekunden zwischen zwei Runden zählen nicht (Neustart, Verbindung weg)."""
MAX_EVENTS = 10_000
"""So viele Schaltvorgänge bleiben gespeichert, die ältesten fallen weg."""
CONTEXT = (
    "outdoor_temperature",
    "flow_temperature",
    "return_temperature",
    "return_target_temperature",
    "hot_water_temperature",
    "regenerative_temperature",
)
"""Diese Werte merkt sich der Mitschnitt zu jeder Runde mit einem Wechsel, dazu die Leistung
der Stromklemme. Daran lässt sich ablesen, worauf ein unbekanntes Bit reagiert."""


def situation(status: str | int | None, lock: str | int | None) -> str | None:
    """Die Lage aus Status und Sperre; unbekannte Codes als Zahl (``status_7``)."""
    if status is None:
        return None
    if isinstance(status, int):
        return f"status_{status}"
    if status != "locked":
        return status
    if lock is None or lock == "none":
        return "locked"
    return f"locked_{lock}"


def situation_of(device: WpmDevice) -> str | None:
    """Die Lage nach der letzten Lesung des Geräts."""

    def code(key: str) -> str | int | None:
        value = device.value(key)
        if value is not None:
            return str(value)
        raw = device.raw(key)
        return raw[0] if isinstance(raw, list) and raw and raw[0] is not None else None

    return situation(code("status"), code("lock"))


def context_of(device: WpmDevice, meter_w: float | None = None) -> list[float | None]:
    """Werte aus ``CONTEXT`` und die Leistung der Stromklemme, gerundet."""
    values: list[float | None] = []
    for key in CONTEXT:
        value = device.value(key)
        values.append(round(float(value), 1) if isinstance(value, int | float) else None)
    values.append(round(meter_w) if meter_w is not None else None)
    return values


def ranges(addresses: Iterable[int]) -> str:
    """Adressen als kurze Liste von Bereichen: ``1–2, 7, 9–40``."""
    parts: list[str] = []
    run: list[int] = []
    for address in sorted(set(addresses)):
        if run and address == run[-1] + 1:
            run.append(address)
            continue
        if run:
            parts.append(_span(run))
        run = [address]
    if run:
        parts.append(_span(run))
    return ", ".join(parts)


def _span(run: list[int]) -> str:
    return str(run[0]) if len(run) == 1 else f"{run[0]}–{run[-1]}"


@dataclass(frozen=True)
class BitSummary:
    """Was ein Bit im Mitschnitt getan hat."""

    address: int
    on: bool | None
    """Zustand bei der letzten Lesung."""
    switches: int
    on_seconds: float
    shares: dict[str, float]
    """Lage → Anteil der Zeit, in der das Bit an war (0 bis 1)."""
    last_change: float | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "address": self.address,
            "on": self.on,
            "switches": self.switches,
            "on_seconds": round(self.on_seconds),
            "shares": {k: round(v, 3) for k, v in self.shares.items()},
            "last_change": self.last_change,
        }


@dataclass
class BitRecorder:
    """Zählt je Bit und Lage die Zeit „an“ und merkt sich die Schaltvorgänge.

    Zeiten sind Unix-Sekunden. Die Zeit zwischen zwei Runden gehört zur Lage und zu den
    Bits der früheren Runde.
    """

    since: float | None = None
    seconds: dict[str, float] = field(default_factory=dict)
    """Lage → Sekunden im Mitschnitt."""
    on_seconds: dict[int, dict[str, float]] = field(default_factory=dict)
    """Bit → Lage → Sekunden an."""
    switches: dict[int, int] = field(default_factory=dict)
    last_change: dict[int, float] = field(default_factory=dict)
    bits: dict[int, bool] = field(default_factory=dict)
    situation: str | None = None
    time: float | None = None
    events: list[list[Any]] = field(default_factory=list)
    """``[Zeit, Bit, 0/1]`` für einen Schaltvorgang, ``[Zeit, Lage]`` für einen Lagewechsel."""
    context: list[list[Any]] = field(default_factory=list)
    """``[Zeit, *Werte]`` je Runde mit einem Wechsel, Werte wie ``CONTEXT`` und Klemme in W."""

    def add(
        self,
        now: float,
        bits: Mapping[int, bool],
        current: str | None,
        context: list[float | None] | None = None,
    ) -> None:
        """Eine Leserunde: Zeit seit der letzten Runde verbuchen, Wechsel merken."""
        if self.since is None:
            self.since = now
        if self.time is not None and self.situation is not None:
            step = now - self.time
            if 0 < step <= MAX_STEP:
                self.seconds[self.situation] = self.seconds.get(self.situation, 0.0) + step
                for address, on in self.bits.items():
                    if on:
                        per = self.on_seconds.setdefault(address, {})
                        per[self.situation] = per.get(self.situation, 0.0) + step
        stamp = round(now)
        count = len(self.events)
        if current is not None and current != self.situation:
            self.events.append([stamp, current])
        for address in sorted(bits):
            on = bool(bits[address])
            before = self.bits.get(address)
            if before is not None and before != on:
                self.switches[address] = self.switches.get(address, 0) + 1
                self.last_change[address] = now
                self.events.append([stamp, address, int(on)])
            self.bits[address] = on
        if context is not None and len(self.events) > count:
            self.context.append([stamp, *context])
        if len(self.events) > MAX_EVENTS:
            del self.events[: len(self.events) - MAX_EVENTS]
            oldest = self.events[0][0]
            self.context = [c for c in self.context if c[0] >= oldest]
        self.situation = current
        self.time = now

    def reset(self) -> None:
        """Von vorn zählen; der zuletzt gelesene Zustand bleibt als Ausgangspunkt."""
        self.since = self.time
        self.seconds = {}
        self.on_seconds = {}
        self.switches = {}
        self.last_change = {}
        self.events = []
        self.context = []

    def summary(self) -> list[BitSummary]:
        """Je Bit, das schon einmal an war oder geschaltet hat, die Anteile je Lage."""
        result: list[BitSummary] = []
        now_on = {a for a, on in self.bits.items() if on}
        addresses = set(self.on_seconds) | set(self.switches) | now_on
        for address in sorted(addresses):
            per = self.on_seconds.get(address, {})
            shares = {
                name: min(1.0, per.get(name, 0.0) / total)
                for name, total in self.seconds.items()
                if total > 0
            }
            result.append(
                BitSummary(
                    address=address,
                    on=self.bits.get(address),
                    switches=self.switches.get(address, 0),
                    on_seconds=sum(per.values()),
                    shares=shares,
                    last_change=self.last_change.get(address),
                )
            )
        return result

    def always_off(self) -> list[int]:
        """Bits, die im ganzen Mitschnitt nie an waren."""
        active = {s.address for s in self.summary()}
        return [a for a in sorted(self.bits) if a not in active]

    # Speichern -------------------------------------------------------------

    def as_dict(self) -> dict[str, Any]:
        return {
            "since": self.since,
            "seconds": {k: round(v, 1) for k, v in self.seconds.items()},
            "on_seconds": {
                str(a): {k: round(v, 1) for k, v in per.items()}
                for a, per in self.on_seconds.items()
            },
            "switches": {str(a): n for a, n in self.switches.items()},
            "last_change": {str(a): t for a, t in self.last_change.items()},
            "bits": {str(a): int(on) for a, on in self.bits.items()},
            "situation": self.situation,
            "time": self.time,
            "events": self.events,
            "context": self.context,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> BitRecorder:
        """Liest einen gespeicherten Mitschnitt; Unlesbares fällt weg."""
        if not data:
            return cls()
        try:
            return cls(
                since=_number(data.get("since")),
                seconds={str(k): float(v) for k, v in (data.get("seconds") or {}).items()},
                on_seconds={
                    int(a): {str(k): float(v) for k, v in per.items()}
                    for a, per in (data.get("on_seconds") or {}).items()
                },
                switches={int(a): int(n) for a, n in (data.get("switches") or {}).items()},
                last_change={int(a): float(t) for a, t in (data.get("last_change") or {}).items()},
                bits={int(a): bool(on) for a, on in (data.get("bits") or {}).items()},
                situation=data.get("situation"),
                time=_number(data.get("time")),
                events=[list(e) for e in (data.get("events") or []) if isinstance(e, list)][
                    -MAX_EVENTS:
                ],
                context=[list(c) for c in (data.get("context") or []) if isinstance(c, list)][
                    -MAX_EVENTS:
                ],
            )
        except (TypeError, ValueError, AttributeError):
            return cls()


def _number(value: Any) -> float | None:
    return float(value) if isinstance(value, int | float) else None
