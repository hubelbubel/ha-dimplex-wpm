"""Diagnose-Download: Rohwerte, Änderungen, Auffälligkeiten, Mitschnitt und Betriebsprotokoll."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from modbus_connection import ModbusError

from .coordinator import DimplexConfigEntry
from .wpm.analysis import findings

TO_REDACT = {CONF_HOST}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: DimplexConfigEntry
) -> dict[str, Any]:
    device = entry.runtime_data.device
    try:
        registers: dict[str, Any] = await device.async_read_raw()
    except ModbusError as err:
        registers = {"error": str(err)}
    values = {p.key: device.value(p.key) for p in device.points}
    raw = {p.key: device.raw(p.key) for p in device.points}
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "options": dict(entry.options),
        "software": device.software,
        "rejected": {
            "holding": sorted(device.rejected_holding),
            "coil": sorted(device.rejected_coils),
        },
        "values": values,
        "run_minutes": device.run_minutes(),
        "meter_w": entry.runtime_data.efficiency.meter_w(),
        "findings": [
            f.as_dict()
            for f in findings(
                device.points,
                values,
                raw,
                software=device.software,
                meter_w=entry.runtime_data.efficiency.meter_w(),
                run_min=device.run_minutes(),
            )
        ],
        "registers": registers,
        "efficiency": entry.runtime_data.efficiency.ledger.as_dict(),
        "bit_recording": entry.runtime_data.recording.diagnostics(device),
        "operation": entry.runtime_data.operation.log.as_dict(),
    }
