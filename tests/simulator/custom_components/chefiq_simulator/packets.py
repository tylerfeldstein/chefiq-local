"""Packets as a Chef iQ thermometer says them, after the layouts in chefiq_ble/parser.py. Temperatures are in °F here and in tenths of a °C on the
air. Protocol 5 was compared with real probes; 4 and 3 follow the description only. The last two bytes of a packet are a checksum that
nobody has worked out. The one here is invented, and nothing reads it.
"""

import binascii
import struct

NO_READING = 0x7FFF


def _raw(fahrenheit):
    return struct.pack("<h", NO_READING if fahrenheit is None else round((fahrenheit - 32) / 0.18))


def _chip(fahrenheit):
    return round((fahrenheit - 32) / 1.8)


def _packet(kind, protocol, content):
    message = bytes([kind, protocol << 4]) + content
    return message + binascii.crc_hqx(message, 0).to_bytes(2, "little")


def _address(address):
    return bytes.fromhex(address.replace(":", ""))


def name(protocol, says):
    return _packet(0, protocol, says.encode()[:12].ljust(12, b"\0"))


def temperatures(protocol, address, air, tips, food=None, battery=100, chip=70):
    """food: what the probe takes for the temperature of the food, the coldest sensor if it is not given."""
    food = min((t for t in tips if t is not None), default=None) if food is None else food
    if protocol == 5:
        return _packet(1, 5, b"".join(map(_raw, (air, food, *tips, air))))
    if protocol == 4:
        return _packet(1, 4, bytes([battery, _chip(chip)]) + b"".join(map(_raw, (air, food, *tips[:3]))))
    return _packet(1, protocol, _address(address) + bytes([battery, _chip(chip)]) + _raw(food) + _raw(air))


def status(protocol, address, battery=100, chip=70):
    """None for protocol 2 and 3, which do not have it."""
    if protocol == 5:
        return _packet(3, 5, _address(address) + bytes([battery, _chip(chip), 0x1E, 1, 3, 2, 1]))
    return _packet(3, 4, _address(address)) if protocol == 4 else None


STATION = bytes.fromhex("5075") + bytes(range(1, 18)) + b"\x05"   # as long as what an iQ Sense says, but its content is invented, except for the end
STATION_OPENS = STATION[:-1] + b"\x01"                            # somebody may pair with it


def report(address, number, tips, air, docked=False, moment=0, signal=-45, battery=90, chip=77, linked=True):
    """What a base station says about a probe over a connection, in the layout of a real one with firmware 4.2.3. None in tips: no reading."""
    def number_of(value):
        return struct.pack("<f", float("nan") if value is None else value)
    food = min((t for t in tips if t is not None), default=None)
    rows = [(0x10, 0x0D, _address(address)), (0x19, 2, bytes([number])), (0x15, 0x0B, b"INVENTED"), (0x17, 0x0B, f"Probe {number}".encode()), (0x18, 0, bytes([linked])), (0x1D, 0, b"\x01"),
            (0x20, 0, bytes([not docked])), (0x12, 2, b"\x01"), (0x00, 6, struct.pack("<I", moment)), (0x21, 1, struct.pack("b", signal)), (0x22, 2, bytes([battery])), (0x23, 9, number_of(chip)),
            (0x24, 9, number_of(food)), (0x25, 9, number_of(air)), (0x26, 0, b"\0"), (0x27, 0, b"\0"), *((0x28 + i, 9, number_of(tip)) for i, tip in enumerate(tips)), (0x2C, 9, number_of(air))]
    return b"".join(struct.pack("<HBB", tag, kind, len(value)) + value for tag, kind, value in rows)
