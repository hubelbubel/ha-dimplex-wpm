"""Registeranalyse: Fühlersuche, Vorher/Nachher und Auffälligkeiten.

Reine Funktionen ohne Home Assistant. Das Panel zeigt die Ergebnisse an; die Texte
dazu stehen dort, hier gibt es nur Codes und Zahlen.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from typing import Any

from .device import to_signed
from .points import SUPPORTED_SOFTWARE, Point

SCALES = (0.1, 1.0)
"""Faktoren, mit denen die Fühlersuche Rohwerte probiert (Temperaturen meist 0,1)."""
NOT_WRITTEN = -999
"""Rohwert −99,9 °C: Register nicht beschrieben oder Fühler fehlt."""
INVALID_RAW = frozenset({0x7FFF, 0x8000, 0xFFFF})
METER_MIN_W = 300.0
"""Erst ab dieser Leistung vergleichen; im Stillstand sagt das nichts."""
STEADY_MIN = 10.0
"""Leistungszahl erst nach so vielen Minuten Lauf prüfen (Anlaufen, Minutenmittel der Klemme)."""
METER_CHECK_MIN = 5.0
"""Register 377 und Stromzähler erst nach so vielen Minuten Lauf vergleichen."""
COP_MIN = 1.0
COP_MAX = 7.0
SPF_MIN = 2.0
SPF_MAX = 6.5


@dataclass(frozen=True)
class Candidate:
    """Ein Register, dessen Wert zum gesuchten Wert passt."""

    address: int
    raw: int
    scale: float
    value: float
    deviation: float
    used_by: str | None = None
    """Schlüssel des Datenpunkts, der diese Adresse schon liest."""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Change:
    address: int
    before: int
    after: int
    used_by: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Finding:
    """Eine Auffälligkeit. ``code`` wählt den Text im Panel, ``data`` füllt ihn."""

    code: str
    key: str | None = None
    data: Mapping[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        return {"code": self.code, "key": self.key, "data": dict(self.data or {})}


def used_addresses(points: Iterable[Point]) -> dict[int, str]:
    """Halteregister, die schon einem Datenpunkt gehören: Adresse → Schlüssel."""
    used: dict[int, str] = {}
    for point in points:
        if point.space != "holding":
            continue
        for offset in range(point.words):
            used.setdefault(point.address + offset, point.key)
    return used


def used_coils(points: Iterable[Point]) -> dict[int, str]:
    """Bits, die schon einem Datenpunkt gehören: Adresse → Schlüssel."""
    return {p.address: p.key for p in points if p.space == "coil"}


def find_candidates(
    raw: Mapping[int, int],
    target: float,
    *,
    tolerance: float = 0.5,
    scales: Iterable[float] = SCALES,
    used: Mapping[int, str] | None = None,
) -> list[Candidate]:
    """Register, deren Wert (vorzeichenbehaftet, mal Faktor) nahe am gesuchten Wert liegt.

    Sortiert nach Abweichung, bei Gleichstand der feinere Faktor zuerst.
    """
    used = used or {}
    found: list[Candidate] = []
    for address, value in raw.items():
        signed = to_signed(value)
        if signed == NOT_WRITTEN or value in INVALID_RAW:
            continue
        for scale in scales:
            scaled = round(signed * scale, 3)
            deviation = round(abs(scaled - target), 3)
            if deviation <= tolerance:
                found.append(Candidate(address, value, scale, scaled, deviation, used.get(address)))
    found.sort(key=lambda c: (c.deviation, c.scale, c.address))
    return found


def narrow(previous: Iterable[Candidate], current: Iterable[Candidate]) -> list[Candidate]:
    """Behält nur Treffer, die bei beiden Messungen mit demselben Faktor passten."""
    keep = {(c.address, c.scale) for c in previous}
    return [c for c in current if (c.address, c.scale) in keep]


def changes(
    before: Mapping[int, int], after: Mapping[int, int], used: Mapping[int, str] | None = None
) -> list[Change]:
    """Register oder Bits, die sich zwischen zwei Lesungen geändert haben, nach Adresse."""
    used = used or {}
    return [
        Change(address, before[address], after[address], used.get(address))
        for address in sorted(before.keys() & after.keys())
        if before[address] != after[address]
    ]


def findings(
    points: Iterable[Point],
    values: Mapping[str, Any],
    raw: Mapping[str, Any],
    *,
    software: str | None,
    meter_w: float | None = None,
    run_min: float | None = None,
) -> list[Finding]:
    """Auffälligkeiten aus einer Lesung.

    ``values`` sind die umgerechneten Werte je Schlüssel, ``raw`` die Rohwerte
    (Liste der Register bzw. bool für Bits). ``meter_w`` ist die Leistung des eigenen
    Stromzählers, ``run_min`` die Laufzeit des Verdichters seit dem Start.
    """
    points = list(points)
    out: list[Finding] = []
    if software is not None and software[0] not in SUPPORTED_SOFTWARE:
        out.append(Finding("software_unsupported", "software", {"software": software}))

    for point in points:
        words = raw.get(point.key)
        # Anfangs ausgeschaltete Fühler sind bekannt leer, das ist keine Auffälligkeit.
        if (
            point.enabled_default
            and point.quantity in ("temperature", "humidity")
            and isinstance(words, list)
            and words
        ):
            first = words[0]
            if first is None:
                continue
            if to_signed(first) == NOT_WRITTEN:
                out.append(Finding("not_written", point.key))
            elif first in INVALID_RAW:
                out.append(Finding("invalid_raw", point.key, {"raw": first}))
            elif first == 0:
                out.append(Finding("zero", point.key))
        if (
            point.kind == "enum"
            and isinstance(words, list)
            and words
            and words[0] is not None
            and values.get(point.key) is None
        ):
            out.append(Finding("unknown_code", point.key, {"code": words[0]}))

    outdoor = values.get("outdoor_temperature")
    if outdoor is not None and not -40 <= outdoor <= 50:
        out.append(Finding("outdoor_implausible", "outdoor_temperature", {"value": outdoor}))

    # Heizleistung und Strom des WPM sind Rechenwerte, die erst im ruhigen Lauf etwas sagen.
    # Im Stillstand oder kurz nach dem Start ergäbe sich eine sinnlose Leistungszahl.
    heat = values.get("heating_power")
    electric = meter_w if meter_w is not None else values.get("electrical_power")
    steady = (
        values.get("compressor_1") is True
        and values.get("status") != "defrost"
        and run_min is not None
        and run_min >= STEADY_MIN
    )
    if steady and heat and electric and heat > 0 and electric >= METER_MIN_W:
        cop = round(heat / electric, 2)
        if not COP_MIN <= cop <= COP_MAX:
            out.append(
                Finding(
                    "cop_implausible",
                    "heating_power",
                    {"cop": cop, "measured": meter_w is not None},
                )
            )

    heat_total = (values.get("heat_energy_heating") or 0) + (
        values.get("heat_energy_hot_water") or 0
    )
    other = values.get("environmental_energy")
    counter_known = any(p.key == "environmental_energy" and p.verified for p in points)
    if heat_total and other and not counter_known:
        ratio = round(heat_total / other, 2)
        if SPF_MIN <= ratio <= SPF_MAX:
            out.append(
                Finding("environmental_like_electric", "environmental_energy", {"ratio": ratio})
            )
        elif ratio < SPF_MIN:
            out.append(Finding("environmental_low_ratio", "environmental_energy", {"ratio": ratio}))

    if values.get("status") == "heating" and values.get("cooling_pump_m17") is True:
        out.append(Finding("cooling_pump_while_heating", "cooling_pump_m17"))
    return out


def write_block_reason(values: Mapping[str, Any], software: str | None) -> str | None:
    """Grund, warum Schreiben gesperrt ist, oder ``None``.

    Geschrieben wird erst, wenn der Softwarestand gelesen und unterstützt ist und die
    Außentemperatur plausibel ist. So landet nichts an einer falschen Adresse.
    """
    if software is None:
        return "software_unknown"
    if software[0] not in SUPPORTED_SOFTWARE:
        return "software_unsupported"
    outdoor = values.get("outdoor_temperature")
    if outdoor is None or not -40 <= outdoor <= 50:
        return "outdoor_implausible"
    return None


FACTORS = (1.0, 10.0, 100.0)
METER_TOLERANCE = 0.35
"""Eine Stromklemme ist nicht genau; bis 35 % Abweichung gilt ein Faktor als passend."""


def meter_power_check(
    raw: int | None,
    scale: float,
    meter_w: float | None,
    compressor_on: bool | None,
    run_min: float | None = None,
) -> Finding | None:
    """Vergleicht Register 377 (elektrische Leistung) mit dem eigenen Stromzähler.

    Liefert ``electrical_confirmed`` (Faktor passt), ``electrical_factor`` (anderer Faktor
    passt besser, mit Vorschlag) oder ``electrical_unclear`` (kein Faktor passt). ``None``,
    solange der Verdichter steht, erst seit kurzem läuft oder zu wenig Leistung anliegt.
    Register 377 springt beim Start früher hoch als eine Klemme mit Minutenmittel.
    """
    if raw is None or meter_w is None or meter_w < METER_MIN_W or compressor_on is not True:
        return None
    if run_min is None or run_min < METER_CHECK_MIN:
        return None
    signed = to_signed(raw)
    if signed <= 0:
        return None
    best = min(FACTORS, key=lambda f: abs(signed * f - meter_w))
    deviation = abs(signed * best - meter_w) / meter_w
    data = {"raw": signed, "meter": round(meter_w), "scale": scale}
    if deviation > METER_TOLERANCE:
        return Finding("electrical_unclear", "electrical_power", data)
    if abs(best - scale) < 1e-9:
        return Finding(
            "electrical_confirmed", "electrical_power", {**data, "value": signed * scale}
        )
    return Finding(
        "electrical_factor",
        "electrical_power",
        {**data, "suggest": best, "value": signed * scale, "value_suggest": signed * best},
    )
