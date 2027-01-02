"""Umzug der Template-Sensoren für den Strom der Wärmepumpe, mit echter Statistik."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import (
    StatisticMeanType,
    async_import_statistics,
    get_last_short_term_statistics,
    get_last_statistics,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
    do_adhoc_statistics,
)

from custom_components.dimplex_wpm.const import (
    CONF_METER_ENERGY,
    CONF_METER_POWER,
    DOMAIN,
    ISSUE_METER_MIGRATE,
    ISSUE_METER_YAML,
)
from custom_components.dimplex_wpm.meter_migration import async_migrate_meter

from .test_meter import ENERGIE, KWH, LEISTUNG, WATT, _runde, _setup

ALT_ENERGIE = "sensor.luftwarmepumpe_energy_total"
ALT_LEISTUNG = "sensor.luftwarmepumpe_power_total"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(recorder_mock: Any, enable_custom_integrations: Any) -> None:
    """Der Recorder muss vor Home Assistant stehen."""


def _vorlagen(hass: HomeAssistant) -> None:
    registry = er.async_get(hass)
    for uid, object_id in (
        ("Luftwärmepumpe Energy Total", "luftwarmepumpe_energy_total"),
        ("Luftwärmepumpe Power Total", "luftwarmepumpe_power_total"),
    ):
        registry.async_get_or_create("sensor", "template", uid, suggested_object_id=object_id)


async def test_vorlagen_stehen_noch_in_der_yaml(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    _vorlagen(hass)
    hass.states.async_set(ALT_ENERGIE, "468.5", KWH)
    hass.states.async_set(ALT_LEISTUNG, "50", WATT)
    await _setup(hass, entry, **{CONF_METER_ENERGY: ALT_ENERGIE, CONF_METER_POWER: ALT_LEISTUNG})
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, ISSUE_METER_YAML)
    assert not issues.async_get_issue(DOMAIN, ISSUE_METER_MIGRATE)
    assert hass.states.get("sensor.warmepumpe_stromzahler_verbrauch_gesamt") is None


@pytest.mark.parametrize("option", ["vorlage", "quelle", "leer"])
async def test_umzug_mit_verlauf(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_client: Any,
    freezer: FrozenDateTimeFactory,
    option: str,
) -> None:
    stunde = dt_util.utcnow().replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)
    async_import_statistics(
        hass,
        {
            "source": "recorder",
            "statistic_id": ALT_ENERGIE,
            "name": None,
            "unit_of_measurement": "kWh",
            "unit_class": "energy",
            "has_sum": True,
            "mean_type": StatisticMeanType.NONE,
        },
        [{"start": stunde, "state": 468.0, "sum": 9000.0}],
    )
    await async_wait_recording_done(hass)
    _vorlagen(hass)
    hass.states.async_set(ENERGIE, "468.5", KWH)
    hass.states.async_set(LEISTUNG, "2700", WATT)
    optionen = {
        "vorlage": {CONF_METER_ENERGY: ALT_ENERGIE, CONF_METER_POWER: ALT_LEISTUNG},
        "quelle": {CONF_METER_ENERGY: ENERGIE, CONF_METER_POWER: LEISTUNG},
        "leer": {},
    }[option]
    await _setup(hass, entry, **optionen)
    issues = ir.async_get(hass)
    assert not issues.async_get_issue(DOMAIN, ISSUE_METER_YAML)
    assert issues.async_get_issue(DOMAIN, ISSUE_METER_MIGRATE)

    await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    resp = await client.post(
        "/api/repairs/issues/fix", json={"handler": DOMAIN, "issue_id": ISSUE_METER_MIGRATE}
    )
    flow = await resp.json()
    assert flow["step_id"] == "confirm"
    vorschlag = {f["name"]: f["description"]["suggested_value"] for f in flow["data_schema"]}
    assert vorschlag == {CONF_METER_ENERGY: ENERGIE, CONF_METER_POWER: LEISTUNG}
    resp = await client.post(f"/api/repairs/issues/fix/{flow['flow_id']}", json=vorschlag)
    assert (await resp.json())["type"] == "create_entry"
    await hass.async_block_till_done()

    registry = er.async_get(hass)
    for entity_id in (ALT_ENERGIE, ALT_LEISTUNG):
        assert registry.async_get(entity_id).platform == DOMAIN
    assert not issues.async_get_issue(DOMAIN, ISSUE_METER_MIGRATE)
    assert entry.options[CONF_METER_ENERGY] == ENERGIE
    # Letzter Stand der Statistik 468,0, seitdem 0,5 kWh: kein Sprung
    assert hass.states.get(ALT_ENERGIE).state == "468.5"
    assert hass.states.get(ALT_LEISTUNG).state == "2700.0"
    # Monatswechsel: läuft weiter statt auf 0
    hass.states.async_set(ENERGIE, "0.2", KWH)
    for _ in range(3):
        await _runde(hass, freezer)
    assert hass.states.get(ALT_ENERGIE).state == "468.7"
    # Die Statistik gehört weiter zur selben ID
    zeilen = await get_instance(hass).async_add_executor_job(
        get_last_statistics, hass, 1, ALT_ENERGIE, False, {"state", "sum"}
    )
    assert zeilen[ALT_ENERGIE][0]["sum"] == 9000.0


async def test_energie_dashboard_ohne_sprung(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Der Recorder rechnet die Summe über den Umzug hinweg ohne Sprung weiter."""
    await async_setup_component(hass, "sensor", {})
    # Nächste volle Stunde: Den laufenden Abschnitt hat der Recorder beim Start schon berechnet, dann
    # fehlte die Statistik (der Test scheiterte zwischen Minute 5 und 10 jeder Stunde)
    beginn = dt_util.utcnow().replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    freezer.move_to(beginn + timedelta(seconds=10))
    zaehler = {**KWH, "state_class": "total_increasing"}
    hass.states.async_set(ALT_ENERGIE, "460.0", zaehler)
    freezer.tick(60)
    hass.states.async_set(ALT_ENERGIE, "468.0", zaehler)
    await async_wait_recording_done(hass)
    do_adhoc_statistics(hass, start=beginn)
    await async_wait_recording_done(hass)

    # Vorlage entfernt, neu gestartet; die Klemme steht inzwischen bei 468,5
    hass.states.async_remove(ALT_ENERGIE)
    _vorlagen(hass)
    hass.states.async_set(ENERGIE, "468.5", KWH)
    hass.states.async_set(LEISTUNG, "50", WATT)
    freezer.move_to(beginn + timedelta(minutes=5, seconds=10))
    await _setup(hass, entry)
    await async_migrate_meter(hass, entry, {CONF_METER_ENERGY: ENERGIE, CONF_METER_POWER: LEISTUNG})
    await hass.async_block_till_done()
    assert hass.states.get(ALT_ENERGIE).state == "468.5"
    await async_wait_recording_done(hass)
    do_adhoc_statistics(hass, start=beginn + timedelta(minutes=5))
    await async_wait_recording_done(hass)
    zeilen = await get_instance(hass).async_add_executor_job(
        get_last_short_term_statistics, hass, 1, ALT_ENERGIE, False, {"state", "sum"}
    )
    assert zeilen[ALT_ENERGIE][0]["state"] == 468.5
    assert zeilen[ALT_ENERGIE][0]["sum"] == pytest.approx(8.5)
