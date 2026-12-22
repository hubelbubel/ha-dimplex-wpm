"""Schutz der Zähler (Wärmemengen, Stromverbrauch, Laufzeiten) gegen Lesefehler.

Zähler steigen nur. Ein Lesefehler (0, ein Sprung nach unten oder ein Unsinnswert) würde in
der Statistik von Home Assistant als Rücksetzen gelten und danach den ganzen Stand noch
einmal zählen.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import logging
from typing import Any, Final

from .points import Point

_LOGGER = logging.getLogger(__name__)

MAX_KWH: Final = 1_000_000.0
"""Mehr zählt keine Wärmepumpe im Haus; darüber ist es ein Lesefehler."""
MAX_KW: Final = 40.0
"""So schnell darf eine Energiemenge höchstens steigen (kWh je Stunde)."""
MARGIN: Final = 2.0
"""Spielraum in kWh oder h: Die Register zählen ganze Einheiten."""
CONFIRM_SECONDS: Final = 600.0
"""So lange muss ein abgelehnter Stand stimmig bleiben, bis er gilt (Regler getauscht)."""
MAX_WORD: Final = 9999
"""Mehr steht in keinem der drei Register eines Zählers mit je vier Stellen."""


@dataclass(frozen=True)
class Reading:
    """Ein Zählerstand mit Zeitpunkt (Unixzeit)."""

    value: float
    at: float


@dataclass(frozen=True)
class _Source:
    """Woher der Stand kommt; bei geänderter Adresse oder geändertem Faktor zählt er neu."""

    address: int
    scale: float


@dataclass(frozen=True)
class _Doubt:
    since: float
    last: Reading


def is_counter(point: Point) -> bool:
    return point.space == "holding" and point.quantity in ("energy", "duration")


def possible(point: Point, old: Reading, new: Reading) -> bool:
    """Liegt der neue Stand so weit über dem alten, wie es in der Zeit sein kann?"""
    hours = max(0.0, new.at - old.at) / 3600
    rate = MAX_KW if point.quantity == "energy" else 1.0
    return old.value <= new.value <= old.value + rate * hours + MARGIN


class CounterGuard:
    """Lässt nur glaubwürdige Zählerstände durch und merkt sich den letzten guten."""

    def __init__(self) -> None:
        self._good: dict[str, tuple[_Source, Reading]] = {}
        self._doubt: dict[str, _Doubt] = {}

    @property
    def doubtful(self) -> bool:
        """Zuletzt wurde ein Stand abgelehnt: bald noch einmal lesen."""
        return bool(self._doubt)

    def value(self, point: Point) -> float | None:
        """Der letzte gute Stand oder ``None``."""
        known = self._good.get(point.key)
        return known[1].value if known and known[0] == _source(point) else None

    def update(
        self, point: Point, words: Sequence[int | None], value: float | None, now: float
    ) -> None:
        """Einen frisch gelesenen Stand prüfen und übernehmen oder ablehnen."""
        if value is None:
            self._doubt.pop(point.key, None)
            return
        source = _source(point)
        known = self._good.get(point.key)
        if known and known[0] != source:
            del self._good[point.key]
            self._doubt.pop(point.key, None)
            known = None
        good = known[1] if known else None
        new = Reading(value, now)
        if self._accept(point, words, good, new):
            self._good[point.key] = (source, new)
            self._doubt.pop(point.key, None)

    def _accept(
        self, point: Point, words: Sequence[int | None], good: Reading | None, new: Reading
    ) -> bool:
        doubt = self._doubt.get(point.key)
        if doubt is None and good is not None and not possible(point, good, new):
            _LOGGER.warning(
                "%s: Zählerstand %s nach %s ist nicht glaubwürdig und zählt vorerst nicht",
                point.key,
                new.value,
                good.value,
            )
        nonsense = (point.kind == "counter3" and any((w or 0) > MAX_WORD for w in words)) or (
            point.quantity == "energy" and new.value > MAX_KWH
        )
        # Eine 0 nach einem echten Stand gilt nie: Ein neuer Regler zählt bald darüber hinaus
        if nonsense or (new.value == 0 and good is not None and good.value > 0):
            self._doubt[point.key] = _Doubt(new.at, new)
            return False
        # Ohne Vergleich gilt jeder Stand außer 0; die 0 muss sich erst bestätigen
        if possible(point, good, new) if good is not None else new.value > 0:
            return True
        since = doubt.since if doubt and possible(point, doubt.last, new) else new.at
        self._doubt[point.key] = _Doubt(since, new)
        return new.at - since >= CONFIRM_SECONDS

    # Speichern -------------------------------------------------------------

    def as_dict(self) -> dict[str, Any]:
        return {
            key: {
                "value": reading.value,
                "at": round(reading.at),
                "address": source.address,
                "scale": source.scale,
            }
            for key, (source, reading) in self._good.items()
        }

    def load(self, data: Mapping[str, Any] | None) -> None:
        """Gespeicherte Stände übernehmen; Unlesbares fehlt danach einfach."""
        for key, item in (data or {}).items():
            try:
                source = _Source(int(item["address"]), float(item["scale"]))
                value = float(item["value"])
                # Ganze Stände bleiben ganze Zahlen, wie frisch gelesen
                value = int(value) if value.is_integer() else value
                self._good[key] = (source, Reading(value, float(item["at"])))
            except (KeyError, TypeError, ValueError, OverflowError):
                continue

    def diagnostics(self) -> dict[str, Any]:
        """Gute Stände und was gerade abgelehnt ist."""
        return {
            "gut": self.as_dict(),
            "abgelehnt": {
                key: {"value": d.last.value, "seit": d.since, "zuletzt": d.last.at}
                for key, d in self._doubt.items()
            },
        }


def _source(point: Point) -> _Source:
    return _Source(point.address, point.scale)
