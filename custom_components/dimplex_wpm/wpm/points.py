"""Datenpunkte des Dimplex-Wärmepumpenmanagers (WPM, Software J/L/M) über Modbus.

Quelle: Dimplex Wiki „Modbus RTU – Datenpunktliste“ (Spalte WPM-Software J/L/M),
abgeglichen an einer HPL 12S-TUW mit WPM-Software M3.11. Was dort nicht sicher
bestätigt ist, trägt ``verified=False`` und einen Hinweis in ``note``.

Dieses Modul kennt Home Assistant nicht.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

Space = Literal["holding", "coil"]
Kind = Literal["number", "counter3", "software", "enum", "bool"]
Quantity = Literal[
    "temperature",
    "power",
    "energy",
    "duration",
    "humidity",
    "state",
    "setting",
    "info",
]


@dataclass(frozen=True, kw_only=True)
class Point:
    """Ein Datenpunkt: wo er liegt und wie der Rohwert zu lesen ist."""

    key: str
    space: Space
    address: int
    kind: Kind = "number"
    quantity: Quantity = "info"
    signed: bool = False
    scale: float = 1.0
    offset: float = 0.0
    options: Mapping[int, str] | None = None
    writable: bool = False
    minimum: float | None = None
    maximum: float | None = None
    step: float = 1.0
    slow: bool = False
    """Nur alle paar Minuten lesen (Einstellungen, Zähler, Softwarestand)."""
    verified: bool = True
    """An der Anlage bestätigt. Sonst zeigt die Diagnose den Hinweis ``note``."""
    note: str = ""
    enabled_default: bool = True
    legacy: tuple[str, ...] = field(default=())
    """Entitäts-IDs aus dem früheren YAML-Package, die dieser Punkt übernimmt."""
    only_running: bool = False
    """Rechenwert des WPM, der bei stehendem Verdichter nicht auf 0 fällt: dann gilt 0."""

    @property
    def words(self) -> int:
        """Anzahl der Register, die der Punkt belegt."""
        return 3 if self.kind in ("counter3", "software") else 1


STATUS = {
    0: "off",
    1: "off",
    2: "heating",
    3: "pool",
    4: "hot_water",
    5: "cooling",
    10: "defrost",
    11: "flow_monitoring",
    24: "mode_switch_delay",
    30: "locked",
}

LOCK = {
    0: "none",
    2: "flow_rate",
    5: "function_check",
    6: "limit_high_temperature",
    7: "system_check",
    8: "cooling_switch_delay",
    9: "pump_prerun",
    10: "minimum_standstill",
    11: "grid_load",
    12: "switching_cycle",
    13: "hot_water_reheating",
    14: "regenerative",
    15: "utility_lock",
    16: "soft_starter",
    17: "flow",
    18: "limit_heat_pump",
    19: "high_pressure",
    20: "low_pressure",
    21: "limit_heat_source",
    23: "system_limit",
    24: "primary_circuit_load",
    25: "external_lock",
    29: "inverter",
    31: "warm_up",
    33: "evd_initialisation",
    34: "second_generator_released",
    35: "fault",
}

FAULT = {
    0: "none",
    1: "n17_1",
    2: "n17_2",
    3: "n17_3",
    4: "n17_4",
    6: "expansion_valve",
    10: "wpio",
    12: "inverter",
    13: "wqif",
    15: "sensor",
    16: "low_pressure_brine",
    19: "primary_circuit",
    20: "defrost",
    21: "low_pressure_brine_2",
    22: "hot_water",
    23: "compressor_load",
    24: "coding",
    25: "low_pressure",
    26: "frost_protection",
    28: "high_pressure",
    29: "temperature_difference",
    30: "hot_gas_thermostat",
    31: "flow",
    32: "warm_up",
}

SENSOR_FAULT = {
    0: "none",
    1: "r1",
    2: "r2",
    3: "r3",
    4: "r7",
    5: "r9",
    6: "r5",
    7: "r13_circuit_3",
    8: "r13_regenerative",
    9: "room_1",
    10: "room_2",
    11: "r6",
    12: "r24",
    14: "r23",
    15: "r25",
    16: "r26",
    17: "humidity_1",
    18: "humidity_2",
    19: "frost_protection",
    20: "hot_gas",
    21: "r2_1",
    22: "r20",
    23: "r11",
    24: "r4",
    26: "r22",
    28: "r2_2",
    29: "rtm_econ",
    30: "r39",
    37: "oil_compressor_1",
    39: "oil_compressor_2",
    41: "hot_gas_compressor_1",
    43: "hot_gas_compressor_2",
    45: "evaporator_air_inlet",
    48: "flow_secondary",
    49: "pressure_secondary",
    50: "flow_primary",
    51: "pressure_primary",
    52: "suction_gas",
}

OPERATING_MODE = {
    0: "summer",
    1: "winter",
    2: "vacation",
    3: "party",
    4: "second_heat_generator",
    5: "cooling",
}

SMART_GRID = {
    0: "hardware_input",
    10: "normal",
    11: "boost",
    12: "setback",
    13: "strong_boost",
}

EXTERNAL_LOCK = {0: "hardware_input", 10: "inactive", 11: "active"}

OUTPUT_NOTE = (
    "Dimplex dokumentiert die Ausgänge nur für Software J und L. "
    "Bei Software M können sie verschoben sein: mit dem Display vergleichen."
)
NO_DISPLAY = (
    " Im Heizbetrieb an, das Display (M3.11) zeigt dazu aber keinen eingeschalteten Ausgang."
)
RECORDING_NOTE = (
    "Nicht von Dimplex dokumentiert, zugeordnet nach dem Mitschnitt der Ein- und Ausgänge "
    "an einer HPL 12S-TUW mit Software M3.11."
)
SAME_AS_HEATING_PUMPS = (
    " Im Mitschnitt schalten Bit 45, 51 und 59 immer gleich: an in Heizen, Pause und Sperre, "
    "aus bei Warmwasser."
)
NO_SENSOR_NOTE = "Lieferte an der Anlage dauerhaft 0,0: vermutlich kein Fühler angeschlossen."


def _temp(key: str, address: int, legacy: str, **kw: object) -> Point:
    return Point(
        key=key,
        space="holding",
        address=address,
        quantity="temperature",
        signed=True,
        scale=0.1,
        legacy=(legacy,),
        **kw,  # type: ignore[arg-type]
    )


def _runtime(key: str, address: int, legacy: str, **kw: object) -> Point:
    return Point(
        key=key,
        space="holding",
        address=address,
        quantity="duration",
        slow=True,
        legacy=(legacy,),
        **kw,  # type: ignore[arg-type]
    )


def _coil(key: str, address: int, legacy: str = "", **kw: object) -> Point:
    return Point(
        key=key,
        space="coil",
        address=address,
        kind="bool",
        quantity="state",
        legacy=(legacy,) if legacy else (),
        **kw,  # type: ignore[arg-type]
    )


def _setting(
    key: str, address: int, legacy: str, minimum: float, maximum: float, **kw: object
) -> Point:
    return Point(
        key=key,
        space="holding",
        address=address,
        quantity="setting",
        writable=True,
        minimum=minimum,
        maximum=maximum,
        slow=True,
        legacy=(legacy,),
        **kw,  # type: ignore[arg-type]
    )


POINTS: tuple[Point, ...] = (
    # Temperaturen
    _temp("outdoor_temperature", 1, "sensor.wp_aussentemperatur"),
    _temp("return_temperature", 2, "sensor.wp_rucklauftemperatur"),
    _temp("hot_water_temperature", 3, "sensor.wp_warmwassertemperatur"),
    _temp("flow_temperature", 5, "sensor.wp_vorlauftemperatur"),
    _temp(
        "source_inlet_temperature",
        6,
        "sensor.wp_warmequelle_eintritt",
        enabled_default=False,
        note=NO_SENSOR_NOTE,
    ),
    _temp(
        "source_outlet_temperature",
        7,
        "sensor.wp_warmequelle_austritt",
        enabled_default=False,
        note=NO_SENSOR_NOTE,
    ),
    _temp(
        "regenerative_temperature",
        25,
        "sensor.wp_regenerativspeicher_temperatur",
        note=(
            "An der Anlage per Fühlersuche gefunden und bestätigt (Register 25). Das Dimplex-Wiki "
            "nennt Register 10 „Temperatur 3. Heizkreis (R13)“; das zeigt hier 0 °C."
        ),
    ),
    _temp("room_temperature_1", 11, "sensor.wp_raumtemperatur_1", enabled_default=False),
    _temp("room_temperature_2", 12, "sensor.wp_raumtemperatur_2", enabled_default=False),
    Point(
        key="room_humidity_1",
        space="holding",
        address=13,
        quantity="humidity",
        scale=0.1,
        enabled_default=False,
        note=NO_SENSOR_NOTE,
        legacy=("sensor.wp_raumfeuchte_1",),
    ),
    Point(
        key="room_humidity_2",
        space="holding",
        address=14,
        quantity="humidity",
        scale=0.1,
        enabled_default=False,
        note=NO_SENSOR_NOTE,
        legacy=("sensor.wp_raumfeuchte_2",),
    ),
    _temp("return_target_temperature", 53, "sensor.wp_rucklaufsolltemperatur"),
    _temp("hot_water_target_current", 58, "sensor.wp_warmwasser_soll_aktuell"),
    # Leistung (ab Software M 3.5)
    Point(
        key="heating_power",
        space="holding",
        address=375,
        quantity="power",
        signed=True,
        scale=10.0,
        verified=False,
        only_running=True,
        note=(
            "Faktor 10 wie bei Dimplex („W/10“). Mit Faktor 100 ergab sich an der Anlage eine "
            "Leistungszahl von 30; mit 10 sind es etwa 3. Noch über ein paar Tage bestätigen. "
            "Rechenwert des WPM, kein Messwert: Bei stehendem Verdichter zeigt das Register "
            "weiter einige Hundert Watt, die Entität dann 0 W."
        ),
        legacy=("sensor.wp_heizleistung",),
    ),
    Point(
        key="electrical_power",
        space="holding",
        address=377,
        quantity="power",
        signed=True,
        scale=10.0,
        only_running=True,
        note=(
            "Faktor 10 an der Anlage mit einer Stromklemme bestätigt. Rechenwert des WPM, kein "
            "Messwert: im Lauf etwa 20 % unter der Klemme (2,2 statt 2,8 kW), bei stehendem "
            "Verdichter weiter rund 800 W und nach dem Abschalten 30 min langsam fallend. Die "
            "Entität zeigt deshalb 0 W, solange der Verdichter steht. Zum Regeln einen echten "
            "Stromzähler oder eine Stromklemme nehmen."
        ),
        legacy=("sensor.wp_elektrische_leistung",),
    ),
    # Systemstatus
    Point(
        key="status",
        space="holding",
        address=103,
        kind="enum",
        quantity="state",
        options=STATUS,
        legacy=("sensor.wp_status",),
    ),
    Point(
        key="lock",
        space="holding",
        address=104,
        kind="enum",
        quantity="state",
        options=LOCK,
        legacy=("sensor.wp_sperre",),
    ),
    Point(
        key="fault",
        space="holding",
        address=105,
        kind="enum",
        quantity="state",
        options=FAULT,
        legacy=("sensor.wp_storung",),
    ),
    Point(
        key="sensor_fault",
        space="holding",
        address=106,
        kind="enum",
        quantity="state",
        options=SENSOR_FAULT,
        legacy=("sensor.wp_sensorfehler",),
    ),
    Point(
        key="software",
        space="holding",
        address=65,
        kind="software",
        slow=True,
        legacy=("sensor.wp_softwarestand",),
    ),
    # Betriebsart und Funktionen
    Point(
        key="operating_mode",
        space="holding",
        address=222,
        kind="enum",
        quantity="setting",
        options=OPERATING_MODE,
        writable=True,
        legacy=("select.wp_betriebsmodus_setzen",),
    ),
    Point(
        key="smart_grid",
        space="holding",
        address=374,
        kind="enum",
        quantity="setting",
        options=SMART_GRID,
        writable=True,
        legacy=("select.wp_smart_grid_setzen",),
    ),
    Point(
        key="external_lock",
        space="holding",
        address=337,
        kind="enum",
        quantity="setting",
        options=EXTERNAL_LOCK,
        writable=True,
        legacy=("select.wp_sperre_extern_setzen",),
    ),
    _setting("party_hours", 223, "number.wp_partystunden_setzen", 0, 72),
    _setting("vacation_days", 224, "number.wp_urlaubstage_setzen", 0, 150),
    # Heizkreis 1
    _setting("parallel_shift", 243, "number.wp_parallelverschiebung_setzen", -19, 19, offset=-19.0),
    _setting("heating_curve_end", 245, "number.wp_heizkurvenendpunkt_setzen", 20, 70),
    _setting(
        "heating_hysteresis",
        47,
        "number.wp_heizkreis_1_hysterese_setzen",
        0.5,
        5,
        scale=0.1,
        step=0.1,
    ),
    _setting(
        "room_target_temperature",
        46,
        "number.wp_raumsolltemperatur_setzen",
        15,
        30,
        scale=0.1,
        step=0.5,
        enabled_default=False,
    ),
    _setting(
        "fixed_target_temperature",
        244,
        "number.wp_festwertsolltemperatur_setzen",
        18,
        60,
        enabled_default=False,
    ),
    # Warmwasser
    _setting("hot_water_target", 254, "number.wp_warmwasser_solltemperatur_setzen", 30, 60),
    _setting("hot_water_maximum", 255, "number.wp_warmwasser_maximaltemperatur_setzen", 40, 65),
    _setting("hot_water_minimum", 352, "number.wp_warmwasser_minimaltemperatur_setzen", 10, 50),
    _setting("hot_water_hysteresis", 252, "number.wp_warmwasser_hysterese_setzen", 2, 15),
    # Laufzeiten in Stunden
    _runtime("runtime_aux_pump", 71, "sensor.wp_laufzeit_zusatzumwalzpumpe"),
    _runtime("runtime_compressor_1", 72, "sensor.wp_laufzeit_verdichter_1"),
    _runtime("runtime_compressor_2", 73, "sensor.wp_laufzeit_verdichter_2", enabled_default=False),
    _runtime("runtime_fan", 74, "sensor.wp_laufzeit_ventilator"),
    _runtime("runtime_second_generator", 75, "sensor.wp_laufzeit_2_warmeerzeuger"),
    _runtime("runtime_heating_pump", 76, "sensor.wp_laufzeit_heizungspumpe"),
    _runtime("runtime_hot_water_pump", 77, "sensor.wp_laufzeit_warmwasserpumpe"),
    _runtime("runtime_flange_heater", 78, "sensor.wp_laufzeit_flanschheizung"),
    # Wärme- und Energiemengen in kWh (Teil 1 + Teil 2 × 10.000 + Teil 3 × 100.000.000)
    Point(
        key="heat_energy_heating",
        space="holding",
        address=303,
        kind="counter3",
        quantity="energy",
        slow=True,
        legacy=("sensor.wp_warmemenge_heizen",),
    ),
    Point(
        key="heat_energy_hot_water",
        space="holding",
        address=306,
        kind="counter3",
        quantity="energy",
        slow=True,
        legacy=("sensor.wp_warmemenge_warmwasser",),
    ),
    Point(
        key="environmental_energy",
        space="holding",
        address=334,
        kind="counter3",
        quantity="energy",
        slow=True,
        note=(
            "Dimplex nennt die Register „Umweltenergie“. Es ist der Stromverbrauch in kWh, den der "
            "WPM ausrechnet, nicht misst. An der Anlage zeigte er im Mittel 57 % der Stromklemme."
        ),
        legacy=("sensor.wp_umweltenergie",),
    ),
    # Eingänge
    _coil("input_smart_grid_1", 3, "binary_sensor.wp_eingang_smart_grid_1"),
    _coil("input_smart_grid_2", 4, "binary_sensor.wp_eingang_smart_grid_2"),
    _coil("input_utility_lock", 5, "binary_sensor.wp_eingang_evu_sperre"),
    _coil("input_external_lock", 6, "binary_sensor.wp_eingang_sperre_extern"),
    # Ausgänge
    _coil("compressor_1", 41, "binary_sensor.wp_verdichter_1"),
    _coil("compressor_2", 42, "binary_sensor.wp_verdichter_2", enabled_default=False),
    _coil("fan", 43, "binary_sensor.wp_ventilator"),
    _coil("second_heat_generator", 44, "binary_sensor.wp_2_warmeerzeuger"),
    _coil(
        "heating_pump_m13",
        45,
        "binary_sensor.wp_heizungspumpe_m13",
        verified=False,
        note=OUTPUT_NOTE + NO_DISPLAY + SAME_AS_HEATING_PUMPS,
    ),
    _coil("hot_water_pump_m18", 46, "binary_sensor.wp_warmwasserpumpe_m18"),
    _coil(
        "mixer_m21_open",
        47,
        "binary_sensor.wp_mischer_m21_auf",
        verified=False,
        note=OUTPUT_NOTE,
        enabled_default=False,
    ),
    _coil(
        "mixer_m21_close",
        48,
        "binary_sensor.wp_mischer_m21_zu",
        verified=False,
        note=OUTPUT_NOTE + " Das Display zeigte „Mischer 2. Heizkreis M22 Zu“, als das Bit an war. "
        "M22 zu ist aber Bit 53. Im Mitschnitt 12 Tage dauernd an, in jeder Lage: "
        "passt zu einem Mischer, der zu bleibt.",
        enabled_default=False,
    ),
    _coil(
        "aux_pump_m16",
        49,
        "binary_sensor.wp_zusatzumwalzpumpe_m16",
        note="Heißt im Display (M3.11) „Erzeugerkreispumpe M16“.",
    ),
    _coil("flange_heater_e9", 50, "binary_sensor.wp_flanschheizung_e9"),
    _coil(
        "heating_pump_m15",
        51,
        "binary_sensor.wp_heizungspumpe_m15",
        verified=False,
        note=OUTPUT_NOTE
        + " Passte im Heizbetrieb zum Display („Heizkreispumpe 2 M15 An“)."
        + SAME_AS_HEATING_PUMPS,
    ),
    _coil(
        "mixer_m22_open",
        52,
        verified=False,
        note=OUTPUT_NOTE + " Im Mitschnitt (12 Tage) nur 23 kurze Impulse, meist direkt nach dem "
        "Abtauen, wenn der Vorlauf kalt ist.",
        enabled_default=False,
    ),
    _coil(
        "mixer_m22_close",
        53,
        verified=False,
        note=OUTPUT_NOTE + " Im Mitschnitt (12 Tage) kurze Impulse unter 30 s, etwa einmal pro "
        "Minute, in jeder Lage, wie bei einem Mischer.",
        enabled_default=False,
    ),
    _coil(
        "four_way_valve",
        54,
        verified=False,
        note=RECORDING_NOTE + " In 12 Tagen bei allen 53 Abtauungen an, mit deren Ende aus, "
        "sonst nie.",
    ),
    _coil(
        "nozzle_ring_heater",
        55,
        verified=False,
        note=RECORDING_NOTE + " Wahrscheinlich: in 12 Tagen bei 48 von 53 Abtauungen an, alle "
        "bis 6,8 °C außen; ab 7,6 °C blieb das Bit aus.",
    ),
    _coil("collective_fault_h5", 57, "binary_sensor.wp_sammelstormeldung_h5"),
    _coil(
        "circulation_pump_m24",
        58,
        verified=False,
        note=RECORDING_NOTE + " Jeden Tag zweimal 30 min an, wie die Zeitfenster 06:00–06:30 "
        "und 16:00–16:30 der Zirkulation; die Uhr des WPM ging dabei rund 15 min vor.",
    ),
    _coil(
        "heating_pump_m14",
        59,
        "binary_sensor.wp_heizungspumpe_m14",
        verified=False,
        note=OUTPUT_NOTE + NO_DISPLAY + SAME_AS_HEATING_PUMPS,
        enabled_default=False,
    ),
    _coil(
        "cooling_pump_m17",
        60,
        "binary_sensor.wp_kuhlpumpe_m17",
        verified=False,
        note=OUTPUT_NOTE + NO_DISPLAY + " Im Mitschnitt 12 Tage dauernd an, auch ohne Kühlen: "
        "wohl kein Pumpenausgang.",
        enabled_default=False,
    ),
    _coil(
        "heating_pump_m20",
        61,
        "binary_sensor.wp_heizungspumpe_m20",
        verified=False,
        note=OUTPUT_NOTE,
        enabled_default=False,
    ),
    _coil(
        "thermostat_switch_n9",
        66,
        "binary_sensor.wp_umschaltung_raumthermostate_heizen_kuhlen_n9",
        verified=False,
        note=OUTPUT_NOTE,
        enabled_default=False,
    ),
    _coil(
        "mixer_m27_close",
        73,
        verified=False,
        note=RECORDING_NOTE + " Dauernd an; aus während „Sperre Regenerativ“ (Kamin-Speicher "
        "warm genug) und kurz nach manchen Abtauungen.",
    ),
    _coil(
        "mixer_m27_open",
        74,
        verified=False,
        note=RECORDING_NOTE + " Zu Beginn jeder „Sperre Regenerativ“ kurz an, dazu nach "
        "manchen Abtauungen, wenn der Speicher mindestens 27 °C hat.",
    ),
)

POINTS_BY_KEY: dict[str, Point] = {p.key: p for p in POINTS}

SUPPORTED_SOFTWARE = frozenset({"J", "L", "M"})
"""Software H nutzt andere Adressen und wird (noch) nicht unterstützt."""

LEGACY_UNIQUE_ID_PREFIX = "dimplex_wpm_"
"""Präfix der unique_id im früheren YAML-Package (Modbus- und Template-Entitäten)."""
