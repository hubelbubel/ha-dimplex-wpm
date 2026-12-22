"""Einrichtung, Entitäten, Schreiben und Diagnose in einem echten Home Assistant."""

from __future__ import annotations

from datetime import timedelta
import time

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from modbus_connection import ModbusConnectionError, ModbusExceptionError
from modbus_connection.mock import MockModbusUnit
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant_custom_component.components.diagnostics import (
    get_diagnostics_for_config_entry,
)

from custom_components.dimplex_wpm.const import DOMAIN


async def test_entitaeten_mit_ids_wie_im_package(
    hass: HomeAssistant, loaded: MockConfigEntry
) -> None:
    assert loaded.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.warmepumpe_aussentemperatur").state == "2.5"
    assert hass.states.get("sensor.warmepumpe_vorlauftemperatur").state == "28.4"
    assert hass.states.get("sensor.warmepumpe_status").state == "heating"
    assert hass.states.get("sensor.warmepumpe_sperre").state == "none"
    assert hass.states.get("sensor.warmepumpe_storung").state == "none"
    assert hass.states.get("sensor.warmepumpe_warmemenge_heizen").state == "25198"
    assert hass.states.get("sensor.warmepumpe_heizleistung").state == "570.0"
    assert hass.states.get("binary_sensor.warmepumpe_verdichter_1").state == "on"
    assert hass.states.get("select.warmepumpe_smart_grid").state == "hardware_input"
    assert hass.states.get("number.warmepumpe_warmwasser_hysterese").state == "7.0"
    assert hass.states.get("number.warmepumpe_parallelverschiebung").state == "0.0"
    # zweifelhafte Ausgänge und leere Fühler sind anfangs aus
    registry = er.async_get(hass)
    assert registry.async_get("binary_sensor.warmepumpe_kuhlpumpe_m17").disabled_by is not None
    assert registry.async_get("sensor.warmepumpe_warmequelle_eintritt").disabled_by is not None


async def test_schreiben(hass: HomeAssistant, loaded: MockConfigEntry, wpm: MockModbusUnit) -> None:
    written: list[tuple[int, int]] = []
    wpm.on_write(lambda e: written.append((e.address, e.values[0])))
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": "select.warmepumpe_smart_grid", "option": "strong_boost"},
        blocking=True,
    )
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": "number.warmepumpe_parallelverschiebung", "value": 3},
        blocking=True,
    )
    assert written == [(374, 13), (243, 22)]
    assert hass.states.get("select.warmepumpe_smart_grid").state == "strong_boost"
    assert hass.states.get("number.warmepumpe_parallelverschiebung").state == "3.0"


async def test_schreiben_gesperrt_bei_unplausibler_aussentemperatur(
    hass: HomeAssistant, entry: MockConfigEntry, wpm: MockModbusUnit
) -> None:
    wpm.load_raw({"holding": {1: 6543}})
    await hass.config.async_update(language="de")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": "number.warmepumpe_warmwasser_hysterese", "value": 3},
            blocking=True,
        )
    assert err.value.translation_key == "write_blocked_outdoor_implausible"


async def test_schreibfehler_wird_gemeldet(
    hass: HomeAssistant, loaded: MockConfigEntry, wpm: MockModbusUnit
) -> None:
    wpm.fail_write(252, ModbusExceptionError(2))
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": "number.warmepumpe_warmwasser_hysterese", "value": 3},
            blocking=True,
        )
    assert err.value.translation_key == "write_failed"


async def test_verbindung_weg_und_wieder_da(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    wpm: MockModbusUnit,
    freezer: FrozenDateTimeFactory,
) -> None:
    wpm.fail_requests(ModbusConnectionError("weg"))
    freezer.tick(timedelta(seconds=31))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.warmepumpe_aussentemperatur").state == STATE_UNAVAILABLE
    # Zähler behalten ihren Wert, damit die Statistik keine Lücke hat
    assert hass.states.get("sensor.warmepumpe_warmemenge_heizen").state == "25198"
    wpm.fail_requests(None)
    freezer.tick(timedelta(seconds=31))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.warmepumpe_aussentemperatur").state == "2.5"


