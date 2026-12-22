"""Konstanten der Integration Dimplex Wärmepumpe."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "dimplex_wpm"
VERSION: Final = "0.6.1"
MANUFACTURER: Final = "Dimplex"
DEVICE_TRANSLATION_KEY: Final = "wpm"
"""Gerätename aus der Übersetzung. Die IDs des früheren YAML-Packages (``sensor.wp_…``)
übernimmt der Umzug ausdrücklich, nicht der Name."""

CONF_UNIT_ID: Final = "unit_id"
CONF_BAUDRATE: Final = "baudrate"
CONF_OVERRIDES: Final = "overrides"
CONF_METER_ENERGY: Final = "meter_energy"
"""Eigener Stromzähler der Wärmepumpe (kWh), zum Abgleich und für die Arbeitszahl."""
CONF_METER_POWER: Final = "meter_power"
"""Leistung aus dem eigenen Stromzähler (W)."""
CONF_ROOM_SENSORS: Final = "room_sensors"
"""Raumtemperaturen aus Home Assistant, für das Betriebsprotokoll und den Export für eine KI."""
CONF_SYSTEM_NOTES: Final = "system_notes"
CONF_CIRCULATION_SWITCH: Final = "circulation_switch"
CONF_CIRCULATION_POWER: Final = "circulation_power"
CONF_FLUE_GAS: Final = "flue_gas"
"""Abgastemperatur des Kamins (fremder Sensor), nur für die Anzeige im Panel."""
CONF_FIREPLACE_STATUS: Final = "fireplace_status"
"""Status der Kaminsteuerung (Text-Sensor, etwa S-Thermatik NEO über esphome-thermatik)."""
"""Beschreibung der Anlage durch den Nutzer (Heizflächen, Speicher, Haus), für den Export."""

SERVICE_EXPORT: Final = "export_for_ai"

TYPE_TCP: Final = "tcp"
TYPE_RTU_OVER_TCP: Final = "rtu_over_tcp"
TYPE_SERIAL: Final = "serial"

DEFAULT_PORT: Final = 502
DEFAULT_UNIT_ID: Final = 1
DEFAULT_BAUDRATE: Final = 9600

SCAN_INTERVAL: Final = timedelta(seconds=30)
SLOW_EVERY: Final = 10
"""Einstellungen, Zähler und Softwarestand werden nur jede zehnte Runde gelesen (5 min)."""
STUCK_TIMEOUTS: Final = 3
"""Nach so vielen Zeitüberschreitungen in Folge wird die Verbindung neu aufgebaut."""

PANEL_URL_PATH: Final = "dimplex-wpm"
PANEL_COMPONENT: Final = "dimplex-wpm-panel"
PANEL_TITLE: Final = "Wärmepumpe"
PANEL_ICON: Final = "mdi:heat-pump"
STATIC_URL: Final = "/dimplex_wpm_static"

ISSUE_YAML_ACTIVE: Final = "yaml_package_active"
ISSUE_MIGRATE: Final = "migrate_yaml_entities"
ISSUE_METER_YAML: Final = "meter_templates_active"
ISSUE_METER_MIGRATE: Final = "migrate_meter_templates"
ISSUE_SOFTWARE: Final = "software_unsupported"
