"""Schnittstelle zwischen Panel und Integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_TYPE
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import async_get_translations
from modbus_connection import ModbusError
import probatio

from .const import (
    CONF_FIREPLACE_STATUS,
    CONF_FLUE_GAS,
    CONF_METER_ENERGY,
    CONF_METER_POWER,
    CONF_OVERRIDES,
    CONF_ROOM_SENSORS,
    CONF_SYSTEM_NOTES,
    CONF_UNIT_ID,
    DOMAIN,
    VERSION,
)
from .coordinator import DimplexConfigEntry
from .efficiency import POWER_TO_W, state_number
from .entity import unique_id
from .export import async_build_export, operation_summary
from .helpers import platform_of
from .migration import legacy_entries, yaml_active
from .sensor import CALCULATED_KEYS
from .wpm import POINTS_BY_KEY, Override
from .wpm.analysis import (
    Candidate,
    changes,
    find_candidates,
    findings,
    meter_power_check,
    narrow,
    used_addresses,
    used_coils,
)


@callback
def async_register(hass: HomeAssistant) -> None:
    for command in (
        ws_info,
        ws_search,
        ws_snapshot,
        ws_compare,
        ws_set_override,
        ws_bits_reset,
        ws_export,
    ):
        websocket_api.async_register_command(hass, command)


def _entry(hass: HomeAssistant, entry_id: str | None) -> DimplexConfigEntry | None:
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry_id in (None, entry.entry_id) and entry.state is ConfigEntryState.LOADED:
            return entry
    return None


async def _info(hass: HomeAssistant, entry: DimplexConfigEntry) -> dict[str, Any]:
    texts = await async_get_translations(hass, hass.config.language, "entity", [DOMAIN])
    coordinator = entry.runtime_data
    device = coordinator.device
    registry = er.async_get(hass)
    points = []
    values: dict[str, Any] = {}
    raw: dict[str, Any] = {}
    for point in device.points:
        base = POINTS_BY_KEY[point.key]
        values[point.key] = device.value(point.key)
        raw[point.key] = device.raw(point.key)
        platform = platform_of(point)
        prefix = f"component.{DOMAIN}.entity.{platform}.{point.key}"
        points.append(
            {
                "key": point.key,
                "name": texts.get(f"{prefix}.name", point.key),
                "platform": platform,
                "state_names": {
                    o: texts.get(f"{prefix}.state.{o}", o)
                    for o in dict.fromkeys(point.options.values())
                }
                if point.options
                else None,
                "entity_id": registry.async_get_entity_id(
                    platform, DOMAIN, unique_id(coordinator, point.key)
                ),
                "space": point.space,
                "kind": point.kind,
                "quantity": point.quantity,
                "address": point.address,
                "base_address": base.address,
                "scale": point.scale,
                "base_scale": base.scale,
                "words": point.words,
                "writable": point.writable,
                "verified": point.verified and point.key not in device.overrides,
                "note": point.note,
                "enabled_default": point.enabled_default,
                "options": list(dict.fromkeys(point.options.values())) if point.options else None,
                "min": point.minimum,
                "max": point.maximum,
                "step": point.step,
                "value": values[point.key],
                "raw": raw[point.key],
            }
        )
    snapshot = coordinator.data
    meter_energy = entry.options.get(CONF_METER_ENERGY)
    meter_power = entry.options.get(CONF_METER_POWER)
    meter_w = state_number(hass, meter_power, POWER_TO_W)
    electrical = device.point("electrical_power")
    raw_377 = device.raw("electrical_power")
    check = meter_power_check(
        raw_377[0] if isinstance(raw_377, list) else None,
        electrical.scale,
        meter_w,
        device.value("compressor_1"),
        device.run_minutes(),
    )
    problems = [
        f.as_dict()
        for f in findings(
            device.points,
            values,
            raw,
            software=device.software,
            meter_w=meter_w,
            run_min=device.run_minutes(),
        )
    ]
    cop_now, cop_source = coordinator.efficiency.current(device)
    if meter_energy:
        # Mit eigenem Stromzähler entscheidet der Tagesvergleich im Panel, nicht die Schätzung.
        problems = [f for f in problems if not f["code"].startswith("environmental_")]
    if check is not None and check.code != "electrical_confirmed":
        problems.append(check.as_dict())
    return {
        "version": VERSION,
        "entry_id": entry.entry_id,
        "connection": {
            "type": entry.data.get(CONF_TYPE),
            "host": entry.data.get(CONF_HOST),
            "port": entry.data.get(CONF_PORT),
            "unit_id": entry.data.get(CONF_UNIT_ID),
        },
        "software": device.software,
        "last_update_success": coordinator.last_update_success,
        "write_block": snapshot.write_block if snapshot else "software_unknown",
        "rejected": sorted(device.rejected_holding),
        "overrides": {k: v.as_dict() for k, v in device.overrides.items()},
        "points": points,
        "findings": problems,
        "meter": {
            "energy": meter_energy,
            "power": meter_power,
            "power_value": meter_w,
            "check": check.as_dict() if check is not None else None,
        },
        "cop_now": {"value": cop_now, "source": cop_source, "run_min": device.run_minutes()},
        "yaml_active": yaml_active(hass),
        "legacy_count": len(legacy_entries(hass)),
        "bits": coordinator.recording.panel(device),
        "operation": operation_summary(coordinator.operation.log),
        "calculated": {
            key: entity_id
            for key in CALCULATED_KEYS
            if (
                entity_id := registry.async_get_entity_id(
                    "sensor", DOMAIN, unique_id(coordinator, key)
                )
            )
        },
        "circulation": coordinator.operation.circulation_switch,
        "flue_gas": entry.options.get(CONF_FLUE_GAS),
        "fireplace_status": entry.options.get(CONF_FIREPLACE_STATUS),
        "notes": bool(entry.options.get(CONF_SYSTEM_NOTES)),
        "rooms": len(entry.options.get(CONF_ROOM_SENSORS) or []),
    }


def _error_not_loaded(connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    connection.send_error(msg["id"], "not_loaded", "Die Integration ist nicht geladen.")


@websocket_api.websocket_command(
    {probatio.Required("type"): "dimplex_wpm/info", probatio.Optional("entry_id"): str}
)
@websocket_api.async_response
async def ws_info(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Datenpunkte, Werte, Änderungen und Auffälligkeiten für das Panel."""
    if (entry := _entry(hass, msg.get("entry_id"))) is None:
        _error_not_loaded(connection, msg)
        return
    connection.send_result(msg["id"], await _info(hass, entry))


