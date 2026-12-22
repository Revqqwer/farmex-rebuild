import struct
import unittest

import damon_profile as p
from damon_profile_keys import MODE1_PROFILE_KEYS, MODE2_PROFILE_KEYS


def make_payload(entries):
    out = bytearray(struct.pack("<H", len(entries)))
    for key, value in entries:
        kb = key.encode("ascii")
        out.append(len(kb))
        out += kb
        out += struct.pack("<I", value)
    return bytes(out)


class DamonProfileTests(unittest.TestCase):
    def test_parse_roundtrip(self):
        payload = make_payload([("a" * 16, 0x12345678), ("b" * 16, 0xDEADBEEF)])
        entries = p.parse_profile_payload(payload)
        self.assertEqual(entries, {"a" * 16: 0x12345678, "b" * 16: 0xDEADBEEF})

    def test_parse_short_payload_raises(self):
        with self.assertRaises(p.ProfileParseError):
            p.parse_profile_payload(b"\x01")

    def test_parse_truncated_tail_stops(self):
        payload = make_payload([("a" * 16, 7)])
        cut = payload[:-2]  # son degerin yarisı eksik
        entries = p.parse_profile_payload(cut)
        self.assertEqual(entries, {})

    def test_parse_extra_records_beyond_count_ignored(self):
        payload = make_payload([("x" * 16, 1), ("y" * 16, 2)])
        payload = struct.pack("<H", 1) + payload[2:]
        entries = p.parse_profile_payload(payload)
        self.assertEqual(entries, {"x" * 16: 1})

    def test_key_tables_shape(self):
        for table, expected_len in ((MODE1_PROFILE_KEYS, 211),
                                    (MODE2_PROFILE_KEYS, 197)):
            self.assertEqual(len(table), expected_len)
            offsets = [o for o, _ in table]
            self.assertEqual(len(set(offsets)), len(offsets))
            for _off, key in table:
                self.assertEqual(len(key), 16)
                self.assertTrue(all(c in "0123456789abcdef" for c in key))

    def test_known_field_offsets(self):
        offs1 = dict((k, o) for o, k in MODE1_PROFILE_KEYS)
        self.assertEqual(offs1["0f123c92b7a8d07b"], p.FIELD_ROOT)
        self.assertEqual(0x55E5A4 + p.FIELD_ROOT, 0x55E5E4)
        self.assertEqual(0x55E5A4 + p.FIELD_CTX, 0x55E5EC)
        self.assertEqual(0x55E5A4 + p.FIELD_FN, 0x55E5F8)
        self.assertEqual(0x55E5A4 + p.FIELD_OFF_750, 0x55E750)
        self.assertEqual(0x55E5A4 + p.FIELD_OFF_754, 0x55E754)

    def test_apply_profile_missing_key_zero(self):
        entries = {"0f123c92b7a8d07b": 0x00400000}
        filled = p.apply_profile(entries, 1)
        self.assertEqual(filled[p.FIELD_ROOT], 0x00400000)
        self.assertEqual(filled[p.FIELD_CTX], 0)

    def test_apply_profile_mode2_differs(self):
        filled1 = p.apply_profile({}, 1)
        filled2 = p.apply_profile({}, 2)
        self.assertEqual(len(filled1), 211)
        self.assertEqual(len(filled2), 197)
        self.assertNotEqual(set(filled1), set(filled2))

    def test_global_values_base(self):
        entries = dict(MODE1_PROFILE_KEYS)
        globals_map = p.profile_global_values(
            {entries[0x40]: 0x400000}, 1)
        self.assertEqual(globals_map[0x55E5E4], 0x400000)
        self.assertEqual(globals_map[0x55E5EC], 0)


if __name__ == "__main__":
    unittest.main()
