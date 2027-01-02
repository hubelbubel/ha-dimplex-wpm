#!/usr/bin/env python3
"""Erzeugt strings.json, translations/de.json und translations/en.json aus einer Quelle.

Aufruf (im Hauptordner):  python3 dev/build_translations.py
Die erzeugten Dateien nicht von Hand ändern, sondern hier und dann neu erzeugen.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).parents[1] / "custom_components" / "dimplex_wpm"

# Schlüssel: (deutsch, englisch)
SENSORS = {
    "outdoor_temperature": ("Außentemperatur", "Outdoor temperature"),
    "return_temperature": ("Rücklauftemperatur", "Return temperature"),
    "hot_water_temperature": ("Warmwassertemperatur", "Hot water temperature"),
    "flow_temperature": ("Vorlauftemperatur", "Flow temperature"),
    "source_inlet_temperature": ("Wärmequelle Eintritt", "Heat source inlet"),
    "source_outlet_temperature": ("Wärmequelle Austritt", "Heat source outlet"),
    "regenerative_temperature": ("Regenerativspeicher Temperatur", "Regenerative storage temperature"),
    "room_temperature_1": ("Raumtemperatur 1", "Room temperature 1"),
    "room_temperature_2": ("Raumtemperatur 2", "Room temperature 2"),
    "room_humidity_1": ("Raumfeuchte 1", "Room humidity 1"),
    "room_humidity_2": ("Raumfeuchte 2", "Room humidity 2"),
    "return_target_temperature": ("Rücklaufsolltemperatur", "Return target temperature"),
    "hot_water_target_current": ("Warmwasser Soll aktuell", "Current hot water target"),
    "heating_power": ("Heizleistung", "Heating power"),
    "electrical_power": ("Elektrische Leistung", "Electrical power"),
    "software": ("Softwarestand", "Software version"),
    "runtime_aux_pump": ("Laufzeit Zusatzumwälzpumpe", "Runtime auxiliary pump"),
    "runtime_compressor_1": ("Laufzeit Verdichter 1", "Runtime compressor 1"),
    "runtime_compressor_2": ("Laufzeit Verdichter 2", "Runtime compressor 2"),
    "runtime_fan": ("Laufzeit Ventilator", "Runtime fan"),
    "runtime_second_generator": ("Laufzeit 2. Wärmeerzeuger", "Runtime second heat generator"),
    "runtime_heating_pump": ("Laufzeit Heizungspumpe", "Runtime heating pump"),
    "runtime_hot_water_pump": ("Laufzeit Warmwasserpumpe", "Runtime hot water pump"),
    "runtime_flange_heater": ("Laufzeit Flanschheizung", "Runtime flange heater"),
    "heat_energy_heating": ("Wärmemenge Heizen", "Heat energy heating"),
    "heat_energy_hot_water": ("Wärmemenge Warmwasser", "Heat energy hot water"),
    "environmental_energy": ("Stromverbrauch", "Electrical energy"),
    "meter_power": ("Stromzähler Leistung", "Meter power"),
    "meter_energy_total": ("Stromzähler Verbrauch gesamt", "Meter energy total"),
}

# Leistungszahl und Arbeitszahlen (gerechnet, kein Register)
EFFICIENCY = {
    "coefficient_of_performance": ("Leistungszahl aktuell", "Coefficient of performance"),
    "performance_factor_today": ("Arbeitszahl heute", "Performance factor today"),
    "performance_factor_7_days": ("Arbeitszahl 7 Tage", "Performance factor 7 days"),
    "performance_factor_30_days": ("Arbeitszahl 30 Tage", "Performance factor 30 days"),
    "performance_factor_total": ("Arbeitszahl gesamt", "Performance factor total"),
}
EFFICIENCY_ATTRIBUTES = {
    "heat_energy": ("Wärme (kWh)", "Heat (kWh)"),
    "electrical_energy": ("Strom (kWh)", "Electricity (kWh)"),
    "days": ("Tage", "Days"),
    "since": ("Seit", "Since"),
}
EFFICIENCY_SOURCE = (
    ("Strom aus", "Electricity from"),
    {
        "meter": ("Eigener Stromzähler", "Own meter"),
        "counter": ("Wärmepumpe (Register)", "Heat pump (registers)"),
    },
)

# Aus Leserunden gerechnet (Betriebsprotokoll): Name und Attribute
OPERATION = {
    "temperature_spread": (
        ("Spreizung", "Temperature spread"),
        {
            "heating_mean_today": ("Ø Heizen heute (im Lauf)", "Mean heating today (running)"),
            "hot_water_mean_today": ("Ø Warmwasser heute (im Lauf)", "Mean hot water today (running)"),
        },
    ),
    "return_deviation": (
        ("Rücklaufabweichung", "Return deviation"),
        {"hysteresis": ("Hysterese (K)", "Hysteresis (K)")},
    ),
    "compressor_starts_today": (
        ("Verdichterstarts heute", "Compressor starts today"),
        {
            "yesterday": ("Gestern", "Yesterday"),
            "run_hours": ("Laufzeit heute (h)", "Runtime today (h)"),
            "minutes_per_start": ("Minuten je Start", "Minutes per start"),
        },
    ),
    "defrosts_today": (
        ("Abtauungen heute", "Defrosts today"),
        {
            "yesterday": ("Gestern", "Yesterday"),
            "minutes": ("Minuten heute", "Minutes today"),
        },
    ),
    "last_run_time": (
        ("Letzte Laufzeit", "Last run time"),
        {"running_minutes": ("Läuft seit (min)", "Running for (min)")},
    ),
    "last_pause_time": (("Letzte Pause", "Last pause"), {}),
}
RUN_MODE = (
    ("Art", "Mode"),
    {
        "heating": ("Heizen", "Heating"),
        "hot_water": ("Warmwasser", "Hot water"),
        "defrost": ("Abtauen", "Defrost"),
        "pool": ("Schwimmbad", "Pool"),
        "cooling": ("Kühlen", "Cooling"),
    },
)

ENUMS = {
    "status": (
        ("Status", "Status"),
        {
            "off": ("Aus", "Off"),
            "heating": ("Heizen", "Heating"),
            "pool": ("Schwimmbad", "Pool"),
            "hot_water": ("Warmwasser", "Hot water"),
            "cooling": ("Kühlen", "Cooling"),
            "defrost": ("Abtauen", "Defrost"),
            "flow_monitoring": ("Durchflussüberwachung", "Flow monitoring"),
            "mode_switch_delay": ("Verzögerung Betriebsmodusumschaltung", "Mode switch delay"),
            "locked": ("Sperre", "Locked"),
        },
    ),
    "lock": (
        ("Sperre", "Lock"),
        {
            "none": ("Keine", "None"),
            "flow_rate": ("Volumenstrom", "Flow rate"),
            "function_check": ("Funktionskontrolle", "Function check"),
            "limit_high_temperature": ("Einsatzgrenze HT", "High temperature limit"),
            "system_check": ("Systemkontrolle", "System check"),
            "cooling_switch_delay": ("Verzögerung Umschaltung Kühlen", "Cooling switch delay"),
            "pump_prerun": ("Pumpenvorlauf", "Pump pre-run"),
            "minimum_standstill": ("Mindeststandzeit", "Minimum standstill"),
            "grid_load": ("Netzbelastung", "Grid load"),
            "switching_cycle": ("Schaltspielsperre", "Switching cycle lock"),
            "hot_water_reheating": ("Warmwasser Nacherwärmung", "Hot water reheating"),
            "regenerative": ("Regenerativ", "Regenerative"),
            "utility_lock": ("EVU-Sperre", "Utility lock"),
            "soft_starter": ("Sanftanlasser", "Soft starter"),
            "flow": ("Durchfluss", "Flow"),
            "limit_heat_pump": ("Einsatzgrenze Wärmepumpe", "Heat pump limit"),
            "high_pressure": ("Hochdruck", "High pressure"),
            "low_pressure": ("Niederdruck", "Low pressure"),
            "limit_heat_source": ("Einsatzgrenze Wärmequelle", "Heat source limit"),
            "system_limit": ("System Grenze", "System limit"),
            "primary_circuit_load": ("Last Primärkreis", "Primary circuit load"),
            "external_lock": ("Sperre Extern", "External lock"),
            "inverter": ("Inverter", "Inverter"),
            "warm_up": ("Aufwärmen", "Warm-up"),
            "evd_initialisation": ("EvD Initialisierung", "EVD initialisation"),
            "second_generator_released": ("2. Wärmeerzeuger freigegeben", "Second generator released"),
            "fault": ("Störung", "Fault"),
        },
    ),
    "fault": (
        ("Störung", "Fault"),
        {
            "none": ("Kein Fehler", "No fault"),
            "n17_1": ("Fehler N17.1", "Fault N17.1"),
            "n17_2": ("Fehler N17.2", "Fault N17.2"),
            "n17_3": ("Fehler N17.3", "Fault N17.3"),
            "n17_4": ("Fehler N17.4", "Fault N17.4"),
            "expansion_valve": ("Elektronisches Expansionsventil", "Electronic expansion valve"),
            "wpio": ("WPIO", "WPIO"),
            "inverter": ("Inverter", "Inverter"),
            "wqif": ("WQIF", "WQIF"),
            "sensor": ("Sensorfehler", "Sensor fault"),
            "low_pressure_brine": ("Niederdruck Sole", "Low pressure brine"),
            "primary_circuit": ("Primärkreis", "Primary circuit"),
            "defrost": ("Abtauen", "Defrost"),
            "low_pressure_brine_2": ("Niederdruck Sole (Störung)", "Low pressure brine (fault)"),
            "hot_water": ("Warmwasser", "Hot water"),
            "compressor_load": ("Last Verdichter", "Compressor load"),
            "coding": ("Codierung", "Coding"),
            "low_pressure": ("Niederdruck", "Low pressure"),
            "frost_protection": ("Frostschutz", "Frost protection"),
            "high_pressure": ("Hochdruck", "High pressure"),
            "temperature_difference": ("Temperaturdifferenz", "Temperature difference"),
            "hot_gas_thermostat": ("Heißgasthermostat", "Hot gas thermostat"),
            "flow": ("Durchfluss", "Flow"),
            "warm_up": ("Aufwärmen", "Warm-up"),
        },
    ),
    "sensor_fault": (
        ("Sensorfehler", "Sensor fault"),
        {
            "none": ("Kein Fehler", "No fault"),
            "r1": ("Außenfühler (R1)", "Outdoor sensor (R1)"),
            "r2": ("Rücklauffühler (R2)", "Return sensor (R2)"),
            "r3": ("Warmwasserfühler (R3)", "Hot water sensor (R3)"),
            "r7": ("Codierung (R7)", "Coding (R7)"),
            "r9": ("Vorlauffühler (R9)", "Flow sensor (R9)"),
            "r5": ("2. Heizkreisfühler (R5)", "Heating circuit 2 sensor (R5)"),
            "r13_circuit_3": ("3. Heizkreisfühler (R13)", "Heating circuit 3 sensor (R13)"),
            "r13_regenerative": ("Regenerativfühler (R13)", "Regenerative sensor (R13)"),
            "room_1": ("Raumfühler 1", "Room sensor 1"),
            "room_2": ("Raumfühler 2", "Room sensor 2"),
            "r6": ("Fühler Wärmequellenaustritt (R6)", "Heat source outlet sensor (R6)"),
            "r24": ("Fühler Wärmequelleneintritt (R24)", "Heat source inlet sensor (R24)"),
            "r23": ("Kollektorfühler (R23)", "Collector sensor (R23)"),
            "r25": ("Niederdrucksensor (R25)", "Low pressure sensor (R25)"),
            "r26": ("Hochdrucksensor (R26)", "High pressure sensor (R26)"),
            "humidity_1": ("Raumfeuchte 1", "Room humidity 1"),
            "humidity_2": ("Raumfeuchte 2", "Room humidity 2"),
            "frost_protection": ("Fühler Frostschutz Kälte", "Frost protection sensor"),
            "hot_gas": ("Heißgas", "Hot gas"),
            "r2_1": ("Rücklauffühler (R2.1)", "Return sensor (R2.1)"),
            "r20": ("Schwimmbadfühler (R20)", "Pool sensor (R20)"),
            "r11": ("Vorlauffühler Kühlen passiv (R11)", "Passive cooling flow sensor (R11)"),
            "r4": ("Rücklauffühler Kühlen passiv (R4)", "Passive cooling return sensor (R4)"),
            "r22": ("Fühler Solarspeicher (R22)", "Solar storage sensor (R22)"),
            "r2_2": ("Anforderungsfühler Heizen (R2.2)", "Heating demand sensor (R2.2)"),
            "rtm_econ": ("RTM Econ", "RTM Econ"),
            "r39": ("Anforderungsfühler Kühlen (R39)", "Cooling demand sensor (R39)"),
            "oil_compressor_1": ("Öltemperaturfühler Verdichter 1", "Oil temperature compressor 1"),
            "oil_compressor_2": ("Öltemperaturfühler Verdichter 2", "Oil temperature compressor 2"),
            "hot_gas_compressor_1": ("Heißgasfühler Verdichter 1", "Hot gas sensor compressor 1"),
            "hot_gas_compressor_2": ("Heißgasfühler Verdichter 2", "Hot gas sensor compressor 2"),
            "evaporator_air_inlet": ("Verdampfer Lufteintrittsfühler", "Evaporator air inlet sensor"),
            "flow_secondary": ("Durchflusssensor Sekundärkreis", "Secondary flow sensor"),
            "pressure_secondary": ("Drucksensor Sekundärkreis", "Secondary pressure sensor"),
            "flow_primary": ("Durchflusssensor Primärkreis", "Primary flow sensor"),
            "pressure_primary": ("Drucksensor Primärkreis", "Primary pressure sensor"),
            "suction_gas": ("Sauggasfühler", "Suction gas sensor"),
        },
    ),
}

SELECTS = {
    "operating_mode": (
        ("Betriebsmodus", "Operating mode"),
        {
            "summer": ("Sommer", "Summer"),
            "winter": ("Winter", "Winter"),
            "vacation": ("Urlaub", "Vacation"),
            "party": ("Party", "Party"),
            "second_heat_generator": ("2. Wärmeerzeuger", "Second heat generator"),
            "cooling": ("Kühlen", "Cooling"),
        },
    ),
    "smart_grid": (
        ("Smart Grid", "Smart Grid"),
        {
            "hardware_input": ("Hardware-Eingang", "Hardware input"),
            "normal": ("Normalbetrieb (gelb)", "Normal (yellow)"),
            "boost": ("Verstärkter Betrieb (grün)", "Boost (green)"),
            "setback": ("Abgesenkter Betrieb (rot)", "Setback (red)"),
            "strong_boost": ("Verstärkt Stufe 3 (dunkelgrün)", "Strong boost (dark green)"),
        },
    ),
    "external_lock": (
        ("Sperre extern", "External lock"),
        {
            "hardware_input": ("Hardware-Eingang", "Hardware input"),
            "inactive": ("Sperre nicht aktiv", "Lock inactive"),
            "active": ("Sperre aktiv", "Lock active"),
        },
    ),
}

NUMBERS = {
    "party_hours": ("Partystunden", "Party hours"),
    "vacation_days": ("Urlaubstage", "Vacation days"),
    "parallel_shift": ("Parallelverschiebung", "Parallel shift"),
    "heating_curve_end": ("Heizkurvenendpunkt", "Heating curve end point"),
    "heating_hysteresis": ("Heizkreis 1 Hysterese", "Heating circuit 1 hysteresis"),
    "room_target_temperature": ("Raumsolltemperatur", "Room target temperature"),
    "fixed_target_temperature": ("Festwertsolltemperatur", "Fixed target temperature"),
    "hot_water_target": ("Warmwasser Solltemperatur", "Hot water target temperature"),
    "hot_water_maximum": ("Warmwasser Maximaltemperatur", "Hot water maximum temperature"),
    "hot_water_minimum": ("Warmwasser Minimaltemperatur", "Hot water minimum temperature"),
    "hot_water_hysteresis": ("Warmwasser Hysterese", "Hot water hysteresis"),
}

BINARY = {
    "input_smart_grid_1": ("Eingang Smart Grid 1", "Input Smart Grid 1"),
    "input_smart_grid_2": ("Eingang Smart Grid 2", "Input Smart Grid 2"),
    "input_utility_lock": ("Eingang EVU-Sperre", "Input utility lock"),
    "input_external_lock": ("Eingang Sperre extern", "Input external lock"),
    "compressor_1": ("Verdichter 1", "Compressor 1"),
    "compressor_2": ("Verdichter 2", "Compressor 2"),
    "fan": ("Ventilator", "Fan"),
    "second_heat_generator": ("2. Wärmeerzeuger", "Second heat generator"),
    "heating_pump_m13": ("Heizungspumpe M13", "Heating pump M13"),
    "hot_water_pump_m18": ("Warmwasserpumpe M18", "Hot water pump M18"),
    "mixer_m21_open": ("Mischer M21 auf", "Mixer M21 open"),
    "mixer_m21_close": ("Mischer M21 zu", "Mixer M21 close"),
    "aux_pump_m16": ("Erzeugerkreispumpe M16", "Generator circuit pump M16"),
    "flange_heater_e9": ("Flanschheizung E9", "Flange heater E9"),
    "heating_pump_m15": ("Heizkreispumpe 2 M15", "Heating circuit pump 2 M15"),
    "mixer_m22_open": ("Mischer M22 auf", "Mixer M22 open"),
    "mixer_m22_close": ("Mischer M22 zu", "Mixer M22 close"),
    "four_way_valve": ("4-Wege-Ventil", "Four-way valve"),
    "nozzle_ring_heater": ("Düsenringheizung", "Nozzle ring heater"),
    "collective_fault_h5": ("Sammelstörmeldung H5", "Collective fault H5"),
    "circulation_pump_m24": ("Zirkulationspumpe M24", "Circulation pump M24"),
    "heating_pump_m14": ("Heizungspumpe M14", "Heating pump M14"),
    "cooling_pump_m17": ("Kühlpumpe M17", "Cooling pump M17"),
    "heating_pump_m20": ("Heizungspumpe M20", "Heating pump M20"),
    "thermostat_switch_n9": ("Umschaltung Raumthermostate N9", "Room thermostat switch N9"),
    "mixer_m27_close": ("Mischer Regenerativ M27 zu", "Regenerative mixer M27 close"),
    "mixer_m27_open": ("Mischer Regenerativ M27 auf", "Regenerative mixer M27 open"),
}

LINK_DATA = {
    "host": ("IP-Adresse oder Name", "Host"),
    "port": ("Port", "Port"),
    "unit_id": ("Modbus-Adresse des WPM", "Modbus address of the WPM"),
    "device": ("Serieller Anschluss", "Serial port"),
    "baudrate": ("Baudrate", "Baud rate"),
}
LINK_HELP = {
    "host": (
        "Die Adresse des Modbus-Wandlers (etwa Waveshare RS485 TO ETH) im Heimnetz.",
        "The address of the Modbus gateway (for example Waveshare RS485 TO ETH).",
    ),
    "port": (
        "Der „Local Port“ des Wandlers, meist 502.",
        "The gateway's local port, usually 502.",
    ),
    "unit_id": (
        "Am WPM unter Einstellungen → Netzwerk → Adresse. Werkseinstellung 1.",
        "Set on the WPM under Settings → Network → Address. Factory default 1.",
    ),
    "device": (
        "Ein RS485-Adapter direkt am Home-Assistant-Rechner.",
        "An RS485 adapter connected to the Home Assistant host.",
    ),
    "baudrate": (
        "Wie am WPM eingestellt, meist 9600 (8N1).",
        "As set on the WPM, usually 9600 (8N1).",
    ),
}
MENU = {
    "tcp": ("Modbus TCP (Wandler übersetzt, Waveshare „Modbus TCP to RTU“)", "Modbus TCP (gateway translates)"),
    "rtu_over_tcp": ("RTU über TCP (Wandler reicht durch, Waveshare „None“)", "RTU over TCP (transparent gateway)"),
    "serial": ("Serieller Anschluss (RS485-Adapter)", "Serial port (RS485 adapter)"),
}
STEP_TEXT = {
    "tcp": ("Modbus TCP", "Modbus TCP"),
    "rtu_over_tcp": ("RTU über TCP", "RTU over TCP"),
    "serial": ("Serieller Anschluss", "Serial port"),
}
DESCRIPTION = (
    "Beim Speichern liest die Integration den Softwarestand und die Außentemperatur. "
    "Unterstützt ist die WPM-Software J, L und M.",
    "On saving, the integration reads the software version and the outdoor temperature. "
    "WPM software J, L and M is supported.",
)
ERRORS = {
    "cannot_connect": (
        "Keine Antwort. IP, Port, Modus des Wandlers und die Modbus-Adresse prüfen.",
        "No answer. Check host, port, gateway mode and Modbus address.",
    ),
    "in_use": (
        "Der Wandler wird schon mit anderen Einstellungen benutzt.",
        "The gateway is already in use with different settings.",
    ),
    "no_wpm": (
        "Es kam eine Antwort, aber kein gültiger Softwarestand. Ist es ein Dimplex-WPM?",
        "An answer came, but no valid software version. Is this a Dimplex WPM?",
    ),
    "software_unsupported": (
        "Softwarestand {software} wird noch nicht unterstützt (nur J, L und M).",
        "Software {software} is not supported yet (only J, L and M).",
    ),
}
EXCEPTIONS = {
    "timeout": ("Der WPM antwortet nicht: {error}", "The WPM does not answer: {error}"),
    "read_failed": ("Lesen fehlgeschlagen: {error}", "Reading failed: {error}"),
    "write_failed": ("Schreiben fehlgeschlagen: {error}", "Writing failed: {error}"),
    "value_out_of_range": (
        "Der Wert {value} liegt außerhalb des erlaubten Bereichs.",
        "The value {value} is out of range.",
    ),
    "write_blocked_software_unknown": (
        "Schreiben gesperrt: Der Softwarestand ist noch nicht gelesen.",
        "Writing blocked: the software version has not been read yet.",
    ),
    "write_blocked_software_unsupported": (
        "Schreiben gesperrt: Dieser Softwarestand wird nicht unterstützt.",
        "Writing blocked: this software version is not supported.",
    ),
    "not_loaded": (
        "Die Wärmepumpe ist nicht geladen.",
        "The heat pump is not loaded.",
    ),
    "write_blocked_outdoor_implausible": (
        "Schreiben gesperrt: Die Außentemperatur ist unplausibel, die Adressen passen vermutlich nicht.",
        "Writing blocked: the outdoor temperature is implausible, the addresses probably do not match.",
    ),
    "write_blocked_remapped": (
        "Schreiben gesperrt: Für diesen Datenpunkt ist in der Diagnose ein anderes Register oder ein anderer Faktor eingetragen. Erst dort zurücksetzen.",
        "Writing blocked: a different register or factor is set for this data point in the diagnostics. Reset it there first.",
    ),
}
ISSUES = {
    "meter_templates_active": (
        (
            "Vorlagen für den Strom der Wärmepumpe können weg",
            "Leistung und Verbrauch des Stromzählers liefert jetzt die Integration. Entferne "
            "die Template-Sensoren {entities} aus deiner YAML und starte Home Assistant neu. "
            "Lösche sie nicht aus der Liste der Entitäten: Danach bietet die Integration an, "
            "IDs, Verlauf und Statistik zu übernehmen.",
        ),
        (
            "Templates for the heat pump meter can go",
            "The integration now provides power and energy of the meter. Remove the template "
            "sensors {entities} from your YAML and restart Home Assistant. Do not delete them "
            "from the entity list: the integration then offers to take over IDs, history and "
            "statistics.",
        ),
    ),
    "yaml_package_active": (
        (
            "Das YAML-Package für den WPM läuft noch",
            "Neben der Integration fragt noch das YAML-Package (`packages/dimplex_wpm.yaml`) "
            "den WPM ab. Zwei Modbus-Verbindungen zum selben Wandler stören sich. "
            "Entferne die Datei aus `/config/packages` und starte Home Assistant neu. "
            "Danach bietet die Integration an, die alten Entitäts-IDs zu übernehmen.",
        ),
        (
            "The YAML package for the WPM is still running",
            "Besides the integration, the YAML package (`packages/dimplex_wpm.yaml`) still polls "
            "the WPM. Two Modbus connections to the same gateway interfere. Remove the file "
            "from `/config/packages` and restart Home Assistant.",
        ),
    ),
    "software_unsupported": (
        (
            "WPM-Software {software} wird nicht unterstützt",
            "Die Adressen der Integration gelten für die Software J, L und M. Bei {software} "
            "können die Werte falsch sein. Schreiben ist gesperrt.",
        ),
        (
            "WPM software {software} is not supported",
            "The addresses apply to software J, L and M. With {software} values may be wrong. "
            "Writing is blocked.",
        ),
    ),
}
MIGRATE = (
    (
        "Entitäten aus dem YAML-Package übernehmen",
        "Im Entitätsregister stehen noch Einträge aus dem früheren YAML-Package.",
        "Übernehmen",
        "{count} alte Einträge (Modbus und Template) werden entfernt. Die Entitäten der "
        "Integration bekommen deren IDs, etwa `sensor.wp_aussentemperatur` oder "
        "`select.wp_smart_grid_setzen`. Verlauf, Statistik, Dashboards und der Energy Hub "
        "laufen damit weiter. Status, Sperre und Störung liefern danach Zustände wie `heating` "
        "oder `none` statt deutschem Text; in der Oberfläche erscheinen sie weiter deutsch.",
        "Die Integration ist nicht geladen.",
        "Das YAML-Package läuft noch. Erst die Datei entfernen und neu starten.",
    ),
    (
        "Take over entities from the YAML package",
        "The entity registry still contains entries from the former YAML package.",
        "Take over",
        "{count} old entries (Modbus and template) are removed. The integration's entities "
        "take over their IDs, so history, statistics, dashboards and the Energy Hub keep working.",
        "The integration is not loaded.",
        "The YAML package is still running. Remove the file and restart first.",
    ),
)

MIGRATE_METER = (
    (
        "Stromzähler der Wärmepumpe übernehmen",
        "Übernehmen",
        "Die Integration ersetzt {entities} und übernimmt die IDs. Verlauf, Statistik, "
        "Dashboards und Automationen laufen weiter. Der Verbrauch zählt ab dem letzten Stand "
        "weiter und springt am Monatsanfang nicht mehr auf 0. Prüfe, ob unten die Sensoren "
        "deiner Stromklemme stehen.",
        "Die Integration ist nicht geladen.",
        "Die Vorlagen stehen noch in der YAML. Erst entfernen und neu starten.",
    ),
    (
        "Take over the heat pump meter",
        "Take over",
        "The integration replaces {entities} and takes over the IDs. History, statistics, "
        "dashboards and automations keep working. Energy continues from the last reading and "
        "no longer drops to 0 each month. Check that the sensors of your clamp meter are "
        "selected below.",
        "The integration is not loaded.",
        "The templates are still in your YAML. Remove them and restart first.",
    ),
)
METER_FIELDS = {
    "meter_energy": ("Stromzähler der Wärmepumpe (Energie)", "Heat pump meter (energy)"),
    "meter_power": ("Stromzähler der Wärmepumpe (Leistung)", "Heat pump meter (power)"),
}


def build(lang: int) -> dict:
    link_step = lambda t: {
        "title": STEP_TEXT[t][lang],
        "description": DESCRIPTION[lang],
        "data": {k: LINK_DATA[k][lang] for k in _fields(t)},
        "data_description": {k: LINK_HELP[k][lang] for k in _fields(t)},
    }
    steps = {
        "user": {
            "title": ("Wie ist der WPM angeschlossen?", "How is the WPM connected?")[lang],
            "menu_options": {k: v[lang] for k, v in MENU.items()},
        },
        "reconfigure": {
            "title": ("Verbindung ändern", "Change connection")[lang],
            "menu_options": {f"reconfigure_{k}": v[lang] for k, v in MENU.items()},
        },
    }
    for t in MENU:
        steps[t] = link_step(t)
        steps[f"reconfigure_{t}"] = link_step(t)
    entity = {
        "sensor": {k: {"name": v[lang]} for k, v in SENSORS.items()},
        "binary_sensor": {k: {"name": v[lang]} for k, v in BINARY.items()},
        "number": {k: {"name": v[lang]} for k, v in NUMBERS.items()},
        "select": {},
    }
    for key, name in EFFICIENCY.items():
        attributes: dict = {
            "source": {
                "name": EFFICIENCY_SOURCE[0][lang],
                "state": {k: v[lang] for k, v in EFFICIENCY_SOURCE[1].items()},
            }
        }
        if key != "coefficient_of_performance":
            attributes.update({k: {"name": v[lang]} for k, v in EFFICIENCY_ATTRIBUTES.items()})
        entity["sensor"][key] = {"name": name[lang], "state_attributes": attributes}
    for key, (name, attrs) in OPERATION.items():
        attributes = {k: {"name": v[lang]} for k, v in attrs.items()}
        if key == "last_run_time":
            attributes["mode"] = {
                "name": RUN_MODE[0][lang],
                "state": {k: v[lang] for k, v in RUN_MODE[1].items()},
            }
        entity["sensor"][key] = {"name": name[lang]}
        if attributes:
            entity["sensor"][key]["state_attributes"] = attributes
    for key, (name, states) in ENUMS.items():
        entity["sensor"][key] = {"name": name[lang], "state": {s: t[lang] for s, t in states.items()}}
    for key, (name, states) in SELECTS.items():
        entity["select"][key] = {"name": name[lang], "state": {s: t[lang] for s, t in states.items()}}
    migrate = MIGRATE[lang]
    issues = {
        key: {"title": text[lang][0], "description": text[lang][1]} for key, text in ISSUES.items()
    }
    issues["migrate_yaml_entities"] = {
        "title": migrate[0],
        "fix_flow": {
            "step": {"confirm": {"title": migrate[2], "description": migrate[3]}},
            "abort": {"not_loaded": migrate[4], "yaml_active": migrate[5]},
        },
    }
    meter = MIGRATE_METER[lang]
    issues["migrate_meter_templates"] = {
        "title": meter[0],
        "fix_flow": {
            "step": {
                "confirm": {
                    "title": meter[1],
                    "description": meter[2],
                    "data": {k: v[lang] for k, v in METER_FIELDS.items()},
                }
            },
            "abort": {"not_loaded": meter[3], "yaml_active": meter[4]},
        },
    }
    return {
        "config": {
            "step": steps,
            "error": {k: v[lang] for k, v in ERRORS.items()},
            "abort": {
                "already_configured": ("Dieser WPM ist schon eingerichtet.", "This WPM is already configured.")[lang],
                "reconfigure_successful": ("Die Verbindung wurde geändert.", "The connection was changed.")[lang],
            },
        },
        "device": {"wpm": {"name": ("Wärmepumpe", "Heat pump")[lang]}},
        "entity": entity,
        "options": {
            "step": {
                "init": {
                    "title": ("Optionen", "Options")[lang],
                    "description": (
                        "Mit einem eigenen Stromzähler an der Wärmepumpe rechnet die Effizienz mit "
                        "gemessenem Strom, und die Diagnose gleicht die Register der Wärmepumpe ab "
                        "(Leistung und den Zähler „Umweltenergie“). Raumtemperaturen und die "
                        "Beschreibung der Anlage gehen in den Export für eine KI. "
                        "Geänderte Adressen aus der Diagnose: {count}.",
                        "With your own electricity meter, efficiency uses measured energy and the "
                        "diagnosis cross-checks the heat pump registers. Room temperatures and the "
                        "system description go into the AI export. Changed addresses: {count}.",
                    )[lang],
                    "data": {
                        "meter_energy": METER_FIELDS["meter_energy"][lang],
                        "meter_power": METER_FIELDS["meter_power"][lang],
                        "room_sensors": ("Raumtemperaturen", "Room temperatures")[lang],
                        "circulation_switch": (
                            "Zirkulationspumpe (Schalter)",
                            "Circulation pump (switch)",
                        )[lang],
                        "circulation_power": (
                            "Leistung der Zirkulationspumpe",
                            "Circulation pump power",
                        )[lang],
                        "flue_gas": ("Abgastemperatur des Kamins", "Fireplace flue gas temperature")[lang],
                        "fireplace_status": ("Status der Kaminsteuerung", "Fireplace controller status")[lang],
                        "system_notes": ("Beschreibung der Anlage", "System description")[lang],
                        "reset": ("Geänderte Adressen zurücksetzen", "Reset changed addresses")[lang],
                    },
                    "data_description": {
                        "meter_energy": (
                            "Zählerstand in kWh; er darf sich monatlich zurücksetzen. Leer lassen, wenn es keinen gibt.",
                            "Energy in kWh; a monthly reset is fine. Leave empty if there is none.",
                        )[lang],
                        "meter_power": (
                            "Aktuelle Leistung in W. Eine Stromklemme reicht für den Abgleich.",
                            "Current power in W. A clamp meter is good enough for the check.",
                        )[lang],
                        "room_sensors": (
                            "Temperaturfühler in den Räumen. Damit sieht eine KI, ob die Heizkurve "
                            "tiefer darf, ohne dass es zu kalt wird.",
                            "Temperature sensors in the rooms, so an AI can judge whether the "
                            "heating curve can go lower.",
                        )[lang],
                        "circulation_switch": (
                            "Steckdose, Schalter oder Helfer, der die Zirkulationspumpe schaltet. "
                            "Das Protokoll zählt dann Laufzeit und Starts und vergleicht, wie schnell "
                            "das Warmwasser mit und ohne Zirkulation abkühlt.",
                            "Plug, switch or helper that runs the hot water circulation pump. The log "
                            "then counts its runtime and starts and compares how fast the hot water "
                            "cools with and without circulation.",
                        )[lang],
                        "circulation_power": (
                            "Leistung in W, falls die Steckdose misst. Leer lassen, wenn nicht.",
                            "Power in W if the plug measures it. Leave empty otherwise.",
                        )[lang],
                        "flue_gas": (
                            "Temperatursensor im Abgas des Kamins, etwa „Exhaust temperature“ der "
                            "S-Thermatik. Das Panel zeigt den Wert am Kamin. Ohne Status richtet sich "
                            "das Feuer nach ihm (ab 50 °C Glut, ab 250 °C volles Feuer).",
                            "Temperature sensor in the fireplace flue, e.g. “Exhaust temperature” of the "
                            "S-Thermatik. The panel shows it at the fireplace. Without a status the fire "
                            "follows it (embers from 50 °C, full fire from 250 °C).",
                        )[lang],
                        "fireplace_status": (
                            "Text-Sensor „Status“ der Kaminsteuerung (Spartherm S-Thermatik NEO über "
                            "esphome-thermatik). Danach brennt das Feuer im Bild: groß beim Anheizen, "
                            "kleiner im Abbrand, nur Glut am Ende.",
                            "Text sensor “Status” of the fireplace controller (Spartherm S-Thermatik NEO "
                            "via esphome-thermatik). The fire in the picture follows it: large while "
                            "heating up, smaller while burning down, embers at the end.",
                        )[lang],
                        "system_notes": (
                            "Für die KI: Heizkörper oder Fußbodenheizung, Wohnfläche, Baujahr, "
                            "Speicher, Kamin, Wünsche (etwa „Bad soll 23 °C haben“).",
                            "For the AI: radiators or underfloor heating, living area, year of "
                            "construction, storage tanks, wishes.",
                        )[lang],
                    },
                }
            },
        },
        "exceptions": {k: {"message": v[lang]} for k, v in EXCEPTIONS.items()},
        "issues": issues,
        "services": {
            "export_for_ai": {
                "name": ("Export für KI", "Export for AI")[lang],
                "description": (
                    "Alle Betriebsdaten, Einstellungen mit Bereichen und eine Anleitung als Text "
                    "für eine KI, die Vorschläge zur Optimierung machen soll. Liefert `markdown` "
                    "und die Rohdaten in `data`.",
                    "All operating data, settings with ranges and instructions as text for an AI "
                    "that should suggest optimisations. Returns `markdown` and the raw `data`.",
                )[lang],
                "fields": {
                    "config_entry_id": {
                        "name": ("Wärmepumpe", "Heat pump")[lang],
                        "description": (
                            "Nur nötig, wenn mehrere Wärmepumpen eingerichtet sind.",
                            "Only needed with more than one heat pump.",
                        )[lang],
                    }
                },
            }
        },
    }


def _fields(connection_type: str) -> list[str]:
    if connection_type == "serial":
        return ["device", "baudrate", "unit_id"]
    return ["host", "port", "unit_id"]


def main() -> None:
    english = build(1)
    (ROOT / "strings.json").write_text(json.dumps(english, ensure_ascii=False, indent=2) + "\n")
    (ROOT / "translations" / "en.json").write_text(
        json.dumps(english, ensure_ascii=False, indent=2) + "\n"
    )
    (ROOT / "translations" / "de.json").write_text(
        json.dumps(build(0), ensure_ascii=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
