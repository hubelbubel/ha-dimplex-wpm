"""Dimplex Wärmepumpe: der Wärmepumpenmanager (WPM) über Modbus, mit eigenem Panel."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.modbus import async_get_unit
from homeassistant.const import Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, issue_registry as ir
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType
import probatio

from .const import (
    CONF_OVERRIDES,
    CONF_UNIT_ID,
    DOMAIN,
    ISSUE_SOFTWARE,
    PANEL_COMPONENT,
    PANEL_ICON,
    PANEL_TITLE,
    PANEL_URL_PATH,
    SERVICE_EXPORT,
    STATIC_URL,
    VERSION,
)
from .coordinator import DimplexConfigEntry, DimplexCoordinator
from .efficiency import STORAGE_VERSION, storage_key
from .entity import async_rename_keys
from .export import async_build_export
from .helpers import create_modbus_params, overrides_from_options
from .meter_migration import async_check_meter_issues
from .migration import async_check_issues
from .operation import (
    STORAGE_VERSION as OPERATION_STORAGE_VERSION,
    storage_key as operation_storage_key,
)
from .recording import (
    STORAGE_VERSION as BITS_STORAGE_VERSION,
    storage_key as bits_storage_key,
)
from .websocket_api import async_register
from .wpm import WpmDevice
from .wpm.recorder import RECORDED_BITS

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
EXPORT_SCHEMA = probatio.Schema({probatio.Optional("config_entry_id"): cv.string})


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Websocket-Befehle, Aktion und Dateien des Panels, einmal für alle Einträge."""
    async_register(hass)

    async def export_for_ai(call: ServiceCall) -> ServiceResponse:
        wanted = call.data.get("config_entry_id")
        for entry in hass.config_entries.async_loaded_entries(DOMAIN):
            if wanted in (None, entry.entry_id):
                result = await async_build_export(hass, entry)
                return {"markdown": result["markdown"], "data": result["data"]}
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_loaded")

    hass.services.async_register(
        DOMAIN,
        SERVICE_EXPORT,
        export_for_ai,
        schema=EXPORT_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), False)]
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: DimplexConfigEntry) -> bool:
    unit = async_get_unit(hass, entry, create_modbus_params(entry.data), entry.data[CONF_UNIT_ID])
    overrides = overrides_from_options(entry.options)
    cleaned = {key: value.as_dict() for key, value in overrides.items()}
    if cleaned != (entry.options.get(CONF_OVERRIDES) or {}):
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_OVERRIDES: cleaned}
        )
    device = WpmDevice(unit, overrides, extra_coils=RECORDED_BITS)
    coordinator = DimplexCoordinator(hass, entry, device)
    await coordinator.efficiency.async_load()
    await coordinator.recording.async_load()
    await coordinator.operation.async_load()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    if device.software_supported is False:
        ir.async_create_issue(
            hass,
            DOMAIN,
            ISSUE_SOFTWARE,
            is_fixable=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key=ISSUE_SOFTWARE,
            translation_placeholders={"software": str(device.software)},
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, ISSUE_SOFTWARE)

    async_rename_keys(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    if PANEL_URL_PATH not in hass.data.get(frontend.DATA_PANELS, {}):
        await panel_custom.async_register_panel(
            hass,
            frontend_url_path=PANEL_URL_PATH,
            webcomponent_name=PANEL_COMPONENT,
            sidebar_title=PANEL_TITLE,
            sidebar_icon=PANEL_ICON,
            module_url=f"{STATIC_URL}/dimplex-wpm-panel.js?v={VERSION}",
            require_admin=False,
            config={"version": VERSION},
        )

    @callback
    def _check(_hass: HomeAssistant) -> None:
        async_check_issues(hass, entry)
        async_check_meter_issues(hass, entry)

    entry.async_on_unload(async_at_started(hass, _check))
    entry.async_on_unload(coordinator.efficiency.async_save)
    entry.async_on_unload(coordinator.recording.async_save)
    entry.async_on_unload(coordinator.operation.async_save)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: DimplexConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded and not [
        e for e in hass.config_entries.async_loaded_entries(DOMAIN) if e.entry_id != entry.entry_id
    ]:
        frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: DimplexConfigEntry) -> None:
    """Die gemerkten Tageswerte der Arbeitszahl, den Mitschnitt und das Protokoll löschen."""
    await Store(hass, STORAGE_VERSION, storage_key(entry.entry_id)).async_remove()
    await Store(hass, BITS_STORAGE_VERSION, bits_storage_key(entry.entry_id)).async_remove()
    await Store(
        hass, OPERATION_STORAGE_VERSION, operation_storage_key(entry.entry_id)
    ).async_remove()
