"""Leistungszahl und Arbeitszahlen: Rechnung ohne HA und die Sensoren in einem echten HA."""

from __future__ import annotations

from datetime import date, timedelta
import time
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from modbus_connection.mock import MockModbusUnit
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.dimplex_wpm.const import CONF_METER_ENERGY, CONF_METER_POWER
from custom_components.dimplex_wpm.efficiency import storage_key
from custom_components.dimplex_wpm.wpm.efficiency import (
    EnergyLedger,
    coefficient_of_performance,
    ratio,
)

TAG = date(2026, 12, 9)


def _tag(n: int) -> date:
    return TAG + timedelta(days=n)


# --------------------------------------------------------------------------- Rechnung


def test_arbeitszahl_erst_ab_genug_strom() -> None:
    assert ratio(10, 2, 2) == 5.0
    assert ratio(10, 1.9, 2) is None
    assert ratio(None, 5, 2) is None
    assert ratio(10, 3, 0.5) == 3.33


def test_leistungszahl_nur_bei_laufendem_verdichter() -> None:
    assert coefficient_of_performance(6600, 2200, True, "heating", 30) == 3.0
    assert coefficient_of_performance(6600, 2200, False, "heating", 30) is None
    assert coefficient_of_performance(-3000, 2200, True, "defrost", 30) is None
    assert coefficient_of_performance(6600, 2200, True, "defrost", 30) is None
    assert coefficient_of_performance(6600, 50, True, "heating", 30) is None


def test_leistungszahl_erst_im_ruhigen_lauf() -> None:
    # Kurz nach dem Start springt der WPM-Strom vor der Klemme hoch: noch keine Leistungszahl
    assert coefficient_of_performance(6600, 2200, True, "heating", None) is None
    assert coefficient_of_performance(6600, 2200, True, "heating", 5) is None
    assert coefficient_of_performance(6600, 2200, True, "heating", 10) == 3.0


def test_tage_werden_aus_zuwaechsen_summiert() -> None:
    ledger = EnergyLedger()
    ledger.add(_tag(0), {"heat": 1000, "counter": 300}, None)
    ledger.add(_tag(0), {"heat": 1030, "counter": 310}, None)
    ledger.add(_tag(1), {"heat": 1070, "counter": 320}, None)
    ledger.add(_tag(2), {"heat": 1100, "counter": 330}, None)

    heute = ledger.period(_tag(2), 1, "counter")
    assert (heute.heat, heute.electric, heute.days, heute.since) == (30, 10, 1, _tag(2))
    assert heute.ratio() == 3.0
    woche = ledger.period(_tag(2), 7, "counter")
    assert (woche.heat, woche.electric, woche.days, woche.since) == (100, 30, 3, _tag(0))
    assert woche.ratio() == 3.33
    # Am ersten Tag nur ein Zuwachs, der Tag zählt trotzdem
    assert ledger.period(_tag(0), 1, "counter").electric == 10


def test_ohne_lesung_fehlen_die_werte() -> None:
    ledger = EnergyLedger()
    ledger.add(_tag(0), {"heat": None, "counter": None}, None)
    assert ledger.period(_tag(0), 1, "counter").ratio() is None
    assert ledger.last == {}


def test_spruenge_und_ruecksetzer() -> None:
    ledger = EnergyLedger()
    ledger.add(_tag(0), {"heat": 1000, "counter": 300, "meter": 50}, "sensor.zaehler")
    # Stromzähler auf 0 zurückgesetzt und wieder 2 kWh gezählt: 2 kWh
    ledger.add(_tag(0), {"heat": 1010, "counter": 303, "meter": 2}, "sensor.zaehler")
    # Register springt nach unten (neuer Bezugspunkt) und um mehr als 100 kWh nach oben
    ledger.add(_tag(0), {"heat": 900, "counter": 500, "meter": 3}, "sensor.zaehler")
    ledger.add(_tag(0), {"heat": 906, "counter": 502, "meter": 5}, "sensor.zaehler")
    tag = ledger.days[_tag(0).isoformat()]
    assert tag == {"heat": 16, "counter": 5, "meter": 5}


def test_stromzaehler_im_lauf_des_tages_eingerichtet() -> None:
    ledger = EnergyLedger()
    ledger.add(_tag(0), {"heat": 1000, "counter": 300}, None)
    ledger.add(_tag(0), {"heat": 1010, "counter": 303, "meter": 40}, "sensor.zaehler")
    ledger.add(_tag(0), {"heat": 1020, "counter": 306, "meter": 43}, "sensor.zaehler")
    # Der erste Tag ist für den Stromzähler unvollständig
    assert ledger.period(_tag(0), 1, "meter").days == 0
    ledger.add(_tag(1), {"heat": 1050, "counter": 316, "meter": 52}, "sensor.zaehler")
    woche = ledger.period(_tag(1), 7, "meter")
    assert (woche.heat, woche.electric, woche.days) == (30, 9, 1)
    # Anderer Stromzähler: neuer Bezugspunkt, der Tag zählt nicht mehr
    ledger.add(_tag(1), {"heat": 1060, "counter": 319, "meter": 7000}, "sensor.anderer")
    assert ledger.period(_tag(1), 7, "meter").days == 0
    assert ledger.period(_tag(1), 7, "counter").days == 2


def test_speichern_und_alte_tage_fallen_weg() -> None:
    ledger = EnergyLedger()
    for n in range(70):
        ledger.add(_tag(n), {"heat": 1000 + 10 * n, "counter": 300 + 3 * n}, None)
    assert len(ledger.days) == 60
    assert min(ledger.days) == _tag(10).isoformat()
    copy = EnergyLedger.from_dict(ledger.as_dict())
    assert copy == ledger
    assert ledger.period(_tag(69), 30, "counter").days == 30
    assert EnergyLedger.from_dict(None) == EnergyLedger()


