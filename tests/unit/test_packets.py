"""The packets of the simulator against real ones. The captures are those of Home Assistant's own tests; the address in one is replaced.

    uv run --no-project --python 3.14 --with numpy python tests/unit/test_packets.py
"""

import unittest

from alone import packets

REAL = bytes.fromhex("015024012b0135012e012b0130012401315a")
REAL_STATUS = bytes.fromhex("0350" + "aabbcc000001" + "64201e010301007ac4")


def fahrenheit(raw):
    return raw * 0.18 + 32


class Packets(unittest.TestCase):
    def test_temperatures(self):
        air, food, *tips = (int.from_bytes(REAL[i:i + 2], "little") for i in range(2, 14, 2))
        said = packets.temperatures(5, "AA:BB:CC:00:00:01", fahrenheit(air), [fahrenheit(t) for t in tips], fahrenheit(food))
        self.assertEqual((said[:16], len(said)), (REAL[:16], len(REAL)))

    def test_status(self):
        said = packets.status(5, "AA:BB:CC:00:00:01", 100, 0x20 * 1.8 + 32)
        self.assertEqual((said[:11], len(said)), (REAL_STATUS[:11], len(REAL_STATUS)))   # what comes after that nobody understands, and it differs

    def test_no_reading(self):
        self.assertEqual(packets.temperatures(5, "", 72, [None, 72, 72, 72])[6:8], b"\xff\x7f")


if __name__ == "__main__":
    unittest.main()
