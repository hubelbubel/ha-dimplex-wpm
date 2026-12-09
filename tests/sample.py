"""Rohwerte eines simulierten WPM (HPL 12S-TUW, Software M3.11), wie an der Anlage gelesen.

Grundlage ist die Auswertung vom 08.12.2026: Außen 2,5 °C, Vorlauf 28,4 °C, Warmwasser
50,4 °C, Status Heizen, Verdichter 1 und Ventilator laufen. Der Regenerativspeicher (R13)
liegt wie an der Anlage auf Register 25; Register 10 zeigt 0 °C.
"""

from __future__ import annotations

HOLDING: dict[int, int] = {
    1: 25,  # Außen 2,5 °C
    2: 254,  # Rücklauf 25,4 °C
    3: 504,  # Warmwasser 50,4 °C
    5: 284,  # Vorlauf 28,4 °C
    6: 0,
    7: 0,
    10: 0,  # laut Wiki R13, an der Anlage 0
    11: 0,
    12: 0,
    13: 0,
    14: 0,
    25: 583,  # Kamin-Speicher (R13) an der Anlage: Register 25, hier 58,3 °C
    46: 200,
    47: 20,
    53: 262,
    58: 500,
    65: 13,  # M
    66: 3,
    67: 11,
    71: 120,
    72: 5295,
    73: 0,
    74: 5124,
    75: 3,
    76: 9100,
    77: 1400,
    78: 2,
    103: 2,  # Heizen
    104: 0,
    105: 0,
    106: 0,
    112: 0xFC19,  # −99,9
    150: 584,  # andere Temperatur in der Nähe, damit die Suche eingrenzen muss
    201: 58,  # Zahl ohne Komma, passt mit Faktor 1
    222: 1,  # Winter
    223: 0,
    224: 0,
    243: 19,  # Parallelverschiebung 0 K
    244: 35,
    245: 45,
    252: 7,
    254: 50,
    255: 55,
    303: 5198,
    304: 2,
    305: 0,
    306: 6030,
    307: 0,
    308: 0,
    334: 8105,
    335: 0,
    336: 0,
    337: 0,
    352: 45,
    374: 0,
    375: 57,
    377: 80,
}

COILS: dict[int, bool] = {
    3: False,
    4: False,
    5: False,
    6: False,
    41: True,
    42: False,
    43: True,
    44: False,
    45: True,  # im Display kein passender Ausgang
    46: False,
    47: False,
    48: True,  # Display: Mischer 2. Heizkreis M22 Zu
    49: True,  # Display: Erzeugerkreispumpe M16 An
    50: False,
    51: True,  # Display: Heizkreispumpe 2 M15 An
    57: False,
    59: True,  # im Display kein passender Ausgang
    60: True,  # Kühlpumpe M17 meldet im Heizbetrieb „in Betrieb“
    61: False,
    66: False,
}


# Ein Stück vom 09.12.2026, nachgestellt aus dem Logbuch der Anlage: Minuten, Lage und die
# Bits, die dabei an waren (41 Verdichter, 43 Ventilator, 45 M13, 46 M18, 49 M16).
DAY_9_DECEMBER: list[tuple[float, str, frozenset[int]]] = [
    (40, "off", frozenset({45})),
    (1, "locked_pump_prerun", frozenset({45, 49})),
    (15, "heating", frozenset({41, 43, 45, 49})),
    (4, "flow_monitoring", frozenset({41, 43, 45, 49})),
    (5, "defrost", frozenset({41, 45, 49})),
    (10, "heating", frozenset({41, 43, 45, 49})),
    (30, "off", frozenset({45})),
    (0.5, "locked_pump_prerun", frozenset({45, 46})),
    (0.5, "locked_pump_prerun", frozenset({46})),
    (28, "hot_water", frozenset({41, 43, 46})),
    (5, "off", frozenset({45})),
    (12, "locked_regenerative", frozenset({45, 49})),
    (1, "off", frozenset({45})),
]


def load(unit: object) -> None:
    """Füllt eine ``MockModbusUnit`` mit den Beispielwerten."""
    unit.load_raw({"holding": HOLDING, "coil": COILS})  # type: ignore[attr-defined]
