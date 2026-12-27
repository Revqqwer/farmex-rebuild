import struct
import unittest

import damon_profile as dp
import damon_session as d
import observed_session as obs


class ObservedSessionTests(unittest.TestCase):
    def test_apply_live_third_fallback_only_when_missing(self):
        filled = {dp.FIELD_OFF_750: 0, dp.FIELD_OFF_754: 0,
                  dp.FIELD_HEARTBEAT_GETTER_A: 0x1B8}
        prepared, used = obs.apply_live_third_fallback(filled)
        self.assertTrue(used)
        self.assertEqual(prepared[dp.FIELD_OFF_750], 0x6A4)
        self.assertEqual(prepared[dp.FIELD_OFF_754], 0x6B4)
        self.assertEqual(filled[dp.FIELD_OFF_750], 0)
        self.assertEqual(filled[dp.FIELD_OFF_754], 0)
        prepared2, used2 = obs.apply_live_third_fallback(prepared)
        self.assertFalse(used2)
        self.assertEqual(prepared2, prepared)
        # Biri doluysa dokunulmaz.
        partial = {dp.FIELD_OFF_750: 0x123, dp.FIELD_OFF_754: 0}
        prepared3, used3 = obs.apply_live_third_fallback(partial)
        self.assertFalse(used3)
        self.assertEqual(prepared3, partial)

    def test_build_observed_observation_uses_fallback_and_reader_types(self):
        filled = {dp.FIELD_ROOT: 0x1000,
                  dp.FIELD_HEARTBEAT_GETTER_A: 0x20,
                  dp.FIELD_HEARTBEAT_GETTER_B: 0x24,
                  dp.FIELD_HEARTBEAT_GETTER_C: 0x28,
                  dp.FIELD_HEARTBEAT_DWORD_A: 0x2C,
                  dp.FIELD_HEARTBEAT_DWORD_E: 0x30,
                  dp.FIELD_HEARTBEAT_DWORD_F: 0x34,
                  dp.FIELD_HEARTBEAT_GETTER_D_NUMERATOR: 0x40,
                  dp.FIELD_HEARTBEAT_GETTER_D_DENOMINATOR: 0x48}
        memory = {
            0x20020: 7, 0x20024: 12, 0x20028: 13,
            0x2002C: 0x11223344, 0x20030: struct.pack("<f", 10.9),
            0x20034: struct.pack("<f", 3.2), 0x20040: struct.pack("<Q", 700),
            0x20048: struct.pack("<Q", 1), 0x206B4: 10,
        }

        def read_dword(address):
            value = memory.get(address, 0)
            return struct.unpack("<I", value)[0] if isinstance(value, bytes) \
                else value

        def read_qword(address):
            return struct.unpack("<Q", memory[address])[0]

        def read_float(address):
            return struct.unpack("<f", memory[address])[0]

        def read_text(address, length):
            if address == 0x206A4:
                return b"QuicKsRevq\x00garbage"
            return bytes([65]) * length

        observation, used = obs.build_observed_observation(
            filled, read_dword=read_dword, read_qword=read_qword,
            read_float=read_float, read_text=read_text,
            root_object_override=0x20000)
        self.assertTrue(used)
        self.assertEqual(observation.getter_a, 7)
        self.assertEqual(observation.getter_b, 12)
        self.assertEqual(observation.getter_c, 13)
        self.assertEqual(observation.getter_d, 7)
        self.assertEqual(observation.dword_a, 0x11223344)
        self.assertEqual(observation.dword_e, 10)
        self.assertEqual(observation.dword_f, 3)
        self.assertEqual(observation.third_text, b"QuicKsRevq")
        self.assertEqual((observation.flag_byte, observation.mode_code,
                          observation.submode_byte, observation.final_flag),
                         (1, 1, 0x35, 0))

    def test_run_observed_heartbeats_accepts_ack_profile_stops_on_ret(self):
        ack_payload = struct.pack("<IQ", 1000, 1) + bytes(9)
        frames = [
            d.SealedFrame(201, 1, ack_payload),
            d.SealedFrame(120, 2, bytes(21)),
            d.SealedFrame(201, 3, ack_payload),
        ]

        class FakeSession:
            heartbeat_observation = None

            def __init__(self, items):
                self.items = list(items)
                self.calls = []

            def keepalive_cycle(self, *, wait, sleep, response_timeout):
                self.calls.append((wait, response_timeout))
                return self.items.pop(0)

        session = FakeSession(frames)
        seen = []
        results = obs.run_observed_heartbeats(
            session, "OBS", 2, response_timeout=12.0,
            sleep=lambda _s: None,
            on_result=lambda index, result: seen.append(
                (index, result.kind)))
        self.assertEqual([r.kind for r in results], ["ack", "profile"])
        self.assertEqual(session.calls, [(True, 12.0), (True, 12.0)])
        self.assertEqual(session.heartbeat_observation, "OBS")
        self.assertEqual(seen, [(1, "ack"), (2, "profile")])

        # Ilk yanit ret ise dongu durur, ikinci cagri yapilmaz.
        ret_session = FakeSession([
            d.SealedFrame(105, 4, b""),
            d.SealedFrame(201, 5, ack_payload),
        ])
        self.assertEqual(obs.run_observed_heartbeats(
            ret_session, "OBS", 2, sleep=lambda _s: None), [])
        self.assertEqual(len(ret_session.calls), 1)
        # Acilamayan yanit da durdurur.
        none_session = FakeSession([None, d.SealedFrame(201, 6, ack_payload)])
        self.assertEqual(obs.run_observed_heartbeats(
            none_session, "OBS", 2, sleep=lambda _s: None), [])
        with self.assertRaises(ValueError):
            obs.run_observed_heartbeats(session, "OBS", 0)
        with self.assertRaises(ValueError):
            obs.run_observed_heartbeats(session, "OBS", True)


if __name__ == "__main__":
    unittest.main()
