"""Zuwächse der Zähler je Tag merken und für Leistungszahl und Arbeitszahlen bereitstellen."""

from __future__ import annotations

from datetime import date
import math
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_UNIT_OF_MEASUREMENT, UnitOfEnergy, UnitOfPower
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .const import CONF_METER_ENERGY, CONF_METER_POWER, DOMAIN
from .store import RegularStore
from .wpm import WpmDevice
from .wpm.counters import CounterGuard
from .wpm.efficiency import (
    Electric,
    EnergyLedger,
    Period,
    Source,
    coefficient_of_performance,
)
from .wpm.meter import MeterTotal

STORAGE_VERSION = 1
SAVE_DELAY = 300

ENERGY_TO_KWH: dict[str, float] = {
    UnitOfEnergy.WATT_HOUR: 0.001,
    UnitOfEnergy.KILO_WATT_HOUR: 1.0,
    UnitOfEnergy.MEGA_WATT_HOUR: 1000.0,
}


def storage_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}.efficiency"


POWER_TO_W: dict[str, float] = {UnitOfPower.WATT: 1.0, UnitOfPower.KILO_WATT: 1000.0}


def state_number(
    hass: HomeAssistant, entity_id: str | None, factors: dict[str, float] | None = None
) -> float | None:
    """Zahlenwert einer Entität, mit ``factors`` in die Grundeinheit umgerechnet."""
    state = hass.states.get(entity_id) if entity_id else None
    if state is None:
        return None
    try:
        value = float(state.state)
    except ValueError:
        return None
    if not math.isfinite(value):
        return None  # „nan“ oder „inf“ würde in den Summen für immer stehen bleiben
    if factors is None:
        return value
    unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
    factor = factors.get(unit) if unit else 1.0
    return value * factor if factor is not None else None


class EfficiencyTracker:
    """Merkt sich je Tag, um wie viel Wärme, Stromverbrauch und eigener Stromzähler stiegen.

    Gespeichert wird im ``.storage`` von Home Assistant, damit 7 und 30 Tage einen Neustart
    überstehen. Die Zeiträume füllen sich ab der Einrichtung.
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.ledger = EnergyLedger()
        self.meter_total = MeterTotal()
        self.counters = CounterGuard()
        """Zählerstände des WPM, gemeinsam mit ``WpmDevice``; hier nur gespeichert."""
        self._store = RegularStore(hass, STORAGE_VERSION, storage_key(entry.entry_id), self.as_dict)

    @property
    def meter_energy(self) -> str | None:
        return self._foreign(self.entry.options.get(CONF_METER_ENERGY))

    @property
    def meter_power(self) -> str | None:
        return self._foreign(self.entry.options.get(CONF_METER_POWER))

    def _foreign(self, entity_id: str | None) -> str | None:
        """Nur fremde Entitäten: Der eigene Verbrauchszähler darf nicht seine Quelle sein."""
        if entity_id is None:
            return None
        known = er.async_get(self.hass).async_get(entity_id)
        return None if known is not None and known.platform == DOMAIN else entity_id

    async def async_load(self) -> None:
        data = await self._store.async_load()
        self.ledger = EnergyLedger.from_dict(data)
        self.meter_total = MeterTotal.from_dict((data or {}).get("meter_total"))
        self.counters.load((data or {}).get("counters"))

    async def async_save(self) -> None:
        await self._store.async_save()

    def as_dict(self) -> dict[str, Any]:
        return {
            **self.ledger.as_dict(),
            "meter_total": self.meter_total.as_dict(),
            "counters": self.counters.as_dict(),
        }

    def today(self) -> date:
        return dt_util.now().date()

    def update_meter(self) -> None:
        """Verbrauchszähler, in jeder Runde: Er hängt nicht an der Verbindung zum WPM."""
        source = self.meter_energy
        value = state_number(self.hass, source, ENERGY_TO_KWH)
        self.meter_total.add(value, source, dt_util.utcnow().timestamp())
        self._store.save_within(SAVE_DELAY)

    def update(self, device: WpmDevice) -> None:
        """Nach jeder Leserunde: die aktuellen Zählerstände übernehmen."""
        heating = device.value("heat_energy_heating")
        hot_water = device.value("heat_energy_hot_water")
        values: dict[Source, float | None] = {
            "heat": heating + hot_water if heating is not None and hot_water is not None else None,
            "counter": device.value("environmental_energy"),
            "meter": state_number(self.hass, self.meter_energy, ENERGY_TO_KWH),
        }
        self.ledger.add(self.today(), values, self.meter_energy)
        self._store.save_within(SAVE_DELAY)

    def period(self, days: int) -> Period:
        """Arbeitszahl über ``days`` Tage: mit eigenem Stromzähler, sobald er Tage hat."""
        today = self.today()
        if self.meter_energy:
            result = self.ledger.period(today, days, "meter")
            if result.days:
                return result
        return self.ledger.period(today, days, "counter")

    def current(self, device: WpmDevice) -> tuple[float | None, Electric]:
        """Leistungszahl im Augenblick und woher die elektrische Leistung kommt."""
        meter_w = state_number(self.hass, self.meter_power, POWER_TO_W)
        source: Electric = "meter" if meter_w is not None else "counter"
        electric = meter_w if meter_w is not None else device.value("electrical_power")
        cop = coefficient_of_performance(
            device.value("heating_power"),
            electric,
            device.value("compressor_1"),
            device.value("status"),
            device.run_minutes(),
        )
        return cop, source

    def meter_w(self) -> float | None:
        """Leistung des eigenen Stromzählers in W oder ``None``."""
        return state_number(self.hass, self.meter_power, POWER_TO_W)
