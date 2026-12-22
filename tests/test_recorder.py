"""Mitschnitt der Ein- und Ausgänge: Anteile je Lage, Schaltvorgänge, Speichern."""

from __future__ import annotations

from modbus_connection import ModbusExceptionError
from modbus_connection.mock import MockModbusConnection

from custom_components.dimplex_wpm.wpm import WpmDevice
from custom_components.dimplex_wpm.wpm.analysis import used_coils
from custom_components.dimplex_wpm.wpm.device import plan_blocks
from custom_components.dimplex_wpm.wpm.points import POINTS
from custom_components.dimplex_wpm.wpm.recorder import (
    CONTEXT,
    MAX_EVENTS,
    RECORDED_BITS,
    BitRecorder,
    context_of,
    ranges,
    situation,
    situation_of,
)

from . import sample

STEP = 30.0
VERDICHTER, VENTILATOR, M13, M18, M16 = 41, 43, 45, 46, 49
UNBEKANNT = 70
"""Ein Bit ohne Datenpunkt, das nur beim Abtauen schaltet (so etwa das 4-Wege-Ventil)."""


def abspielen(
    tag: list[tuple[float, str, frozenset[int]]],
    rec: BitRecorder | None = None,
    start: float = 1_765_270_000.0,
    extra: dict[str, set[int]] | None = None,
) -> BitRecorder:
    """Spielt Leserunden im Abstand von 30 s ab; ``extra`` schaltet je Lage weitere Bits."""
    rec = rec or BitRecorder()
    now = start
    alle = {a for _, _, an in tag for a in an} | {a for an in (extra or {}).values() for a in an}
    for minuten, lage, an in tag:
        jetzt_an = set(an) | (extra or {}).get(lage, set())
        for _ in range(round(minuten * 60 / STEP)):
            rec.add(now, {a: a in jetzt_an for a in alle | {1}}, lage)
            now += STEP
    return rec


def tag_wie_am_9_dezember() -> BitRecorder:
    """Der Tag aus dem Logbuch, dazu ein unbekanntes Bit, das nur beim Abtauen an ist."""
    return abspielen(sample.DAY_9_DECEMBER, extra={"defrost": {UNBEKANNT}})


def test_anteile_je_lage_wie_an_der_anlage() -> None:
    rec = tag_wie_am_9_dezember()
    bits = {s.address: s for s in rec.summary()}
    assert rec.seconds["defrost"] == 300
    assert rec.seconds["hot_water"] == 28 * 60
    # Verdichter läuft auch beim Abtauen, der Ventilator steht dann
    assert bits[VERDICHTER].shares["defrost"] == 1
    assert bits[VENTILATOR].shares["defrost"] == 0
    assert bits[VENTILATOR].shares["heating"] == 1
    # Warmwasserpumpe nur bei Warmwasser
    assert bits[M18].shares["hot_water"] == 1
    assert bits[M18].shares["heating"] == 0
    # Heizungspumpe: im Heizbetrieb auch in Pausen und bei Sperre Regenerativ, bei Warmwasser aus
    assert bits[M13].shares["off"] == 1
    assert bits[M13].shares["locked_regenerative"] == 1
    assert bits[M13].shares["hot_water"] == 0
    # Erzeugerkreispumpe: bei jeder Heizanforderung, bei Warmwasser aus
    assert bits[M16].shares["locked_regenerative"] == 1
    assert bits[M16].shares["off"] == 0
    assert bits[M16].shares["hot_water"] == 0
    # Das unbekannte Bit gehört zum Abtauen
    assert bits[UNBEKANNT].shares == {
        "off": 0,
        "locked_pump_prerun": 0,
        "heating": 0,
        "flow_monitoring": 0,
        "defrost": 1,
        "hot_water": 0,
        "locked_regenerative": 0,
    }
    assert bits[UNBEKANNT].switches == 2
    assert 1 not in bits
    assert rec.always_off() == [1]


