"""Schnittstelle zum Panel: Info, Fühlersuche, Vorher/Nachher, Adresse ändern."""

from __future__ import annotations

import time

from homeassistant.core import HomeAssistant
from modbus_connection.mock import MockModbusUnit
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dimplex_wpm.const import CONF_OVERRIDES


async def test_info(hass: HomeAssistant, loaded: MockConfigEntry, hass_ws_client) -> None:
    loaded.runtime_data.device.running_since = time.monotonic() - 1800
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "dimplex_wpm/info"})
    msg = await client.receive_json()
    assert msg["success"]
    info = msg["result"]
    assert info["software"] == "M3.11"
    assert info["write_block"] is None
    points = {p["key"]: p for p in info["points"]}
    assert points["outdoor_temperature"]["entity_id"] == "sensor.warmepumpe_aussentemperatur"
    assert points["smart_grid"]["entity_id"] == "select.warmepumpe_smart_grid"
    assert points["regenerative_temperature"]["verified"] is True
    assert points["regenerative_temperature"]["address"] == 25
    assert points["heating_power"]["value"] == 570
    assert {f["code"] for f in info["findings"]} >= {"cop_implausible"}


async def test_abgleich_mit_stromzaehler(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_ws_client
) -> None:
    from custom_components.dimplex_wpm.const import CONF_METER_ENERGY, CONF_METER_POWER

    loaded.runtime_data.device.running_since = time.monotonic() - 1800
    hass.states.async_set("sensor.wp_leistung", "7600")
    hass.config_entries.async_update_entry(
        loaded,
        options={CONF_METER_ENERGY: "sensor.wp_zaehler", CONF_METER_POWER: "sensor.wp_leistung"},
    )
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "dimplex_wpm/info"})
    info = (await client.receive_json())["result"]
    assert info["meter"]["energy"] == "sensor.wp_zaehler"
    assert info["meter"]["power_value"] == 7600
    assert info["meter"]["check"]["code"] == "electrical_factor"
    assert "electrical_factor" in {f["code"] for f in info["findings"]}
    # Leistung passt zum Faktor: bestätigt, keine Auffälligkeit
    hass.states.async_set("sensor.wp_leistung", "830")
    await client.send_json_auto_id({"type": "dimplex_wpm/info"})
    info = (await client.receive_json())["result"]
    assert info["meter"]["check"]["code"] == "electrical_confirmed"
    assert "electrical_factor" not in {f["code"] for f in info["findings"]}


async def test_fuehlersuche_und_zuordnen(
    hass: HomeAssistant, loaded: MockConfigEntry, wpm: MockModbusUnit, hass_ws_client
) -> None:
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "dimplex_wpm/search", "target": 58})
    msg = await client.receive_json()
    first = msg["result"]["candidates"]
    assert {c["address"] for c in first} == {25, 150, 201}
    wpm.load_raw({"holding": {25: 591, 150: 600}})
    await client.send_json_auto_id(
        {
            "type": "dimplex_wpm/search",
            "target": 59,
            "previous": [[c["address"], c["scale"]] for c in first],
        }
    )
    msg = await client.receive_json()
    assert [c["address"] for c in msg["result"]["candidates"]] == [25]

    await client.send_json_auto_id(
        {"type": "dimplex_wpm/set_override", "key": "regenerative_temperature", "address": 150}
    )
    msg = await client.receive_json()
    assert msg["success"], msg
    await hass.async_block_till_done()
    assert loaded.options[CONF_OVERRIDES] == {"regenerative_temperature": {"address": 150}}
    assert hass.states.get("sensor.warmepumpe_regenerativspeicher_temperatur").state == "60.0"

    # zurücksetzen
    await client.send_json_auto_id(
        {"type": "dimplex_wpm/set_override", "key": "regenerative_temperature", "address": None}
    )
    msg = await client.receive_json()
    await hass.async_block_till_done()
    assert loaded.options[CONF_OVERRIDES] == {}
    assert hass.states.get("sensor.warmepumpe_regenerativspeicher_temperatur").state == "59.1"


async def test_faktor_aendern(hass: HomeAssistant, loaded: MockConfigEntry, hass_ws_client) -> None:
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": "dimplex_wpm/set_override", "key": "electrical_power", "scale": 100}
    )
    msg = await client.receive_json()
    assert msg["success"]
    await hass.async_block_till_done()
    assert hass.states.get("sensor.warmepumpe_elektrische_leistung").state == "8000.0"


async def test_vorher_nachher(
    hass: HomeAssistant, loaded: MockConfigEntry, wpm: MockModbusUnit, hass_ws_client
) -> None:
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "dimplex_wpm/snapshot"})
    before = (await client.receive_json())["result"]["raw"]
    wpm.load_raw({"holding": {254: 52, 300: 1}})
    await client.send_json_auto_id({"type": "dimplex_wpm/compare", "before": before})
    result = (await client.receive_json())["result"]["changes"]
    assert result == [
        {"address": 254, "before": 50, "after": 52, "used_by": "hot_water_target"},
        {"address": 300, "before": 0, "after": 1, "used_by": None},
    ]


