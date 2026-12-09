"""Leistungszahl und Arbeitszahlen aus Leistungen und Zählerständen (ohne Home Assistant).

Für die Arbeitszahl über Tage merkt sich ``EnergyLedger`` je Tag, um wie viel die Zähler
gestiegen sind: Wärme (Heizen + Warmwasser), Stromverbrauch des WPM (Register 334–336,
``counter``) und der eigene Stromzähler (``meter``). Gerechnet wird mit Zuwächsen statt mit
Zählerständen, damit ein zurückgesetzter Stromzähler oder eine Lücke nichts verfälscht.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Literal

Source = Literal["heat", "counter", "meter"]
Electric = Literal["counter", "meter"]
SOURCES: tuple[Source, ...] = ("heat", "counter", "meter")

KEEP_DAYS = 60
"""Tage im Speicher: heute und die 59 davor (Arbeitszahl 30 Tage und der Export)."""
MAX_STEP_KWH = 100.0
"""Größere Sprünge zwischen zwei Lesungen sind kein Verbrauch (anderer Zähler, falscher Faktor)."""
MIN_ELECTRIC_KWH: dict[Electric, float] = {"counter": 2.0, "meter": 0.5}
"""Darunter keine Arbeitszahl: Register 334–336 zählt nur ganze kWh."""
MIN_ELECTRIC_W = 100.0
"""Darunter keine Leistungszahl (Verdichter aus, nur Steuerung und Pumpen)."""


def ratio(heat: float | None, electric: float | None, minimum: float) -> float | None:
    """Wärme ÷ Strom auf zwei Stellen, ``None`` ohne Werte oder unter ``minimum`` Strom."""
    if heat is None or electric is None or electric < minimum or heat < 0:
        return None
    return round(heat / electric, 2)


STEADY_MIN = 10.0
"""Leistungszahl erst nach so vielen Minuten Lauf: Anlaufen und Minutenmittel einer Klemme."""


def coefficient_of_performance(
    heating_w: float | None,
    electric_w: float | None,
    compressor_on: bool | None,
    status: str | None,
    run_min: float | None = None,
) -> float | None:
    """Leistungszahl im Augenblick: nur im ruhigen Lauf und nicht beim Abtauen.

    Heizleistung und Strom des WPM sind Rechenwerte. Kurz nach dem Start springt der
    Strom des WPM früher hoch als eine Stromklemme, die über eine Minute mittelt.
    """
    if not compressor_on or status == "defrost" or heating_w is None or heating_w <= 0:
        return None
    if run_min is None or run_min < STEADY_MIN:
        return None
    return ratio(heating_w, electric_w, MIN_ELECTRIC_W)


@dataclass(frozen=True)
class Period:
    """Summen eines Zeitraums."""

    heat: float
    electric: float
    source: Electric
    days: int
    since: date | None

    def ratio(self) -> float | None:
        return ratio(self.heat, self.electric, MIN_ELECTRIC_KWH[self.source])


@dataclass
class EnergyLedger:
    """Zuwächse je Tag (ISO-Datum → Quelle → kWh) und der letzte Zählerstand je Quelle.

    ``meter_partial`` an einem Tag heißt: Der eigene Stromzähler kam erst im Lauf des Tages
    dazu (eingerichtet oder getauscht), während die Wärme schon gezählt wurde. Solche Tage
    zählen für die Arbeitszahl mit dem Stromzähler nicht.
    """

    days: dict[str, dict[str, Any]] = field(default_factory=dict)
    last: dict[str, float] = field(default_factory=dict)
    meter_id: str | None = None

    def add(self, day: date, values: dict[Source, float | None], meter_id: str | None) -> None:
        """Neue Zählerstände übernehmen."""
        if meter_id != self.meter_id:
            self.meter_id = meter_id
            self.last.pop("meter", None)
        heat_known = "heat" in self.last
        entry = self.days.setdefault(day.isoformat(), {})
        for source in SOURCES:
            value = values.get(source)
            if value is None:
                continue
            prev = self.last.get(source)
            self.last[source] = value
            if prev is None:
                if source == "meter" and heat_known:
                    entry["meter_partial"] = True
                continue
            step = value - prev
            if step < 0 and source == "meter":
                step = value  # Stromzähler zurückgesetzt, zählt wieder ab 0
            if step < 0 or step > MAX_STEP_KWH:
                continue  # neuer Bezugspunkt, kein Verbrauch
            entry[source] = entry.get(source, 0.0) + step
        self._prune(day)

    def _prune(self, today: date) -> None:
        oldest = (today - timedelta(days=KEEP_DAYS - 1)).isoformat()
        for key in [k for k in self.days if k < oldest or k > today.isoformat()]:
            del self.days[key]

    def period(self, today: date, n: int, source: Electric) -> Period:
        """Summen der letzten ``n`` Tage inklusive heute."""
        first = (today - timedelta(days=n - 1)).isoformat()
        last = today.isoformat()
        keys = sorted(k for k in self.days if first <= k <= last)
        if source == "meter":
            keys = [
                k for k in keys if "meter" in self.days[k] and not self.days[k].get("meter_partial")
            ]
        heat = sum(self.days[k].get("heat", 0.0) for k in keys)
        electric = sum(self.days[k].get(source, 0.0) for k in keys)
        return Period(
            heat=round(heat, 3),
            electric=round(electric, 3),
            source=source,
            days=len(keys),
            since=date.fromisoformat(keys[0]) if keys else None,
        )

    def as_dict(self) -> dict[str, Any]:
        return {"days": self.days, "last": self.last, "meter_id": self.meter_id}

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> EnergyLedger:
        if not data:
            return cls()
        return cls(
            days={k: dict(v) for k, v in (data.get("days") or {}).items()},
            last={k: float(v) for k, v in (data.get("last") or {}).items()},
            meter_id=data.get("meter_id"),
        )
