"""Gemeinsame Basis aller Entitäten."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from modbus_connection import ModbusError

from .const import DEVICE_TRANSLATION_KEY, DOMAIN, MANUFACTURER
from .coordinator import DimplexCoordinator
from .wpm import Point


def device_info(coordinator: DimplexCoordinator) -> DeviceInfo:
    """Ein Gerät je Eintrag; der Name kommt aus der Übersetzung („Wärmepumpe“)."""
    entry = coordinator.config_entry
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        translation_key=DEVICE_TRANSLATION_KEY,
        manufacturer=MANUFACTURER,
        model="Wärmepumpenmanager (WPM)",
        sw_version=coordinator.device.software,
    )


def unique_id(coordinator: DimplexCoordinator, key: str) -> str:
    """Der WPM liefert über Modbus keine Seriennummer, daher hängt die ID am Eintrag."""
    return f"{coordinator.config_entry.entry_id}_{key}"


RENAMED_KEYS = {"output_53": "mixer_m22_close", "output_55": "nozzle_ring_heater"}
"""Schlüssel bis 0.6.1 → heute, für Ausgänge, die erst später einen Namen bekamen."""


@callback
def async_rename_keys(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Hängt umbenannte Datenpunkte um: Entitäts-ID, Verlauf und Einstellungen bleiben."""
    registry = er.async_get(hass)
    for old, new in RENAMED_KEYS.items():
        entity_id = registry.async_get_entity_id("binary_sensor", DOMAIN, f"{entry.entry_id}_{old}")
        new_id = f"{entry.entry_id}_{new}"
        if entity_id and not registry.async_get_entity_id("binary_sensor", DOMAIN, new_id):
            registry.async_update_entity(entity_id, new_unique_id=new_id)


class DimplexEntity(CoordinatorEntity[DimplexCoordinator]):
    """Eine Entität zu einem Datenpunkt des WPM."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: DimplexCoordinator, point: Point) -> None:
        super().__init__(coordinator)
        self.key = point.key
        self._attr_translation_key = point.key
        self._attr_unique_id = unique_id(coordinator, point.key)
        self._attr_device_info = device_info(coordinator)
        self._attr_entity_registry_enabled_default = point.enabled_default

    @property
    def point(self) -> Point:
        """Der Datenpunkt mit der aktuell gültigen Adresse (Änderungen aus der Analyse)."""
        return self.coordinator.device.point(self.key)

    @property
    def available(self) -> bool:
        point = self.point
        device = self.coordinator.device
        rejected = device.rejected_coils if point.space == "coil" else device.rejected_holding
        return super().available and point.address not in rejected

    @property
    def device_value(self) -> Any:
        return self.coordinator.device.value(self.key)

    async def async_write(self, value: Any) -> None:
        """Schreibt in den WPM, wenn die Grundprüfung das erlaubt."""
        reason = self.coordinator.data.write_block if self.coordinator.data else "software_unknown"
        if reason is not None:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key=f"write_blocked_{reason}"
            )
        if self.key in self.coordinator.device.overrides:
            # Zum Lesen darf ein Datenpunkt umziehen. Geschrieben wird nur, wohin points.py zeigt:
            # Ein Zahlendreher träfe sonst ein fremdes Register, ein Faktor umginge die Grenzen.
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="write_blocked_remapped"
            )
        try:
            await self.coordinator.device.async_write(self.key, value)
        except ValueError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="value_out_of_range",
                translation_placeholders={"value": str(value)},
            ) from err
        except ModbusError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        self.coordinator.operation.note_write(self.key, self.coordinator.device.value(self.key))
        self.coordinator.async_update_listeners()
        self.coordinator.request_slow()
        await self.coordinator.async_request_refresh()
