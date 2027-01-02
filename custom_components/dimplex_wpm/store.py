"""Speicher für Daten, die sich in jeder Leserunde ändern."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store


class RegularStore:
    """Schreibt spätestens ``delay`` Sekunden nach einer Änderung.

    ``Store.async_delay_save`` allein genügt nicht: Jeder weitere Aufruf schiebt das Schreiben
    hinaus. Kommt alle 30 s einer, steht bis zum Beenden nichts auf der Platte, und nach einem
    Stromausfall fehlt alles seit dem letzten Neustart.
    """

    def __init__(
        self, hass: HomeAssistant, version: int, key: str, content: Callable[[], dict[str, Any]]
    ) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, version, key)
        self._content = content
        self._pending = False

    async def async_load(self) -> dict[str, Any] | None:
        return await self._store.async_load()

    async def async_save(self) -> None:
        """Sofort schreiben."""
        self._pending = False
        await self._store.async_save(self._content())

    def save_within(self, delay: float) -> None:
        """Steht das Schreiben schon an, bleibt es beim früheren Zeitpunkt."""
        if not self._pending:
            self._pending = True
            self._store.async_delay_save(self._written, delay)

    def _written(self) -> dict[str, Any]:
        self._pending = False
        return self._content()