# --------------------------------------------------------------------------- Sensoren


async def _lesen(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Eine Leserunde mit Zählern."""
    entry.runtime_data.request_slow()
    freezer.tick(timedelta(seconds=31))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


def _laeuft_seit(entry: MockConfigEntry, minuten: float) -> None:
    """Der Verdichter läuft schon so lange (für Leistungszahl und Prüfungen)."""
    entry.runtime_data.device.running_since = time.monotonic() - minuten * 60


def _state(hass: HomeAssistant, name: str) -> Any:
    return hass.states.get(f"sensor.warmepumpe_{name}")


async def test_sensoren_mit_registern(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    wpm: MockModbusUnit,
    freezer: FrozenDateTimeFactory,
) -> None:
    # Wärme 25198 + 6030 kWh, Strom 8105 kWh
    gesamt = _state(hass, "arbeitszahl_gesamt")
    assert gesamt.state == "3.85"
    assert gesamt.attributes["heat_energy"] == 31228
    assert gesamt.attributes["electrical_energy"] == 8105
    # Verdichter gerade erst gestartet: noch keine Leistungszahl
    assert _state(hass, "leistungszahl_aktuell").state == STATE_UNKNOWN
    # Heizleistung 570 W, elektrisch 800 W (Register 375/377, Faktor 10), seit 30 min im Lauf
    _laeuft_seit(loaded, 30)
    await _lesen(hass, loaded, freezer)
    aktuell = _state(hass, "leistungszahl_aktuell")
    assert aktuell.state == "0.71"
    assert aktuell.attributes["source"] == "counter"
    assert _state(hass, "arbeitszahl_heute").state == STATE_UNKNOWN

    # +10 kWh Heizen, +10 kWh Warmwasser, +5 kWh Strom
    wpm.load_raw({"holding": {303: 5208, 306: 6040, 334: 8110}})
    await _lesen(hass, loaded, freezer)
    heute = _state(hass, "arbeitszahl_heute")
    assert heute.state == "4.0"
    assert heute.attributes["source"] == "counter"
    assert heute.attributes["heat_energy"] == 20
    assert heute.attributes["electrical_energy"] == 5
    assert heute.attributes["days"] == 1
    assert _state(hass, "arbeitszahl_7_tage").state == "4.0"
    assert _state(hass, "arbeitszahl_30_tage").state == "4.0"

    # Verdichter aus: keine Leistungszahl, und die Rechenwerte des WPM zeigen 0 W
    wpm.load_raw({"coil": {41: False}})
    await _lesen(hass, loaded, freezer)
    assert _state(hass, "leistungszahl_aktuell").state == STATE_UNKNOWN
    assert loaded.runtime_data.device.run_minutes() is None
    assert hass.states.get("sensor.warmepumpe_heizleistung").state == "0.0"
    assert hass.states.get("sensor.warmepumpe_elektrische_leistung").state == "0.0"


async def test_sensoren_mit_eigenem_stromzaehler(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    wpm: MockModbusUnit,
    freezer: FrozenDateTimeFactory,
) -> None:
    await hass.config.async_update(language="de")
    hass.states.async_set("sensor.zaehler", "100", {"unit_of_measurement": "kWh"})
    hass.states.async_set("sensor.leistung", "0.6", {"unit_of_measurement": "kW"})
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        entry, options={CONF_METER_ENERGY: "sensor.zaehler", CONF_METER_POWER: "sensor.leistung"}
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    _laeuft_seit(entry, 30)
    await _lesen(hass, entry, freezer)
    aktuell = _state(hass, "leistungszahl_aktuell")
    assert (aktuell.state, aktuell.attributes["source"]) == ("0.95", "meter")

    wpm.load_raw({"holding": {303: 5208, 306: 6040, 334: 8110}})
    hass.states.async_set("sensor.zaehler", "104000", {"unit_of_measurement": "Wh"})
    await _lesen(hass, entry, freezer)
    heute = _state(hass, "arbeitszahl_heute")
    assert (heute.state, heute.attributes["source"]) == ("5.0", "meter")
    # Gesamt bleibt beim Register: Der Stromzähler kennt die Jahre davor nicht
    assert _state(hass, "arbeitszahl_gesamt").attributes["source"] == "counter"

    # Stromzähler nicht verfügbar: Leistungszahl wieder aus Register 377
    hass.states.async_set("sensor.leistung", "unavailable")
    await _lesen(hass, entry, freezer)
    assert _state(hass, "leistungszahl_aktuell").attributes["source"] == "counter"


async def test_tageswerte_ueberstehen_neustart(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    wpm: MockModbusUnit,
    freezer: FrozenDateTimeFactory,
    hass_storage: dict[str, Any],
) -> None:
    wpm.load_raw({"holding": {303: 5208, 306: 6040, 334: 8110}})
    await _lesen(hass, loaded, freezer)
    assert await hass.config_entries.async_reload(loaded.entry_id)
    await hass.async_block_till_done()
    assert hass_storage[storage_key(loaded.entry_id)]["data"]["last"]["counter"] == 8110
    assert _state(hass, "arbeitszahl_heute").state == "4.0"

    assert await hass.config_entries.async_remove(loaded.entry_id)
    await hass.async_block_till_done()
    assert storage_key(loaded.entry_id) not in hass_storage
