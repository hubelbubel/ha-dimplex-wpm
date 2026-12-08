"""Ein- und Ausgänge des WPM (Verdichter, Pumpen, Smart-Grid-Eingänge)."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import DimplexConfigEntry, DimplexCoordinator
from .entity import DimplexEntity
from .wpm import Point

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DimplexConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        DimplexBinarySensor(coordinator, p) for p in coordinator.device.points if p.space == "coil"
    )


class DimplexBinarySensor(DimplexEntity, BinarySensorEntity):
    """Ein Ein- oder Ausgang."""

    def __init__(self, coordinator: DimplexCoordinator, point: Point) -> None:
        super().__init__(coordinator, point)
        if point.key.startswith("input_"):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        elif point.key == "collective_fault_h5":
            self._attr_device_class = BinarySensorDeviceClass.PROBLEM
        else:
            self._attr_device_class = BinarySensorDeviceClass.RUNNING

    @property
    def is_on(self) -> bool | None:
        value = self.device_value
        return None if value is None else bool(value)