async def _scan(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> tuple[DimplexConfigEntry, dict[int, int]] | None:
    if (entry := _entry(hass, msg.get("entry_id"))) is None:
        _error_not_loaded(connection, msg)
        return None
    try:
        raw = await entry.runtime_data.device.async_scan()
    except ModbusError as err:
        connection.send_error(msg["id"], "read_failed", str(err))
        return None
    return entry, raw


async def _scan_coils(
    entry: DimplexConfigEntry, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> dict[int, bool] | None:
    try:
        return await entry.runtime_data.device.async_scan_coils()
    except ModbusError as err:
        connection.send_error(msg["id"], "read_failed", str(err))
        return None


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "dimplex_wpm/search",
        probatio.Optional("entry_id"): str,
        probatio.Required("target"): probatio.Coerce(float),
        probatio.Optional("tolerance", default=0.5): probatio.Coerce(float),
        probatio.Optional("previous"): [[probatio.Coerce(float)]],
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_search(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Fühlersuche: Register, deren Wert zum Wert am Display passt."""
    if (scanned := await _scan(hass, connection, msg)) is None:
        return
    entry, raw = scanned
    used = used_addresses(entry.runtime_data.device.points)
    found = find_candidates(raw, msg["target"], tolerance=msg["tolerance"], used=used)
    if msg.get("previous"):
        previous = [Candidate(int(a), 0, s, 0, 0) for a, s in msg["previous"]]
        found = narrow(previous, found)
    connection.send_result(
        msg["id"], {"registers": len(raw), "candidates": [c.as_dict() for c in found[:40]]}
    )


@websocket_api.websocket_command(
    {probatio.Required("type"): "dimplex_wpm/snapshot", probatio.Optional("entry_id"): str}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_snapshot(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Alle Register lesen, als „Vorher“ für den Vergleich."""
    if (scanned := await _scan(hass, connection, msg)) is None:
        return
    entry, raw = scanned
    if (coils := await _scan_coils(entry, connection, msg)) is None:
        return
    connection.send_result(
        msg["id"],
        {
            "raw": {str(a): v for a, v in raw.items()},
            "coils": {str(a): v for a, v in coils.items()},
        },
    )


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "dimplex_wpm/compare",
        probatio.Optional("entry_id"): str,
        probatio.Required("before"): {str: int},
        probatio.Optional("before_coils"): {str: bool},
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_compare(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Was hat sich seit „Vorher“ geändert?"""
    if (scanned := await _scan(hass, connection, msg)) is None:
        return
    entry, raw = scanned
    before = {int(a): int(v) for a, v in msg["before"].items()}
    points = entry.runtime_data.device.points
    result: dict[str, Any] = {
        "changes": [c.as_dict() for c in changes(before, raw, used_addresses(points))]
    }
    if "before_coils" in msg:
        if (coils := await _scan_coils(entry, connection, msg)) is None:
            return
        before_coils = {int(a): bool(v) for a, v in msg["before_coils"].items()}
        result["coil_changes"] = [
            c.as_dict() for c in changes(before_coils, coils, used_coils(points))
        ]
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {
        probatio.Required("type"): "dimplex_wpm/set_override",
        probatio.Optional("entry_id"): str,
        probatio.Required("key"): str,
        probatio.Optional("address"): probatio.Any(
            None, probatio.All(int, probatio.Range(min=0, max=65535))
        ),
        probatio.Optional("scale"): probatio.Any(None, probatio.Coerce(float)),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_override(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Adresse und/oder Faktor eines Datenpunkts ändern; beides ``None`` = zurücksetzen."""
    if (entry := _entry(hass, msg.get("entry_id"))) is None:
        _error_not_loaded(connection, msg)
        return
    key = msg["key"]
    if key not in POINTS_BY_KEY:
        connection.send_error(msg["id"], "unknown_key", key)
        return
    base = POINTS_BY_KEY[key]
    address = msg.get("address")
    scale = msg.get("scale")
    if address == base.address:
        address = None
    if scale in (base.scale, 0):
        scale = None
    overrides = dict(entry.options.get(CONF_OVERRIDES) or {})
    override = Override(address=address, scale=scale)
    device = entry.runtime_data.device
    if override.as_dict():
        overrides[key] = override.as_dict()
        device.overrides[key] = override
    else:
        overrides.pop(key, None)
        device.overrides.pop(key, None)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_OVERRIDES: overrides}
    )
    entry.runtime_data.request_slow()
    await entry.runtime_data.async_refresh()
    connection.send_result(msg["id"], await _info(hass, entry))


@websocket_api.websocket_command(
    {probatio.Required("type"): "dimplex_wpm/bits_reset", probatio.Optional("entry_id"): str}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_bits_reset(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Den Mitschnitt der Ein- und Ausgänge von vorn beginnen."""
    if (entry := _entry(hass, msg.get("entry_id"))) is None:
        _error_not_loaded(connection, msg)
        return
    await entry.runtime_data.recording.async_reset()
    connection.send_result(msg["id"], await _info(hass, entry))


@websocket_api.websocket_command(
    {probatio.Required("type"): "dimplex_wpm/export", probatio.Optional("entry_id"): str}
)
@websocket_api.async_response
async def ws_export(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Der Export für eine KI als Markdown, mit Kennzahlen für das Panel."""
    if (entry := _entry(hass, msg.get("entry_id"))) is None:
        _error_not_loaded(connection, msg)
        return
    result = await async_build_export(hass, entry)
    connection.send_result(
        msg["id"],
        {k: result[k] for k in ("markdown", "filename", "summary")},
    )
