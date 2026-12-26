"""What a base station says. The layout is that of a real one with firmware 4.2.3, the addresses and values are invented.

    uv run --no-project --python 3.14 --with numpy python tests/unit/test_report.py
"""

import importlib
import struct
import unittest

from alone import packets

report = importlib.import_module("chefiq_local.report")
ONE, TWO = "AA:BB:CC:00:00:01", "AA:BB:CC:00:00:02"
# What a real one said, one probe on the counter and one in its dock. Only the addresses were exchanged
REAL_OUT = bytes.fromhex("10000d06aabbcc000001190002010018000001011d0000010020000001011200020100000006042d03306b21000101df22000201642300090400009a4224000904"
                         "3d0a964225000904ec51954226000001002700000100280009043d0a964229000904b81e97422a0009043d0a96422b00090414ae95422c000904ec519542")
REAL_DOCKED = bytes.fromhex("10000d06aabbcc000002190002010218000001011d0000010020000001001200020100000006046102306b21000101d82200020160230009043333a14224000904"
                            "14ae9e4225000904c3f59d4226000001002700000100280009043d0a9f422900090414ae9e422a0009043d0a9f422b0009043d0a9f422c000904c3f59d42")


def row(tag, kind, value):
    return struct.pack("<HBB", tag, kind, len(value)) + value


class Reports(unittest.TestCase):
    def test_what_a_real_one_said(self):
        [said] = report.read(REAL_OUT)
        self.assertEqual((said.address, said.docked, said.number, said.signal, said.battery), (ONE, False, None, -33, 100))
        self.assertEqual((said.tips, said.air, said.chip), ([75, 75.6, 75, 74.8], 74.7, 77))
        [said] = report.read(REAL_DOCKED)
        self.assertEqual((said.address, said.docked, said.number, said.battery, said.tips), (TWO, True, 2, 96, [None] * 4))

    def test_the_simulated_one_speaks_like_it(self):
        """The simulated one once said yes and no in another way, and so nobody noticed that a real one was not understood."""
        def layout(data):
            return [(tag, kind, len(raw)) for block in report._blocks(data) for tag, (kind, raw) in block.items() if tag not in (0x15, 0x17)]   # these two are only in the list
        self.assertEqual(layout(packets.report(ONE, 1, [70] * 4, 70)), layout(REAL_OUT))

    def test_one_that_is_out(self):
        [said] = report.read(packets.report(ONE, 1, [120.5, 121, 130, 150], 300, moment=1000, signal=-45, battery=88))
        self.assertEqual((said.address, said.docked, said.number, said.name, said.time, said.signal, said.battery), (ONE, False, 1, "Probe 1", 1000, -45, 88))
        self.assertEqual((said.tips, said.air, said.food, said.chip), ([120.5, 121, 130, 150], 300, 120.5, 77))

    def test_what_is_in_its_dock_measures_nothing(self):
        [said] = report.read(packets.report(ONE, 1, [90, 90, 90, 90], 90, docked=True))
        self.assertEqual((said.docked, said.battery, said.tips, said.air, said.food, said.chip), (True, 90, [None] * 4, None, None, None))

    def test_the_list_has_one_after_the_other(self):
        both = packets.report(ONE, 1, [70] * 4, 70) + packets.report(TWO, 2, [80] * 4, 80, docked=True)
        self.assertEqual([(said.address, said.number, said.docked) for said in report.read(both)], [(ONE, 1, False), (TWO, 2, True)])

    def test_no_reading(self):
        [said] = report.read(packets.report(ONE, 1, [None, 2000, -300, 150], float("inf")))
        self.assertEqual((said.tips, said.air), ([None, None, None, 150], None))

    def test_one_that_the_station_does_not_hear(self):
        self.assertEqual(list(report.read(packets.report(ONE, 1, [70] * 4, 70, linked=False))), [])

    def test_what_is_broken_is_no_report(self):
        whole = packets.report(ONE, 1, [70] * 4, 70)
        for broken in (*(whole[:i] for i in range(len(whole))), whole + b"\0", b"\xff" * 40, row(0x20, 1, b"\1"), row(0x10, 1, b"\1") + row(0x20, 1, b"\1"), row(0x10, 13, bytes(6)) + row(0x20, 0, b"\7")):
            # Cut off between two rows it is shorter, but not wrong
            for said in report.read(broken):
                self.assertEqual((said.address, said.docked), (ONE, False))
        self.assertEqual(list(report.read(whole[:30])), [])

    def test_nothing_secret_is_kept(self):
        [said] = report.read(packets.report(ONE, 1, [70] * 4, 70) + row(0x1B, 0x0B, b"somebody"))
        self.assertEqual(said.unknown, {(0x1D, 0, 1), (0x12, 2, 1), (0x26, 0, 1), (0x27, 0, 1), (0x1B, 0x0B, 8)})
        self.assertNotIn("INVENTED", repr(said))
        self.assertNotIn("somebody", repr(said))


if __name__ == "__main__":
    unittest.main()
