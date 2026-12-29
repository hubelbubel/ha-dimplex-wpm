"""Tests der Gerätebibliothek gegen den simulierten WPM (ohne Home Assistant)."""

from __future__ import annotations

from modbus_connection import ModbusExceptionError
from modbus_connection.mock import MockModbusConnection
import pytest

from custom_components.dimplex_wpm.wpm import POINTS, Override, WpmDevice, decode, encode
from custom_components.dimplex_wpm.wpm.analysis import (
    changes,
    find_candidates,
    findings,
    meter_power_check,
    narrow,
    used_addresses,
    write_block_reason,
)
from custom_components.dimplex_wpm.wpm.device import plan_blocks
from custom_components.dimplex_wpm.wpm.points import POINTS_BY_KEY

from . import sample


@pytest.fixture
def unit():
    conn = MockModbusConnection()
    u = conn.for_unit(1)
    sample.load(u)
    return u


async def test_werte_wie_an_der_anlage(unit) -> None:
    device = WpmDevice(unit)
    await device.async_update()
    assert device.value("outdoor_temperature") == 2.5
    assert device.value("flow_temperature") == 28.4
    assert device.value("hot_water_temperature") == 50.4
    assert device.value("status") == "heating"
    assert device.value("operating_mode") == "winter"
    assert device.value("smart_grid") == "hardware_input"
    assert device.value("software") == "M3.11"
    assert device.software_supported is True
    assert device.value("heat_energy_heating") == 25198
    assert device.value("heat_energy_hot_water") == 6030
    assert device.value("runtime_compressor_1") == 5295
    assert device.value("compressor_1") is True
    assert device.value("parallel_shift") == 0
    assert device.value("heating_hysteresis") == 2.0
    # Faktor 10: Rohwert 57 → 570 W
    assert device.value("heating_power") == 570
    assert device.value("electrical_power") == 800


async def test_schnelle_runde_ohne_einstellungen(unit) -> None:
    device = WpmDevice(unit)
    await device.async_update(slow=False)
    assert device.value("outdoor_temperature") == 2.5
    assert device.value("hot_water_target") is None
    assert device.value("software") is None


def test_bloecke_fassen_zusammen() -> None:
    assert plan_blocks([1, 2, 3, 5, 10, 53, 58]) == [(1, 10), (53, 6)]
    assert plan_blocks(range(1, 40)) == [(1, 32), (33, 7)]
    assert plan_blocks([]) == []


async def test_rueckfall_bei_abgelehntem_block(unit) -> None:
    unit.fail_read(7, ModbusExceptionError(2))
    device = WpmDevice(unit)
    result = await device.async_update(slow=False)
    assert 7 in result.rejected
    assert device.value("outdoor_temperature") == 2.5
    assert device.value("flow_temperature") == 28.4
    # beim nächsten Mal wird die abgelehnte Adresse ausgelassen
    holding, _ = device.addresses(slow=False)
    assert 7 not in holding


async def test_aenderung_von_adresse_und_faktor(unit) -> None:
    device = WpmDevice(unit, {"regenerative_temperature": Override(address=150)})
    await device.async_update()
    assert device.value("regenerative_temperature") == 58.4
    device.overrides["electrical_power"] = Override(scale=100.0)
    assert device.value("electrical_power") == 8000


async def test_schreiben_rechnet_um_und_prueft_bereich(unit) -> None:
    device = WpmDevice(unit)
    written: list[tuple[int, int]] = []
    unit.on_write(lambda event: written.append((event.address, event.values[0])))
    assert await device.async_write("parallel_shift", -2) == 17
    assert await device.async_write("heating_hysteresis", 1.5) == 15
    assert await device.async_write("smart_grid", "boost") == 11
    assert written == [(243, 17), (47, 15), (374, 11)]
    with pytest.raises(ValueError):
        await device.async_write("hot_water_target", 75)
    with pytest.raises(ValueError):
        await device.async_write("outdoor_temperature", 3)


def test_decode_encode_rundlauf() -> None:
    for point in POINTS:
        if not point.writable or point.kind != "number":
            continue
        for value in (point.minimum, point.maximum):
            assert decode(point, [encode(point, value)]) == pytest.approx(value)


def test_unbekannter_code_bleibt_none() -> None:
    assert decode(POINTS_BY_KEY["status"], [99]) is None
    assert decode(POINTS_BY_KEY["outdoor_temperature"], [0xFFF6]) == -1.0


async def test_fuehlersuche_findet_den_speicher(unit) -> None:
    device = WpmDevice(unit)
    raw = await device.async_scan(1, 400)
    used = used_addresses(device.points)
    first = find_candidates(raw, 58.0, used=used)
    assert {(c.address, c.scale) for c in first} == {(25, 0.1), (150, 0.1), (201, 1.0)}
    assert first[0].address == 201  # 58 genau, Faktor 1
    # zweite Messung: Speicher 59,1 °C → nur Adresse 25 bleibt
    unit.load_raw({"holding": {25: 591}})
    second = find_candidates(await device.async_scan(1, 400), 59.0, used=used)
    assert [c.address for c in narrow(first, second)] == [25]


async def test_fuehlersuche_mit_abgelehnten_registern(unit) -> None:
    unit.fail_read(30, ModbusExceptionError(2))
    raw = await WpmDevice(unit).async_scan(1, 50, block=25)
    assert 30 not in raw
    assert raw[25] == 583


def test_vorher_nachher() -> None:
    assert [c.address for c in changes({1: 5, 2: 7, 3: 1}, {1: 5, 2: 8, 4: 2}, {2: "x"})] == [2]


