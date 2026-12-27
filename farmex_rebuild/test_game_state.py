import struct
import unittest

import game_state as gs


class FakeRpc:
    def __init__(self, mem):
        self.mem = mem

    def read(self, pid, addr, size, mask=0):
        data = bytearray()
        for i in range(size):
            value = self.mem.get(addr + i)
            if value is None:
                return {"status": 1, "data": b""}
            data.append(value)
        return {"status": 0, "data": bytes(data)}


def put(mem, addr, data):
    for i, byte in enumerate(data):
        mem[addr + i] = byte


def put_u32(mem, addr, value):
    put(mem, addr, struct.pack("<I", value))


def put_f32(mem, addr, value):
    put(mem, addr, struct.pack("<f", value))


class GameStateTests(unittest.TestCase):
    ROOT = 0x3234D028

    def make_mem(self, overrides=None):
        mem = {}
        put(mem, self.ROOT + 0x6A4, b"QuicKsRevq")
        put_u32(mem, self.ROOT + 0x6B4, 10)
        put_u32(mem, self.ROOT + 0x6D4, 2481)
        put_u32(mem, self.ROOT + 0x6D8, 2000)
        put_u32(mem, self.ROOT + 0xD5C, 3027)
        put_u32(mem, self.ROOT + 0xD60, 1500)
        put_f32(mem, self.ROOT + 0x3CC, 1450.345)
        put_f32(mem, self.ROOT + 0x3D4, 620.349)
        put_u32(mem, self.ROOT + 0x660, 0xD331)
        put(mem, self.ROOT + 0x1184, b"\x00")
        put(mem, self.ROOT + 0x140, b"\x02")
        put_f32(mem, self.ROOT + 0x1190, 1450.0)
        put_f32(mem, self.ROOT + 0x1198, 620.0)
        for offset, value in (overrides or {}).items():
            if isinstance(value, float):
                put_f32(mem, self.ROOT + offset, value)
            elif isinstance(value, bytes):
                put(mem, self.ROOT + offset, value)
            else:
                put_u32(mem, self.ROOT + offset, value)
        return mem

    def test_read_game_state_full_snapshot(self):
        state = gs.read_game_state(
            FakeRpc(self.make_mem()), 35788, self.ROOT)
        self.assertEqual(state.name, "QuicKsRevq")
        self.assertEqual((state.hp, state.maxhp, state.mp, state.maxmp),
                         (2000, 2481, 1500, 3027))
        self.assertAlmostEqual(state.x, 1450.345, places=3)
        self.assertAlmostEqual(state.y, 620.349, places=3)
        self.assertEqual(state.target_id, 0xD331)
        self.assertEqual((state.moving, state.state), (0, 2))
        self.assertAlmostEqual(state.dest_x, 1450.0, places=3)
        self.assertAlmostEqual(state.dest_y, 620.0, places=3)

    def test_target_sentinels_filled_override_and_validation(self):
        for sentinel in (0, 0xFFFFFFFF):
            mem = self.make_mem({0x660: sentinel})
            state = gs.read_game_state(FakeRpc(mem), 1, self.ROOT)
            self.assertIsNone(state.target_id)
        # filled +0x208 ofseti varsa 0x660 yerine o kullanilir.
        mem = self.make_mem()
        put_u32(mem, self.ROOT + 0x700, 0x1234)
        state = gs.read_game_state(
            FakeRpc(mem), 1, self.ROOT, filled={0x208: 0x700})
        self.assertEqual(state.target_id, 0x1234)
        # HP > maxHP reddedilir; eksik bellek okumasi hata verir.
        with self.assertRaises(RuntimeError):
            gs.read_game_state(
                FakeRpc(self.make_mem({0x6D8: 9999})), 1, self.ROOT)
        with self.assertRaises(RuntimeError):
            gs.read_game_state(FakeRpc({}), 1, self.ROOT)


if __name__ == "__main__":
    unittest.main()
