import json
import os
import struct
import tempfile
import unittest

import damon_profile as p
import damon_session as d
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

    def test_profile_cache_roundtrip_stale_identity_and_invalid_entry(self):
        with tempfile.TemporaryDirectory() as folder:
            game = os.path.join(folder, "KnightOnLine.exe")
            cache = os.path.join(folder, "profile.json")
            with open(game, "wb") as stream:
                stream.write(b"game-image")
            entries = {"a" * 16: 0x00400000, "raw-ascii-key": 7,
                       "raw-\u00ff-key": 8, "": 9}
            p.save_profile_cache(entries, cache, game)
            self.assertEqual(p.load_profile_cache(cache, game), entries)
            with open(game, "ab") as stream:
                stream.write(b"changed")
            with self.assertRaises(ValueError):
                p.load_profile_cache(cache, game)

            with open(game, "wb") as stream:
                stream.write(b"game-image")
            with open(cache, encoding="utf-8") as stream:
                document = json.loads(stream.read())
            document["entries"]["a" * 16] = -1
            with open(cache, "w", encoding="utf-8") as stream:
                json.dump(document, stream)
            with self.assertRaises(ValueError):
                p.load_profile_cache(cache, game)

    def test_heartbeat_observation_uses_profile_offsets_and_reader_types(self):
        filled = {
            p.FIELD_ROOT: 0x1000,
            p.FIELD_HEARTBEAT_GETTER_A: 0x20,
            p.FIELD_HEARTBEAT_GETTER_B: 0x24,
            p.FIELD_HEARTBEAT_GETTER_C: 0x28,
            p.FIELD_HEARTBEAT_DWORD_A: 0x2C,
            p.FIELD_HEARTBEAT_DWORD_E: 0x30,
            p.FIELD_HEARTBEAT_DWORD_F: 0x34,
            p.FIELD_OFF_750: 0x38,
            p.FIELD_OFF_754: 0x3C,
            p.FIELD_HEARTBEAT_GETTER_D_NUMERATOR: 0x40,
            p.FIELD_HEARTBEAT_GETTER_D_DENOMINATOR: 0x48,
        }
        dwords = {
            0x1000: 0x2000,
            0x2020: 0xA1,
            0x2024: 0xB2,
            0x2028: 0xC3,
            0x202C: 0x11223344,
            0x2038: 0x4000,
            0x203C: 16,
        }
        floats = {0x2030: 12.75, 0x2034: 15.9}
        qwords = {0x2040: 700, 0x2048: 1}
        text_calls = []

        def read_text(address, length):
            text_calls.append((address, length))
            return b"T" * length

        observation = p.heartbeat_observation_from_profile(
            filled, flag_byte=1, mode_code=2, submode_byte=10, final_flag=1,
            read_dword=dwords.__getitem__, read_qword=qwords.__getitem__,
            read_float=floats.__getitem__, read_text=read_text)
        self.assertEqual(
            (observation.getter_a, observation.getter_b,
             observation.getter_c, observation.getter_d),
            (0xA1, 0xB2, 0xC3, 7))
        self.assertEqual(observation.dword_a, 0x11223344)
        self.assertEqual(observation.dword_e, 12)
        self.assertEqual(observation.dword_f, 15)
        self.assertEqual(observation.third_text, b"T" * 16)
        self.assertEqual(text_calls, [(0x4000, 16)])
        self.assertEqual(
            (observation.word_a, observation.dword_b, observation.dword_c,
             observation.dword_d),
            (0, 0, 0, 0))
        payload = d.build_observed_heartbeat_payload(
            observation, "123456789", "12345678")
        self.assertEqual(len(payload), 70)

    def test_heartbeat_observation_rejects_zero_root_before_field_reads(self):
        for root_slot, object_base in ((0, 0), (0x1000, 0)):
            with self.subTest(root_slot=root_slot, object_base=object_base):
                calls = []

                def read_dword(address):
                    calls.append(address)
                    return object_base

                with self.assertRaises(ValueError):
                    p.heartbeat_observation_from_profile(
                        {p.FIELD_ROOT: root_slot}, flag_byte=1,
                        mode_code=1, submode_byte=10, final_flag=0,
                        read_dword=read_dword,
                        read_qword=lambda address: 1,
                        read_float=lambda address: 0.0,
                        read_text=lambda address, length: b"")
                self.assertLessEqual(len(calls), 1)

    def test_heartbeat_parts_accept_runtime_root_override(self):
        def read_dword(address):
            values = {0x1000: 0x2000, 0x2000: 0x4000, 0x2004: 16}
            return values.get(address, 0)

        parts = p.heartbeat_parts_from_profile(
            {p.FIELD_ROOT: 0, p.FIELD_OFF_750: 0, p.FIELD_OFF_754: 4},
            read_dword=read_dword,
            read_qword=lambda address: 1, read_float=lambda address: 0.0,
            read_text=lambda address, length: b"T" * length,
            root_slot_override=0x1000)
        self.assertEqual(parts["third_text"], b"T" * 16)

    def test_heartbeat_parts_accept_direct_root_object_override(self):
        def read_dword(address):
            values = {0x20000: 0x40000, 0x20004: 16}
            return values.get(address, 0)

        parts = p.heartbeat_parts_from_profile(
            {p.FIELD_ROOT: 0, p.FIELD_OFF_750: 0, p.FIELD_OFF_754: 4},
            read_dword=read_dword,
            read_qword=lambda address: 1, read_float=lambda address: 0.0,
            read_text=lambda address, length: b"T" * length,
            root_object_override=0x20000)
        self.assertEqual(parts["third_text"], b"T" * 16)

    def test_heartbeat_observation_reads_short_inline_third_text(self):
        filled = {p.FIELD_ROOT: 0x1000, p.FIELD_OFF_750: 0x6A4,
                  p.FIELD_OFF_754: 0x6B4}
        text_calls = []

        def read_dword(address):
            values = {0x1000: 0x2000, 0x26A4: 0x63697551, 0x26B4: 10}
            return values.get(address, 0)

        def read_text(address, length):
            text_calls.append((address, length))
            return b"QuicKsRevq\x00garbage"

        observation = p.heartbeat_observation_from_profile(
            filled, flag_byte=1, mode_code=1, submode_byte=0x35, final_flag=0,
            read_dword=read_dword, read_qword=lambda address: 1,
            read_float=lambda address: 0.0, read_text=read_text)
        self.assertEqual(observation.third_text, b"QuicKsRevq")
        self.assertEqual(text_calls, [(0x26A4, 0xFF)])
        payload = d.build_observed_heartbeat_payload(
            observation, "123456789", "12345678")
        self.assertEqual(len(payload), 64)
        self.assertEqual(payload[1:11], b"\x09123456789")
        self.assertEqual(payload[11:13], b"\x01\x35")
        self.assertEqual(payload[53:], b"\x0aQuicKsRevq")
        frame = d.DamonSession(bytes(32), bytes(16)).seal(
            d.TYPE2_HEARTBEAT, payload)
        self.assertEqual(len(frame), 103)
        self.assertEqual(struct.unpack_from("<H", frame, 17)[0], 66)
        # Kurucu kendiliginden NUL eklemez; NUL eklemek string iceriginin
        # parcasi olur ve uzunluk baytini de degistirir (orijinal strlen
        # davranisiyla uyumlu degil).
        with_nul = d.build_observed_heartbeat_payload(
            observation, "123456789\x00", "12345678\x00")
        self.assertEqual(with_nul[1], 10)
        self.assertEqual(with_nul[45], 9)
        self.assertEqual(len(with_nul), 66)

    def test_heartbeat_observation_rejects_text_length_mismatch(self):
        def read_dword(address):
            return 0x2000 if address == 0x1000 else 16

        with self.assertRaises(ValueError):
            p.heartbeat_observation_from_profile(
                {p.FIELD_ROOT: 0x1000}, flag_byte=1, mode_code=1,
                submode_byte=10, final_flag=0, read_dword=read_dword,
                read_qword=lambda address: 1,
                read_float=lambda address: 0.0,
                read_text=lambda address, length: b"T" * 15)

    def test_heartbeat_mode_code_and_float_guards(self):
        self.assertEqual([p.heartbeat_mode_code(i) for i in range(4)],
                         [1, 2, 3, 4])
        self.assertEqual(p.heartbeat_mode_code(99), 0xFF)
        self.assertEqual(p.heartbeat_submode_code(False, False, False, False),
                         0x0A)
        self.assertEqual(p.heartbeat_submode_code(False, True, False, False),
                         0x33)
        self.assertEqual(p.heartbeat_submode_code(True, False, False, False),
                         0x09)
        self.assertEqual(p.heartbeat_submode_code(True, True, False, False),
                         0x35)
        self.assertEqual(p.heartbeat_submode_code(True, False, True, False),
                         0x02)
        self.assertEqual(p.heartbeat_submode_code(True, True, True, False),
                         0x34)
        self.assertEqual(p.heartbeat_submode_code(True, False, True, True),
                         0x01)
        self.assertEqual(p.heartbeat_submode_code(True, True, True, True),
                         0x01)
        with self.assertRaises(ValueError):
            p.heartbeat_submode_code(1, False, False, False)
        self.assertEqual(p._heartbeat_int32(12.75), 12)
        self.assertEqual(p._heartbeat_int32(-3.9), 0xFFFFFFFD)
        with self.assertRaises(ValueError):
            p._heartbeat_int32(float("nan"))
        self.assertEqual(p.heartbeat_getter_d_from_qwords(700, 1), 7)
        self.assertEqual(p.heartbeat_getter_d_from_qwords(750, 1), 7)
        self.assertEqual(
            p.heartbeat_getter_d_from_qwords((1 << 64) - 700, 1), 249)
        with self.assertRaises(ValueError):
            p.heartbeat_getter_d_from_qwords(1, 0)


if __name__ == "__main__":
    unittest.main()