def test_zeitleiste_mit_lage_und_schaltvorgaengen() -> None:
    rec = tag_wie_am_9_dezember()
    lagen = [e[1] for e in rec.events if len(e) == 2]
    assert lagen[:5] == ["off", "locked_pump_prerun", "heating", "flow_monitoring", "defrost"]
    schalten = [(e[1], e[2]) for e in rec.events if len(e) == 3]
    assert (UNBEKANNT, 1) in schalten and (UNBEKANNT, 0) in schalten
    assert schalten.count((M18, 1)) == 1


def test_zuordnung_nach_dem_mitschnitt_vom_11_dezember() -> None:
    rec = abspielen(sample.DAY_11_DECEMBER)
    bits = {s.address: s for s in rec.summary()}
    used = used_coils(POINTS)
    # 4-Wege-Ventil: bei jeder Abtauung, sonst nur kurz davor und danach
    assert used[54] == "four_way_valve"
    assert bits[54].shares["defrost"] == 1
    assert bits[54].shares["off"] == 0
    # 55 nur bei der langen Abtauung
    assert used[55] == "nozzle_ring_heater"
    assert used[52] == "mixer_m22_open"
    assert used[53] == "mixer_m22_close"
    assert round(bits[55].shares["defrost"], 2) == 0.75
    assert set(bits[55].shares.values()) == {0, bits[55].shares["defrost"]}
    # Zirkulationspumpe nur in der Pause, eine halbe Stunde
    assert used[58] == "circulation_pump_m24"
    assert bits[58].on_seconds == 30 * 60
    assert bits[58].switches == 2
    # Mischer Regenerativ: zu außer bei Sperre Regenerativ, auf zu deren Beginn
    assert used[73] == "mixer_m27_close"
    assert used[74] == "mixer_m27_open"
    assert bits[73].shares["locked_regenerative"] == 0
    assert bits[73].shares["hot_water"] == 1
    assert bits[74].on_seconds == 60
    # Heizungspumpen: alle drei gleich, bei Warmwasser aus
    shares = {a: bits[a].shares for a in (45, 51, 59)}
    assert shares[45] == shares[51] == shares[59]
    assert shares[45]["hot_water"] == 0.02
    assert shares[45]["off"] == 1


def test_werte_zu_jedem_wechsel() -> None:
    rec = BitRecorder()
    werte = [5.2, 33.1, 27.2, 28.1, 47.9, 29.7, 2140]
    rec.add(1000.0, {41: False}, "off", werte)
    rec.add(1030.0, {41: False}, "off", werte)
    rec.add(1060.0, {41: True}, "heating", werte)
    # Nur Runden mit einem Wechsel: die erste (Lage) und die dritte (Lage und Bit)
    assert rec.context == [[1000, *werte], [1060, *werte]]
    again = BitRecorder.from_dict(rec.as_dict())
    assert again.context == rec.context
    rec.reset()
    assert rec.context == []


def test_alte_werte_fallen_mit_den_schaltvorgaengen_weg() -> None:
    rec = BitRecorder()
    for i in range(MAX_EVENTS + 50):
        rec.add(float(i * 30), {41: i % 2 == 0}, "heating", [float(i)])
    assert len(rec.events) == MAX_EVENTS
    assert rec.context[0][0] == rec.events[0][0]


async def test_werte_aus_dem_geraet() -> None:
    unit = MockModbusConnection().for_unit(1)
    sample.load(unit)
    device = WpmDevice(unit)
    await device.async_update(slow=True)
    werte = context_of(device, 2140.4)
    assert len(werte) == len(CONTEXT) + 1
    assert werte[0] == device.value("outdoor_temperature")
    assert werte[-1] == 2140
    assert context_of(device)[-1] is None


