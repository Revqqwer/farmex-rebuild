"""event_join_live.py saf kısımlarının testleri (KO gerektirmez)."""
import unittest

import event_join_live as ejl


class TestPacketFormats(unittest.TestCase):
    def test_ft_packet(self):
        self.assertEqual(ejl.FT_PACKET,
                         bytes.fromhex("55000e") + b"13015_Iris.lua")
        self.assertEqual(len(ejl.FT_PACKET), 17)

    def test_utc_packet(self):
        self.assertEqual(ejl.UTC_PACKET,
                         bytes.fromhex("55000f") + b"29190_Ereya.lua")
        self.assertEqual(len(ejl.UTC_PACKET), 18)


class TestConstants(unittest.TestCase):
    def test_addresses(self):
        self.assertEqual(ejl.CONN_SLOT, 0x1135AF4)
        self.assertEqual(ejl.SEND_FN, 0x708700)
        self.assertEqual(ejl.VIRTUAL_ALLOC, 0x75FA65F0)


if __name__ == "__main__":
    unittest.main()
