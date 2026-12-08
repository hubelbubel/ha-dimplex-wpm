"""Einstellbare Zahlenwerte des WPM (Solltemperaturen, Hysteresen, Parallelverschiebung)."""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import DimplexConfigEntry, DimplexCoordinator
from .entity import DimplexEntity
from .wpm import Point

PARALLEL_UPDATES = 1

KELVIN_KEYS = frozenset({"parallel_shift", "heating_hysteresis", "hot_water_hysteresis"})
"""Temperaturdifferenzen in K. Bewusst ohne device_class, sonst rechnet HA sie wie °C um."""
UNITS = {"party_hours": UnitOfTime.HOURS, "vacation_days": UnitOfTime.DAYS}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DimplexConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        DimplexNumber(coordinator, p)
        for p in coordinator.device.points
        if p.writable and p.kind == "number"
    )


class DimplexNumber(DimplexEntity, NumberEntity):
    """Ein Einstellwert."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator: DimplexCoordinator, point: Point) -> None:
        super().__init__(coordinator, point)
        assert point.minimum is not None and point.maximum is not None
        self._attr_native_min_value = point.minimum
        self._attr_native_max_value = point.maximum
        self._attr_native_step = point.step
        if point.key in KELVIN_KEYS:
            self._attr_native_unit_of_measurement = UnitOfTemperature.KELVIN
        elif point.key in UNITS:
            self._attr_native_unit_of_measurement = UNITS[point.key]
        else:
            self._attr_device_class = NumberDeviceClass.TEMPERATURE
            self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    @property
    def native_value(self) -> float | None:
        value = self.device_value
        return None if value is None else float(value)

    async def async_set_native_value(self, value: float) -> None:
        await self.async_write(value)
