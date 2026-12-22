"""Messwerte, Zustände und Zähler des WPM."""

from __future__ import annotations

from datetime import date, timedelta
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
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import DimplexConfigEntry, DimplexCoordinator
from .entity import DimplexEntity, device_info, unique_id
from .meter_migration import old_sensors
from .wpm import Point
from .wpm.efficiency import MIN_ELECTRIC_KWH, ratio
from .wpm.operation import Bucket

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
            SpreadSensor(coordinator),
            ReturnDeviationSensor(coordinator),
            CompressorStartsSensor(coordinator),
            DefrostsSensor(coordinator),
            LastRunSensor(coordinator),
            LastPauseSensor(coordinator),
        ]
    )
    # Stehen die Vorlagen noch, warten die neuen Sensoren auf den Umzug (Reparaturhinweis)
    waiting = old_sensors(hass, entry)
    tracker = coordinator.efficiency
    if tracker.meter_power and MeterPowerSensor.key not in waiting:
        async_add_entities([MeterPowerSensor(coordinator)])
    if tracker.meter_energy and MeterEnergySensor.key not in waiting:
        async_add_entities([MeterEnergySensor(coordinator)])


PERIODS = {
    "performance_factor_today": 1,
    "performance_factor_7_days": 7,
    "performance_factor_30_days": 30,
}
CALCULATED_KEYS = (
    "coefficient_of_performance",
    *PERIODS,
    "performance_factor_total",
    "temperature_spread",
    "return_deviation",
    "compressor_starts_today",
    "defrosts_today",
    "last_run_time",
    "last_pause_time",
)
"""Gerechnete Sensoren ohne Register; das Panel braucht ihre Entitäts-IDs für den Verlauf."""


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


class CalculatedSensor(CoordinatorEntity[DimplexCoordinator], SensorEntity):
    """Gerechneter Wert ohne eigenes Register."""

    _attr_has_entity_name = True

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


class MeterPowerSensor(CalculatedSensor):
    """Leistung des eigenen Stromzählers; folgt der Quelle sofort und ohne den WPM."""

    key = "meter_power"
    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator: DimplexCoordinator) -> None:
        super().__init__(coordinator, self.key)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        source = self.coordinator.efficiency.meter_power
        assert source is not None

        @callback
        def _changed(_event: Event[EventStateChangedData]) -> None:
            self._update()
            self.async_write_ha_state()

        self.async_on_remove(async_track_state_change_event(self.hass, source, _changed))

    @property
    def available(self) -> bool:
        return self._attr_native_value is not None

    def _update(self) -> None:
        self._attr_native_value = _rounded(self.coordinator.efficiency.meter_w(), 2)


class MeterEnergySensor(CalculatedSensor):
    """Verbrauch aus dem eigenen Stromzähler, läuft über dessen Rücksetzer hinweg weiter."""

    key = "meter_energy_total"
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_suggested_display_precision = 1

    def __init__(self, coordinator: DimplexCoordinator) -> None:
        super().__init__(coordinator, self.key)

    @property
    def available(self) -> bool:
        return self._attr_native_value is not None

    def _update(self) -> None:
        self._attr_native_value = _rounded(self.coordinator.efficiency.meter_total.total, 3)


