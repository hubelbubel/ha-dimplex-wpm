"""Mitschnitt der Ein- und Ausgänge speichern und für Panel und Diagnose aufbereiten."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .wpm import WpmDevice
from .wpm.analysis import used_coils
from .wpm.recorder import RECORDED_BITS, BitRecorder, ranges, situation_of

STORAGE_VERSION = 1
SAVE_DELAY = 300


def storage_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}.bits"


def _local(timestamp: float | None) -> str | None:
    if timestamp is None:
        return None
    return dt_util.as_local(datetime.fromtimestamp(timestamp, dt_util.UTC)).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


class BitRecording:
    """Hält den Mitschnitt, füttert ihn nach jeder Leserunde und speichert ihn verzögert."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.recorder = BitRecorder()
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, storage_key(entry.entry_id)
        )

    async def async_load(self) -> None:
        self.recorder = BitRecorder.from_dict(await self._store.async_load())

    async def async_save(self) -> None:
        await self._store.async_save(self.recorder.as_dict())

    def update(self, device: WpmDevice) -> None:
        """Nach jeder erfolgreichen Leserunde."""
        bits = {a: device.coils[a] for a in RECORDED_BITS if a in device.coils}
        self.recorder.add(dt_util.utcnow().timestamp(), bits, situation_of(device))
        self._store.async_delay_save(self.recorder.as_dict, SAVE_DELAY)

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
        timeline: list[str] = []
        for event in rec.events:
            when = _local(float(event[0])) if event and isinstance(event[0], int | float) else "?"
            if len(event) == 2:
                timeline.append(f"{when} Lage {event[1]}")
            elif len(event) == 3:
                name = used.get(int(event[1]))
                label = f" ({name})" if name else ""
                timeline.append(f"{when} Bit {event[1]} {'an' if event[2] else 'aus'}{label}")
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
