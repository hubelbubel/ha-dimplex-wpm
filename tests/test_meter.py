"""Verbrauchszähler aus dem eigenen Stromzähler: Rechnung und Sensoren."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from modbus_connection import ModbusTimeoutError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.dimplex_wpm.const import (
    CONF_METER_ENERGY,
    CONF_METER_POWER,
    DOMAIN,
)
from custom_components.dimplex_wpm.wpm.meter import MeterTotal

ENERGIE = "sensor.warmepumpe_gesamt_energy_this_month"
LEISTUNG = "sensor.warmepumpe_gesamt_power_minute_average"
KWH = {"unit_of_measurement": "kWh", "device_class": "energy"}
WATT = {"unit_of_measurement": "W", "device_class": "power"}


# --------------------------------------------------------------------------- Rechnung


def _zaehle(*werte: float | None, zaehler: MeterTotal | None = None) -> MeterTotal:
    """Eine Lesung je 30 s."""
    zaehler = zaehler or MeterTotal()
    start = zaehler.changed or 0.0
    for n, wert in enumerate(werte, 1):
        zaehler.add(wert, "sensor.a", start + 30 * n)
    return zaehler


def test_zaehlt_nur_zuwaechse() -> None:
    assert _zaehle(468.0, 468.5, None, 470.0).total == pytest.approx(2.0)


def test_monatswechsel_laeuft_weiter() -> None:
    # 1 kWh, dann Rücksetzer auf 0,02 und weiter bis 0,5
    assert _zaehle(467.0, 468.0, 0.02, 0.03, 0.05, 0.5).total == pytest.approx(1.5)


def test_lesefehler_zaehlen_nicht() -> None:
    assert _zaehle(50.0, 0.0, 50.1).total == pytest.approx(0.1)
    assert _zaehle(50.0, 0.0, 0.0, 50.1).total == pytest.approx(0.1)
    assert _zaehle(50.0, 99999.0, 50.1).total == pytest.approx(0.1)
    assert _zaehle(50.0, 49.99, 50.0, 50.1).total == pytest.approx(0.1)


def test_dauerhafter_sprung_ist_neuer_bezugspunkt() -> None:
    assert _zaehle(50.0, 7000.0, 7000.0, 7000.0, 7001.0).total == pytest.approx(1.0)


def test_lange_luecke_zaehlt_mit() -> None:
    zaehler = _zaehle(50.0)
    zaehler.add(170.0, "sensor.a", 48 * 3600)
    assert zaehler.total == pytest.approx(120.0)


def test_anderer_zaehler_und_speichern() -> None:
    zaehler = _zaehle(50.0, 52.0)
    zaehler = MeterTotal.from_dict(zaehler.as_dict())
    zaehler.add(9000.0, "sensor.b", 100)
    zaehler.add(9001.0, "sensor.b", 130)
    assert zaehler.total == pytest.approx(3.0)
    assert MeterTotal.from_dict(None) == MeterTotal()


# --------------------------------------------------------------------------- Sensoren


async def _runde(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    freezer.tick(timedelta(seconds=31))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def _setup(hass: HomeAssistant, entry: MockConfigEntry, **options: str) -> None:
    await hass.config.async_update(language="de")
    entry.add_to_hass(hass)
    if options:
        hass.config_entries.async_update_entry(entry, options=options)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_sensoren_auch_ohne_verbindung_zum_wpm(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hass.states.async_set(ENERGIE, "468.5", KWH)
    hass.states.async_set(LEISTUNG, "2.75", {"unit_of_measurement": "kW"})
    await _setup(hass, entry, **{CONF_METER_ENERGY: ENERGIE, CONF_METER_POWER: LEISTUNG})
    gesamt = "sensor.warmepumpe_stromzahler_verbrauch_gesamt"
    leistung = "sensor.warmepumpe_stromzahler_leistung"
    assert hass.states.get(gesamt).state == "0.0"
    assert hass.states.get(gesamt).attributes["state_class"] == "total_increasing"
    assert hass.states.get(leistung).state == "2750.0"

    async def fehler(**_: Any) -> None:
        raise ModbusTimeoutError("weg")

    monkeypatch.setattr(entry.runtime_data.device, "async_update", fehler)
    hass.states.async_set(ENERGIE, "469.0", KWH)
    await _runde(hass, freezer)
    assert entry.runtime_data.last_update_success is False
    assert hass.states.get(gesamt).state == "0.5"
    # Leistung folgt der Quelle sofort
    hass.states.async_set(LEISTUNG, "50", WATT)
    await hass.async_block_till_done()
    assert hass.states.get(leistung).state == "50.0"
    hass.states.async_set(LEISTUNG, STATE_UNAVAILABLE)
    await hass.async_block_till_done()
    assert hass.states.get(leistung).state == STATE_UNAVAILABLE

    # Der Stand übersteht einen Neustart
    monkeypatch.undo()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(gesamt).state == "0.5"


async def test_ohne_stromzaehler_keine_sensoren(
    hass: HomeAssistant, loaded: MockConfigEntry
) -> None:
    registry = er.async_get(hass)
    for key in ("meter_power", "meter_energy_total"):
        assert registry.async_get_entity_id("sensor", DOMAIN, f"{loaded.entry_id}_{key}") is None


async def test_eigener_zaehler_ist_nie_seine_quelle(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    hass.states.async_set(ENERGIE, "10", KWH)
    await _setup(hass, entry, **{CONF_METER_ENERGY: ENERGIE})
    hass.config_entries.async_update_entry(
        entry, options={CONF_METER_ENERGY: "sensor.warmepumpe_stromzahler_verbrauch_gesamt"}
    )
    assert entry.runtime_data.efficiency.meter_energy is None