class EfficiencySensor(CalculatedSensor):
    """Leistungszahl oder Arbeitszahl."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2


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


def _rounded(value: float | None, digits: int = 1) -> float | None:
    return None if value is None else round(value, digits)


class DifferenceSensor(CalculatedSensor):
    """Temperaturdifferenz in K, bewusst ohne device_class (sonst rechnet HA sie wie °C um)."""

    _attr_native_unit_of_measurement = UnitOfTemperature.KELVIN
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1

    def _difference(self, minuend: str, subtrahend: str) -> float | None:
        device = self.coordinator.device
        a, b = device.value(minuend), device.value(subtrahend)
        return None if a is None or b is None else round(a - b, 1)


class SpreadSensor(DifferenceSensor):
    """Spreizung: Vorlauf − Rücklauf, dazu das Mittel im ruhigen Lauf von heute."""

    def __init__(self, coordinator: DimplexCoordinator) -> None:
        super().__init__(coordinator, "temperature_spread")

    def _update(self) -> None:
        self._attr_native_value = self._difference("flow_temperature", "return_temperature")
        log = self.coordinator.operation.log
        day = log.day(log.today)
        self._attr_extra_state_attributes = {
            "heating_mean_today": _rounded(day.mean("spread_heating")) if day else None,
            "hot_water_mean_today": _rounded(day.mean("spread_hot_water")) if day else None,
        }


class ReturnDeviationSensor(DifferenceSensor):
    """Rücklauf − Rücklauf-Soll: positiv heißt wärmer als verlangt."""

    def __init__(self, coordinator: DimplexCoordinator) -> None:
        super().__init__(coordinator, "return_deviation")

    def _update(self) -> None:
        self._attr_native_value = self._difference(
            "return_temperature", "return_target_temperature"
        )
        self._attr_extra_state_attributes = {
            "hysteresis": self.coordinator.device.value("heating_hysteresis")
        }


class DailyCountSensor(CalculatedSensor):
    """Zähler für heute; um Mitternacht wieder 0 (die Statistik summiert über die Tage)."""

    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def _days(self) -> tuple[Bucket | None, Bucket | None]:
        log = self.coordinator.operation.log
        today = log.today
        if today is None:
            return None, None
        yesterday = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
        return log.day(today), log.day(yesterday)


class CompressorStartsSensor(DailyCountSensor):
    """Starts des Verdichters heute, aus dem Bit „Verdichter 1“."""

    def __init__(self, coordinator: DimplexCoordinator) -> None:
        super().__init__(coordinator, "compressor_starts_today")

    def _update(self) -> None:
        today, yesterday = self._days()
        if self.coordinator.operation.log.today is None:
            self._attr_native_value = None
            return
        self._attr_native_value = today.starts if today else 0
        self._attr_extra_state_attributes = {
            "yesterday": yesterday.starts if yesterday else None,
            "run_hours": round(today.run / 3600, 2) if today else 0.0,
            "minutes_per_start": today.minutes_per_start() if today else None,
        }


class DefrostsSensor(DailyCountSensor):
    """Abtauungen heute (Wechsel in den Status „Abtauen“)."""

    def __init__(self, coordinator: DimplexCoordinator) -> None:
        super().__init__(coordinator, "defrosts_today")

    def _update(self) -> None:
        today, yesterday = self._days()
        if self.coordinator.operation.log.today is None:
            self._attr_native_value = None
            return
        self._attr_native_value = today.defrosts if today else 0
        self._attr_extra_state_attributes = {
            "yesterday": yesterday.defrosts if yesterday else None,
            "minutes": round(today.situations.get("defrost", 0.0) / 60, 1) if today else 0.0,
        }


class DurationSensor(CalculatedSensor):
    """Dauer in Minuten."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0


class LastRunSensor(DurationSensor):
    """Dauer des letzten vollständigen Verdichterlaufs."""

    def __init__(self, coordinator: DimplexCoordinator) -> None:
        super().__init__(coordinator, "last_run_time")

    def _update(self) -> None:
        log = self.coordinator.operation.log
        last = log.last_cycle()
        self._attr_native_value = last["minutes"] if last else None
        self._attr_extra_state_attributes = {
            "mode": last["mode"] if last else None,
            "running_minutes": log.running_minutes(),
        }


class LastPauseSensor(DurationSensor):
    """Stillstand des Verdichters vor dem letzten Start."""

    def __init__(self, coordinator: DimplexCoordinator) -> None:
        super().__init__(coordinator, "last_pause_time")

    def _update(self) -> None:
        self._attr_native_value = self.coordinator.operation.log.last_pause()
