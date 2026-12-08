"""Gemeinsame Fixtures: ein echtes Home Assistant und ein simulierter WPM."""

from __future__ import annotations

from collections.abc import AsyncIterator, Generator
from contextlib import asynccontextmanager
from typing import Any
from unittest.mock import patch

from homeassistant.const import CONF_HOST, CONF_PORT, CONF_TYPE
from homeassistant.core import HomeAssistant
from modbus_connection.mock import MockModbusConnection, MockModbusUnit
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dimplex_wpm.const import CONF_UNIT_ID, DOMAIN, TYPE_TCP

from . import sample

ENTRY_DATA = {CONF_TYPE: TYPE_TCP, CONF_HOST: "192.168.20.50", CONF_PORT: 502, CONF_UNIT_ID: 1}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: Any) -> None:
    """Die Integration aus ``custom_components`` laden."""


@pytest.fixture
def wpm() -> MockModbusUnit:
    """Der simulierte WPM mit den Werten der Anlage."""
    unit = MockModbusConnection().for_unit(1)
    sample.load(unit)
    return unit


@pytest.fixture(autouse=True)
def patch_modbus(wpm: MockModbusUnit) -> Generator[None]:
    """Statt einer echten Verbindung bekommen Einrichtung und Integration den Simulator."""

    @asynccontextmanager
    async def temporary(hass: HomeAssistant, params: Any, unit_id: int) -> AsyncIterator[Any]:
        yield wpm

    with (
        patch("custom_components.dimplex_wpm.async_get_unit", return_value=wpm),
        patch("custom_components.dimplex_wpm.config_flow.async_get_temporary_unit", temporary),
    ):
        yield


@pytest.fixture
def entry() -> MockConfigEntry:
    return MockConfigEntry(domain=DOMAIN, title="Dimplex Wärmepumpe", data=ENTRY_DATA)


@pytest.fixture
async def loaded(hass: HomeAssistant, entry: MockConfigEntry) -> MockConfigEntry:
    """Eingerichtete Integration (Sprache Deutsch wie beim Nutzer)."""
    await hass.config.async_update(language="de")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
