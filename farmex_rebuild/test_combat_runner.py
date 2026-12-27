import struct
import unittest
from unittest import mock

import combat_runner as cr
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


def put_f32(mem, addr, value):
    for i, byte in enumerate(struct.pack("<f", float(value))):
        mem[addr + i] = byte


def put_bytes(mem, addr, data):
    for i, byte in enumerate(data):
        mem[addr + i] = byte


class CombatRunnerTests(unittest.TestCase):
    ROOT = 0x3234D028
    TREE = 0x321DDC60
    ACTOR = 0x9A73E560
    RECORD = 0x32CA24C4
    CONTEXT = 0x2A5F97C8

    def make_mem(self, player=(100.0, 100.0), actor=(110.0, 120.0),
                 target_id=0xD367):
        mem = {}
        put_f32(mem, self.ROOT + 0x3CC, player[0])
        put_f32(mem, self.ROOT + 0x3D4, player[1])
        put_u32(mem, self.ROOT + 0x660, target_id)
        put_u32(mem, cr.ACTOR_TREE_SLOT, self.TREE)
        put_u32(mem, sr.SKILL_CTX_SLOT, 0x31F2CE38)
        put_u32(mem, 0x31F2CE38 + sr.SKILL_CTX_OFFSET, self.CONTEXT)
        put_f32(mem, self.ACTOR + 0x3CC, actor[0])
        put_f32(mem, self.ACTOR + 0x3D4, actor[1])
        put_u32(mem, self.RECORD, 208570)
        put_bytes(mem, self.RECORD + 4, b"Dark pursuer".ljust(32, b"\x00"))
        return mem

    def spy(self, calls):
        def build(fn, ecx=0, args=()):
            calls.append((fn, ecx, tuple(args)))
            return (b"\x00", {"eax_off": kb.REMOTE_CALL_EAX_OFF,
                              "edx_off": kb.REMOTE_CALL_EDX_OFF})
        return build

    def test_actor_position_call_contract(self):
        rpc = FakeRpc(self.make_mem(), [(self.ACTOR, 0)])
        calls = []
        with mock.patch.object(kb, "build_remote_call_agent",
                               self.spy(calls)):
            actor = cr.actor_position(rpc, 1234, 0xD367)
        self.assertEqual(actor.address, self.ACTOR)
        self.assertAlmostEqual(actor.x, 110.0)
        self.assertAlmostEqual(actor.y, 120.0)
        self.assertEqual(calls, [(cr.ACTOR_LOOKUP_FN, self.TREE, (0xD367, 1))])

    def test_actor_position_missing_returns_none(self):
        rpc = FakeRpc(self.make_mem(), [(0, 0)])
        with mock.patch.object(kb, "build_remote_call_agent", self.spy([])):
            self.assertIsNone(cr.actor_position(rpc, 1234, 0xD367))

    def test_target_distance_computes_euclidean(self):
        mem = self.make_mem(player=(100.0, 100.0), actor=(130.0, 140.0))
        rpc = FakeRpc(mem, [(self.ACTOR, 0)])
        with mock.patch.object(kb, "build_remote_call_agent", self.spy([])):
            info = cr.target_distance(rpc, 1234, self.ROOT)
        self.assertEqual(info.target_id, 0xD367)
        self.assertAlmostEqual(info.distance, 50.0)
        self.assertAlmostEqual(info.player_x, 100.0)
        self.assertAlmostEqual(info.player_y, 100.0)

    def test_no_target_does_not_call_remote(self):
        rpc = FakeRpc(self.make_mem(target_id=0xFFFFFFFF), [])
        result = cr.combat_tick(rpc, 1234, self.ROOT, 208570)
        self.assertEqual((result.status, result.ok), ("no_target", False))
        self.assertEqual(rpc.exec_calls, [])

    def test_out_of_range_skips_skill_calls(self):
        mem = self.make_mem(player=(100.0, 100.0), actor=(130.0, 140.0))
        rpc = FakeRpc(mem, [(self.ACTOR, 0)])
        calls = []
        with mock.patch.object(kb, "build_remote_call_agent",
                               self.spy(calls)):
            result = cr.combat_tick(rpc, 1234, self.ROOT, 208570,
                                    max_range=40.0)
        self.assertEqual((result.status, result.ok), ("out_of_range", False))
        self.assertAlmostEqual(result.distance, 50.0)
        self.assertIsNone(result.skill)
        self.assertEqual(len(calls), 1)

    def test_in_range_cast_accepted_uses_three_calls_no_movement(self):
        mem = self.make_mem(player=(100.0, 100.0), actor=(110.0, 120.0))
        rpc = FakeRpc(mem, [(self.ACTOR, 0), (self.RECORD, 0),
                            (0x3234D001, 0x2BBA2FE8)])
        calls = []
        with mock.patch.object(kb, "build_remote_call_agent",
                               self.spy(calls)):
            result = cr.combat_tick(rpc, 1234, self.ROOT, 208570)
        self.assertEqual((result.status, result.ok), ("cast_accepted", True))
        self.assertAlmostEqual(result.distance, 22.36068, places=4)
        self.assertEqual(calls, [
            (cr.ACTOR_LOOKUP_FN, self.TREE, (0xD367, 1)),
            (sr.SKILL_LOOKUP_FN, 0, (208570,)),
            (sr.SKILL_DISPATCH_FN, self.CONTEXT, (0xD367, self.RECORD))])
        movement = {0x827F80, 0x89D0E0, 0x894BE0}
        self.assertFalse(movement & {c[0] for c in calls})

    def test_cast_rejected_is_not_ok(self):
        mem = self.make_mem()
        rpc = FakeRpc(mem, [(self.ACTOR, 0), (self.RECORD, 0),
                            (0xFFFFFF00, 0)])
        with mock.patch.object(kb, "build_remote_call_agent", self.spy([])):
            result = cr.combat_tick(rpc, 1234, self.ROOT, 208570)
        self.assertEqual((result.status, result.ok), ("cast_rejected", False))

    def test_wait_and_cast_polls_until_accepted(self):
        out = cr.CombatTick("out_of_range", False, 0xD367, 45.0, None)
        ok = cr.CombatTick("cast_accepted", True, 0xD367, 20.0, None)
        sleeps = []
        with mock.patch.object(cr, "combat_tick",
                               side_effect=[out, out, ok]) as m:
            result = cr.wait_and_cast(FakeRpc({}), 1, self.ROOT, 208570,
                                      timeout=5.0, poll=0.25,
                                      sleep=sleeps.append)
        self.assertTrue(result.ok)
        self.assertEqual(m.call_count, 3)
        self.assertEqual(sleeps, [0.25, 0.25])

    def test_wait_and_cast_timeout_and_no_target(self):
        out = cr.CombatTick("out_of_range", False, 0xD367, 45.0, None)
        now = [0.0]

        def fake_sleep(seconds):
            now[0] += seconds

        with mock.patch.object(cr, "combat_tick", return_value=out):
            result = cr.wait_and_cast(FakeRpc({}), 1, self.ROOT, 208570,
                                      timeout=0.6, poll=0.25,
                                      sleep=fake_sleep, monotonic=lambda: now[0])
        self.assertEqual((result.status, result.ok), ("timeout", False))
        self.assertEqual(result.detail, "out_of_range")
        self.assertAlmostEqual(now[0], 0.6)
        none_tick = cr.CombatTick("no_target", False, None, None, None)
        with mock.patch.object(cr, "combat_tick", return_value=none_tick) as m:
            result = cr.wait_and_cast(FakeRpc({}), 1, self.ROOT, 208570,
                                      sleep=lambda s: self.fail("uyumamali"))
        self.assertEqual(result.status, "no_target")
        self.assertEqual(m.call_count, 1)

    def test_wait_and_cast_max_attempts(self):
        out = cr.CombatTick("cast_rejected", False, 0xD367, 10.0, None)
        sleeps = []
        with mock.patch.object(cr, "combat_tick", return_value=out) as m:
            result = cr.wait_and_cast(FakeRpc({}), 1, self.ROOT, 208570,
                                      timeout=10.0, poll=0.1, max_attempts=3,
                                      sleep=sleeps.append)
        self.assertEqual(result.status, "cast_rejected")
        self.assertEqual(m.call_count, 3)
        self.assertEqual(sleeps, [0.1, 0.1])

    def test_cast_loop_two_casts_then_target_lost(self):
        acc = cr.CombatTick("cast_accepted", True, 0xD367, 20.0, None)
        gone = cr.CombatTick("no_target", False, None, None, None)
        now = [0.0]
        sleeps = []

        def fake_sleep(seconds):
            sleeps.append(round(seconds, 3))
            now[0] += seconds

        with mock.patch.object(cr, "combat_tick",
                               side_effect=[acc, acc, gone]) as m:
            summary = cr.cast_loop(FakeRpc({}), 1, self.ROOT, 208570,
                                   max_casts=5, timeout=30.0, poll=0.25,
                                   cast_gap=1.8, sleep=fake_sleep,
                                   monotonic=lambda: now[0])
        self.assertEqual(summary.status, "target_lost")
        self.assertTrue(summary.ok)
        self.assertEqual(len(summary.casts), 2)
        self.assertEqual(summary.target_id, 0xD367)
        self.assertEqual(m.call_count, 3)
        self.assertEqual(sleeps, [1.8, 1.8])

    def test_cast_loop_stops_at_max_casts(self):
        acc = cr.CombatTick("cast_accepted", True, 0xD367, 20.0, None)
        now = [0.0]
        sleeps = []

        def fake_sleep(seconds):
            sleeps.append(round(seconds, 3))
            now[0] += seconds

        with mock.patch.object(cr, "combat_tick", return_value=acc) as m:
            summary = cr.cast_loop(FakeRpc({}), 1, self.ROOT, 208570,
                                   max_casts=2, timeout=30.0, poll=0.25,
                                   cast_gap=1.8, sleep=fake_sleep,
                                   monotonic=lambda: now[0])
        self.assertEqual((summary.status, summary.ok), ("max_casts", True))
        self.assertEqual(len(summary.casts), 2)
        self.assertEqual(m.call_count, 2)
        self.assertEqual(sleeps, [1.8])

    def test_cast_loop_polls_out_of_range_until_timeout(self):
        out = cr.CombatTick("out_of_range", False, 0xD367, 55.0, None)
        now = [0.0]
        sleeps = []

        def fake_sleep(seconds):
            sleeps.append(round(seconds, 3))
            now[0] += seconds

        with mock.patch.object(cr, "combat_tick", return_value=out) as m:
            summary = cr.cast_loop(FakeRpc({}), 1, self.ROOT, 208570,
                                   max_casts=3, timeout=1.0, poll=0.25,
                                   cast_gap=1.8, sleep=fake_sleep,
                                   monotonic=lambda: now[0])
        self.assertEqual((summary.status, summary.ok), ("timeout", False))
        self.assertEqual(summary.casts, ())
        self.assertEqual(sleeps, [0.25, 0.25, 0.25, 0.25])
        self.assertEqual(m.call_count, 4)

    def test_cast_loop_stops_on_target_change(self):
        acc = cr.CombatTick("cast_accepted", True, 0xD367, 20.0, None)
        other = cr.CombatTick("out_of_range", False, 0xD368, 80.0, None)
        now = [0.0]

        def fake_sleep(seconds):
            now[0] += seconds

        with mock.patch.object(cr, "combat_tick",
                               side_effect=[acc, other]) as m:
            summary = cr.cast_loop(FakeRpc({}), 1, self.ROOT, 208570,
                                   max_casts=3, timeout=30.0, poll=0.25,
                                   cast_gap=1.8, sleep=fake_sleep,
                                   monotonic=lambda: now[0])
        self.assertEqual((summary.status, summary.ok),
                         ("target_changed", True))
        self.assertEqual(summary.target_id, 0xD367)
        self.assertEqual(len(summary.casts), 1)
        self.assertEqual(m.call_count, 2)

    def test_cast_loop_default_unlimited_until_target_lost(self):
        acc = cr.CombatTick("cast_accepted", True, 0xD367, 20.0, None)
        gone = cr.CombatTick("no_target", False, None, None, None)
        now = [0.0]
        sleeps = []

        def fake_sleep(seconds):
            sleeps.append(round(seconds, 3))
            now[0] += seconds

        with mock.patch.object(cr, "combat_tick",
                               side_effect=[acc, acc, acc, gone]) as m:
            summary = cr.cast_loop(FakeRpc({}), 1, self.ROOT, 208570,
                                   timeout=30.0, poll=0.25, cast_gap=1.5,
                                   sleep=fake_sleep, monotonic=lambda: now[0])
        self.assertEqual(summary.status, "target_lost")
        self.assertTrue(summary.ok)
        self.assertEqual(len(summary.casts), 3)
        self.assertEqual(sleeps, [1.5, 1.5, 1.5])

    def test_read_move_state_and_send_move_command(self):
        mem = self.make_mem()
        put_bytes(mem, self.ROOT + cr.MOVE_MOVING_OFF, b"\x01")
        put_bytes(mem, self.ROOT + cr.MOVE_STATE_OFF, b"\x02")
        put_f32(mem, self.ROOT + cr.MOVE_DEST_X_OFF, 111.5)
        put_f32(mem, self.ROOT + cr.MOVE_DEST_Y_OFF, 222.5)
        put_u32(mem, cr.MOVE_CTX_SLOT, 0x31F2CE38)
        rpc = FakeRpc(mem, [(0, 0)])
        ms = cr.read_move_state(rpc, 1234, self.ROOT)
        self.assertEqual(ms, cr.MoveState(1, 2, 111.5, 222.5))
        self.assertTrue(cr.send_move_command(rpc, 1234, self.ROOT, 111.5, 222.5))
        self.assertEqual(len(rpc.exec_calls), 1)
        with self.assertRaises(ValueError):
            cr.send_move_command(rpc, 1234, self.ROOT, float("nan"), 1.0)

    def test_cast_loop_resume_move_only_when_requested(self):
        acc = cr.CombatTick("cast_accepted", True, 0xD367, 20.0, None)
        gone = cr.CombatTick("no_target", False, None, None, None)
        now = [0.0]

        def fake_sleep(seconds):
            now[0] += seconds

        rpc = FakeRpc({})
        with mock.patch.object(cr, "combat_tick", side_effect=[acc, gone]), \
                mock.patch.object(cr, "read_move_state",
                                  return_value=cr.MoveState(1, 2, 120.0, 100.0)), \
                mock.patch.object(cr, "send_move_command",
                                  return_value=True) as mv:
            summary = cr.cast_loop(rpc, 1, self.ROOT, 208570,
                                   resume_move=True, timeout=10.0, poll=0.25,
                                   cast_gap=1.5, sleep=fake_sleep,
                                   monotonic=lambda: now[0])
        self.assertEqual(summary.status, "target_lost")
        mv.assert_called_once_with(rpc, 1, self.ROOT, 120.0, 100.0)

        now[0] = 0.0
        with mock.patch.object(cr, "combat_tick", side_effect=[acc, gone]), \
                mock.patch.object(cr, "send_move_command") as mv2:
            summary = cr.cast_loop(rpc, 1, self.ROOT, 208570,
                                   timeout=10.0, poll=0.25, cast_gap=1.5,
                                   sleep=fake_sleep, monotonic=lambda: now[0])
        self.assertEqual(summary.status, "target_lost")
        mv2.assert_not_called()

    def test_cast_loop_rejects_invalid_arguments(self):
        with self.assertRaises(ValueError):
            cr.cast_loop(FakeRpc({}), 1, self.ROOT, 208570, max_casts=0)
        with self.assertRaises(ValueError):
            cr.cast_loop(FakeRpc({}), 1, self.ROOT, 208570, max_casts=True)
        with self.assertRaises(ValueError):
            cr.cast_loop(FakeRpc({}), 1, self.ROOT, 208570, timeout=0)
        with self.assertRaises(ValueError):
            cr.cast_loop(FakeRpc({}), 1, self.ROOT, 208570, poll=0)
        with self.assertRaises(ValueError):
            cr.cast_loop(FakeRpc({}), 1, self.ROOT, 208570, cast_gap=-1)


if __name__ == "__main__":
    unittest.main()
