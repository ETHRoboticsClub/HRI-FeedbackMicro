#!/usr/bin/env python3
"""Send feedback frames to the actuator board over Bluetooth LE.

    pip install bleak
    python3 tools/ble_send.py                # test pattern: ERMs pulse in turn, servos sway
    python3 tools/ble_send.py --rate 200     # frames per second (default 100)

The board advertises as "HRI-Feedback" (cfg::BLE_NAME) with the Nordic UART Service.
Frames are the same bytes as over USB (src/frame_reader.h), written to the RX characteristic.

To send from the simulation, reuse BoardLink:

    async with BoardLink() as board:
        await board.send(pressure=[p0, p1, p2, p3], wrist_deg=[w0, w1])

macOS: the first run asks for Bluetooth permission for the terminal app.
"""
import argparse
import asyncio
import binascii
import math
import struct
import time

from bleak import BleakClient, BleakScanner

BOARD_NAME = "HRI-Feedback"
NUS_RX = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"
TYPE_FEEDBACK = 0x01


def encode_frame(seq, pressure, wrist_deg):
    """30 bytes: AA 55 | type | seq | 4 x f32 pressure | 2 x f32 wrist | crc16 (little-endian)."""
    body = struct.pack("<BB4f2f", TYPE_FEEDBACK, seq & 0xFF, *pressure, *wrist_deg)
    return b"\xaa\x55" + body + struct.pack("<H", binascii.crc_hqx(body, 0xFFFF))


class BoardLink:
    def __init__(self, name=BOARD_NAME, scan_timeout=10.0):
        self.name = name
        self.scan_timeout = scan_timeout
        self.client = None
        self.seq = 0

    async def __aenter__(self):
        device = await BleakScanner.find_device_by_name(self.name, timeout=self.scan_timeout)
        if device is None:
            raise SystemExit(f'No BLE device named "{self.name}" found. Is the board powered and not connected elsewhere?')
        self.client = BleakClient(device)
        await self.client.connect()
        self.chunk = max(20, self.client.mtu_size - 3)  # bytes per write; frames may span writes
        print(f"connected to {device.name} ({device.address}), MTU {self.client.mtu_size}")
        return self

    async def __aexit__(self, *exc):
        await self.client.disconnect()

    async def send(self, pressure, wrist_deg):
        frame = encode_frame(self.seq, pressure, wrist_deg)
        self.seq += 1
        for i in range(0, len(frame), self.chunk):
            await self.client.write_gatt_char(NUS_RX, frame[i : i + self.chunk], response=False)


async def test_pattern(rate, name):
    period = 1.0 / rate
    async with BoardLink(name) as board:
        print(f"sending {rate} frames/s, Ctrl+C to stop")
        t0 = time.monotonic()
        next_t = t0
        while True:
            t = time.monotonic() - t0
            # ERMs: one at a time, 0 -> 15 N -> 0, each for 1 s
            active = int(t) % 4
            pressure = [15.0 * math.sin(math.pi * (t % 1.0)) if i == active else 0.0 for i in range(4)]
            # servos: +-60 deg, 4 s period, the second one a quarter period behind
            wrist = [60.0 * math.sin(2 * math.pi * t / 4), 60.0 * math.cos(2 * math.pi * t / 4)]
            await board.send(pressure, wrist)
            next_t += period
            await asyncio.sleep(max(0.0, next_t - time.monotonic()))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rate", type=float, default=100.0, help="frames per second (default 100)")
    ap.add_argument("--name", default=BOARD_NAME, help=f'BLE name to connect to (default "{BOARD_NAME}")')
    args = ap.parse_args()
    try:
        asyncio.run(test_pattern(args.rate, args.name))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
