"""Export für eine KI: Bericht ohne HA, Websocket für das Panel und die Aktion mit Antwort."""

from __future__ import annotations

from datetime import date, timedelta
import os
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dimplex_wpm.const import (
    CONF_CIRCULATION_POWER,
    CONF_CIRCULATION_SWITCH,
    CONF_METER_POWER,
    CONF_ROOM_SENSORS,
    CONF_SYSTEM_NOTES,
    DOMAIN,
)
from custom_components.dimplex_wpm.wpm.operation import OperationLog
from custom_components.dimplex_wpm.wpm.report import num

from .test_operation import HEIZEN, PAUSE, WARMWASSER, abspielen

KALT = {**HEIZEN, "outdoor": -3.5, "return_target": 34.0, "flow": 38.5, "return": 33.0}


def zwei_tage(start: float) -> OperationLog:
    """Zwei Tage mit Takten bei 2,5 °C und längeren Läufen bei −3,5 °C, dazu Warmwasser."""
    tag = [
        (25, "off", False, PAUSE),
        (1, "locked_pump_prerun", False, PAUSE),
        (12, "heating", True, HEIZEN),
        (3, "defrost", True, {**HEIZEN, "heat_w": -2000.0}),
        (6, "heating", True, HEIZEN),
        (20, "locked_regenerative", False, {**PAUSE, "regenerative": 61.0}),
        (30, "hot_water", True, WARMWASSER),
        (40, "heating", True, KALT),
        (3, "off", False, PAUSE),
    ]
    raum = {"rooms": {"sensor.wohnzimmer": 21.4}, "modes": {"smart_grid": "normal"}}
    log, _ = abspielen(
        [
            (
                m,
                lage,
                an,
                {
                    **w,
                    **raum,
                    **({"modes": {"smart_grid": "boost"}} if lage == "hot_water" else {}),
                },
            )
            for m, lage, an, w in tag * 12 * 2
        ],
        start=start,
    )
    return log


async def _fill(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    coordinator = entry.runtime_data
    # 56 Stunden, die mit der letzten Lesung enden
    log = zwei_tage(coordinator.operation.log.last_time - 56 * 3600)
    log.settings["heating_hysteresis"] = 2.0
    log.note_write(log.last_time - 3600, "heating_hysteresis", 1.5)
    log.changes.insert(0, [log.last_time - 7200, "smart_grid", "normal", "boost", "wpm"])
    coordinator.operation.log = log
    ledger = coordinator.efficiency.ledger
    heute = date.fromisoformat(log.today)
    for n, (heat, counter) in enumerate(((180, 52), (150, 44), (60, 17))):
        ledger.days[(heute - timedelta(days=2 - n)).isoformat()] = {
            "heat": heat,
            "counter": counter,
        }


@pytest.fixture
async def gefuellt(hass: HomeAssistant, loaded: MockConfigEntry) -> MockConfigEntry:
    hass.states.async_set(
        "sensor.wohnzimmer",
        "21.4",
        {"friendly_name": "Wohnzimmer", "unit_of_measurement": "°C", "device_class": "temperature"},
    )
    hass.states.async_set("sensor.wp_leistung", "2750", {"unit_of_measurement": "W"})
    hass.states.async_set("switch.zirkulation", "on", {"friendly_name": "Zirkulationspumpe"})
    hass.states.async_set("sensor.zirkulation_leistung", "0.02", {"unit_of_measurement": "kW"})
    hass.config_entries.async_update_entry(
        loaded,
        options={
            CONF_SYSTEM_NOTES: "Fußbodenheizung im EG, Heizkörper im OG, 160 m², Baujahr 1998.",
            CONF_ROOM_SENSORS: ["sensor.wohnzimmer"],
            CONF_METER_POWER: "sensor.wp_leistung",
            CONF_CIRCULATION_SWITCH: "switch.zirkulation",
            CONF_CIRCULATION_POWER: "sensor.zirkulation_leistung",
        },
    )
    await _fill(hass, loaded)
    return loaded


def test_zahlen_mit_komma() -> None:
    assert num(2.25, 1) == "2,2" or num(2.25, 1) == "2,3"
    assert num(-0.04, 1) == "0,0"
    assert num(-3.5, 1, "°C") == "-3,5 °C"
    assert num(None) == "–"


async def test_export_ueber_das_panel(
    hass: HomeAssistant, gefuellt: MockConfigEntry, hass_ws_client
) -> None:
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "dimplex_wpm/export"})
    msg = await client.receive_json()
    assert msg["success"], msg
    result = msg["result"]
    md = result["markdown"]
    assert result["filename"].startswith("waermepumpe-") and result["filename"].endswith(".md")
    summary = result["summary"]
    assert summary["cycles"] >= 40
    assert summary["changes"] == 2
    assert summary["notes"] is True and summary["rooms"] == 1 and summary["meter"] is True
    # Auftrag, Anlage, Einstellungen mit Bereichen und alle Abschnitte
    for heading in (
        "## Auftrag an dich",
        "## Anlage",
        "## So regelt der WPM",
        "## Einstellungen (über Home Assistant änderbar)",
        "## Jetzt",
        "## Arbeitszahl",
        "## Betrieb je Tag",
        "## Temperaturen und Energie je Tag",
        "### Räume je Tag (Ø °C)",
        "## Betrieb nach Außentemperatur",
        "## Stundenwerte",
        "## Verdichterläufe",
        "## Änderungen an Einstellungen",
        "## Auffälligkeiten",
        "## Datenqualität",
    ):
        assert heading in md, heading
    assert "Fußbodenheizung im EG" in md
    assert "Wohnzimmer 21,4 °C" in md
    assert "| Heizkreis 1 Hysterese | `heating_hysteresis` | 2,0 K | 0,5 bis 5,0 K | 0,1 |" in md
    assert "Normalbetrieb (gelb) (`normal`)" in md
    assert "| Spreizung (Vorlauf − Rücklauf) | 3,0 K | gerechnet |" in md
    assert "| Lage | Heizen | Status |" in md
    assert "| WW 30, Heizen" in md or ", WW 30" in md
    assert "Leistung sensor.wp_leistung" in md
    # Klassen nach Außentemperatur: −4 bis −2 °C und 2 bis 4 °C
    assert "| -4 bis -2 °C |" in md
    assert "| 2 bis 4 °C |" in md
    # Änderungen mit Quelle
    assert "1,5 K → 2,0 K" in md or "2,0 K → 1,5 K" in md
    assert "Normalbetrieb (gelb) → Verstärkter Betrieb (grün) | am WPM oder unbekannt" in md
    assert "Home Assistant |" in md
    # Zeitanteile der Auswahl-Einstellungen und Smart Grid je Stunde
    assert "## Einstellungen je Tag" in md
    assert "Normalbetrieb (gelb) " in md and "Verstärkter Betrieb (grün) " in md
    assert "| Smart Grid |" in md
    assert "| N/V |" in md or "| V/N |" in md
    if os.environ.get("DIMPLEX_PREVIEW"):
        out = Path(__file__).parents[1] / "dev" / "export-beispiel.md"
        out.write_text(md)


