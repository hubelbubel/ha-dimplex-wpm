"""Umzug der Template-Sensoren für den Strom der Wärmepumpe (``Luftwärmepumpe … Total``).

Die Sensoren „Stromzähler Leistung“ und „Stromzähler Verbrauch gesamt“ entstehen erst nach dem
Umzug und bekommen dabei die Entitäts-IDs der Vorlagen. So schreibt der Recorder Verlauf und
Langzeitstatistik unter derselben ID weiter, und Dashboards und das Energie-Dashboard bleiben.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import (
    get_last_short_term_statistics,
    get_last_statistics,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er, issue_registry as ir

from .const import (
    CONF_METER_ENERGY,
    CONF_METER_POWER,
    DOMAIN,
    ISSUE_METER_MIGRATE,
    ISSUE_METER_YAML,
)
from .coordinator import DimplexConfigEntry


@dataclass(frozen=True)
class Vorlage:
    """Ein Template-Sensor, den die Integration ablöst."""

    option: str
    unique_id: str
    source: str
    """Sensor, den die Vorlage nur durchreichte: Vorschlag für die Option."""


VORLAGEN: dict[str, Vorlage] = {
    "meter_power": Vorlage(
        CONF_METER_POWER,
        "Luftwärmepumpe Power Total",
        "sensor.warmepumpe_gesamt_power_minute_average",
    ),
    "meter_energy_total": Vorlage(
        CONF_METER_ENERGY,
        "Luftwärmepumpe Energy Total",
        "sensor.warmepumpe_gesamt_energy_this_month",
    ),
}
"""Schlüssel des neuen Sensors → Vorlage."""


@callback
def own_entity_id(hass: HomeAssistant, entry: DimplexConfigEntry, key: str) -> str | None:
    return er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{key}")


@callback
def old_sensors(hass: HomeAssistant, entry: DimplexConfigEntry) -> dict[str, str]:
    """Vorlagen im Entitätsregister, die noch umzuziehen sind: Schlüssel → Entitäts-ID."""
    registry = er.async_get(hass)
    return {
        key: old
        for key, vorlage in VORLAGEN.items()
        if (old := registry.async_get_entity_id("sensor", "template", vorlage.unique_id))
        and own_entity_id(hass, entry, key) is None
    }


@callback
def templates_active(hass: HomeAssistant, entry: DimplexConfigEntry) -> bool:
    """Stehen die Vorlagen noch in der YAML?"""
    return any(
        (state := hass.states.get(old)) is not None and not state.attributes.get("restored")
        for old in old_sensors(hass, entry).values()
    )


@callback
def suggested_sources(hass: HomeAssistant, entry: DimplexConfigEntry) -> dict[str, str]:
    """Quellen für die Optionen: die eingestellten, sonst die der Vorlagen."""
    old = old_sensors(hass, entry)
    result = {}
    for vorlage in VORLAGEN.values():
        current = entry.options.get(vorlage.option)
        if current and current not in old.values():
            result[vorlage.option] = current
        elif hass.states.get(vorlage.source) is not None:
            result[vorlage.option] = vorlage.source
    return result


@callback
def async_check_meter_issues(hass: HomeAssistant, entry: DimplexConfigEntry) -> None:
    """Erst die Vorlagen entfernen lassen, dann den Umzug anbieten."""
    old = old_sensors(hass, entry)
    active = templates_active(hass, entry)
    for issue, wanted in (
        (ISSUE_METER_YAML, bool(old) and active),
        (ISSUE_METER_MIGRATE, bool(old) and not active),
    ):
        if not wanted:
            ir.async_delete_issue(hass, DOMAIN, issue)
            continue
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue,
            is_fixable=issue == ISSUE_METER_MIGRATE,
            severity=ir.IssueSeverity.WARNING,
            translation_key=issue,
            translation_placeholders={"entities": ", ".join(f"`{e}`" for e in old.values())},
            data={"entry_id": entry.entry_id},
        )


async def _last_state(hass: HomeAssistant, entity_id: str) -> tuple[float, float] | None:
    """Letzter Stand in der Statistik (kWh) und dessen Zeitpunkt (Unix)."""
    if "recorder" not in hass.config.components:
        return None
    for query in (get_last_short_term_statistics, get_last_statistics):
        rows = await get_instance(hass).async_add_executor_job(
            partial(query, hass, 1, entity_id, False, {"state"})
        )
        for row in rows.get(entity_id, []):
            if (state := row.get("state")) is not None:
                return float(state), float(row["start"])
    return None


async def async_migrate_meter(
    hass: HomeAssistant, entry: DimplexConfigEntry, sources: dict[str, str]
) -> dict[str, str]:
    """Löst die Vorlagen ab und lädt neu; Rückgabe: Schlüssel → übernommene Entitäts-ID."""
    old = old_sensors(hass, entry)
    tracker = entry.runtime_data.efficiency
    if (energy := old.get("meter_energy_total")) and (last := await _last_state(hass, energy)):
        # Beim alten Stand weiterzählen, sonst zeigt das Energie-Dashboard einen Sprung
        tracker.meter_total.take_over(last[0], sources.get(CONF_METER_ENERGY), last[1])
    if energy and entry.options.get(CONF_METER_ENERGY) == energy:
        # Die Vorlage reichte die Quelle nur durch: Der Tag zählt für die Arbeitszahl weiter
        tracker.ledger.meter_id = sources.get(CONF_METER_ENERGY)
    registry = er.async_get(hass)
    for key, entity_id in old.items():
        registry.async_remove(entity_id)
        hass.states.async_remove(entity_id)  # Platzhalter der verwaisten Entität
        new = registry.async_get_or_create(
            "sensor",
            DOMAIN,
            f"{entry.entry_id}_{key}",
            config_entry=entry,
            suggested_object_id=entity_id.split(".", 1)[1],
        )
        if new.entity_id != entity_id:
            registry.async_update_entity(new.entity_id, new_entity_id=entity_id)
    hass.config_entries.async_update_entry(entry, options={**entry.options, **sources})
    ir.async_delete_issue(hass, DOMAIN, ISSUE_METER_MIGRATE)
    await hass.config_entries.async_reload(entry.entry_id)
    return old
