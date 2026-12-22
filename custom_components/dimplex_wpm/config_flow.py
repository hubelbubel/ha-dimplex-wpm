"""Einrichtung: Wie ist der Wärmepumpenmanager erreichbar?"""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from homeassistant.components.modbus import async_get_temporary_unit
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_DEVICE, CONF_HOST, CONF_PORT, CONF_TYPE
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SerialPortSelector,
    TextSelector,
    TextSelectorConfig,
)
from modbus_connection import ModbusError
import probatio

from .const import (
    CONF_BAUDRATE,
    CONF_CIRCULATION_POWER,
    CONF_CIRCULATION_SWITCH,
    CONF_FIREPLACE_STATUS,
    CONF_FLUE_GAS,
    CONF_METER_ENERGY,
    CONF_METER_POWER,
    CONF_OVERRIDES,
    CONF_ROOM_SENSORS,
    CONF_SYSTEM_NOTES,
    CONF_UNIT_ID,
    DEFAULT_BAUDRATE,
    DEFAULT_PORT,
    DEFAULT_UNIT_ID,
    DOMAIN,
    TYPE_RTU_OVER_TCP,
    TYPE_SERIAL,
    TYPE_TCP,
)
from .helpers import create_modbus_params
from .wpm import POINTS_BY_KEY, WpmDevice

_LOGGER = logging.getLogger(__name__)

TITLE = "Dimplex Wärmepumpe"
TYPES = (TYPE_TCP, TYPE_RTU_OVER_TCP, TYPE_SERIAL)


def _number(minimum: int, maximum: int) -> probatio.All[int]:
    return probatio.All(
        NumberSelector(NumberSelectorConfig(mode=NumberSelectorMode.BOX, min=minimum, max=maximum)),
        probatio.Coerce(int),
    )


def _schema(connection_type: str, defaults: Mapping[str, Any]) -> probatio.Schema:
    unit = {
        probatio.Required(
            CONF_UNIT_ID, default=defaults.get(CONF_UNIT_ID, DEFAULT_UNIT_ID)
        ): _number(1, 247)
    }
    if connection_type == TYPE_SERIAL:
        return probatio.Schema(
            {
                probatio.Required(
                    CONF_DEVICE, default=defaults.get(CONF_DEVICE, probatio.UNDEFINED)
                ): SerialPortSelector(),
                probatio.Required(
                    CONF_BAUDRATE, default=defaults.get(CONF_BAUDRATE, DEFAULT_BAUDRATE)
                ): _number(1200, 115200),
                **unit,
            }
        )
    return probatio.Schema(
        {
            probatio.Required(
                CONF_HOST, default=defaults.get(CONF_HOST, probatio.UNDEFINED)
            ): TextSelector(),
            probatio.Required(CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)): _number(
                1, 65535
            ),
            **unit,
        }
    )


async def async_probe(hass: HomeAssistant, data: Mapping[str, Any]) -> WpmDevice:
    """Liest Softwarestand und Temperaturen über eine vorübergehende Verbindung."""
    async with async_get_temporary_unit(
        hass, create_modbus_params(data), data[CONF_UNIT_ID]
    ) as unit:
        device = WpmDevice(unit)
        await device.async_update(slow=True)
        return device


async def _async_validate(
    hass: HomeAssistant, data: Mapping[str, Any]
) -> tuple[dict[str, str], dict[str, str]]:
    """Fehler und Platzhalter für das Formular; leer heißt: alles gut."""
    try:
        device = await async_probe(hass, data)
    except HomeAssistantError:
        return {"base": "in_use"}, {}
    except ModbusError as err:
        _LOGGER.debug("WPM nicht erreichbar: %s", err)
        return {"base": "cannot_connect"}, {}
    software = device.software
    if software is None:
        return {"base": "no_wpm"}, {}
    if not device.software_supported:
        return {"base": "software_unsupported"}, {"software": software}
    return {}, {"software": software}


