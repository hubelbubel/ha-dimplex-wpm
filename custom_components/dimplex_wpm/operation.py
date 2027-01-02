"""Betriebsprotokoll speichern und nach jeder Leserunde füttern."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_UNIT_OF_MEASUREMENT,
    STATE_OFF,
    STATE_ON,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import CONF_CIRCULATION_POWER, CONF_CIRCULATION_SWITCH, CONF_ROOM_SENSORS, DOMAIN
from .efficiency import POWER_TO_W, state_number
from .store import RegularStore
from .wpm import WpmDevice
from .wpm.operation import SETTING_KEYS, OperationLog, sample_from

STORAGE_VERSION = 1
SAVE_DELAY = 600


def storage_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}.operation"


def hour_key(when: datetime) -> str:
    """Stunde in Ortszeit, wie das Protokoll sie führt."""
    return dt_util.as_local(when).strftime("%Y-%m-%d %H")


def local_text(timestamp: float | None, fmt: str = "%d.%m.%Y %H:%M") -> str | None:
    if timestamp is None:
        return None
    return dt_util.as_local(datetime.fromtimestamp(timestamp, dt_util.UTC)).strftime(fmt)


class OperationRecording:
    """Hält das Betriebsprotokoll und speichert es verzögert im ``.storage``."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.log = OperationLog()
        self._store = RegularStore(
            hass,
            STORAGE_VERSION,
            storage_key(entry.entry_id),
            lambda: self.log.as_dict(),  # noqa: PLW0108 - async_load ersetzt das Protokoll
        )

    @property
    def room_sensors(self) -> list[str]:
        return list(self.entry.options.get(CONF_ROOM_SENSORS) or [])

    def rooms(self) -> dict[str, float | None]:
        """Raumtemperaturen in °C aus den hinterlegten Entitäten."""
        out: dict[str, float | None] = {}
        for entity_id in self.room_sensors:
            value = state_number(self.hass, entity_id)
            state = self.hass.states.get(entity_id)
            unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT) if state else None
            if value is not None and unit == UnitOfTemperature.FAHRENHEIT:
                value = (value - 32) / 1.8
            out[entity_id] = None if value is None else round(value, 2)
        return out

    @property
    def circulation_switch(self) -> str | None:
        return self.entry.options.get(CONF_CIRCULATION_SWITCH) or None

    def circulation(self) -> bool | None:
        """Läuft die Zirkulationspumpe? ``None`` ohne Schalter oder wenn er nicht erreichbar ist."""
        entity_id = self.circulation_switch
        state = self.hass.states.get(entity_id) if entity_id else None
        if state is None or state.state not in (STATE_ON, STATE_OFF):
            return None
        return state.state == STATE_ON

    def circulation_w(self) -> float | None:
        """Leistung der Zirkulationspumpe in W, wenn die Steckdose misst."""
        entity_id = self.entry.options.get(CONF_CIRCULATION_POWER)
        if not entity_id:
            return None
        return state_number(self.hass, entity_id, POWER_TO_W)

    async def async_load(self) -> None:
        self.log = OperationLog.from_dict(await self._store.async_load())

    async def async_save(self) -> None:
        await self._store.async_save()

    def update(self, device: WpmDevice, meter_w: float | None) -> None:
        """Nach jeder erfolgreichen Leserunde."""
        now = dt_util.utcnow()
        self.log.add(
            sample_from(
                device,
                time=now.timestamp(),
                hour=hour_key(now),
                meter_w=meter_w,
                rooms=self.rooms(),
                circulation=self.circulation(),
                circulation_w=self.circulation_w(),
            )
        )
        self.log.observe_settings(now.timestamp(), {k: device.value(k) for k in SETTING_KEYS})
        self._store.save_within(SAVE_DELAY)

    def note_write(self, key: str, value: Any) -> None:
        if key in SETTING_KEYS:
            self.log.note_write(dt_util.utcnow().timestamp(), key, value)
