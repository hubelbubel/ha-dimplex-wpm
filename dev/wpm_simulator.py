#!/usr/bin/env python3
"""Ein kleiner Modbus-TCP-Server, der den WPM mit den Werten aus tests/sample.py nachbildet.

Kann Coils (FC 1), Halteregister (FC 3) lesen und Register schreiben (FC 6, 16). Werte
schwanken leicht, damit sich im Panel etwas bewegt. Nur für die Entwicklung.

Aufruf: python3 dev/wpm_simulator.py [--port 15020]
"""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
import random
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import sample

ILLEGAL_FUNCTION = 1
ILLEGAL_ADDRESS = 2


class Wpm:
    """Speicher des simulierten WPM."""

    def __init__(self) -> None:
        self.holding = dict(sample.HOLDING)
        self.coils = dict(sample.COILS)

    def tick(self) -> None:
        """Lässt Temperaturen ein wenig schwanken."""
        for address in (1, 2, 3, 5, 23):
            self.holding[address] = max(0, self.holding[address] + random.choice((-1, 0, 0, 1)))

    def handle(self, pdu: bytes) -> bytes:
        function = pdu[0]
        if function == 1:
            start, count = struct.unpack(">HH", pdu[1:5])
            bits = [self.coils.get(start + i, False) for i in range(count)]
            data = bytearray((count + 7) // 8)
            for i, bit in enumerate(bits):
                if bit:
                    data[i // 8] |= 1 << (i % 8)
            return bytes([1, len(data)]) + bytes(data)
        if function == 3:
            start, count = struct.unpack(">HH", pdu[1:5])
            if start + count > 401:
                return bytes([0x83, ILLEGAL_ADDRESS])
            words = [self.holding.get(start + i, 0) & 0xFFFF for i in range(count)]
            return bytes([3, count * 2]) + struct.pack(f">{count}H", *words)
        if function == 6:
            address, value = struct.unpack(">HH", pdu[1:5])
            self.holding[address] = value
            return pdu[:5]
        if function == 16:
            start, count = struct.unpack(">HH", pdu[1:5])
            for i in range(count):
                (self.holding[start + i],) = struct.unpack(">H", pdu[6 + 2 * i : 8 + 2 * i])
            return pdu[:5]
        return bytes([function | 0x80, ILLEGAL_FUNCTION])


async def serve(port: int) -> None:
    wpm = Wpm()

    async def client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            while True:
                header = await reader.readexactly(7)
                tid, pid, length, unit = struct.unpack(">HHHB", header)
                pdu = await reader.readexactly(length - 1)
                reply = wpm.handle(pdu)
                writer.write(struct.pack(">HHHB", tid, pid, len(reply) + 1, unit) + reply)
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            writer.close()

    async def drift() -> None:
        while True:
            await asyncio.sleep(10)
            wpm.tick()

    server = await asyncio.start_server(client, "127.0.0.1", port)
    print(f"WPM-Simulator auf 127.0.0.1:{port}", flush=True)
    async with server:
        await asyncio.gather(server.serve_forever(), drift())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=15020)
    asyncio.run(serve(parser.parse_args().port))
