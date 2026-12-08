"""Messwerte, Zustände und Zähler des WPM."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import DimplexConfigEntry, DimplexCoordinator
from .entity import DimplexEntity
from .wpm import Point

PARALLEL_UPDATES = 0

DIAGNOSTIC_KEYS = frozenset({"software", "sensor_fault"})


def sensor_points(coordinator: DimplexCoordinator) -> list[Point]:
    """Alle nur lesbaren Halteregister (Einstellungen sind number/select)."""
    return [p for p in coordinator.device.points if p.space == "holding" and not p.writable]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DimplexConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        (DimplexTotalSensor if p.quantity in ("energy", "duration") else DimplexSensor)(
            coordinator, p
        )
        for p in sensor_points(coordinator)
    )


class DimplexSensor(DimplexEntity, SensorEntity):
    """Ein Messwert oder Zustand."""

    def __init__(self, coordinator: DimplexCoordinator, point: Point) -> None:
        super().__init__(coordinator, point)
        if point.key in DIAGNOSTIC_KEYS:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        match point.quantity:
            case "temperature":
                self._attr_device_class = SensorDeviceClass.TEMPERATURE
                self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
                self._attr_state_class = SensorStateClass.MEASUREMENT
                self._attr_suggested_display_precision = 1
            case "humidity":
                self._attr_device_class = SensorDeviceClass.HUMIDITY
                self._attr_native_unit_of_measurement = PERCENTAGE
                self._attr_state_class = SensorStateClass.MEASUREMENT
            case "power":
                self._attr_device_class = SensorDeviceClass.POWER
                self._attr_native_unit_of_measurement = UnitOfPower.WATT
                self._attr_state_class = SensorStateClass.MEASUREMENT
                self._attr_suggested_display_precision = 0
        if point.kind == "enum":
            assert point.options is not None
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = list(dict.fromkeys(point.options.values()))

    @property
    def native_value(self) -> Any:
        return self.device_value


class DimplexTotalSensor(DimplexEntity, RestoreSensor):
    """Zähler (Energie, Laufzeit). Behält den letzten Wert, damit die Statistik keine Lücken hat."""

    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(self, coordinator: DimplexCoordinator, point: Point) -> None:
        super().__init__(coordinator, point)
        if point.quantity == "energy":
            self._attr_device_class = SensorDeviceClass.ENERGY
            self._attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
        else:
            self._attr_device_class = SensorDeviceClass.DURATION
            self._attr_native_unit_of_measurement = UnitOfTime.HOURS
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        self._attr_suggested_display_precision = 0

    @property
    def available(self) -> bool:
        return self._attr_native_value is not None or super().available

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_sensor_data()) is not None:
            self._attr_native_value = last.native_value
        self._take_value()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._take_value()
        super()._handle_coordinator_update()

    def _take_value(self) -> None:
        value = self.device_value
        if value is not None:
            self._attr_native_value = value