class DimplexWpmConfigFlow(ConfigFlow, domain=DOMAIN):
    """Richtet einen Dimplex-WPM ein."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> DimplexOptionsFlow:
        return DimplexOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Wie ist der WPM angeschlossen?"""
        return self.async_show_menu(step_id="user", menu_options=list(TYPES))

    async def async_step_tcp(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._async_step_link(TYPE_TCP, user_input)

    async def async_step_rtu_over_tcp(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_step_link(TYPE_RTU_OVER_TCP, user_input)

    async def async_step_serial(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._async_step_link(TYPE_SERIAL, user_input)

    async def _async_step_link(
        self, connection_type: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}
        if user_input is not None:
            data = {CONF_TYPE: connection_type, **user_input}
            self._async_abort_entries_match(_match(data))
            errors, placeholders = await _async_validate(self.hass, data)
            if not errors:
                return self.async_create_entry(title=TITLE, data=data)
        return self.async_show_form(
            step_id=connection_type,
            data_schema=self.add_suggested_values_to_schema(
                _schema(connection_type, {}), user_input or {}
            ),
            errors=errors,
            description_placeholders=placeholders,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Verbindung ändern, etwa eine neue IP des Waveshare."""
        return self.async_show_menu(
            step_id="reconfigure", menu_options=[f"reconfigure_{t}" for t in TYPES]
        )

    async def async_step_reconfigure_tcp(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_step_reconfigure_link(TYPE_TCP, user_input)

    async def async_step_reconfigure_rtu_over_tcp(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_step_reconfigure_link(TYPE_RTU_OVER_TCP, user_input)

    async def async_step_reconfigure_serial(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_step_reconfigure_link(TYPE_SERIAL, user_input)

    async def _async_step_reconfigure_link(
        self, connection_type: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}
        if user_input is not None:
            data = {CONF_TYPE: connection_type, **user_input}
            if create_modbus_params(data).endpoint != create_modbus_params(entry.data).endpoint:
                self._async_abort_entries_match(_match(data))
            # Die laufende Verbindung des Eintrags würde die neue Einstellung blockieren.
            await self.hass.config_entries.async_unload(entry.entry_id)
            errors, placeholders = await _async_validate(self.hass, data)
            if not errors:
                return self.async_update_reload_and_abort(entry, data=data)
            await self.hass.config_entries.async_setup(entry.entry_id)
        defaults = entry.data if entry.data.get(CONF_TYPE) == connection_type else {}
        return self.async_show_form(
            step_id=f"reconfigure_{connection_type}",
            data_schema=self.add_suggested_values_to_schema(
                _schema(connection_type, defaults), user_input or {}
            ),
            errors=errors,
            description_placeholders=placeholders,
        )


def _match(data: Mapping[str, Any]) -> dict[str, Any]:
    """Merkmale, an denen ein schon eingerichteter WPM erkannt wird."""
    if data[CONF_TYPE] == TYPE_SERIAL:
        return {CONF_DEVICE: data[CONF_DEVICE], CONF_UNIT_ID: data[CONF_UNIT_ID]}
    return {
        CONF_HOST: data[CONF_HOST],
        CONF_PORT: data[CONF_PORT],
        CONF_UNIT_ID: data[CONF_UNIT_ID],
    }


OPTION_KEYS = (
    CONF_METER_ENERGY,
    CONF_METER_POWER,
    CONF_ROOM_SENSORS,
    CONF_CIRCULATION_SWITCH,
    CONF_CIRCULATION_POWER,
    CONF_FLUE_GAS,
    CONF_FIREPLACE_STATUS,
    CONF_SYSTEM_NOTES,
)
# Was eine Zirkulationspumpe schalten kann: Steckdose, Helfer, Relais oder Rückmeldekontakt.
CIRCULATION_DOMAINS = ["switch", "input_boolean", "binary_sensor", "fan", "light"]


class DimplexOptionsFlow(OptionsFlowWithReload):
    """Optionen: eigener Stromzähler, Raumtemperaturen und Beschreibung für den Export,
    geänderte Adressen zurücksetzen.

    Gefunden und geändert werden Adressen in der Diagnose des Panels (Fühlersuche);
    hier lassen sie sich ohne Panel wieder auf den Standard stellen.
    """

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        options = dict(self.config_entry.options)
        overrides: dict[str, dict[str, Any]] = dict(options.get(CONF_OVERRIDES) or {})
        if user_input is not None:
            runtime = getattr(self.config_entry, "runtime_data", None)
            for key in user_input.get("reset", []):
                overrides.pop(key, None)
                if runtime is not None:
                    runtime.device.overrides.pop(key, None)
                    runtime.request_slow()
            for key in OPTION_KEYS:
                value = user_input.get(key)
                if isinstance(value, str):
                    value = value.strip()
                if value:
                    options[key] = value
                else:
                    options.pop(key, None)
            return self.async_create_entry(data={**options, CONF_OVERRIDES: overrides})
        own = [
            e.entity_id
            for e in er.async_entries_for_config_entry(
                er.async_get(self.hass), self.config_entry.entry_id
            )
        ]
        fields: dict[Any, Any] = {
            probatio.Optional(CONF_METER_ENERGY): EntitySelector(
                EntitySelectorConfig(
                    domain="sensor", device_class=SensorDeviceClass.ENERGY, exclude_entities=own
                )
            ),
            probatio.Optional(CONF_METER_POWER): EntitySelector(
                EntitySelectorConfig(
                    domain="sensor", device_class=SensorDeviceClass.POWER, exclude_entities=own
                )
            ),
            probatio.Optional(CONF_ROOM_SENSORS): EntitySelector(
                EntitySelectorConfig(
                    domain="sensor", device_class=SensorDeviceClass.TEMPERATURE, multiple=True
                )
            ),
            probatio.Optional(CONF_CIRCULATION_SWITCH): EntitySelector(
                EntitySelectorConfig(domain=CIRCULATION_DOMAINS)
            ),
            probatio.Optional(CONF_CIRCULATION_POWER): EntitySelector(
                EntitySelectorConfig(domain="sensor", device_class=SensorDeviceClass.POWER)
            ),
            probatio.Optional(CONF_FLUE_GAS): EntitySelector(
                EntitySelectorConfig(domain="sensor", device_class=SensorDeviceClass.TEMPERATURE)
            ),
            probatio.Optional(CONF_FIREPLACE_STATUS): EntitySelector(
                EntitySelectorConfig(domain="sensor")
            ),
            probatio.Optional(CONF_SYSTEM_NOTES): TextSelector(TextSelectorConfig(multiline=True)),
        }
        if overrides:
            choices = {key: _describe(key, value) for key, value in overrides.items()}
            fields[probatio.Optional("reset", default=[])] = cv.multi_select(choices)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                probatio.Schema(fields),
                {k: options[k] for k in OPTION_KEYS if k in options},
            ),
            description_placeholders={"count": str(len(overrides))},
        )


def _describe(key: str, value: Mapping[str, Any]) -> str:
    """Kurztext einer Änderung, etwa „regenerative_temperature: Register 23 statt 10“."""
    base = POINTS_BY_KEY[key]
    parts = []
    if value.get("address") is not None:
        parts.append(f"Register {value['address']} statt {base.address}")
    if value.get("scale") is not None:
        parts.append(f"Faktor {value['scale']} statt {base.scale}")
    return f"{key}: {', '.join(parts)}"
