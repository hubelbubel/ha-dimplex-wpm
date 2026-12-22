"""Reparaturhinweise: Entitäten aus dem YAML-Package und Stromzähler-Vorlagen übernehmen."""

from __future__ import annotations

from typing import Any

from homeassistant.components.repairs import RepairsFlow, RepairsFlowResult
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.selector import EntitySelector, EntitySelectorConfig
import probatio

from .const import CONF_METER_ENERGY, CONF_METER_POWER, ISSUE_METER_MIGRATE, ISSUE_MIGRATE
from .meter_migration import (
    VORLAGEN,
    async_migrate_meter,
    old_sensors,
    suggested_sources,
    templates_active,
)
from .migration import async_migrate, legacy_entries, yaml_active


class MigrateFlow(RepairsFlow):
    """Bestätigen, dann werden die alten Einträge ersetzt."""

    def __init__(self, entry_id: str) -> None:
        self.entry_id = entry_id

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        if entry is None or not hasattr(entry, "runtime_data"):
            return self.async_abort(reason="not_loaded")
        if yaml_active(self.hass):
            return self.async_abort(reason="yaml_active")
        if user_input is not None:
            result = async_migrate(self.hass, entry)
            return self.async_create_entry(
                data={"removed": len(result.removed), "renamed": len(result.renamed)}
            )
        return self.async_show_form(
            step_id="confirm",
            data_schema=probatio.Schema({}),
            description_placeholders={"count": str(len(legacy_entries(self.hass)))},
        )


class MigrateMeterFlow(RepairsFlow):
    """Quellen bestätigen, dann lösen eigene Sensoren die Vorlagen ab."""

    def __init__(self, entry_id: str) -> None:
        self.entry_id = entry_id

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        if entry is None or not hasattr(entry, "runtime_data"):
            return self.async_abort(reason="not_loaded")
        if templates_active(self.hass, entry):
            return self.async_abort(reason="yaml_active")
        old = old_sensors(self.hass, entry)
        if user_input is not None:
            await async_migrate_meter(self.hass, entry, user_input)
            return self.async_create_entry(data={})
        classes = {
            CONF_METER_ENERGY: SensorDeviceClass.ENERGY,
            CONF_METER_POWER: SensorDeviceClass.POWER,
        }
        fields = {
            probatio.Required(VORLAGEN[key].option): EntitySelector(
                EntitySelectorConfig(
                    domain="sensor",
                    device_class=classes[VORLAGEN[key].option],
                    exclude_entities=list(old.values()),
                )
            )
            for key in old
        }
        return self.async_show_form(
            step_id="confirm",
            data_schema=self.add_suggested_values_to_schema(
                probatio.Schema(fields), suggested_sources(self.hass, entry)
            ),
            description_placeholders={"entities": ", ".join(f"`{e}`" for e in old.values())},
        )


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None
) -> RepairsFlow:
    assert data is not None
    if issue_id == ISSUE_METER_MIGRATE:
        return MigrateMeterFlow(str(data["entry_id"]))
    assert issue_id == ISSUE_MIGRATE
    return MigrateFlow(str(data["entry_id"]))
