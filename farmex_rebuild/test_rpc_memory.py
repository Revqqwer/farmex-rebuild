import struct
import unittest

import damon_profile as profile
from rpc_memory import RpcMemoryError, RpcMemoryReader


class FakeRpc:
    def __init__(self, memory, *, silent=False, short=False):
        self.memory = memory
        self.silent = silent
        self.short = short
        self.calls = []

    def read(self, pid, address, size):
        self.calls.append((pid, address, size))
        if self.silent:
            return None
        data = bytearray()
        for offset in range(size):
            if address + offset not in self.memory:
                return {"status": 1, "err": 5, "size": 0, "data": b""}
            data.append(self.memory[address + offset])
        if self.short:
            data = data[:-1]
        return {"status": 0, "err": 0, "size": len(data), "data": bytes(data)}


def put(memory, address, data):
    for index, value in enumerate(data):
        memory[address + index] = value


class RpcMemoryTests(unittest.TestCase):
    def test_dword_float_text_and_null_defaults(self):
        memory = {}
        put(memory, 0x2000, struct.pack("<I", 0x11223344))
        put(memory, 0x2004, struct.pack("<f", 12.75))
        put(memory, 0x2008, struct.pack("<Q", 700))
        put(memory, 0x3000, b"0123456789ABCDEF")
        rpc = FakeRpc(memory)
        reader = RpcMemoryReader(rpc, 1234)
        self.assertEqual(reader.read_dword(0x2000), 0x11223344)
        self.assertAlmostEqual(reader.read_float(0x2004), 12.75)
        self.assertEqual(reader.read_qword(0x2008), 700)
        self.assertEqual(reader.read_text(0x3000, 16), b"0123456789ABCDEF")
        self.assertEqual(reader.read_dword(0), 0)
        self.assertEqual(reader.read_qword(0), 0)
        self.assertEqual(reader.read_float(0), 0.0)
        self.assertEqual(reader.read_text(0x3000, 0), b"")
        self.assertEqual(rpc.calls[:4],
                         [(1234, 0x2000, 4), (1234, 0x2004, 4),
                          (1234, 0x2008, 8), (1234, 0x3000, 16)])

    def test_rpc_errors_and_short_data_are_not_values(self):
        reader = RpcMemoryReader(FakeRpc({}), 1)
        with self.assertRaises(RpcMemoryError):
            reader.read_dword(0x400000)
        with self.assertRaises(RpcMemoryError):
            RpcMemoryReader(FakeRpc({}, silent=True), 1).read_float(0x400000)
        short_memory = {}
        put(short_memory, 0x400000, b"ABCD")
        with self.assertRaises(RpcMemoryError):
            RpcMemoryReader(FakeRpc(short_memory, short=True), 1).read_text(
                0x400000, 4)
        with self.assertRaises(RpcMemoryError):
            reader.read_text(0, 4)

    def test_profile_to_observed_heartbeat_over_rpc(self):
        filled = {
            profile.FIELD_ROOT: 0x1000,
            profile.FIELD_HEARTBEAT_GETTER_A: 0x20,
            profile.FIELD_HEARTBEAT_GETTER_B: 0x24,
            profile.FIELD_HEARTBEAT_GETTER_C: 0x28,
            profile.FIELD_HEARTBEAT_DWORD_A: 0x2C,
            profile.FIELD_HEARTBEAT_DWORD_E: 0x30,
            profile.FIELD_HEARTBEAT_DWORD_F: 0x34,
            profile.FIELD_OFF_750: 0x38,
            profile.FIELD_OFF_754: 0x3C,
            profile.FIELD_HEARTBEAT_GETTER_D_NUMERATOR: 0x40,
            profile.FIELD_HEARTBEAT_GETTER_D_DENOMINATOR: 0x48,
        }
        memory = {}
        for address, value in (
                (0x1000, 0x2000), (0x2020, 0xA1), (0x2024, 0xB2),
                (0x2028, 0xC3), (0x202C, 0x11223344),
                (0x2038, 0x4000), (0x203C, 16)):
            put(memory, address, struct.pack("<I", value))
        put(memory, 0x2030, struct.pack("<f", 12.75))
        put(memory, 0x2034, struct.pack("<f", 15.9))
        put(memory, 0x2040, struct.pack("<Q", 700))
        put(memory, 0x2048, struct.pack("<Q", 1))
        put(memory, 0x4000, b"T" * 16)
        observation = profile.heartbeat_observation_from_rpc(
            filled, FakeRpc(memory), 4321,
            flag_byte=1, mode_code=2, submode_byte=10, final_flag=1)
        self.assertEqual(
            (observation.getter_a, observation.getter_b,
             observation.getter_c, observation.getter_d),
            (0xA1, 0xB2, 0xC3, 7))
        self.assertEqual(observation.dword_a, 0x11223344)
        self.assertEqual((observation.dword_e, observation.dword_f), (12, 15))
        self.assertEqual(observation.third_text, b"T" * 16)
        import damon_session as session
        payload = session.build_observed_heartbeat_payload(
            observation, "123456789", "12345678")
        self.assertEqual(len(payload), 70)


if __name__ == "__main__":
    unittest.main()
