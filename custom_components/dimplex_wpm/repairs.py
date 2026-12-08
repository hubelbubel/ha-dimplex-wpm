"""Reparaturhinweis „Entitäten aus dem YAML-Package übernehmen“."""

from __future__ import annotations

from typing import Any

import probatio
from homeassistant.components.repairs import RepairsFlow
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult

from .const import ISSUE_MIGRATE
from .migration import async_migrate, legacy_entries, yaml_active


class MigrateFlow(RepairsFlow):
    """Bestätigen, dann werden die alten Einträge ersetzt."""

    def __init__(self, entry_id: str) -> None:
        self.entry_id = entry_id

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> FlowResult:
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


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None
) -> RepairsFlow:
    assert issue_id == ISSUE_MIGRATE and data is not None
    return MigrateFlow(str(data["entry_id"]))
