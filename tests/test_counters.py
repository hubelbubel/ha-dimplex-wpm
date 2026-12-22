"""Schutz der Zähler gegen Lesefehler."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant, State
from modbus_connection.mock import MockModbusUnit
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    mock_restore_cache_with_extra_data,
)

from custom_components.dimplex_wpm.efficiency import storage_key
from custom_components.dimplex_wpm.wpm.counters import CounterGuard
from custom_components.dimplex_wpm.wpm.points import POINTS_BY_KEY, Point

HEIZEN = POINTS_BY_KEY["heat_energy_heating"]
LAUFZEIT = POINTS_BY_KEY["runtime_compressor_1"]
SENSOR = "sensor.warmepumpe_warmemenge_heizen"


def _lies(guard: CounterGuard, point: Point, wert: float, at: float) -> float | None:
    words = [int(wert) % 10_000, int(wert) // 10_000, 0] if point is HEIZEN else [int(wert)]
    guard.update(point, words, wert, at)
    return guard.value(point)


@pytest.mark.parametrize("falsch", [0, 24000, 25220, 99999999])
def test_lesefehler_gilt_nicht_und_der_naechste_gute_stand_schon(falsch: int) -> None:
    guard = CounterGuard()
    assert _lies(guard, HEIZEN, 25198, 0) == 25198
    assert _lies(guard, HEIZEN, falsch, 300) == 25198
    assert guard.doubtful
    assert _lies(guard, HEIZEN, 25199, 330) == 25199
    assert not guard.doubtful


def test_anstieg_darf_zur_vergangenen_zeit_passen() -> None:
    guard = CounterGuard()
    _lies(guard, HEIZEN, 25198, 0)
    # 3 Tage ohne Home Assistant: 250 kWh sind möglich
    assert _lies(guard, HEIZEN, 25448, 3 * 86400) == 25448
    _lies(guard, LAUFZEIT, 5295, 0)
    assert _lies(guard, LAUFZEIT, 5300, 3600) == 5295
    assert _lies(guard, LAUFZEIT, 5296, 3630) == 5296


def test_neuer_stand_gilt_nach_zehn_minuten() -> None:
    guard = CounterGuard()
    _lies(guard, HEIZEN, 25198, 0)
    assert _lies(guard, HEIZEN, 12, 30) == 25198
    assert _lies(guard, HEIZEN, 12, 600) == 25198
    assert _lies(guard, HEIZEN, 13, 630) == 13


def test_springende_werte_bestaetigen_sich_nicht() -> None:
    guard = CounterGuard()
    _lies(guard, HEIZEN, 25198, 0)
    for n in range(1, 60):
        assert _lies(guard, HEIZEN, 100 if n % 2 else 9000, n * 30) == 25198


def test_null_gilt_nur_ohne_frueheren_stand() -> None:
    guard = CounterGuard()
    assert _lies(guard, LAUFZEIT, 0, 0) is None
    assert _lies(guard, LAUFZEIT, 0, 600) == 0
    assert not guard.doubtful
    _lies(guard, HEIZEN, 25198, 0)
    for n in range(1, 60):
        assert _lies(guard, HEIZEN, 0, n * 30) == 25198


def test_unsinn_in_einem_register_gilt_auch_ohne_vergleich_nicht() -> None:
    guard = CounterGuard()
    guard.update(HEIZEN, [65535, 2, 0], 85535, 0)
    assert guard.value(HEIZEN) is None


def test_gespeichert_und_bei_neuer_adresse_von_vorn() -> None:
    guard = CounterGuard()
    _lies(guard, HEIZEN, 25198, 0)
    neu = CounterGuard()
    neu.load({**guard.as_dict(), "kaputt": {"value": "x"}})
    assert _lies(neu, HEIZEN, 0, 60) == 25198
    anders = replace(HEIZEN, address=400)
    assert neu.value(anders) is None
    neu.update(anders, [50, 0, 0], 50, 90)
    assert neu.value(anders) == 50


async def _runde(hass: HomeAssistant, freezer: FrozenDateTimeFactory, sekunden: int = 31) -> None:
    freezer.tick(timedelta(seconds=sekunden))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_sensor_und_neustart(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    wpm: MockModbusUnit,
    freezer: FrozenDateTimeFactory,
    hass_storage: dict[str, Any],
) -> None:
    assert hass.states.get(SENSOR).state == "25198"
    wpm.load_raw({"holding": {303: 0, 304: 0}})
    loaded.runtime_data.request_slow()
    await _runde(hass, freezer)
    assert hass.states.get(SENSOR).state == "25198"
    # Die Arbeitszahl rechnet mit demselben Stand
    assert loaded.runtime_data.efficiency.ledger.last["heat"] == 31228

    # Auch die erste Lesung nach einem Neustart ist geschützt
    assert await hass.config_entries.async_reload(loaded.entry_id)
    await hass.async_block_till_done()
    assert (
        hass_storage[storage_key(loaded.entry_id)]["data"]["counters"]["heat_energy_heating"][
            "value"
        ]
        == 25198
    )
    assert hass.states.get(SENSOR).state == "25198"

    # Schon in der nächsten Runde wird nachgelesen, nicht erst nach 5 Minuten
    wpm.load_raw({"holding": {303: 5199, 304: 2}})
    await _runde(hass, freezer)
    assert hass.states.get(SENSOR).state == "25199"


async def test_null_direkt_nach_dem_update_behaelt_den_wiederhergestellten_stand(
    hass: HomeAssistant, entry: MockConfigEntry, wpm: MockModbusUnit
) -> None:
    """Ohne gespeicherte Stände (Update von 0.6.0) überschreibt eine 0 nichts."""
    await hass.config.async_update(language="de")
    mock_restore_cache_with_extra_data(
        hass,
        [
            (
                State(SENSOR, "25198"),
                {"native_value": 25198, "native_unit_of_measurement": "kWh"},
            )
        ],
    )
    wpm.load_raw({"holding": {303: 0, 304: 0}})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(SENSOR).state == "25198"
