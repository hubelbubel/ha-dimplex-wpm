"""Lesen und Schreiben am Dimplex-WPM über eine ``ModbusUnit``.

Die Verbindung selbst gehört Home Assistant (gemeinsame Modbus-Verbindung). Dieses
Modul bekommt nur die Unit und kennt Home Assistant nicht.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, replace
import logging
import time
from typing import Any

from modbus_connection import ModbusExceptionError, ModbusUnit

from .counters import CounterGuard, is_counter
from .points import POINTS, SUPPORTED_SOFTWARE, Point

_LOGGER = logging.getLogger(__name__)

MAX_BLOCK = 32
"""Höchstens so viele Register oder Bits in einer Anfrage."""
MAX_GAP = 8
"""Lücken bis zu dieser Größe werden mitgelesen, statt eine neue Anfrage zu stellen."""
MESSAGE_SPACING = 0.05
"""Pause zwischen zwei Anfragen in Sekunden; der WPM am RS485 mag es nicht zu schnell."""
SCAN_FIRST = 1
SCAN_LAST = 400
SCAN_COILS_LAST = 128


@dataclass(frozen=True)
class Override:
    """Vom Nutzer geänderte Adresse und/oder Faktor eines Datenpunkts."""

    address: int | None = None
    scale: float | None = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Override:
        address = data.get("address")
        scale = data.get("scale")
        return cls(
            address=int(address) if address is not None else None,
            scale=float(scale) if scale is not None else None,
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            k: v for k, v in (("address", self.address), ("scale", self.scale)) if v is not None
        }


def plan_blocks(addresses: Iterable[int], avoid: Collection[int] = ()) -> list[tuple[int, int]]:
    """Fasst Adressen zu Blöcken (Start, Anzahl) für möglichst wenige Anfragen zusammen.

    Lücken werden mitgelesen, außer sie enthalten eine Adresse aus ``avoid`` (vom WPM
    abgelehnt): Sonst scheitert der Block in jeder Runde und fällt auf Einzelanfragen zurück.
    """
    blocks: list[tuple[int, int]] = []
    for address in sorted(set(addresses)):
        if blocks:
            start, count = blocks[-1]
            end = start + count - 1
            if (
                address - end <= MAX_GAP
                and address - start < MAX_BLOCK
                and not any(a in avoid for a in range(end + 1, address))
            ):
                blocks[-1] = (start, address - start + 1)
                continue
        blocks.append((address, 1))
    return blocks


def to_signed(raw: int) -> int:
    """Liest ein 16-Bit-Register als vorzeichenbehaftete Zahl."""
    raw &= 0xFFFF
    return raw - 0x10000 if raw & 0x8000 else raw


def decode(point: Point, words: list[int | None]) -> Any:
    """Rechnet die Rohwerte eines Datenpunkts in seinen Wert um (``None`` = unbekannt)."""
    if any(w is None for w in words):
        return None
    values = [int(w) for w in words]  # type: ignore[arg-type]
    if point.kind == "counter3":
        return values[0] + values[1] * 10_000 + values[2] * 100_000_000
    if point.kind == "software":
        letter, number, index = values
        if not 1 <= letter <= 26:
            return None
        return f"{chr(64 + letter)}{number}.{index}"
    if point.kind == "enum":
        assert point.options is not None
        return point.options.get(values[0])  # unbekannter Code: None, Rohwert bleibt lesbar
    raw = to_signed(values[0]) if point.signed else values[0]
    value = raw * point.scale + point.offset
    return round(value, 3)


def encode(point: Point, value: Any) -> int:
    """Rechnet einen zu schreibenden Wert in den Rohwert um und prüft den Bereich."""
    if point.kind == "enum":
        assert point.options is not None
        for code, option in point.options.items():
            if option == value:
                return code
        raise ValueError(f"unbekannte Option {value!r} für {point.key}")
    number = float(value)
    if point.minimum is not None and number < point.minimum - 1e-9:
        raise ValueError(f"{point.key}: {number} liegt unter {point.minimum}")
    if point.maximum is not None and number > point.maximum + 1e-9:
        raise ValueError(f"{point.key}: {number} liegt über {point.maximum}")
    raw = round((number - point.offset) / point.scale)
    return raw & 0xFFFF


@dataclass
class ReadResult:
    """Was ein Lesedurchgang gebracht hat."""

    requests: int = 0
    failed: int = 0
    """Anfragen, auf die nichts kam (Zeitüberschreitung, Verbindung weg)."""
    rejected: tuple[int, ...] = ()
    """Adressen, die der WPM mit einer Modbus-Ausnahme ablehnt."""


class WpmDevice:
    """Ein Dimplex-WPM an einer Modbus-Unit."""

    def __init__(
        self,
        unit: ModbusUnit,
        overrides: Mapping[str, Override] | None = None,
        points: Iterable[Point] = POINTS,
        extra_coils: Iterable[int] = (),
    ) -> None:
        self.unit = unit
        self.extra_coils = frozenset(extra_coils)
        """Bits, die zusätzlich zu den Datenpunkten jede Runde gelesen werden (Mitschnitt)."""
        unit.set_message_spacing(MESSAGE_SPACING)
        self._base = {p.key: p for p in points}
        self.overrides: dict[str, Override] = dict(overrides or {})
        self.holding: dict[int, int] = {}
        self.coils: dict[int, bool] = {}
        self.rejected_holding: set[int] = set()
        self.rejected_coils: set[int] = set()
        self.counters = CounterGuard()
        """Letzte glaubwürdige Zählerstände; ``value`` liefert für Zähler nur diese."""
        self.running_since: float | None = None
        """``time.monotonic()``, seit der Verdichter läuft; ``None``, solange er steht."""

    # Datenpunkte -----------------------------------------------------------

    def point(self, key: str) -> Point:
        """Der Datenpunkt mit Adresse und Faktor, wie sie gerade gelten (inkl. Änderung)."""
        point = self._base[key]
        override = self.overrides.get(key)
        if override is None:
            return point
        changes: dict[str, Any] = {}
        if override.address is not None:
            changes["address"] = override.address
        if override.scale is not None and point.kind == "number":
            changes["scale"] = override.scale
        return replace(point, **changes) if changes else point

    @property
    def points(self) -> list[Point]:
        return [self.point(key) for key in self._base]

    def words(self, point: Point) -> list[int | None]:
        return [self.holding.get(point.address + i) for i in range(point.words)]

    def value(self, key: str) -> Any:
        """Der zuletzt gelesene Wert eines Datenpunkts oder ``None``.

        Rechenwerte des WPM (``only_running``) sind 0, solange der Verdichter steht; den
        Rohwert liefert weiter ``raw``. Zähler liefern den letzten glaubwürdigen Stand.
        """
        point = self.point(key)
        if point.space == "coil":
            return self.coils.get(point.address)
        if is_counter(point):
            return self.counters.value(point)
        value = decode(point, self.words(point))
        if point.only_running and value is not None and self.value("compressor_1") is False:
            return 0.0
        return value

    def run_minutes(self, now: float | None = None) -> float | None:
        """Minuten, seit der Verdichter läuft; ``None``, solange er steht oder unbekannt ist."""
        if self.running_since is None:
            return None
        return ((time.monotonic() if now is None else now) - self.running_since) / 60

    def _track_running(self, now: float | None = None) -> None:
        on = self.value("compressor_1")
        if on is True and self.running_since is None:
            self.running_since = time.monotonic() if now is None else now
        elif on is not True:
            self.running_since = None

    def raw(self, key: str) -> list[int | None] | bool | None:
        point = self.point(key)
        if point.space == "coil":
            return self.coils.get(point.address)
        return self.words(point)

    @property
    def software(self) -> str | None:
        return self.value("software") if "software" in self._base else None

    @property
    def software_supported(self) -> bool | None:
        """``None``, solange der Softwarestand nicht gelesen ist."""
        software = self.software
        if software is None:
            return None
        return software[0] in SUPPORTED_SOFTWARE

    # Lesen -----------------------------------------------------------------

    def addresses(self, *, slow: bool) -> tuple[set[int], set[int]]:
        """Register- und Bitadressen eines Durchgangs (``slow`` = mit Einstellungen und Zählern)."""
        holding: set[int] = set()
        coils: set[int] = set()
        for point in self.points:
            if point.slow and not slow:
                continue
            if point.space == "coil":
                coils.add(point.address)
            else:
                holding.update(range(point.address, point.address + point.words))
        coils |= self.extra_coils
        return holding - self.rejected_holding, coils - self.rejected_coils

    async def async_update(self, *, slow: bool = True) -> ReadResult:
        """Liest alle Datenpunkte (ohne ``slow`` nur die schnellen)."""
        holding, coils = self.addresses(slow=slow)
        result = ReadResult()
        rejected: list[int] = []
        for space, addresses, avoid in (
            ("holding", holding, self.rejected_holding),
            ("coil", coils, self.rejected_coils),
        ):
            for start, count in plan_blocks(addresses, avoid):
                result.requests += 1
                try:
                    values = await self._read(space, start, count)
                except ModbusExceptionError:
                    rejected.extend(await self._read_single(space, start, count, addresses))
                    continue
                self._store(space, start, values)
        result.rejected = tuple(sorted(rejected))
        self._track_running()
        if slow:
            self._check_counters()
        return result

    def _check_counters(self) -> None:
        now = time.time()
        for point in self.points:
            if is_counter(point):
                words = self.words(point)
                self.counters.update(point, words, decode(point, words), now)

    async def _read(self, space: str, start: int, count: int) -> list[Any]:
        if space == "coil":
            return await self.unit.read_coils(start, count)
        return await self.unit.read_holding_registers(start, count)

    def _store(self, space: str, start: int, values: list[Any]) -> None:
        target: dict[int, Any] = self.coils if space == "coil" else self.holding
        for offset, value in enumerate(values):
            target[start + offset] = bool(value) if space == "coil" else int(value)

    async def _read_single(self, space: str, start: int, count: int, wanted: set[int]) -> list[int]:
        """Rückfall, wenn ein Block abgelehnt wird: jede gewünschte Adresse einzeln."""
        rejected: list[int] = []
        for address in range(start, start + count):
            if address not in wanted:
                continue
            try:
                values = await self._read(space, address, 1)
            except ModbusExceptionError:
                rejected.append(address)
                (self.rejected_coils if space == "coil" else self.rejected_holding).add(address)
                continue
            self._store(space, address, values)
        if rejected:
            _LOGGER.debug("WPM lehnt %s-Adressen ab: %s", space, rejected)
        return rejected

    async def async_scan(
        self, first: int = SCAN_FIRST, last: int = SCAN_LAST, block: int = 25
    ) -> dict[int, int]:
        """Liest alle Halteregister im Bereich, für die Fühlersuche. Abgelehnte fehlen."""
        found: dict[int, int] = {}
        start = first
        while start <= last:
            count = min(block, last - start + 1)
            try:
                values = await self.unit.read_holding_registers(start, count)
            except ModbusExceptionError:
                for address in range(start, start + count):
                    try:
                        (value,) = await self.unit.read_holding_registers(address, 1)
                    except ModbusExceptionError:
                        continue
                    found[address] = int(value)
            else:
                for offset, value in enumerate(values):
                    found[start + offset] = int(value)
            start += count
        return found

    async def async_scan_coils(
        self, first: int = SCAN_FIRST, last: int = SCAN_COILS_LAST, block: int = 32
    ) -> dict[int, bool]:
        """Liest alle Bits (Ein- und Ausgänge) im Bereich, für den Vergleich. Abgelehnte fehlen."""
        found: dict[int, bool] = {}
        start = first
        while start <= last:
            count = min(block, last - start + 1)
            try:
                values = await self.unit.read_coils(start, count)
            except ModbusExceptionError:
                for address in range(start, start + count):
                    try:
                        (value,) = await self.unit.read_coils(address, 1)
                    except ModbusExceptionError:
                        continue
                    found[address] = bool(value)
            else:
                for offset, value in enumerate(values[:count]):
                    found[start + offset] = bool(value)
            start += count
        return found

    async def async_read_raw(self) -> dict[str, dict[int, Any]]:
        """Alle Datenpunkte frisch gelesen, als Rohwerte (für die Diagnose)."""
        await self.async_update(slow=True)
        holding, coils = self.addresses(slow=True)
        return {
            "holding": {a: self.holding[a] for a in sorted(holding) if a in self.holding},
            "coil": {a: self.coils[a] for a in sorted(coils) if a in self.coils},
        }

    # Schreiben -------------------------------------------------------------

    async def async_write(self, key: str, value: Any) -> int:
        """Schreibt einen Wert und gibt den geschriebenen Rohwert zurück."""
        point = self.point(key)
        if not point.writable or point.space != "holding":
            raise ValueError(f"{key} ist nicht beschreibbar")
        raw = encode(point, value)
        await self.unit.write_register(point.address, raw)
        self.holding[point.address] = raw
        return raw
