"""What a base station (iQ Sense) says about its probes, once somebody has paired it.

A report is a row of [tag, 2 bytes][type, 1 byte][length, 1 byte][value], the low byte first. The list of its probes is the same, one report
after the other. Measured on one device with firmware 4.2.3 (docs/developers/protocol.md). Tags that nobody understands are left alone: only
which there are is remembered, never what they say, because one of them may tell who somebody is.
"""

from dataclasses import dataclass, field
import math
import struct

BYTES, UNSIGNED, TIME, FLOAT, TEXT, ADDRESS = (0, 1, 2), 4, 6, 9, 0x0B, 0x0D    # the types. 0 is yes or no
WHO, WHEN, LINKED, NUMBER, NAME, OUT, SIGNAL, BATTERY, CHIP, FOOD, AIR = 0x10, 0x00, 0x18, 0x19, 0x17, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25   # the tags
TIPS = (0x28, 0x29, 0x2A, 0x2B)
IDLE = {0x2C, 0x14, 0x13}     # understood too, but not used: the air once more, and the versions of the probe
SECRET = {0x15}               # the serial number
READING = (-40, 1100)         # °F. What is outside of it is a sensor that says nothing


@dataclass
class Report:
    address: str
    docked: bool
    time: int | None = None       # Unix seconds, by the clock of the base station
    number: int | None = None     # the one that is printed on the probe
    name: str | None = None
    signal: int | None = None     # dBm, at the base station
    battery: int | None = None
    chip: float | None = None     # all temperatures are in °F
    food: float | None = None     # what the probe itself takes for the temperature of the food
    air: float | None = None
    tips: list = field(default_factory=lambda: [None] * 4)
    unknown: set = field(default_factory=set)   # (tag, type, length)


def _value(kind, raw):
    if kind == FLOAT and len(raw) == 4:
        value = struct.unpack("<f", raw)[0]
        return round(value, 1) if math.isfinite(value) and READING[0] <= value <= READING[1] else None
    if kind == TEXT:
        return raw.split(b"\0")[0].decode(errors="replace").strip() or None
    if kind == ADDRESS and len(raw) == 6:
        return raw.hex(":").upper()
    return int.from_bytes(raw, "little") if kind in (*BYTES, UNSIGNED, TIME) and raw else None


def _blocks(data):
    """One dict for each probe: tag -> (type, the raw value). A new one begins where a tag comes again. None at all if the length does not come out."""
    blocks, at = [{}], 0
    while at + 4 <= len(data):
        tag, kind, length = struct.unpack_from("<HBB", data, at)
        raw, at = bytes(data[at + 4:at + 4 + length]), at + 4 + length
        if tag in blocks[-1]:
            blocks.append({})
        blocks[-1][tag] = kind, raw
    return blocks if at == len(data) else []


def read(data):
    """The reports in it. What does not say of which probe it speaks, and whether that is in its dock, is none."""
    for block in _blocks(data):
        said = {tag: _value(*one) for tag, one in block.items() if tag not in SECRET}

        def number(tag, low, high):
            return value if isinstance(value := said.get(tag), (int, float)) and low <= value <= high else None
        address, out = said.get(WHO), number(OUT, 0, 1)
        if not isinstance(address, str) or out is None or (out and said.get(LINKED, 1) != 1):   # not linked: it is out, and the station does not hear it itself
            continue
        signal = number(SIGNAL, 0, 255)
        report = Report(address, not out, said.get(WHEN), number(NUMBER, 1, 9), said.get(NAME) if isinstance(said.get(NAME), str) else None, signal and signal - 256 if (signal or 0) > 127 else None, number(BATTERY, 0, 100),
                        unknown={(tag, kind, len(raw)) for tag, (kind, raw) in block.items() if tag not in {WHO, WHEN, LINKED, NUMBER, NAME, OUT, SIGNAL, BATTERY, CHIP, FOOD, AIR, *TIPS} | IDLE | SECRET})
        if out:   # in the dock it warms up while it charges, and that is no temperature of anything
            report.chip, report.food, report.air, *report.tips = (number(tag, *READING) for tag in (CHIP, FOOD, AIR, *TIPS))
        yield report
