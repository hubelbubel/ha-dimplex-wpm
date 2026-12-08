"""Umzug vom früheren YAML-Package (``packages/dimplex_wpm.yaml``).

Die Entitäten der Integration übernehmen die IDs des Packages (etwa
``sensor.wp_aussentemperatur``). So bleiben Verlauf, Statistik, Dashboards und die
Einstellungen im Energy Hub erhalten.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN, ISSUE_MIGRATE, ISSUE_YAML_ACTIVE
from .coordinator import DimplexConfigEntry
from .entity import unique_id
from .wpm.points import LEGACY_UNIQUE_ID_PREFIX

_LOGGER = logging.getLogger(__name__)

LEGACY_PLATFORMS = frozenset({"modbus", "template"})


@dataclass
class MigrationResult:
    removed: list[str] = field(default_factory=list)
    renamed: dict[str, str] = field(default_factory=dict)
    """Neue Entitäts-ID → übernommene alte ID."""


@callback
def legacy_entries(hass: HomeAssistant) -> list[er.RegistryEntry]:
    """Einträge des YAML-Packages im Entitätsregister."""
    registry = er.async_get(hass)
    return [
        entry
        for entry in registry.entities.values()
        if entry.platform in LEGACY_PLATFORMS
        and (entry.unique_id or "").startswith(LEGACY_UNIQUE_ID_PREFIX)
    ]


@callback
def yaml_active(hass: HomeAssistant) -> bool:
    """Läuft das YAML-Package noch? Dann liefern seine Modbus-Entitäten echte Zustände."""
    for entry in legacy_entries(hass):
        if entry.platform != "modbus":
            continue
        state = hass.states.get(entry.entity_id)
        if state is not None and not state.attributes.get("restored"):
            return True
    return False


@callback
def async_check_issues(hass: HomeAssistant, entry: DimplexConfigEntry) -> None:
    """Legt die Reparaturhinweise zum Umzug an oder entfernt sie."""
    active = yaml_active(hass)
    leftovers = bool(legacy_entries(hass))
    if active:
        ir.async_create_issue(
            hass,
            DOMAIN,
            ISSUE_YAML_ACTIVE,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_YAML_ACTIVE,
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, ISSUE_YAML_ACTIVE)
    if leftovers and not active:
        ir.async_create_issue(
            hass,
            DOMAIN,
            ISSUE_MIGRATE,
            is_fixable=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_MIGRATE,
            data={"entry_id": entry.entry_id},
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, ISSUE_MIGRATE)


@callback
def async_migrate(hass: HomeAssistant, entry: DimplexConfigEntry) -> MigrationResult:
    """Entfernt die alten Einträge und gibt deren IDs an die neuen Entitäten."""
    registry = er.async_get(hass)
    result = MigrationResult()
    for old in legacy_entries(hass):
        registry.async_remove(old.entity_id)
        result.removed.append(old.entity_id)
    for point in entry.runtime_data.device.points:
        for wanted in point.legacy:
            domain = wanted.split(".", 1)[0]
            current = registry.async_get_entity_id(
                domain, DOMAIN, unique_id(entry.runtime_data, point.key)
            )
            if current is None or current == wanted:
                continue
            if registry.async_get(wanted) is not None:
                _LOGGER.warning("%s ist noch belegt, %s behält seine ID", wanted, current)
                continue
            registry.async_update_entity(current, new_entity_id=wanted)
            result.renamed[current] = wanted
    ir.async_delete_issue(hass, DOMAIN, ISSUE_MIGRATE)
    return result