async def test_auffaelligkeiten_an_der_anlage(unit) -> None:
    device = WpmDevice(unit)
    await device.async_update()
    values = {p.key: device.value(p.key) for p in device.points}
    raw = {p.key: device.raw(p.key) for p in device.points}
    codes = {
        (f.code, f.key) for f in findings(device.points, values, raw, software=device.software)
    }
    assert ("zero", "regenerative_temperature") not in codes  # Register 25 bestätigt
    assert ("zero", "source_inlet_temperature") not in codes  # bekannt leer, anfangs aus
    # Bedeutung der Register ist bekannt (gerechneter Strom), also keine Schätzung mehr
    assert ("environmental_like_electric", "environmental_energy") not in codes
    # Bit 60 ist dauernd an, die Meldung dazu half niemandem
    assert "cooling_pump_m17" not in {key for _, key in codes}
    # Verdichter gerade erst gestartet: Leistungszahl wird noch nicht geprüft
    assert ("cop_implausible", "heating_power") not in codes
    # Nach 30 min Lauf: 570 W / 800 W = 0,7 → unplausibel (Rohwerte des ersten Auslesens)
    codes = {
        (f.code, f.key)
        for f in findings(device.points, values, raw, software=device.software, run_min=30)
    }
    assert ("cop_implausible", "heating_power") in codes
    # Mit Stromklemme zählt deren Leistung: 570 W / 190 W = 3 → plausibel, aber unter 300 W
    # wird nicht geprüft; 570 W / 2.800 W = 0,2 → unplausibel
    measured = findings(
        device.points, values, raw, software=device.software, run_min=30, meter_w=2800
    )
    assert [f.data for f in measured if f.code == "cop_implausible"] == [
        {"cop": 0.2, "measured": True}
    ]


async def test_rechenwerte_bei_stehendem_verdichter(unit) -> None:
    """Heizleistung und Strom des WPM fallen im Stillstand nicht auf 0; die Werte schon."""
    unit.load_raw({"coil": {41: False}})
    device = WpmDevice(unit)
    await device.async_update()
    assert device.raw("heating_power") == [57]
    assert device.raw("electrical_power") == [80]
    assert device.value("heating_power") == 0.0
    assert device.value("electrical_power") == 0.0
    assert device.run_minutes() is None
    values = {p.key: device.value(p.key) for p in device.points}
    raw = {p.key: device.raw(p.key) for p in device.points}
    codes = {
        f.code for f in findings(device.points, values, raw, software=device.software, run_min=30)
    }
    assert "cop_implausible" not in codes
    assert "power_without_compressor" not in codes
    # Verdichter startet: Laufzeit zählt ab jetzt
    unit.load_raw({"coil": {41: True}})
    await device.async_update()
    assert device.value("electrical_power") == 800.0
    assert device.run_minutes() is not None and device.run_minutes() < 1


def test_schreibsperre() -> None:
    assert write_block_reason({"outdoor_temperature": 2.5}, "M3.11") is None
    assert write_block_reason({"outdoor_temperature": 2.5}, None) == "software_unknown"
    assert write_block_reason({"outdoor_temperature": 2.5}, "H5.0") == "software_unsupported"
    assert write_block_reason({"outdoor_temperature": 654.3}, "M3.11") == "outdoor_implausible"


def test_registerliste_eindeutig() -> None:
    keys = [p.key for p in POINTS]
    assert len(keys) == len(set(keys))
    legacy = [i for p in POINTS for i in p.legacy]
    assert len(legacy) == len(set(legacy))
    for point in POINTS:
        if point.writable:
            assert point.space == "holding"
        if not point.verified:
            assert point.note


def test_abgleich_elektrische_leistung_mit_stromzaehler() -> None:
    # Rohwert 80: mit Faktor 10 → 800 W; Klemme misst 820 W → Faktor passt
    ok = meter_power_check(80, 10.0, 820.0, True, 30)
    assert ok is not None and ok.code == "electrical_confirmed"
    # Klemme misst 7.600 W → Faktor 100 passt besser (Abweichung 5 %)
    suggest = meter_power_check(80, 10.0, 7600.0, True, 30)
    assert suggest is not None and suggest.code == "electrical_factor"
    assert suggest.data == {
        "raw": 80,
        "meter": 7600,
        "scale": 10.0,
        "suggest": 100.0,
        "value": 800.0,
        "value_suggest": 8000.0,
    }
    # Klemme misst 1.600 W → kein Faktor passt
    unclear = meter_power_check(80, 10.0, 1600.0, True, 30)
    assert unclear is not None and unclear.code == "electrical_unclear"
    # Verdichter aus oder zu wenig Leistung → nichts sagen
    assert meter_power_check(80, 10.0, 820.0, False, 30) is None
    assert meter_power_check(80, 10.0, 150.0, True, 30) is None
    assert meter_power_check(None, 10.0, 820.0, True, 30) is None
    # Erst seit kurzem im Lauf: Register 377 springt vor der Klemme hoch → noch nicht vergleichen
    assert meter_power_check(80, 10.0, 7600.0, True, 2) is None
    assert meter_power_check(80, 10.0, 7600.0, True, None) is None


async def test_bits_lesen() -> None:
    """Alle Bits im Bereich, in Blöcken gelesen, für den Vergleich der Ausgänge."""
    unit = MockModbusConnection().for_unit(1)
    unit.load_raw({"coil": {41: True, 43: True}})
    coils = await WpmDevice(unit).async_scan_coils(1, 96, block=32)
    assert coils[41] is True and coils[43] is True and coils[42] is False
    assert sorted(coils) == list(range(1, 97))