async def test_vorher_nachher_ausgaenge(
    hass: HomeAssistant, loaded: MockConfigEntry, wpm: MockModbusUnit, hass_ws_client
) -> None:
    """Auch die Ein- und Ausgänge lassen sich vergleichen, um sie dem Display zuzuordnen."""
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "dimplex_wpm/snapshot"})
    snap = (await client.receive_json())["result"]
    assert snap["coils"]["41"] is True
    assert snap["coils"]["90"] is False
    wpm.load_raw({"coil": {46: True, 59: False, 90: True}})
    await client.send_json_auto_id(
        {"type": "dimplex_wpm/compare", "before": snap["raw"], "before_coils": snap["coils"]}
    )
    result = (await client.receive_json())["result"]
    assert result["changes"] == []
    assert result["coil_changes"] == [
        {"address": 46, "before": False, "after": True, "used_by": "hot_water_pump_m18"},
        {"address": 59, "before": True, "after": False, "used_by": "heating_pump_m14"},
        {"address": 90, "before": False, "after": True, "used_by": None},
    ]


async def test_analyse_nur_fuer_admins(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_ws_client, hass_read_only_access_token
) -> None:
    client = await hass_ws_client(hass, hass_read_only_access_token)
    await client.send_json_auto_id({"type": "dimplex_wpm/search", "target": 58})
    msg = await client.receive_json()
    assert not msg["success"]
    assert msg["error"]["code"] == "unauthorized"


async def test_beispieldaten_fuer_die_vorschau(
    hass: HomeAssistant, loaded: MockConfigEntry, wpm: MockModbusUnit, hass_ws_client
) -> None:
    """Schreibt mit DIMPLEX_PREVIEW=1 die Antworten für dev/preview.html."""
    import json
    import os
    from pathlib import Path

    from custom_components.dimplex_wpm.const import CONF_SYSTEM_NOTES

    from . import sample
    from .test_export import _fill
    from .test_recorder import abspielen

    # Zweimal der Vormittag vom 11.12. im Mitschnitt, wie an der Anlage aufgenommen.
    recorder = loaded.runtime_data.recording.recorder
    abspielen(sample.DAY_11_DECEMBER * 2, recorder, recorder.time + 30)
    # Zwei Tage Betriebsprotokoll und eine Beschreibung der Anlage für den Reiter KI.
    hass.config_entries.async_update_entry(
        loaded, options={CONF_SYSTEM_NOTES: "Fußbodenheizung, 160 m², Baujahr 1998."}
    )
    await _fill(hass, loaded)
    client = await hass_ws_client(hass)

    async def ask(**msg):
        await client.send_json_auto_id(msg)
        reply = await client.receive_json()
        assert reply["success"], reply
        return reply["result"]

    data = {"info": await ask(type="dimplex_wpm/info")}
    assert {b["address"] for b in data["info"]["bits"]["bits"]} >= {41, 43, 46, 49, 54, 58, 73}
    first = await ask(type="dimplex_wpm/search", target=58.5)
    data["search"] = first
    snap = await ask(type="dimplex_wpm/snapshot")
    before = snap["raw"]
    wpm.load_raw({"holding": {25: 591, 252: 8, 2: 256}, "coil": {46: True, 59: False}})
    data["narrow"] = await ask(
        type="dimplex_wpm/search",
        target=59,
        previous=[[c["address"], c["scale"]] for c in first["candidates"]],
    )
    compared = await ask(type="dimplex_wpm/compare", before=before, before_coils=snap["coils"])
    data["changes"] = compared["changes"]
    data["coil_changes"] = compared["coil_changes"]
    data["export"] = await ask(type="dimplex_wpm/export")
    assert data["info"]["operation"]["days"]
    assert data["info"]["calculated"]["temperature_spread"] == "sensor.warmepumpe_spreizung"
    assert data["info"]["points"][0]["name"] == "Außentemperatur"
    assert data["info"]["flue_gas"] is None  # ohne Abgasfühler bleibt der Kamin wie bisher
    assert data["info"]["fireplace_status"] is None
    if os.environ.get("DIMPLEX_PREVIEW"):
        out = Path(__file__).parents[1] / "dev" / "preview-data.json"
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")


async def test_mitschnitt_im_panel_und_neu_beginnen(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_ws_client
) -> None:
    recorder = loaded.runtime_data.recording.recorder
    recorder.add(recorder.time + 30, {41: False, 46: True}, "hot_water")
    recorder.add(recorder.time + 60, {41: False, 46: True}, "hot_water")
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "dimplex_wpm/info"})
    bits = (await client.receive_json())["result"]["bits"]
    assert bits["seconds"] == {"heating": 30, "hot_water": 60}
    by_bit = {b["address"]: b for b in bits["bits"]}
    assert by_bit[41]["used_by"] == "compressor_1"
    assert by_bit[41]["shares"] == {"heating": 1.0, "hot_water": 0.0}
    assert by_bit[46]["switches"] == 1
    assert bits["events"] >= 3
    await client.send_json_auto_id({"type": "dimplex_wpm/bits_reset"})
    msg = await client.receive_json()
    assert msg["success"]
    assert msg["result"]["bits"]["seconds"] == {}
    assert msg["result"]["bits"]["events"] == 0
