"""Auswahlen des WPM: Betriebsmodus, Smart Grid und Sperre extern."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import DimplexConfigEntry, DimplexCoordinator
from .entity import DimplexEntity
from .wpm import Point

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DimplexConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        DimplexSelect(coordinator, p)
        for p in coordinator.device.points
        if p.writable and p.kind == "enum"
    )


class DimplexSelect(DimplexEntity, SelectEntity):
    """Eine Auswahl, die in den WPM geschrieben wird."""

    def __init__(self, coordinator: DimplexCoordinator, point: Point) -> None:
        super().__init__(coordinator, point)
        assert point.options is not None
        self._attr_options = list(dict.fromkeys(point.options.values()))

    @property
    def current_option(self) -> str | None:
        value = self.device_value
        return None if value is None else str(value)

    async def async_select_option(self, option: str) -> None:
        await self.async_write(option)
