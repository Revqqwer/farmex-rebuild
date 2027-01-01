"""animationless_cast.py saf kısımlarının testleri (KO gerektirmez)."""
import unittest

import animationless_cast as ac


class TestBuildCastPackets(unittest.TestCase):
    def test_four_packets(self):
        pkts = ac.build_cast_packets(208570, 0x11223344, 0x55667788)
        self.assertEqual(len(pkts), 4)

    def test_pkt1(self):
        pkt1 = ac.build_cast_packets(208570, 0x11223344, 0x55667788)[0]
        self.assertEqual(len(pkt1), 48)
        self.assertEqual(pkt1[0:2], b"\x31\x01")
        self.assertEqual(pkt1[2:6], b"\xba\x2e\x03\x00")   # 208570
        self.assertEqual(pkt1[6:10], b"\x44\x33\x22\x11")  # charID
        self.assertEqual(pkt1[10:14], b"\x88\x77\x66\x55")  # target
        self.assertEqual(pkt1[0x2A:0x2E], b"\x0d\x00\x00\x00")  # 0x0D

    def test_pkt4_neg101(self):
        pkt4 = ac.build_cast_packets(208570, 0x11223344, 0x55667788)[3]
        self.assertEqual(len(pkt4), 38)  # koordinatsız (0x4E5690)
        self.assertEqual(pkt4[0:2], b"\x31\x04")
        self.assertEqual(pkt4[0x1A:0x1E], b"\x9b\xff\xff\xff")  # -101

    def test_pkt4_with_coords(self):
        pkt4 = ac.build_cast_packets(208570, 0x11223344, 0x55667788,
                                     x=0x11111111, y=0x22222222, z=0x33333333)[3]
        self.assertEqual(len(pkt4), 42)  # koordinatlı (0x4E5348)
        self.assertEqual(pkt4[0xE:0x12], b"\x11\x11\x11\x11")
        self.assertEqual(pkt4[0x12:0x16], b"\x22\x22\x22\x22")
        self.assertEqual(pkt4[0x16:0x1A], b"\x33\x33\x33\x33")
        self.assertEqual(pkt4[0x1A:0x1E], b"\x9b\xff\xff\xff")

    def test_pkt2_pkt3_opcodes(self):
        pkt2, pkt3 = ac.build_cast_packets(208570, 0, 0)[1:3]
        self.assertEqual(pkt2[0:2], b"\x31\x02")
        self.assertEqual(pkt3[0:2], b"\x31\x03")
        self.assertEqual(len(pkt2), 34)
        self.assertEqual(len(pkt3), 34)


if __name__ == "__main__":
    unittest.main()
