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
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import DimplexConfigEntry, DimplexCoordinator
from .entity import DimplexEntity, device_info, unique_id
from .wpm import Point
from .wpm.efficiency import MIN_ELECTRIC_KWH, ratio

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
    async_add_entities(
        [
            CoefficientOfPerformanceSensor(coordinator),
            *(PerformanceFactorSensor(coordinator, key, days) for key, days in PERIODS.items()),
            TotalPerformanceFactorSensor(coordinator),
        ]
    )


PERIODS = {
    "performance_factor_today": 1,
    "performance_factor_7_days": 7,
    "performance_factor_30_days": 30,
}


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


class EfficiencySensor(CoordinatorEntity[DimplexCoordinator], SensorEntity):
    """Gerechnete Kennzahl ohne eigenes Register (Leistungszahl, Arbeitszahl)."""

    _attr_has_entity_name = True
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator: DimplexCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._attr_translation_key = key
        self._attr_unique_id = unique_id(coordinator, key)
        self._attr_device_info = device_info(coordinator)
        self._update()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._update()
        super()._handle_coordinator_update()

    def _update(self) -> None:
        raise NotImplementedError


class CoefficientOfPerformanceSensor(EfficiencySensor):
    """Heizleistung ÷ elektrische Leistung, solange der Verdichter läuft."""

    def __init__(self, coordinator: DimplexCoordinator) -> None:
        super().__init__(coordinator, "coefficient_of_performance")

    def _update(self) -> None:
        tracker = self.coordinator.efficiency
        self._attr_native_value, source = tracker.current(self.coordinator.device)
        self._attr_extra_state_attributes = {"source": source}


class PerformanceFactorSensor(EfficiencySensor):
    """Wärme ÷ Strom über die letzten Tage (heute, 7, 30)."""

    def __init__(self, coordinator: DimplexCoordinator, key: str, days: int) -> None:
        self._days = days
        super().__init__(coordinator, key)

    def _update(self) -> None:
        period = self.coordinator.efficiency.period(self._days)
        self._attr_native_value = period.ratio()
        self._attr_extra_state_attributes = {
            "source": period.source,
            "heat_energy": period.heat,
            "electrical_energy": period.electric,
            "days": period.days,
            "since": period.since.isoformat() if period.since else None,
        }


class TotalPerformanceFactorSensor(EfficiencySensor):
    """Wärme ÷ Stromverbrauch seit Einbau, beides aus den Zählern des WPM."""

    def __init__(self, coordinator: DimplexCoordinator) -> None:
        super().__init__(coordinator, "performance_factor_total")

    def _update(self) -> None:
        device = self.coordinator.device
        heating = device.value("heat_energy_heating")
        hot_water = device.value("heat_energy_hot_water")
        heat = heating + hot_water if heating is not None and hot_water is not None else None
        electric = device.value("environmental_energy")
        if heat is not None and electric is not None:
            self._attr_native_value = ratio(heat, electric, MIN_ELECTRIC_KWH["counter"])
            self._attr_extra_state_attributes = {
                "source": "counter",
                "heat_energy": heat,
                "electrical_energy": electric,
            }