async def test_nicht_erreichbar_beim_start(
    hass: HomeAssistant, entry: MockConfigEntry, wpm: MockModbusUnit
) -> None:
    wpm.fail_requests(ModbusConnectionError("weg"))
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_entladen(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    assert await hass.config_entries.async_unload(loaded.entry_id)
    assert loaded.state is ConfigEntryState.NOT_LOADED


async def test_diagnose(hass: HomeAssistant, loaded: MockConfigEntry, hass_client) -> None:
    loaded.runtime_data.device.running_since = time.monotonic() - 1800
    result = await get_diagnostics_for_config_entry(hass, hass_client, loaded)
    assert not [k for k, v in result.items() if isinstance(v, dict) and "fehler" in v]
    assert result["software"] == "M3.11"
    assert result["entry"]["host"] == "**REDACTED**"
    assert result["registers"]["holding"]["1"] == 25 or result["registers"]["holding"][1] == 25
    codes = {f["code"] for f in result["findings"]}
    assert "cop_implausible" in codes
    assert len(result["registers"]["coil"]) == 128


async def test_mitschnitt_in_der_diagnose_und_gespeichert(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    wpm: MockModbusUnit,
    freezer: FrozenDateTimeFactory,
    hass_storage,
) -> None:
    from custom_components.dimplex_wpm.diagnostics import async_get_config_entry_diagnostics

    freezer.tick(timedelta(seconds=30))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    # Warmwasser: Warmwasserpumpe an, Heizungspumpe aus, dazu ein Bit ohne Datenpunkt
    wpm.load_raw({"holding": {103: 4}, "coil": {45: False, 46: True, 49: False, 90: True}})
    for _ in range(2):
        freezer.tick(timedelta(seconds=30))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    result = (await async_get_config_entry_diagnostics(hass, loaded))["bit_recording"]
    # Die Zeit bis zur nächsten Runde gehört zur Lage der früheren Runde
    assert result["hours"] == {"heating": round(60 / 3600, 2), "hot_water": round(30 / 3600, 2)}
    bits = {b["bit"]: b for b in result["bits"]}
    assert bits[46]["used_by"] == "hot_water_pump_m18"
    assert bits[46]["on_share"] == {"heating": 0.0, "hot_water": 1.0}
    assert bits[45]["on_share"] == {"heating": 1.0, "hot_water": 0.0}
    assert bits[90]["used_by"] is None
    assert bits[90]["switches"] == 1
    assert any(line.endswith("Lage hot_water") for line in result["timeline"])
    assert any(line.endswith("Bit 46 an (hot_water_pump_m18)") for line in result["timeline"])
    # Nach den Wechseln einer Runde die Werte dazu, ohne Stromklemme ohne Leistung
    werte = [line for line in result["timeline"] if " Werte: " in line]
    assert werte
    assert "Außen" in werte[-1] and "Kamin" in werte[-1] and "Klemme" not in werte[-1]
    assert result["always_off"] == "1–40, 42, 44, 47, 50, 52–58, 61–89, 91–128"
    assert await hass.config_entries.async_unload(loaded.entry_id)
    stored = hass_storage[f"{DOMAIN}.{loaded.entry_id}.bits"]["data"]
    assert stored["bits"]["90"] == 1


async def test_software_h_wird_gemeldet(
    hass: HomeAssistant, entry: MockConfigEntry, wpm: MockModbusUnit
) -> None:
    from homeassistant.helpers import issue_registry as ir

    wpm.load_raw({"holding": {65: 8}})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, "software_unsupported")


async def test_haengender_wandler_wird_neu_verbunden(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    wpm: MockModbusUnit,
    freezer: FrozenDateTimeFactory,
) -> None:
    from unittest.mock import AsyncMock

    from modbus_connection import ModbusTimeoutError

    wpm.disconnect = AsyncMock()
    wpm.fail_requests(ModbusTimeoutError("keine Antwort"))
    for _ in range(3):
        freezer.tick(timedelta(seconds=31))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    wpm.disconnect.assert_awaited_once()
    assert hass.states.get("sensor.warmepumpe_aussentemperatur").state == STATE_UNAVAILABLE


async def test_uebernommene_adresse_faellt_aus_den_optionen(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Hat ein Update die gefundene Adresse übernommen, verschwindet die alte Änderung."""
    from custom_components.dimplex_wpm.const import CONF_OVERRIDES

    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        entry,
        options={
            CONF_OVERRIDES: {
                "regenerative_temperature": {"address": 25},
                "electrical_power": {"scale": 100},
            }
        },
    )
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.options[CONF_OVERRIDES] == {"electrical_power": {"scale": 100.0}}


async def test_umbenannte_ausgaenge_behalten_id_und_einstellungen(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Aus „Ausgang 53/55“ (bis 0.6.1) werden M22 zu und Düsenringheizung, ohne neue Entität."""
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    for key, object_id in (
        ("output_53", "keller_warmepumpe_ausgang_53"),
        ("output_55", "keller_warmepumpe_ausgang_55_abtauen"),
    ):
        registry.async_get_or_create(
            "binary_sensor",
            DOMAIN,
            f"{entry.entry_id}_{key}",
            suggested_object_id=object_id,
            config_entry=entry,
        )
    await hass.config.async_update(language="de")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    for key, entity_id, name in (
        ("mixer_m22_close", "binary_sensor.keller_warmepumpe_ausgang_53", "Mischer M22 zu"),
        (
            "nozzle_ring_heater",
            "binary_sensor.keller_warmepumpe_ausgang_55_abtauen",
            "Düsenringheizung",
        ),
    ):
        assert (
            registry.async_get_entity_id("binary_sensor", DOMAIN, f"{entry.entry_id}_{key}")
            == entity_id
        )
        assert registry.async_get(entity_id).original_name == name
    for key in ("output_53", "output_55"):
        assert not registry.async_get_entity_id("binary_sensor", DOMAIN, f"{entry.entry_id}_{key}")
