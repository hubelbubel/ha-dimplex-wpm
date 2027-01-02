"""Mitschnitt der Ein- und Ausgänge speichern und für Panel und Diagnose aufbereiten."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .store import RegularStore
from .wpm import WpmDevice
from .wpm.analysis import used_coils
from .wpm.recorder import RECORDED_BITS, BitRecorder, context_of, ranges, situation_of

STORAGE_VERSION = 1
SAVE_DELAY = 300
CONTEXT_LABELS = ("Außen", "Vorlauf", "Rücklauf", "Rücklauf-Soll", "Warmwasser", "Kamin")


def storage_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}.bits"


def _local(timestamp: float | None) -> str | None:
    if timestamp is None:
        return None
    return dt_util.as_local(datetime.fromtimestamp(timestamp, dt_util.UTC)).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def _values(values: list[Any]) -> str:
    """Werte einer Runde lesbar: ``Außen 4.2, Vorlauf 33.1, …, Klemme 2140 W``."""
    parts = [
        f"{label} {value}"
        for label, value in zip(CONTEXT_LABELS, values, strict=False)
        if value is not None
    ]
    if len(values) > len(CONTEXT_LABELS) and values[len(CONTEXT_LABELS)] is not None:
        parts.append(f"Klemme {values[len(CONTEXT_LABELS)]} W")
    return ", ".join(parts) or "–"


class BitRecording:
    """Hält den Mitschnitt, füttert ihn nach jeder Leserunde und speichert ihn verzögert."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.recorder = BitRecorder()
        self._store = RegularStore(
            hass,
            STORAGE_VERSION,
            storage_key(entry.entry_id),
            lambda: self.recorder.as_dict(),  # noqa: PLW0108 - async_load ersetzt den Mitschnitt
        )

    async def async_load(self) -> None:
        self.recorder = BitRecorder.from_dict(await self._store.async_load())

    async def async_save(self) -> None:
        await self._store.async_save()

    def update(self, device: WpmDevice, meter_w: float | None = None) -> None:
        """Nach jeder erfolgreichen Leserunde; ``meter_w`` ist die Leistung der Stromklemme."""
        bits = {a: device.coils[a] for a in RECORDED_BITS if a in device.coils}
        self.recorder.add(
            dt_util.utcnow().timestamp(),
            bits,
            situation_of(device),
            context_of(device, meter_w),
        )
        self._store.save_within(SAVE_DELAY)

    async def async_reset(self) -> None:
        self.recorder.reset()
        await self.async_save()

    def panel(self, device: WpmDevice) -> dict[str, Any]:
        """Kurzfassung für das Panel: Zeit je Lage und je Bit die Anteile."""
        rec = self.recorder
        used = used_coils(device.points)
        return {
            "since": rec.since,
            "seconds": {k: round(v) for k, v in rec.seconds.items()},
            "bits": [{**s.as_dict(), "used_by": used.get(s.address)} for s in rec.summary()],
            "always_off": ranges(rec.always_off()),
            "events": len(rec.events),
        }

    def diagnostics(self, device: WpmDevice) -> dict[str, Any]:
        """Für den Diagnose-Download: Zusammenfassung und lesbare Zeitleiste (Ortszeit)."""
        rec = self.recorder
        used = used_coils(device.points)
        context = {c[0]: c[1:] for c in rec.context if c}
        timeline: list[str] = []
        for index, event in enumerate(rec.events):
            stamp = event[0] if event and isinstance(event[0], int | float) else None
            when = _local(float(stamp)) if stamp is not None else "?"
            if len(event) == 2:
                timeline.append(f"{when} Lage {event[1]}")
            elif len(event) == 3:
                name = used.get(int(event[1]))
                label = f" ({name})" if name else ""
                timeline.append(f"{when} Bit {event[1]} {'an' if event[2] else 'aus'}{label}")
            following = rec.events[index + 1][0] if index + 1 < len(rec.events) else None
            if stamp in context and following != stamp:
                timeline.append(f"{when} Werte: {_values(context[stamp])}")
        return {
            "since": _local(rec.since),
            "hours": {k: round(v / 3600, 2) for k, v in rec.seconds.items()},
            "bits": [
                {
                    "bit": s.address,
                    "used_by": used.get(s.address),
                    "on_now": s.on,
                    "switches": s.switches,
                    "on_hours": round(s.on_seconds / 3600, 2),
                    "on_share": {k: round(v, 2) for k, v in s.shares.items()},
                    "last_change": _local(s.last_change),
                }
                for s in rec.summary()
            ],
            "always_off": ranges(rec.always_off()),
            "timeline": timeline,
        }
