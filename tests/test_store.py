"""Gespeichert wird auch, wenn sich jede Leserunde etwas ändert."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.dimplex_wpm import efficiency, operation, recording
from custom_components.dimplex_wpm.efficiency import ENERGY_TO_KWH, state_number
from custom_components.dimplex_wpm.wpm import Override


async def _runden(hass: HomeAssistant, freezer: FrozenDateTimeFactory, minuten: int) -> None:
    for _ in range(minuten * 2):
        freezer.tick(timedelta(seconds=30))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()


async def test_laufend_gespeichert_nicht_erst_beim_beenden(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    hass_storage: dict[str, Any],
    freezer: FrozenDateTimeFactory,
) -> None:
    """Nach einem Stromausfall fehlen höchstens die letzten Minuten."""
    keys = [m.storage_key(loaded.entry_id) for m in (efficiency, recording, operation)]
    for key in keys:
        hass_storage.pop(key, None)
    await _runden(hass, freezer, 11)
    assert [key for key in keys if key not in hass_storage] == []
    # und danach wieder, nicht nur einmal
    for key in keys:
        del hass_storage[key]
    await loaded.runtime_data.recording.async_reset()
    await _runden(hass, freezer, 11)
    assert [key for key in keys if key not in hass_storage] == []


@pytest.mark.parametrize("wert", ["nan", "inf", "-inf", "unavailable"])
def test_kein_unsinn_vom_stromzaehler(hass: HomeAssistant, wert: str) -> None:
    hass.states.async_set("sensor.klemme", wert, {"unit_of_measurement": "kWh"})
    assert state_number(hass, "sensor.klemme", ENERGY_TO_KWH) is None


async def test_geaenderte_adresse_wird_nicht_beschrieben(
    hass: HomeAssistant, loaded: MockConfigEntry, wpm: Any
) -> None:
    device = loaded.runtime_data.device
    device.overrides["hot_water_target"] = Override(address=999)
    vorher = dict(wpm.holding)
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": "number.warmepumpe_warmwasser_solltemperatur", "value": 50},
            blocking=True,
        )
    assert err.value.translation_key == "write_blocked_remapped"
    assert dict(wpm.holding) == vorher
