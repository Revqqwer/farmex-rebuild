import struct
import unittest
from unittest import mock

import movement_runner as mr


class FakeRpc:
    def __init__(self, mem):
        self.mem = mem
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
        return {"status": 0, "eax": 0x1000, "err": 0}


def put_f32(mem, addr, value):
    for i, byte in enumerate(struct.pack("<f", float(value))):
        mem[addr + i] = byte


def put_u32(mem, addr, value):
    for i, byte in enumerate(struct.pack("<I", value)):
        mem[addr + i] = byte


def put_bytes(mem, addr, data):
    for i, byte in enumerate(data):
        mem[addr + i] = byte


class MovementRunnerTests(unittest.TestCase):
    ROOT = 0x3234D028
    CTX = 0x1135ADC

    def make_mem(self, x, y, moving=0, state=0):
        mem = {}
        put_f32(mem, self.ROOT + 0x3CC, x)
        put_f32(mem, self.ROOT + 0x3D4, y)
        put_bytes(mem, self.ROOT + 0x1184, bytes([moving]))
        put_bytes(mem, self.ROOT + 0x140, bytes([state]))
        put_u32(mem, self.CTX, 0x31F2CE38)
        return mem

    def run_with_frames(self, mem, frames, target, **kwargs):
        now = [0.0]
        queue = list(frames)

        def fake_sleep(seconds):
            now[0] += seconds
            if queue:
                x, y, moving, state = queue.pop(0)
                put_f32(mem, self.ROOT + 0x3CC, x)
                put_f32(mem, self.ROOT + 0x3D4, y)
                put_bytes(mem, self.ROOT + 0x1184, bytes([moving]))
                put_bytes(mem, self.ROOT + 0x140, bytes([state]))
        rpc = FakeRpc(mem)
        result = mr.move_to(rpc, 1234, self.ROOT, target[0], target[1],
                            sleep=fake_sleep, monotonic=lambda: now[0],
                            **kwargs)
        return rpc, result

    def test_move_to_reaches_with_stationary_settle(self):
        mem = self.make_mem(100.0, 100.0)
        frames = [(102.0, 100.0, 1, 2), (104.0, 100.0, 0, 0)]
        rpc, result = self.run_with_frames(
            mem, frames, (104.6, 100.0), poll=0.2, settle=0.35)
        self.assertTrue(result.ok)
        self.assertEqual(result.status, "reached")
        self.assertAlmostEqual(result.start_x, 100.0)
        self.assertAlmostEqual(result.end_x, 104.0)
        self.assertAlmostEqual(result.remaining, 0.6)
        self.assertEqual(len(rpc.exec_calls), 1)
        self.assertGreater(len(rpc.exec_calls[0][0]), 100)

    def test_move_to_stopped_short_is_not_ok(self):
        mem = self.make_mem(100.0, 100.0)
        frames = [(102.0, 100.0, 1, 2), (103.0, 100.0, 0, 0)]
        _rpc, result = self.run_with_frames(
            mem, frames, (110.0, 100.0), poll=0.2, settle=0.35)
        self.assertFalse(result.ok)
        self.assertEqual(result.status, "stopped_short")
        self.assertAlmostEqual(result.remaining, 7.0)

    def test_move_to_timeout_and_stuck(self):
        mem = self.make_mem(100.0, 100.0)
        frames = [(100.2 * (i + 1), 100.0, 1, 2) for i in range(10)]
        _rpc, result = self.run_with_frames(
            mem, frames, (200.0, 100.0), poll=0.2, timeout=0.5)
        self.assertFalse(result.ok)
        self.assertEqual(result.status, "timeout")
        mem = self.make_mem(100.0, 100.0)
        frames = [(100.0, 100.0, 1, 2) for _ in range(5)]
        _rpc, result = self.run_with_frames(
            mem, frames, (120.0, 100.0), poll=0.2, timeout=3.0,
            stuck_after=0.4)
        self.assertFalse(result.ok)
        self.assertEqual(result.status, "stuck")

    def test_move_to_already_near_does_not_exec(self):
        mem = self.make_mem(100.0, 100.0)
        rpc, result = self.run_with_frames(mem, [], (100.3, 100.0))
        self.assertTrue(result.ok)
        self.assertEqual(result.status, "reached")
        self.assertEqual(result.detail, "already_near")
        self.assertEqual(rpc.exec_calls, [])
        with self.assertRaises(ValueError):
            mr.move_to(rpc, 1234, self.ROOT, float("nan"), 100.0)

    def test_move_to_missing_context_and_nonfinite_coordinate(self):
        mem = self.make_mem(100.0, 100.0)
        put_u32(mem, self.CTX, 0)
        rpc = FakeRpc(mem)
        result = mr.move_to(rpc, 1234, self.ROOT, 110.0, 100.0)
        self.assertEqual((result.status, result.ok, result.detail),
                         ("error", False, "ctx_yok"))
        bad = self.make_mem(100.0, 100.0)
        put_f32(bad, self.ROOT + 0x3CC, float("inf"))
        with self.assertRaises(RuntimeError):
            mr.read_xy(FakeRpc(bad), 1234, self.ROOT)

    def test_move_route_stops_after_first_failure(self):
        ok = mr.MoveResult("reached", True, 0, 0, 1, 1, 1, 1, 0, 0)
        bad = mr.MoveResult("timeout", False, 0, 0, 1, 1, 0, 0, 1, 1)
        with mock.patch.object(mr, "move_to", side_effect=[ok, bad, ok]) as m:
            results = mr.move_route(FakeRpc({}), 1, 2,
                                    [(1, 1), (2, 2), (3, 3)])
        self.assertEqual([r.status for r in results], ["reached", "timeout"])
        self.assertEqual(m.call_count, 2)
        with self.assertRaises(ValueError):
            mr.move_route(FakeRpc({}), 1, 2, [(1, 2, 3)])


if __name__ == "__main__":
    unittest.main()
