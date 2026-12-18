"""Betriebsprotokoll: Läufe, Pausen, Spreizung, Abtauen, Klassen, Änderungen, Speichern."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from modbus_connection.mock import MockModbusConnection
import pytest

from custom_components.dimplex_wpm.wpm import WpmDevice
from custom_components.dimplex_wpm.wpm.operation import (
    KEEP_HOURS,
    OperationLog,
    Sample,
    bin_key,
    sample_from,
)

from . import sample

STEP = 30.0
BEGINN = 1_765_270_800.0  # 09.12.2025 09:00 UTC


def stunde(t: float) -> str:
    return datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%d %H")


def abspielen(
    phasen: list[tuple[float, str, bool, dict[str, Any]]],
    log: OperationLog | None = None,
    start: float = BEGINN,
) -> tuple[OperationLog, float]:
    """Spielt Runden im Abstand von 30 s ab: (Minuten, Lage, Verdichter, Werte)."""
    log = log or OperationLog()
    now = start
    lauf_seit: float | None = None
    for minuten, lage, an, werte in phasen:
        for _ in range(round(minuten * 60 / STEP)):
            if an and lauf_seit is None:
                lauf_seit = now
            if not an:
                lauf_seit = None
            extra = {
                k: v
                for k, v in werte.items()
                if k
                in (
                    "meter_w",
                    "electric_w",
                    "heat_w",
                    "rooms",
                    "circulation",
                    "circulation_w",
                    "modes",
                )
            }
            log.add(
                Sample(
                    time=now,
                    hour=stunde(now),
                    running=an,
                    situation=lage,
                    run_minutes=(now - lauf_seit) / 60 if lauf_seit is not None else None,
                    values={k: v for k, v in werte.items() if k not in extra},
                    **extra,
                )
            )
            now += STEP
    return log, now


HEIZEN = {
    "outdoor": 2.5,
    "flow": 35.0,
    "return": 30.0,
    "return_target": 31.0,
    "hot_water": 48.0,
    "heat_w": 7000.0,
    "electric_w": 2200.0,
}
PAUSE = {"outdoor": 2.5, "flow": 29.0, "return": 28.5, "return_target": 31.0, "hot_water": 47.0}
WARMWASSER = {**HEIZEN, "flow": 52.0, "return": 46.0, "hot_water": 50.0}


def tag() -> tuple[OperationLog, float]:
    return abspielen(
        [
            (10, "off", False, PAUSE),
            (20, "heating", True, HEIZEN),
            (5, "defrost", True, {**HEIZEN, "heat_w": -2000.0}),
            (10, "heating", True, HEIZEN),
            (15, "off", False, PAUSE),
            (30, "hot_water", True, WARMWASSER),
            (5, "off", False, PAUSE),
        ]
    )


def test_laeufe_mit_pause_art_und_abtauen() -> None:
    log, _ = tag()
    assert len(log.cycles) == 2
    heizen, warmwasser = log.cycles
    assert heizen["mode"] == "heating"
    assert heizen["minutes"] == 35
    assert heizen["defrosts"] == 1
    assert heizen["situations"] == {"heating": 30.0, "defrost": 5.0}
    assert heizen["pause_before"] is None  # Ende des Laufs davor nicht gesehen
    assert heizen["partial"] is False
    # Spreizung nur im ruhigen Lauf und ohne Abtauen: 35 − 30
    assert heizen["spread"] == 5.0
    assert heizen["return_end"] == 30.0
    assert warmwasser["mode"] == "hot_water"
    assert warmwasser["pause_before"] == 15
    assert warmwasser["hot_water_end"] == 50.0
    assert warmwasser["spread"] == 6.0
    # Wärme 7 kW über 30 min Heizen, −2 kW beim Abtauen
    assert heizen["heat_kwh"] == round(7 * 0.5 - 2 / 12, 2)
    assert heizen["electric_kwh"] == round(2.2 * 35 / 60, 2)
    assert heizen["electric_source"] == "wpm"


def test_tageswerte_starts_laufzeit_und_spreizung() -> None:
    log, _ = tag()
    day = log.days[log.today]
    assert day.starts == 2
    assert day.defrosts == 1
    assert day.run == (35 + 30) * 60
    assert day.minutes_per_start() == 32.5
    assert round(day.mean("spread_heating"), 2) == 5.0
    assert round(day.mean("spread_hot_water"), 2) == 6.0
    assert round(day.mean("flow_heating"), 2) == 35.0
    assert day.situations["defrost"] == 300
    assert day.low["outdoor"] == day.high["outdoor"] == 2.5
    # Stunden: 95 min ab 09:00, also zwei Stunden
    assert sorted(log.hours) == ["2025-12-09 09", "2025-12-09 10"]
    assert sum(b.starts for b in log.hours.values()) == 2
    assert log.bins[bin_key(2.5)].starts == 2
    assert log.last_pause() == 15
    assert log.last_cycle()["mode"] == "hot_water"


def test_rucklaufabweichung_und_raeume() -> None:
    probe = Sample(
        time=0,
        hour="2025-12-09 09",
        running=False,
        situation="off",
        values={"flow": 30.0, "return": 29.0, "return_target": 31.5},
        rooms={"sensor.wohnzimmer": 21.5, "sensor.bad": 22.5, "sensor.weg": None},
    )
    m = probe.measures()
    assert m["spread"] == 1.0
    assert m["return_deviation"] == -2.5
    assert "spread_run" not in m
    assert m["room_mean"] == 22.0
    assert m["room_min"] == 21.5
    assert m["room:sensor.bad"] == 22.5
    assert "room:sensor.bad" not in probe.measures(rooms=False)


def test_luecke_schliesst_den_lauf_und_zaehlt_keinen_start() -> None:
    log, now = abspielen([(5, "off", False, PAUSE), (10, "heating", True, HEIZEN)])
    assert log.days[log.today].starts == 1
    # 10 Minuten keine Antwort, danach läuft der Verdichter noch
    log, now = abspielen([(10, "heating", True, HEIZEN)], log, now + 600)
    assert len(log.cycles) == 1
    assert log.cycles[0]["partial"] is True
    assert log.cycle is not None and log.cycle.partial
    assert log.days[log.today].starts == 1
    assert log.running_minutes() is None
    # Nach dem Lauf ist die Pause davor unbekannt
    log, now = abspielen([(10, "off", False, PAUSE), (10, "heating", True, HEIZEN)], log, now)
    assert log.cycles[-1]["partial"] is True
    assert log.cycle is not None and log.cycle.pause_before == 10


def test_stromklemme_zaehlt_wenn_sie_werte_hat() -> None:
    mit = {**HEIZEN, "meter_w": 2800.0}
    log, _ = abspielen(
        [(5, "off", False, PAUSE), (20, "heating", True, mit), (5, "off", False, PAUSE)]
    )
    lauf = log.cycles[0]
    assert lauf["electric_source"] == "meter"
    assert lauf["electric_kwh"] == round(2.8 * 20 / 60, 2)
    assert lauf["cop"] == round(7 / 2.8, 2)


def test_einstellungen_aenderungen_mit_quelle() -> None:
    log = OperationLog()
    log.observe_settings(
        100, {"heating_hysteresis": 2.0, "smart_grid": "normal", "party_hours": None}
    )
    assert log.changes == []
    log.note_write(200, "heating_hysteresis", 1.5)
    log.observe_settings(230, {"heating_hysteresis": 1.5, "smart_grid": "normal"})
    log.observe_settings(260, {"heating_hysteresis": 1.5, "smart_grid": "boost"})
    assert log.changes == [
        [200, "heating_hysteresis", 2.0, 1.5, "ha"],
        [260, "smart_grid", "normal", "boost", "wpm"],
    ]


def test_klassen_nach_aussentemperatur() -> None:
    assert bin_key(2.5) == "2"
    assert bin_key(3.99) == "2"
    assert bin_key(-0.1) == "-2"
    assert bin_key(-4.0) == "-4"


def test_alte_stunden_fallen_weg() -> None:
    log, _ = abspielen([(KEEP_HOURS * 60 + 180, "off", False, PAUSE)])
    assert len(log.hours) == KEEP_HOURS
    assert len(log.days) == 9


def test_speichern_und_laden_mit_offenem_lauf() -> None:
    log, now = abspielen([(5, "off", False, PAUSE), (10, "heating", True, HEIZEN)])
    log.observe_settings(now, {"hot_water_hysteresis": 7.0})
    geladen = OperationLog.from_dict(log.as_dict())
    assert geladen.days[log.today].starts == 1
    assert geladen.cycle is not None and geladen.cycle.start == log.cycle.start
    assert geladen.settings == {"hot_water_hysteresis": 7.0}
    # Nach dem Neustart fehlt die letzte Runde: der offene Lauf wird abgeschlossen
    geladen, _ = abspielen([(1, "heating", True, HEIZEN)], geladen, now + 30)
    assert geladen.cycles[0]["partial"] is True
    assert geladen.cycles[0]["minutes"] == round((now - STEP - log.cycle.start) / 60, 1)
    assert OperationLog.from_dict({"days": "kaputt"}).days == {}


async def test_runde_aus_dem_geraet() -> None:
    unit = MockModbusConnection().for_unit(1)
    sample.load(unit)
    device = WpmDevice(unit)
    await device.async_update()
    probe = sample_from(device, time=1.0, hour="2026-12-09 14", meter_w=2700.0)
    assert probe.running is True
    assert probe.situation == "heating"
    assert probe.values["outdoor"] == 2.5
    assert probe.values["flow"] == 28.4
    assert probe.values["return_target"] == 26.2
    assert probe.values["regenerative"] == 58.3
    assert probe.heat_w == 570
    assert probe.meter_w == 2700
    assert probe.flange_heater is False
    assert probe.modes["smart_grid"] == device.value("smart_grid") is not None
    assert probe.values["parallel_shift"] == device.value("parallel_shift")
    assert probe.values["curve_end"] == device.value("heating_curve_end")
    assert probe.measures()["spread"] == 3.0


# --------------------------------------------------------------------------- in Home Assistant


# Feste Uhrzeit am Vormittag: Die 31 Minuten im Test dürfen nicht über Mitternacht laufen.
@pytest.mark.freeze_time("2026-12-10 10:00:00+00:00")
async def test_sensoren_aus_dem_protokoll(hass, loaded, wpm, freezer, hass_storage) -> None:
    from datetime import timedelta

    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    from custom_components.dimplex_wpm.const import DOMAIN

    async def runden(n: int) -> None:
        for _ in range(n):
            freezer.tick(timedelta(seconds=30))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    state = hass.states.get("sensor.warmepumpe_spreizung")
    assert state.state == "3.0"
    assert state.attributes["unit_of_measurement"] == "K"
    assert hass.states.get("sensor.warmepumpe_rucklaufabweichung").state == "-0.8"
    assert hass.states.get("sensor.warmepumpe_rucklaufabweichung").attributes["hysteresis"] == 2.0
    assert hass.states.get("sensor.warmepumpe_verdichterstarts_heute").state == "0"
    # Verdichter 10 min aus, 20 min an (mit 2 min Abtauen), dann wieder aus
    wpm.load_raw({"holding": {103: 0}, "coil": {41: False}})
    await runden(20)
    wpm.load_raw({"holding": {103: 2}, "coil": {41: True}})
    await runden(36)
    wpm.load_raw({"holding": {103: 10}})
    await runden(4)
    wpm.load_raw({"holding": {103: 0}, "coil": {41: False}})
    await runden(2)
    starts = hass.states.get("sensor.warmepumpe_verdichterstarts_heute")
    assert starts.state == "1"
    # Der Lauf beim Einrichten (Beginn unbekannt) zählt zur Laufzeit, aber nicht als Start
    assert starts.attributes["minutes_per_start"] == 20.5
    assert hass.states.get("sensor.warmepumpe_abtauungen_heute").state == "1"
    lauf = hass.states.get("sensor.warmepumpe_letzte_laufzeit")
    assert lauf.state == "20.0"
    assert lauf.attributes["mode"] == "heating"
    # Das Ende des Laufs beim Einrichten war zu sehen, also ist die Pause davor bekannt
    assert hass.states.get("sensor.warmepumpe_letzte_pause").state == "10.0"
    wpm.load_raw({"holding": {103: 2}, "coil": {41: True}})
    await runden(1)
    assert hass.states.get("sensor.warmepumpe_letzte_pause").state == "1.0"

    # Änderung über Home Assistant landet mit Quelle im Protokoll und wird gespeichert
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": "number.warmepumpe_heizkreis_1_hysterese", "value": 1.5},
        blocking=True,
    )
    log = loaded.runtime_data.operation.log
    assert log.changes[-1][1:] == ["heating_hysteresis", 2.0, 1.5, "ha"]
    assert await hass.config_entries.async_unload(loaded.entry_id)
    stored = hass_storage[f"{DOMAIN}.{loaded.entry_id}.operation"]["data"]
    assert stored["changes"][-1][1] == "heating_hysteresis"
    assert [c["partial"] for c in stored["cycles"]] == [True, False]


def test_zirkulation_laufzeit_starts_strom_und_abkuehlung() -> None:
    """Pause mit 20 min Zirkulation: Starts, Laufzeit, Strom, Abkühlung je Zustand."""
    log = OperationLog()
    now = BEGINN
    ww = 50.0
    # 60 min ohne Laden: 20 min aus (−0,5 K/h), 20 min an (−3 K/h), 20 min aus
    for minute in range(0, 60 * 2):
        t = now + minute * STEP
        an = 40 <= minute < 80
        log.add(
            Sample(
                time=t,
                hour=stunde(t),
                running=False,
                situation="off",
                values={**PAUSE, "hot_water": round(ww, 3)},
                circulation=an,
                circulation_w=25.0 if an else 0.0,
            )
        )
        ww -= (3.0 if an else 0.5) * STEP / 3600
    day = log.days[stunde(BEGINN)[:10]]
    assert day.switches["circulation"] == 1
    assert round(day.on["circulation"] / 60) == 20
    assert round(day.energy["circulation"], 4) == round(25 * 20 / 60 / 1000, 4)
    assert day.cooling(True) == 3.0
    assert day.cooling(False) == 0.5
    # Speichern und Laden behält die Starts
    assert OperationLog.from_dict(log.as_dict()).days[stunde(BEGINN)[:10]].switches == {
        "circulation": 1
    }


def test_zirkulation_zaehlt_nicht_beim_laden() -> None:
    log, _ = abspielen(
        [
            (10, "off", False, {**PAUSE, "circulation": False}),
            (10, "hot_water", True, {**WARMWASSER, "circulation": True}),
        ]
    )
    day = log.days[stunde(BEGINN)[:10]]
    assert day.cooling(True) is None
    assert day.cooling(False) == 0.0
    assert day.switches == {"circulation": 1}


def test_ohne_schalter_keine_zirkulation() -> None:
    log, _ = tag()
    day = next(iter(log.days.values()))
    assert day.switches == {}
    assert "circulation" not in day.on
    assert day.cooling(True) is None and day.cooling(False) is None


def test_smart_grid_und_heizkurve_je_tag() -> None:
    log, _ = abspielen(
        [
            (
                60,
                "heating",
                True,
                {**HEIZEN, "parallel_shift": 0.0, "modes": {"smart_grid": "normal"}},
            ),
            (
                30,
                "heating",
                True,
                {**HEIZEN, "parallel_shift": 2.0, "modes": {"smart_grid": "boost"}},
            ),
        ]
    )
    day = log.days[stunde(BEGINN)[:10]]
    # die letzte Runde zählt erst mit der nächsten
    assert day.mode_hours("smart_grid") == {"normal": 1.0, "boost": 0.49}
    assert round(day.mean("parallel_shift") or 0, 2) == round(2.0 * 29.5 / 89.5, 2)
    assert OperationLog.from_dict(log.as_dict()).days[stunde(BEGINN)[:10]].mode_hours(
        "smart_grid"
    ) == {"normal": 1.0, "boost": 0.49}
