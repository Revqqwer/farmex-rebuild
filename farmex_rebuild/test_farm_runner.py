import os
import struct
import tempfile
import unittest
from unittest import mock

import combat_runner as cr
import farm_runner as fr
import movement_runner as mr
import skill_runner as sr


class FakeRpc:
    def __init__(self, mem):
        self.mem = mem
        self.writes = []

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

    def write(self, pid, addr, data, mask=0):
        self.writes.append((addr, bytes(data)))
        for i, byte in enumerate(data):
            self.mem[addr + i] = byte
        return {"status": 0, "err": 0, "size": len(data), "data": b""}


def put_u32(mem, addr, value):
    for i, byte in enumerate(struct.pack("<I", value)):
        mem[addr + i] = byte


def put_f32(mem, addr, value):
    for i, byte in enumerate(struct.pack("<f", float(value))):
        mem[addr + i] = byte


def put_bytes(mem, addr, data):
    for i, byte in enumerate(data):
        mem[addr + i] = byte


class FarmRunnerTests(unittest.TestCase):
    ROOT = 0x328FC020
    TREE = 0x200000
    SENTINEL = 0x300000
    NODE1 = 0x400000
    NODE2 = 0x400020
    NODE3 = 0x400040
    ACTOR1 = 0x900000
    ACTOR2 = 0x910000
    ACTOR3 = 0x920000
    CTX = 0x500000

    def make_mem(self):
        mem = {}
        put_f32(mem, self.ROOT + 0x3CC, 100.0)
        put_f32(mem, self.ROOT + 0x3D4, 100.0)
        put_u32(mem, self.ROOT + 0x660, 0xFFFFFFFF)
        put_u32(mem, 0x1135A28, self.TREE)
        put_u32(mem, self.TREE + 0x60, self.SENTINEL)
        put_u32(mem, self.SENTINEL, self.NODE1)
        put_u32(mem, sr.SKILL_CTX_SLOT, 0x31F2CE38)
        put_u32(mem, 0x31F2CE38 + sr.SKILL_CTX_OFFSET, self.CTX)

        def node(addr, left, right, parent, actor_id, actor):
            put_bytes(mem, addr, struct.pack("<6I", left, right, parent, 0,
                                             actor_id, actor))

        node(self.NODE1, self.SENTINEL, self.NODE2, self.SENTINEL,
             0xB771, self.ACTOR1)
        node(self.NODE2, self.SENTINEL, self.NODE3, self.SENTINEL,
             0xB772, self.ACTOR2)
        node(self.NODE3, self.SENTINEL, self.SENTINEL, self.SENTINEL,
             0xB773, self.ACTOR3)

        def actor(addr, name, x, y, cls=0xFFFFFFFF, state=3):
            put_bytes(mem, addr, b"\x00" * 0x6E0)
            put_bytes(mem, addr + 0x6A4, name.ljust(32, b"\x00"))
            put_f32(mem, addr + 0x3CC, x)
            put_f32(mem, addr + 0x3D4, y)
            put_u32(mem, addr + 0x6CC, cls)
            put_u32(mem, addr + 0x6DC, state)

        actor(self.ACTOR1, b"Lycan", 110.0, 100.0)
        actor(self.ACTOR2, b"Loup-Garou", 130.0, 140.0)
        actor(self.ACTOR3, b"PlayerOne", 101.0, 100.0, cls=0x66)
        return mem

    def test_list_monsters_filters_and_sorts(self):
        rpc = FakeRpc(self.make_mem())
        monsters = fr.list_monsters(rpc, 1, self.ROOT)
        self.assertEqual([m.name for m in monsters], ["Lycan", "Loup-Garou"])
        self.assertEqual(monsters[0].id, 0xB771)
        self.assertAlmostEqual(monsters[0].distance, 10.0)
        self.assertAlmostEqual(monsters[1].distance, 50.0)

    def test_list_monsters_skips_weird_name_and_dead_state(self):
        mem = self.make_mem()
        put_u32(mem, self.ACTOR1 + 0x6DC, 0xFA)
        rpc = FakeRpc(mem)
        monsters = fr.list_monsters(rpc, 1, self.ROOT)
        self.assertEqual([m.name for m in monsters], ["Loup-Garou"])
        put_bytes(mem, self.ACTOR1 + 0x6A4, b"XvN_".ljust(32, b"\x00"))
        put_u32(mem, self.ACTOR1 + 0x6DC, 3)
        put_bytes(mem, self.ACTOR2 + 0x6A4, b"\xff\xfe".ljust(32, b"\x00"))
        rpc = FakeRpc(mem)
        self.assertEqual(fr.list_monsters(rpc, 1, self.ROOT), [])

    def test_nearest_monster_respects_max_distance(self):
        rpc = FakeRpc(self.make_mem())
        near = fr.nearest_monster(rpc, 1, self.ROOT, max_distance=40.0)
        self.assertEqual(near.id, 0xB771)
        self.assertIsNone(fr.nearest_monster(rpc, 1, self.ROOT,
                                              max_distance=5.0))

    def test_select_target_writes_root_and_ctx(self):
        mem = self.make_mem()
        rpc = FakeRpc(mem)
        self.assertTrue(fr.select_target(rpc, 1, self.ROOT, 0xB771))
        self.assertEqual(struct.unpack("<I", rpc.read(
            1, self.ROOT + 0x660, 4)["data"])[0], 0xB771)
        self.assertEqual(struct.unpack("<I", rpc.read(
            1, self.CTX + 0x50, 4)["data"])[0], 0xB771)
        with self.assertRaises(ValueError):
            fr.select_target(rpc, 1, self.ROOT, 0)

    def test_save_load_home_roundtrip(self):
        rpc = FakeRpc(self.make_mem())
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "home.json")
            home = fr.save_home(path, rpc, 1, self.ROOT)
            self.assertEqual((home.x, home.y), (100.0, 100.0))
            loaded = fr.load_home(path)
            self.assertEqual(loaded, home)
            with open(path, "w", encoding="utf-8") as stream:
                stream.write('{"x": "bad", "y": 1}')
            with self.assertRaises(ValueError):
                fr.load_home(path)

    def test_return_home_near_and_far(self):
        rpc = FakeRpc(self.make_mem())
        home = fr.HomePoint(100.5, 100.5)
        called = []
        self.assertTrue(fr.return_home(
            rpc, 1, self.ROOT, home,
            move=lambda *a, **k: called.append(a)))
        self.assertEqual(called, [])
        far = fr.HomePoint(150.0, 100.0)
        ok_move = mr.MoveResult("reached", True, 100.0, 100.0, 150.0, 100.0,
                                150.0, 100.0, 0.0, 1.0)
        self.assertTrue(fr.return_home(
            rpc, 1, self.ROOT, far,
            move=lambda *a, **k: called.append(a) or ok_move))
        self.assertEqual(len(called), 1)
        bad = mr.MoveResult("stuck", False, 0, 0, 0, 0, 0, 0, 1, 1)
        self.assertFalse(fr.return_home(rpc, 1, self.ROOT, far,
                                        move=lambda *a, **k: bad))

    def test_farm_cycles_kills_until_limit(self):
        rpc = FakeRpc(self.make_mem())
        home = fr.HomePoint(100.0, 100.0)
        monster = fr.ActorInfo(0xB771, self.ACTOR1, "Lycan", 110.0,
                               100.0, 10.0)
        cast_summary = cr.CombatSummary("target_lost", True, (object(),),
                                        0xB771, 4.0)
        loop = mock.Mock(return_value=cast_summary)
        with mock.patch.object(fr, "return_home", return_value=True), \
                mock.patch.object(fr, "nearest_monster",
                                  return_value=monster), \
                mock.patch.object(fr, "select_target", return_value=True) as sel:
            summary = fr.farm_cycles(rpc, 1, self.ROOT, 208570, home,
                                     cycles=2, cast_loop=loop,
                                     cast_kwargs={"timeout": 5.0})
        self.assertTrue(summary.home_ok)
        self.assertEqual(len(summary.cycles), 2)
        self.assertTrue(all(c.ok for c in summary.cycles))
        self.assertEqual(sel.call_count, 2)
        self.assertEqual(loop.call_count, 2)
        self.assertEqual(loop.call_args.kwargs["timeout"], 5.0)

    def test_farm_cycles_stops_when_no_monster_or_select_fails(self):
        rpc = FakeRpc(self.make_mem())
        home = fr.HomePoint(100.0, 100.0)
        loop = mock.Mock()
        with mock.patch.object(fr, "return_home", return_value=True), \
                mock.patch.object(fr, "nearest_monster", return_value=None) as nm:
            summary = fr.farm_cycles(rpc, 1, self.ROOT, 208570, home,
                                     cycles=3, search_retries=2, cast_loop=loop,
                                     sleep=lambda s: None)
        self.assertEqual(summary.cycles[0].status, "no_monster")
        self.assertEqual(summary.detail, "no_monster")
        self.assertEqual(nm.call_count, 2)
        loop.assert_not_called()
        monster = fr.ActorInfo(0xB771, self.ACTOR1, "Lycan", 110.0,
                               100.0, 10.0)
        with mock.patch.object(fr, "return_home", return_value=True), \
                mock.patch.object(fr, "nearest_monster", return_value=monster), \
                mock.patch.object(fr, "select_target", return_value=False):
            summary = fr.farm_cycles(rpc, 1, self.ROOT, 208570, home,
                                     cycles=3)
        self.assertEqual(summary.cycles[0].status, "select_failed")
        self.assertFalse(summary.cycles[0].ok)


if __name__ == "__main__":
    unittest.main()
