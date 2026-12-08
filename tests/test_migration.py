"""Umzug vom YAML-Package: Reparaturhinweise und Übernahme der alten IDs."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dimplex_wpm.const import DOMAIN, ISSUE_MIGRATE, ISSUE_YAML_ACTIVE

OLD = [
    ("sensor", "modbus", "dimplex_wpm_reg_1", "wp_aussentemperatur"),
    ("sensor", "modbus", "dimplex_wpm_reg_103", "wp_statuscode"),
    ("sensor", "template", "dimplex_wpm_status_text", "wp_status"),
    ("sensor", "modbus", "dimplex_wpm_reg_252", "wp_warmwasser_hysterese"),
    ("number", "template", "dimplex_wpm_num_ww_hyst", "wp_warmwasser_hysterese_setzen"),
    ("select", "template", "dimplex_wpm_select_smart_grid", "wp_smart_grid_setzen"),
    ("binary_sensor", "modbus", "dimplex_wpm_coil_50", "wp_flanschheizung_e9"),
    ("sensor", "template", "dimplex_wpm_waermemenge_heizen", "wp_warmemenge_heizen"),
]


def _old_entries(hass: HomeAssistant) -> None:
    registry = er.async_get(hass)
    for domain, platform, uid, object_id in OLD:
        registry.async_get_or_create(domain, platform, uid, suggested_object_id=object_id)


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await hass.config.async_update(language="de")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _fix(hass: HomeAssistant, hass_client) -> dict:
    await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    resp = await client.post(
        "/api/repairs/issues/fix", json={"handler": DOMAIN, "issue_id": ISSUE_MIGRATE}
    )
    flow = await resp.json()
    assert flow["step_id"] == "confirm"
    assert flow["description_placeholders"]["count"] == str(len(OLD))
    resp = await client.post(f"/api/repairs/issues/fix/{flow['flow_id']}", json={})
    return await resp.json()


async def test_umzug_uebernimmt_alte_ids(hass: HomeAssistant, entry: MockConfigEntry, hass_client) -> None:
    _old_entries(hass)
    await _setup(hass, entry)
    # die alten IDs sind belegt, die neuen Entitäten weichen aus
    assert hass.states.get("sensor.wp_aussentemperatur_2").state == "2.5"
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, ISSUE_MIGRATE)
    assert not issues.async_get_issue(DOMAIN, ISSUE_YAML_ACTIVE)

    result = await _fix(hass, hass_client)
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()

    registry = er.async_get(hass)
    for entity_id, platform in (
        ("sensor.wp_aussentemperatur", DOMAIN),
        ("sensor.wp_status", DOMAIN),
        ("number.wp_warmwasser_hysterese_setzen", DOMAIN),
        ("select.wp_smart_grid_setzen", DOMAIN),
        ("binary_sensor.wp_flanschheizung_e9", DOMAIN),
        ("sensor.wp_warmemenge_heizen", DOMAIN),
    ):
        assert registry.async_get(entity_id).platform == platform, entity_id
    assert registry.async_get("sensor.wp_statuscode") is None
    assert registry.async_get("sensor.wp_warmwasser_hysterese") is None
    assert hass.states.get("sensor.wp_aussentemperatur").state == "2.5"
    assert hass.states.get("select.wp_smart_grid_setzen").state == "hardware_input"
    assert not issues.async_get_issue(DOMAIN, ISSUE_MIGRATE)


async def test_yaml_laeuft_noch(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    _old_entries(hass)
    # Das Package liefert noch echte Zustände (nicht „restored“)
    hass.states.async_set("sensor.wp_aussentemperatur", "2.5")
    await _setup(hass, entry)
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, ISSUE_YAML_ACTIVE)
    assert not issues.async_get_issue(DOMAIN, ISSUE_MIGRATE)


async def test_ohne_package_keine_hinweise(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await _setup(hass, entry)
    issues = ir.async_get(hass)
    assert not issues.async_get_issue(DOMAIN, ISSUE_MIGRATE)
    assert not issues.async_get_issue(DOMAIN, ISSUE_YAML_ACTIVE)
