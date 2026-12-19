"""Einrichtung und Ändern der Verbindung."""

from __future__ import annotations

from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_DEVICE, CONF_HOST, CONF_PORT, CONF_TYPE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from modbus_connection import ModbusConnectionError
from modbus_connection.mock import MockModbusUnit
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dimplex_wpm.const import (
    CONF_BAUDRATE,
    CONF_UNIT_ID,
    DOMAIN,
    TYPE_RTU_OVER_TCP,
    TYPE_SERIAL,
    TYPE_TCP,
)
from custom_components.dimplex_wpm.helpers import create_modbus_params

from .conftest import ENTRY_DATA

LINK = {CONF_HOST: "192.168.20.50", CONF_PORT: 502, CONF_UNIT_ID: 1}


async def _start(hass: HomeAssistant, step: str):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.MENU
    return await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": step})


async def test_einrichten_modbus_tcp(hass: HomeAssistant) -> None:
    result = await _start(hass, TYPE_TCP)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], LINK)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Dimplex Wärmepumpe"
    assert result["data"] == {CONF_TYPE: TYPE_TCP, **LINK}


async def test_einrichten_rtu_ueber_tcp(hass: HomeAssistant) -> None:
    result = await _start(hass, TYPE_RTU_OVER_TCP)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], LINK)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    params = create_modbus_params(result["data"])
    assert params.device == "socket://192.168.20.50:502"
    assert params.framer == "rtu"


async def test_einrichten_seriell(hass: HomeAssistant) -> None:
    result = await _start(hass, TYPE_SERIAL)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_DEVICE: "/dev/ttyUSB0", CONF_BAUDRATE: 9600, CONF_UNIT_ID: 1}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize(
    ("change", "error"),
    [
        ({"fail": ModbusConnectionError("weg")}, "cannot_connect"),
        ({"holding": {65: 0}}, "no_wpm"),
        ({"holding": {65: 8}}, "software_unsupported"),
    ],
)
async def test_fehler_und_erneut_versuchen(
    hass: HomeAssistant, wpm: MockModbusUnit, change: dict, error: str
) -> None:
    if "fail" in change:
        wpm.fail_requests(change["fail"])
    else:
        wpm.load_raw(change)
    result = await _start(hass, TYPE_TCP)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], LINK)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}
    # Problem behoben: Einrichtung klappt im selben Ablauf
    wpm.fail_requests(None)
    wpm.load_raw({"holding": {65: 13}})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], LINK)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_schon_eingerichtet(hass: HomeAssistant) -> None:
    MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA).add_to_hass(hass)
    result = await _start(hass, TYPE_TCP)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], LINK)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_verbindung_aendern(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    result = await loaded.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "reconfigure_tcp"}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**LINK, CONF_HOST: "192.168.20.51"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert loaded.data[CONF_HOST] == "192.168.20.51"


async def test_verbindung_aendern_scheitert(
    hass: HomeAssistant, loaded: MockConfigEntry, wpm: MockModbusUnit
) -> None:
    result = await loaded.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "reconfigure_rtu_over_tcp"}
    )
    wpm.fail_requests(ModbusConnectionError("weg"))
    result = await hass.config_entries.flow.async_configure(result["flow_id"], LINK)
    assert result["errors"] == {"base": "cannot_connect"}
    assert loaded.data[CONF_TYPE] == TYPE_TCP


async def test_optionen_stromzaehler_setzen_und_entfernen(
    hass: HomeAssistant, loaded: MockConfigEntry
) -> None:
    from custom_components.dimplex_wpm.const import (
        CONF_FIREPLACE_STATUS,
        CONF_FLUE_GAS,
        CONF_METER_ENERGY,
        CONF_METER_POWER,
        CONF_ROOM_SENSORS,
        CONF_SYSTEM_NOTES,
    )

    hass.states.async_set(
        "sensor.wp_zaehler", "1234.5", {"device_class": "energy", "unit_of_measurement": "kWh"}
    )
    hass.states.async_set(
        "sensor.wp_leistung", "820", {"device_class": "power", "unit_of_measurement": "W"}
    )
    result = await hass.config_entries.options.async_init(loaded.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert "reset" not in str(result["data_schema"].schema)
    hass.states.async_set("sensor.kamin_status", "Rising")
    hass.states.async_set(
        "sensor.kamin_abgas", "184", {"device_class": "temperature", "unit_of_measurement": "°C"}
    )
    hass.states.async_set(
        "sensor.wohnzimmer", "21.4", {"device_class": "temperature", "unit_of_measurement": "°C"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_METER_ENERGY: "sensor.wp_zaehler",
            CONF_METER_POWER: "sensor.wp_leistung",
            CONF_ROOM_SENSORS: ["sensor.wohnzimmer"],
            CONF_FLUE_GAS: "sensor.kamin_abgas",
            CONF_FIREPLACE_STATUS: "sensor.kamin_status",
            CONF_SYSTEM_NOTES: "  Fußbodenheizung EG, Heizkörper OG  ",
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert loaded.options[CONF_METER_ENERGY] == "sensor.wp_zaehler"
    assert loaded.options[CONF_METER_POWER] == "sensor.wp_leistung"
    assert loaded.options[CONF_ROOM_SENSORS] == ["sensor.wohnzimmer"]
    assert loaded.options[CONF_SYSTEM_NOTES] == "Fußbodenheizung EG, Heizkörper OG"
    assert loaded.options[CONF_FLUE_GAS] == "sensor.kamin_abgas"
    assert loaded.options[CONF_FIREPLACE_STATUS] == "sensor.kamin_status"
    # Die Raumtemperatur geht ab der nächsten Runde ins Protokoll
    assert loaded.runtime_data.operation.rooms() == {"sensor.wohnzimmer": 21.4}
    result = await hass.config_entries.options.async_init(loaded.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert CONF_METER_ENERGY not in loaded.options
    assert CONF_ROOM_SENSORS not in loaded.options
    assert CONF_SYSTEM_NOTES not in loaded.options
    assert CONF_FLUE_GAS not in loaded.options
    assert CONF_FIREPLACE_STATUS not in loaded.options


async def test_optionen_setzen_aenderung_zurueck(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    from custom_components.dimplex_wpm.const import CONF_OVERRIDES

    await hass.config.async_update(language="de")
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        entry, options={CONF_OVERRIDES: {"regenerative_temperature": {"address": 150}}}
    )
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.warmepumpe_regenerativspeicher_temperatur").state == "58.4"
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"reset": ["regenerative_temperature"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_OVERRIDES] == {}
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.warmepumpe_regenerativspeicher_temperatur").state == "58.3"
