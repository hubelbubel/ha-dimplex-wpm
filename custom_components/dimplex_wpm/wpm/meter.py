"""Durchlaufender Verbrauchszähler aus einem eigenen Stromzähler (ohne Home Assistant).

Eine Stromklemme setzt ihren kWh-Zähler oft jeden Monat auf 0 zurück. ``MeterTotal`` zählt nur
die Zuwächse und läuft deshalb immer weiter. Lesefehler (kurz 0, kurz ein viel zu hoher Wert)
zählen nicht: Ein unerwarteter Stand gilt erst, wenn er ``CONFIRM`` Runden bleibt.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

CONFIRM = 3
"""So viele Runden in Folge (je 30 s) muss ein Rücksetzer oder Sprung bestehen."""
RESET_BELOW = 0.9
"""Erst unter diesem Anteil des letzten Stands gilt ein Rückgang als Rücksetzer (wie in HA)."""
MAX_KW = 30.0
"""Mehr kann ein Hausanschluss für die Wärmepumpe nicht liefern; darüber ist es ein Lesefehler."""
MARGIN_KWH = 5.0


@dataclass
class MeterTotal:
    """Summe in kWh und der letzte Stand der Quelle."""

    total: float | None = None
    last: float | None = None
    source: str | None = None
    changed: float | None = None
    """Zeitpunkt (Unix) der letzten Änderung der Quelle; begrenzt den glaubhaften Zuwachs."""
    pending: int = 0

    def add(self, value: float | None, source: str | None, now: float) -> None:
        """Neuen Stand der Quelle übernehmen."""
        if source != self.source:
            # Anderer Zähler: Die Summe läuft weiter, der Bezugspunkt ist neu
            self.source, self.last, self.pending = source, None, 0
        if value is None or value < 0:
            return
        if self.last is None or self.total is None:
            self.total = self.total or 0.0
            self._accept(value, now)
            return
        step = value - self.last
        hours = max(0.0, now - (self.changed or now)) / 3600
        limit = MARGIN_KWH + MAX_KW * hours
        if 0 <= step <= limit:
            self.pending = 0
            if step:
                self.total += step
                self._accept(value, now)
            return
        if step < 0 and value >= RESET_BELOW * self.last:
            self.pending = 0
            return  # Rundung der Quelle; weiter geht es ab dem bisherigen Höchststand
        self.pending += 1
        if self.pending < CONFIRM:
            return
        if step < 0 and value <= limit:
            self.total += value  # zurückgesetzt, zählt wieder ab 0
        self._accept(value, now)

    def _accept(self, value: float, now: float) -> None:
        self.last, self.changed, self.pending = value, now, 0

    def take_over(self, state: float, source: str | None, at: float) -> None:
        """Beim letzten Stand eines abgelösten Sensors weiterzählen, der ``source`` spiegelte."""
        self.total, self.source = state, source
        self._accept(state, at)

    def as_dict(self) -> dict[str, Any]:
        return {
            "total": self.total,
            "last": self.last,
            "source": self.source,
            "changed": self.changed,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> MeterTotal:
        data = data or {}
        return cls(
            total=data.get("total"),
            last=data.get("last"),
            source=data.get("source"),
            changed=data.get("changed"),
        )
