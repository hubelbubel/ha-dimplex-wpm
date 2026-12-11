"""Export für eine KI: Eingaben aus Home Assistant einsammeln und den Bericht bauen."""

from __future__ import annotations

from typing import Any

from homeassistant.const import ATTR_FRIENDLY_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util

from .const import (
    CONF_CIRCULATION_POWER,
    CONF_METER_ENERGY,
    CONF_METER_POWER,
    CONF_SYSTEM_NOTES,
    DOMAIN,
    VERSION,
)
from .coordinator import DimplexConfigEntry
from .helpers import platform_of
from .wpm.analysis import findings
from .wpm.operation import OperationLog
from .wpm.recorder import situation_of
from .wpm.report import PointInfo, ReportInput, bucket_row, build

EXPORT_LANGUAGE = "de"
"""Der Bericht ist deutsch, die Namen der Datenpunkte deshalb auch."""
PANEL_DAYS = 7
PERIODS = {"today": 1, "7": 7, "30": 30}


def operation_summary(log: OperationLog) -> dict[str, Any]:
    """Kurzfassung des Protokolls für das Panel: heute, die letzten Tage, letzter Lauf."""
    days = sorted(log.days)[-PANEL_DAYS:]
    last = log.last_cycle()
    return {
        "since": log.since,
        "today": log.today,
        "days": [{"day": k, **_panel_row(bucket_row(log.days[k]))} for k in days],
        "last_run": last,
        "last_pause": log.last_pause(),
        "running_minutes": log.running_minutes(),
        "counts": {
            "days": len(log.days),
            "hours": len(log.hours),
            "cycles": len(log.cycles),
            "changes": len(log.changes),
            "bins": len(log.bins),
        },
    }


def _panel_row(row: dict[str, Any]) -> dict[str, Any]:
    keys = (
        "starts",
        "run_hours",
        "minutes_per_start",
        "defrosts",
        "outdoor",
        "spread_heating",
        "spread_hot_water",
        "flow_heating",
        "return_target",
        "flange_heater_hours",
        "situation_hours",
    )
    return {k: row[k] for k in keys}


def _name(hass: HomeAssistant, entity_id: str) -> str:
    """Anzeigename mit Entitäts-ID, damit die KI beides kennt."""
    state = hass.states.get(entity_id)
    name = state.attributes.get(ATTR_FRIENDLY_NAME) if state else None
    return f"„{name}“ ({entity_id})" if name else entity_id


async def async_build_export(hass: HomeAssistant, entry: DimplexConfigEntry) -> dict[str, Any]:
    """Markdown, dieselben Zahlen als ``data``, Dateiname und Kennzahlen für das Panel."""
    coordinator = entry.runtime_data
    device = coordinator.device
    texts = await async_get_translations(hass, EXPORT_LANGUAGE, "entity", [DOMAIN])
    points: list[PointInfo] = []
    for point in device.points:
        prefix = f"component.{DOMAIN}.entity.{platform_of(point)}.{point.key}"
        options = dict.fromkeys(point.options.values()) if point.options else {}
        points.append(
            PointInfo(
                point=point,
                name=texts.get(f"{prefix}.name", point.key),
                value=device.value(point.key),
                state_names={o: texts.get(f"{prefix}.state.{o}", o) for o in options},
            )
        )
    efficiency = coordinator.efficiency
    operation = coordinator.operation
    heating = device.value("heat_energy_heating")
    hot_water = device.value("heat_energy_hot_water")
    heat_total = heating + hot_water if heating is not None and hot_water is not None else None
    cop_now, cop_source = efficiency.current(device)
    meter_w = efficiency.meter_w()
    values = {p.key: device.value(p.key) for p in device.points}
    raw = {p.key: device.raw(p.key) for p in device.points}
    rooms = {
        entity_id: str(state.attributes.get(ATTR_FRIENDLY_NAME) or entity_id)
        if (state := hass.states.get(entity_id))
        else entity_id
        for entity_id in operation.room_sensors
    }
    circulation = operation.circulation_switch
    circulation_power = entry.options.get(CONF_CIRCULATION_POWER)
    now = dt_util.now()
    report = ReportInput(
        created=now,
        tz=dt_util.get_default_time_zone(),
        version=VERSION,
        software=device.software,
        points=points,
        log=operation.log,
        ledger=efficiency.ledger,
        periods={key: efficiency.period(days) for key, days in PERIODS.items()},
        total=(heat_total, device.value("environmental_energy")),
        cop_now=cop_now,
        cop_source=cop_source,
        run_minutes=device.run_minutes(),
        situation=situation_of(device),
        meter_energy=entry.options.get(CONF_METER_ENERGY),
        meter_power=entry.options.get(CONF_METER_POWER),
        meter_w=meter_w,
        rooms=rooms,
        room_values=operation.rooms(),
        notes=entry.options.get(CONF_SYSTEM_NOTES),
        circulation=_name(hass, circulation) if circulation else None,
        circulation_on=operation.circulation(),
        circulation_power=_name(hass, circulation_power) if circulation_power else None,
        findings=findings(
            device.points,
            values,
            raw,
            software=device.software,
            meter_w=meter_w,
            run_min=device.run_minutes(),
        ),
        write_block=coordinator.data.write_block if coordinator.data else "software_unknown",
    )
    markdown, data = build(report)
    log = operation.log
    return {
        "markdown": markdown,
        "data": data,
        "filename": f"waermepumpe-{now:%Y-%m-%d-%H%M}.md",
        "summary": {
            **operation_summary(log)["counts"],
            "since": log.since,
            "notes": bool(report.notes),
            "rooms": len(rooms),
            "circulation": bool(circulation),
            "meter": bool(report.meter_energy or report.meter_power),
            "characters": len(markdown),
            "words": len(markdown.split()),
        },
    }
