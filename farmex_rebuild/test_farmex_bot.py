"""farmex_bot yardimcilari icin birim testleri."""
import struct
import unittest

import farmex_bot


class ProfileDumpTests(unittest.TestCase):
    def test_parse_maps_addresses_back_to_field_offsets(self):
        addrs = {0x58: 0x707A3E, 0x60: 0x5113F0}
        raw = (struct.pack("<III", 0x707A3E, 0x1234, 0)
               + struct.pack("<III", 0x5113F0, 0x81FE00, 0xDEAD))
        rows = farmex_bot.parse_profile_scan_dump(raw, addrs)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0], {"field": 0x58, "addr": 0x707A3E,
                                   "value": 0x1234, "inner": None})
        self.assertEqual(rows[1], {"field": 0x60, "addr": 0x5113F0,
                                   "value": 0x81FE00, "inner": 0xDEAD})

    def test_parse_ignores_partial_trailing_record(self):
        addrs = {0x58: 0x1000}
        raw = struct.pack("<III", 0x1000, 1, 2) + b"\x00\x00"
        self.assertEqual(len(farmex_bot.parse_profile_scan_dump(raw, addrs)), 1)

    def test_parse_unknown_address_field_is_none(self):
        rows = farmex_bot.parse_profile_scan_dump(
            struct.pack("<III", 0x2222, 5, 0), {0x58: 0x1000})
        self.assertIsNone(rows[0]["field"])

    def test_parse_sampler_dump(self):
        raw = (struct.pack("<I", 0x1234) + b"ABCD"
               + struct.pack("<I", 0x5678) + b"EFGH" + b"x")
        rows = farmex_bot.parse_sampler_dump(raw, size=4)
        self.assertEqual(rows, [(0x1234, b"ABCD"), (0x5678, b"EFGH")])


if __name__ == "__main__":
    unittest.main()
