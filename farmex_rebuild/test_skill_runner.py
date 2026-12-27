import struct
import unittest
from unittest import mock

import ko_bridge as kb
import skill_runner as sr


class FakeRpc:
    def __init__(self, mem, results=None):
        self.mem = mem
        self.results = list(results or [])
        self.exec_calls = []

    def read(self, pid, addr, size, mask=0):
        data = bytearray()
        for i in range(size):
            value = self.mem.get(addr + i)
            if value is None:
                return {"status": 1, "err": 5, "data": b""}
            data.append(value)
        return {"status": 0, "err": 0, "size": size, "data": bytes(data)}

    def u32(self, pid, addr, mask=0):
        response = self.read(pid, addr, 4)
        if response.get("status") != 0:
            return None
        return struct.unpack("<I", response["data"])[0]

    def exec(self, pid, agent, timeout=0):
        self.exec_calls.append((agent, timeout))
        if not self.results:
            return {"status": 1, "eax": 0, "err": 5}
        eax, edx = self.results.pop(0)
        page = 0x10000 + 0x1000 * len(self.exec_calls)
        put_u32(self.mem, page + kb.REMOTE_CALL_EAX_OFF, eax)
        put_u32(self.mem, page + kb.REMOTE_CALL_EDX_OFF, edx)
        return {"status": 0, "eax": page, "err": 0}


def put_u32(mem, addr, value):
    for i, byte in enumerate(struct.pack("<I", value)):
        mem[addr + i] = byte


def put_bytes(mem, addr, data):
    for i, byte in enumerate(data):
        mem[addr + i] = byte


class SkillRunnerTests(unittest.TestCase):
    ROOT_SLOT = 0x1135ADC
    CONTEXT = 0x2A5F97C8
    RECORD = 0x32CA24C4

    def base_mem(self, name=b"Dark pursuer"):
        mem = {}
        put_u32(mem, self.ROOT_SLOT, 0x31F2CE38)
        put_u32(mem, 0x31F2CE38 + 0x4A8, self.CONTEXT)
        put_u32(mem, self.RECORD, 208570)
        put_bytes(mem, self.RECORD + 4, name.ljust(32, b"\x00"))
        return mem

    def spy_agent(self, calls):
        def build(fn, ecx=0, args=()):
            calls.append((fn, ecx, tuple(args)))
            return (b"\x00", {"eax_off": kb.REMOTE_CALL_EAX_OFF,
                              "edx_off": kb.REMOTE_CALL_EDX_OFF})
        return build

    def test_skill_action_id(self):
        self.assertEqual(sr.skill_action_id(208, 570), 208570)
        self.assertEqual(sr.DARK_PURSUER_ACTION_ID, 208570)
        self.assertEqual(sr.ARCHER_PREFIX * 1000 + sr.DARK_PURSUER_NUMBER, 208570)
        for bad in ((-1, 570), (208, 1000), ("208", 570), (208, -1)):
            with self.assertRaises(ValueError):
                sr.skill_action_id(*bad)

    def test_lookup_skill_reads_record_and_name(self):
        mem = self.base_mem()
        rpc = FakeRpc(mem, [(self.RECORD, 0x1234)])
        calls = []
        with mock.patch.object(kb, "build_remote_call_agent",
                               self.spy_agent(calls)):
            record = sr.lookup_skill(rpc, 1234, 208570)
        self.assertEqual(record.address, self.RECORD)
        self.assertEqual(record.action_id, 208570)
        self.assertEqual(record.name, "Dark pursuer")
        self.assertEqual(calls, [(sr.SKILL_LOOKUP_FN, 0, (208570,))])

    def test_lookup_skill_none_when_not_found(self):
        rpc = FakeRpc(self.base_mem(), [(0, 0)])
        with mock.patch.object(kb, "build_remote_call_agent",
                               self.spy_agent([])):
            self.assertIsNone(sr.lookup_skill(rpc, 1234, 108570))

    def test_read_context_and_target_sentinels(self):
        mem = self.base_mem()
        put_u32(mem, 0x3234D028 + 0x660, 0xD367)
        rpc = FakeRpc(mem)
        self.assertEqual(sr.read_context(rpc, 1234), self.CONTEXT)
        self.assertEqual(sr.read_target_id(rpc, 1234, 0x3234D028), 0xD367)
        put_u32(mem, 0x3234D028 + 0x660, 0xFFFFFFFF)
        self.assertIsNone(sr.read_target_id(rpc, 1234, 0x3234D028))
        put_u32(mem, 0x3234D028 + 0x660, 0)
        self.assertIsNone(sr.read_target_id(rpc, 1234, 0x3234D028))
        empty = {}
        put_u32(empty, self.ROOT_SLOT, 0)
        with self.assertRaises(RuntimeError):
            sr.read_context(FakeRpc(empty), 1234)

    def test_use_skill_accepted_calls_dispatch_once(self):
        rpc = FakeRpc(self.base_mem(), [(self.RECORD, 0),
                                        (0x3234D001, 0x2BBA4F98)])
        calls = []
        with mock.patch.object(kb, "build_remote_call_agent",
                               self.spy_agent(calls)):
            result = sr.use_skill(rpc, 1234, 0xD366, 208570)
        self.assertTrue(result.ok)
        self.assertEqual(result.status, "accepted")
        self.assertEqual(result.record.name, "Dark pursuer")
        self.assertEqual((result.eax, result.edx), (0x3234D001, 0x2BBA4F98))
        self.assertEqual(calls, [
            (sr.SKILL_LOOKUP_FN, 0, (208570,)),
            (sr.SKILL_DISPATCH_FN, self.CONTEXT, (0xD366, self.RECORD))])
        self.assertEqual(len(rpc.exec_calls), 2)

    def test_use_skill_rejected_sets_not_ok(self):
        rpc = FakeRpc(self.base_mem(), [(self.RECORD, 0),
                                        (0xFFFFFF00, 0x3234D028)])
        with mock.patch.object(kb, "build_remote_call_agent",
                               self.spy_agent([])):
            result = sr.use_skill(rpc, 1234, 0xD366, 208570)
        self.assertFalse(result.ok)
        self.assertEqual(result.status, "rejected")
        self.assertEqual(result.eax & 0xFF, 0)

    def test_use_skill_no_target_does_not_exec(self):
        rpc = FakeRpc(self.base_mem(), [])
        for target in (0, 0xFFFFFFFF):
            result = sr.use_skill(rpc, 1234, target, 208570)
            self.assertEqual((result.status, result.ok), ("no_target", False))
        self.assertEqual(rpc.exec_calls, [])

    def test_use_skill_lookup_failed_skips_dispatch(self):
        rpc = FakeRpc(self.base_mem(), [(0, 0)])
        calls = []
        with mock.patch.object(kb, "build_remote_call_agent",
                               self.spy_agent(calls)):
            result = sr.use_skill(rpc, 1234, 0xD366, 999999)
        self.assertFalse(result.ok)
        self.assertEqual(result.status, "lookup_failed")
        self.assertEqual(len(calls), 1)

    def test_use_skill_error_when_exec_fails(self):
        rpc = FakeRpc(self.base_mem(), [])
        with mock.patch.object(kb, "build_remote_call_agent",
                               self.spy_agent([])):
            result = sr.use_skill(rpc, 1234, 0xD366, 208570)
        self.assertFalse(result.ok)
        self.assertEqual(result.status, "error")
        self.assertEqual(result.detail, "RuntimeError")


if __name__ == "__main__":
    unittest.main()
