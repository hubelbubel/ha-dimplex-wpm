"""Regelmäßiges Lesen des WPM."""

from __future__ import annotations

from dataclasses import dataclass
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from modbus_connection import ModbusError, ModbusTimeoutError

from .const import DOMAIN, SCAN_INTERVAL, SLOW_EVERY, STUCK_TIMEOUTS
from .efficiency import EfficiencyTracker
from .operation import OperationRecording
from .recording import BitRecording
from .wpm import WpmDevice
from .wpm.analysis import write_block_reason

_LOGGER = logging.getLogger(__name__)

type DimplexConfigEntry = ConfigEntry[DimplexCoordinator]


@dataclass
class WpmSnapshot:
    """Ergebnis einer Leserunde."""

    slow_read: bool
    rejected: tuple[int, ...] = ()
    write_block: str | None = None


class DimplexCoordinator(DataUpdateCoordinator[WpmSnapshot]):
    """Liest alle 30 s die Betriebsdaten, alle 5 min auch Einstellungen und Zähler."""

    config_entry: DimplexConfigEntry

    def __init__(self, hass: HomeAssistant, entry: DimplexConfigEntry, device: WpmDevice) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.device = device
        self.efficiency = EfficiencyTracker(hass, entry)
        device.counters = self.efficiency.counters
        self.recording = BitRecording(hass, entry)
        self.operation = OperationRecording(hass, entry)
        self._round = 0
        self._timeouts = 0
        self._slow_pending = True

    def request_slow(self) -> None:
        """Bei der nächsten Runde auch Einstellungen und Zähler lesen."""
        self._slow_pending = True

    async def _async_update_data(self) -> WpmSnapshot:
        self.efficiency.update_meter()
        slow = self._slow_pending or self._round % SLOW_EVERY == 0
        try:
            result = await self.device.async_update(slow=slow)
        except ModbusTimeoutError as err:
            self._timeouts += 1
            if self._timeouts >= STUCK_TIMEOUTS:
                # Manche Wandler halten die Verbindung offen, obwohl dahinter nichts antwortet.
                self._timeouts = 0
                await self.device.unit.disconnect()
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="timeout",
                translation_placeholders={"error": str(err)},
            ) from err
        except ModbusError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="read_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        self._timeouts = 0
        self._round += 1
        if slow:
            # Ein abgelehnter Zählerstand wird gleich in der nächsten Runde nachgeprüft
            self._slow_pending = self.device.counters.doubtful
        self.efficiency.update(self.device)
        meter_w = self.efficiency.meter_w()
        self.recording.update(self.device, meter_w)
        self.operation.update(self.device, meter_w)
        values = {key: self.device.value(key) for key in ("outdoor_temperature",)}
        return WpmSnapshot(
            slow_read=slow,
            rejected=result.rejected,
            write_block=write_block_reason(values, self.device.software),
        )
