"""Kleine Helfer: Verbindungsparameter und Änderungen aus den Optionen."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.const import CONF_DEVICE, CONF_HOST, CONF_PORT, CONF_TYPE
from modbus_connection import ModbusSerialParams, ModbusTcpParams

from .const import CONF_BAUDRATE, CONF_OVERRIDES, TYPE_RTU_OVER_TCP, TYPE_SERIAL
from .wpm import POINTS_BY_KEY, Override, Point


def create_modbus_params(data: Mapping[str, Any]) -> ModbusSerialParams | ModbusTcpParams:
    """Verbindungsparameter aus den Daten des Eintrags.

    Modbus TCP: Der Waveshare steht auf „Modbus TCP to RTU“ und übersetzt selbst.
    RTU über TCP: Der Waveshare reicht die seriellen Rahmen nur durch („transparent“).
    """
    if data[CONF_TYPE] == TYPE_SERIAL:
        return ModbusSerialParams(device=data[CONF_DEVICE], baudrate=data[CONF_BAUDRATE])
    if data[CONF_TYPE] == TYPE_RTU_OVER_TCP:
        return ModbusSerialParams(
            device=f"socket://{data[CONF_HOST]}:{data[CONF_PORT]}", framer="rtu"
        )
    return ModbusTcpParams(host=data[CONF_HOST], port=data[CONF_PORT])


def overrides_from_options(options: Mapping[str, Any]) -> dict[str, Override]:
    """Die vom Nutzer gespeicherten Adress- und Faktoränderungen.

    Änderungen, die inzwischen dem Standard entsprechen (etwa nach einem Update, das die
    gefundene Adresse übernommen hat), fallen weg.
    """
    result: dict[str, Override] = {}
    for key, value in (options.get(CONF_OVERRIDES) or {}).items():
        base = POINTS_BY_KEY.get(key)
        if base is None:
            continue
        override = Override.from_dict(value)
        address = None if override.address == base.address else override.address
        scale = None if override.scale == base.scale else override.scale
        if address is not None or scale is not None:
            result[key] = Override(address=address, scale=scale)
    return result


def platform_of(point: Point) -> str:
    """Die Plattform, auf der ein Datenpunkt als Entität erscheint."""
    if point.space == "coil":
        return "binary_sensor"
    if point.writable:
        return "select" if point.kind == "enum" else "number"
    return "sensor"
