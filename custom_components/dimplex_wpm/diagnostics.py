"""Diagnose-Download: Rohwerte, Änderungen, Auffälligkeiten, Mitschnitt und Betriebsprotokoll."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .const import VERSION
from .coordinator import DimplexConfigEntry
from .diagnose import async_diagnose
from .wpm.analysis import findings


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: DimplexConfigEntry
) -> dict[str, Any]:
    """Alles für Fragen zu Registern, Betrieb und Effizienz; die Adresse ist geschwärzt."""

    def werte() -> dict[str, Any]:
        device = entry.runtime_data.device
        return {p.key: device.value(p.key) for p in device.points}

    def roh() -> dict[str, Any]:
        device = entry.runtime_data.device
        return {p.key: device.raw(p.key) for p in device.points}

    def auffaellig() -> list[dict[str, Any]]:
        device = entry.runtime_data.device
        return [
            f.as_dict()
            for f in findings(
                device.points,
                werte(),
                roh(),
                software=device.software,
                meter_w=entry.runtime_data.efficiency.meter_w(),
                run_min=device.run_minutes(),
            )
        ]

    return await async_diagnose(
        hass,
        entry,
        VERSION,
        {
            "software": lambda: entry.runtime_data.device.software,
            "write_block": lambda: entry.runtime_data.data.write_block,
            "rejected": lambda: {
                "holding": sorted(entry.runtime_data.device.rejected_holding),
                "coil": sorted(entry.runtime_data.device.rejected_coils),
            },
            "values": werte,
            "raw": roh,
            "run_minutes": lambda: entry.runtime_data.device.run_minutes(),  # noqa: PLW0108
            "meter_w": lambda: entry.runtime_data.efficiency.meter_w(),  # noqa: PLW0108
            "findings": auffaellig,
            "registers": lambda: entry.runtime_data.device.async_read_raw(),  # noqa: PLW0108
            "efficiency": lambda: entry.runtime_data.efficiency.ledger.as_dict(),  # noqa: PLW0108
            "meter_total": lambda: entry.runtime_data.efficiency.meter_total.as_dict(),  # noqa: PLW0108
            "counters": lambda: entry.runtime_data.device.counters.diagnostics(),  # noqa: PLW0108
            "bit_recording": lambda: entry.runtime_data.recording.diagnostics(
                entry.runtime_data.device
            ),
            "operation": lambda: entry.runtime_data.operation.log.as_dict(),  # noqa: PLW0108
        },
        protokoll=("modbus",),
    )