async def test_aktion_liefert_markdown_und_daten(
    hass: HomeAssistant, gefuellt: MockConfigEntry
) -> None:
    response = await hass.services.async_call(
        DOMAIN, "export_for_ai", {}, blocking=True, return_response=True
    )
    assert response["markdown"].startswith("# Wärmepumpe")
    data = response["data"]
    assert data["settings"]["heating_hysteresis"]["min"] == 0.5
    assert data["settings"]["smart_grid"]["options"][0] == "hardware_input"
    assert data["derived"]["temperature_spread"] == 3.0
    tage = {t["day"]: t for t in data["days"]}
    heute = gefuellt.runtime_data.operation.log.today
    gestern = (date.fromisoformat(heute) - timedelta(days=1)).isoformat()
    assert tage[gestern]["starts"] > 10
    assert tage[gestern]["spread_heating"] is not None
    assert tage[gestern]["performance_factor"] == round(150 / 44, 2)
    assert {b["outdoor_from"] for b in data["outdoor_bins"]} == {-4, 2}
    assert data["cycles"][-1]["mode"] in ("heating", "hot_water")
    assert data["rooms"] == {"sensor.wohnzimmer": "Wohnzimmer"}


async def test_aktion_ohne_geladene_waermepumpe(
    hass: HomeAssistant, loaded: MockConfigEntry
) -> None:
    assert await hass.config_entries.async_unload(loaded.entry_id)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "export_for_ai", {}, blocking=True, return_response=True
        )


async def test_zirkulation_im_export(
    hass: HomeAssistant, gefuellt: MockConfigEntry, hass_ws_client
) -> None:
    operation = gefuellt.runtime_data.operation
    assert operation.circulation() is True
    assert operation.circulation_w() == 20.0
    hass.states.async_set("switch.zirkulation", "unavailable")
    assert operation.circulation() is None
    hass.states.async_set("switch.zirkulation", "off", {"friendly_name": "Zirkulationspumpe"})
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "dimplex_wpm/export"})
    result = (await client.receive_json())["result"]
    md = result["markdown"]
    assert result["summary"]["circulation"] is True
    assert "| Zirkulationspumpe | geschaltet über „Zirkulationspumpe“ (switch.zirkulation)" in md
    assert "| Zirkulationspumpe (Schalter in Home Assistant) | aus | Home Assistant |" in md
    assert "## Zirkulation je Tag" in md
    assert "| Zirkulation min |" in md


async def test_ohne_zirkulation_kein_abschnitt(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_ws_client
) -> None:
    await _fill(hass, loaded)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "dimplex_wpm/export"})
    md = (await client.receive_json())["result"]["markdown"]
    assert "## Zirkulation je Tag" not in md
    assert "Zirkulation min" not in md
    assert "geschaltet über" not in md
