"""farmex_bot yardimcilari icin birim testleri."""
import contextlib
import io
import os
import struct
import tempfile
import unittest
from unittest import mock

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

    def test_parse_vitals_dump(self):
        addrs = {0x40: 0x11289C0}
        root = 0x30000000
        vals = {0x6D4: 500, 0x6D8: 400, 0xD5C: 300, 0xD60: 200}
        raw = struct.pack("<III", 0x11289C0, 0, root)
        for off, _name in farmex_bot.ko_bridge.VITALS_OFFSETS:
            raw += struct.pack("<III", 0x11289C0, off, vals[off])
        rows = farmex_bot.parse_vitals_dump(raw, addrs)
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertEqual(r["field"], 0x40)
        self.assertEqual(r["root"], root)
        self.assertEqual((r["maxhp"], r["hp"], r["maxmp"], r["mp"]),
                         (500, 400, 300, 200))
        self.assertTrue(farmex_bot._plausible(r["hp"], r["maxhp"]))

    def test_fetch_profile_single_attempt_and_keep_alive(self):
        with mock.patch.object(
                farmex_bot.damon_session, "establish_session",
                return_value=(None, 104, b"")) as establish:
            session, addrs, entries = farmex_bot.fetch_profile(
                "kullanici", "sifre", logger=lambda _msg: None)
        self.assertIsNone(session)
        self.assertEqual(addrs, {})
        self.assertEqual(entries, [])
        establish.assert_called_once_with(
            "kullanici", "sifre", mode_byte=1, flag_byte=1, keep_alive=True)

    def test_fetch_profile_uses_matching_cache_when_live_profile_empty(self):
        cached = {"a" * 16: 0x00400000}
        with mock.patch.object(
                farmex_bot.damon_session, "establish_session",
                return_value=(object(), 12, b"")), \
                mock.patch.object(
                farmex_bot.damon_profile, "parse_profile_payload",
                return_value={}), \
                mock.patch.object(
                farmex_bot.damon_profile, "apply_profile",
                return_value={0x40: 0x00400000}), \
                mock.patch.object(
                farmex_bot.damon_profile, "load_profile_cache",
                return_value=cached) as load_cache, \
                mock.patch.object(
                farmex_bot.damon_profile, "save_profile_cache") as save_cache:
            session, addrs, entries = farmex_bot.fetch_profile(
                "kullanici", "sifre", logger=lambda _msg: None)
        self.assertIsNotNone(session)
        self.assertEqual(addrs, {0x40: 0x00400000})
        self.assertEqual(entries, cached)
        load_cache.assert_called_once_with(farmex_bot.PROFILE_CACHE,
                                           farmex_bot.KO_EXE)
        save_cache.assert_not_called()

    def test_fetch_profile_merges_partial_live_update_into_cache(self):
        cached = {"old-key": 2, "shared-key": 0}
        live = {"shared-key": 1, "new-key": 3}
        with mock.patch.object(
                farmex_bot.damon_session, "establish_session",
                return_value=(object(), 12, b"")), \
                mock.patch.object(
                farmex_bot.damon_profile, "parse_profile_payload",
                return_value=live), \
                mock.patch.object(
                farmex_bot.damon_profile, "apply_profile",
                return_value={0x40: 0x00400000}) as apply, \
                mock.patch.object(
                farmex_bot.damon_profile, "load_profile_cache",
                return_value=cached), \
                mock.patch.object(
                farmex_bot.damon_profile, "save_profile_cache") as save_cache:
            session, addrs, entries = farmex_bot.fetch_profile(
                "kullanici", "sifre", logger=lambda _msg: None)
        merged = {"old-key": 2, "shared-key": 1, "new-key": 3}
        self.assertIsNotNone(session)
        self.assertEqual(addrs, {0x40: 0x00400000})
        self.assertEqual(entries, merged)
        self.assertEqual(apply.call_args.args[0], merged)
        save_cache.assert_called_once_with(merged, farmex_bot.PROFILE_CACHE,
                                           farmex_bot.KO_EXE)

    def test_report_bridge_trace_missing_file_logs_without_error(self):
        missing = os.path.join(tempfile.gettempdir(),
                               "farmex_missing_trace_test.bin")
        if os.path.exists(missing):
            os.remove(missing)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            farmex_bot.report_bridge_trace(missing)
        self.assertIn("kopru izleme dosyasi yok", output.getvalue())


if __name__ == "__main__":
    unittest.main()