def test_luecke_zaehlt_nicht() -> None:
    rec = BitRecorder()
    rec.add(1000.0, {41: True}, "heating")
    rec.add(1030.0, {41: True}, "heating")
    rec.add(1630.0, {41: True}, "heating")  # 10 Minuten nichts gelesen
    assert rec.seconds == {"heating": 30.0}


def test_unbekannte_lage_zaehlt_nicht() -> None:
    rec = BitRecorder()
    rec.add(1000.0, {41: True}, None)
    rec.add(1030.0, {41: True}, "heating")
    rec.add(1060.0, {41: True}, "heating")
    assert rec.seconds == {"heating": 30.0}


def test_speichern_und_laden() -> None:
    rec = tag_wie_am_9_dezember()
    again = BitRecorder.from_dict(rec.as_dict())
    assert [s.as_dict() for s in again.summary()] == [s.as_dict() for s in rec.summary()]
    assert again.events == rec.events
    assert again.situation == "off"
    assert BitRecorder.from_dict(None).summary() == []
    assert BitRecorder.from_dict({"seconds": "kaputt"}).summary() == []


def test_von_vorn_beginnen() -> None:
    rec = tag_wie_am_9_dezember()
    rec.reset()
    # Übrig bleibt nur, was gerade an ist, ohne Zeit und Schaltvorgänge
    assert [(s.address, s.on_seconds, s.switches) for s in rec.summary()] == [(M13, 0, 0)]
    assert rec.events == []
    assert rec.since == rec.time
    rec.add(rec.time + 30, {M13: True}, "off")
    assert rec.seconds == {"off": 30.0}


def test_alte_schaltvorgaenge_fallen_weg() -> None:
    rec = BitRecorder()
    for i in range(MAX_EVENTS + 50):
        rec.add(float(i * 30), {41: i % 2 == 0}, "heating")
    assert len(rec.events) == MAX_EVENTS
    assert rec.switches[41] == MAX_EVENTS + 49


def test_lage() -> None:
    assert situation("heating", "none") == "heating"
    assert situation("locked", "regenerative") == "locked_regenerative"
    assert situation("locked", "none") == "locked"
    assert situation(7, None) == "status_7"
    assert situation(None, "none") is None


def test_bereiche() -> None:
    assert ranges([1, 2, 3, 5, 7, 8]) == "1–3, 5, 7–8"
    assert ranges([]) == ""


def test_bloecke_ueberbruecken_keine_abgelehnte_adresse() -> None:
    assert plan_blocks([1, 2, 3, 5]) == [(1, 5)]
    assert plan_blocks([1, 2, 3, 5], avoid={4}) == [(1, 3), (5, 1)]


async def test_geraet_liest_alle_bits_und_lage() -> None:
    unit = MockModbusConnection().for_unit(1)
    sample.load(unit)
    device = WpmDevice(unit, extra_coils=RECORDED_BITS)
    await device.async_update()
    assert set(RECORDED_BITS) <= set(device.coils)
    assert situation_of(device) == "heating"
    unit.load_raw({"holding": {103: 30, 104: 14}})
    await device.async_update(slow=False)
    assert situation_of(device) == "locked_regenerative"
    unit.load_raw({"holding": {103: 99}})
    await device.async_update(slow=False)
    assert situation_of(device) == "status_99"


async def test_abgelehntes_bit_nur_einmal_einzeln_gelesen() -> None:
    unit = MockModbusConnection().for_unit(1)
    sample.load(unit)
    unit.fail_read(100, ModbusExceptionError(2), register_type="coil")
    device = WpmDevice(unit, extra_coils=RECORDED_BITS)
    result = await device.async_update(slow=False)
    assert 100 in result.rejected
    unit.read_events.clear()
    result = await device.async_update(slow=False)
    coils = [(e.address, e.count) for e in unit.read_events if e.register_type == "coil"]
    assert all(not start <= 100 < start + count for start, count in coils)
    assert len(coils) == 5
    assert result.rejected == ()
