"""tools/live_rpc.py tarama mantigi icin birim testleri (oyun gerekmez).

Gercek RPC koprusu yerine bellek sozlugu uzerinden calisan FakeRpc
kullanilir; HP/MP aday tespiti, makul-isaretci filtresi ve sessizlikte
durdurma dogrulanir.
"""
import importlib.util
import os
import struct
import unittest


def load_live_rpc():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools",
                        "live_rpc.py")
    spec = importlib.util.spec_from_file_location("live_rpc_mod", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


lr = load_live_rpc()


class FakeRpc:
    """Bellek sozlugu uzerinden RPC taklidi: {adres: bayt}."""

    def __init__(self, mem):
        self.mem = mem

    def read(self, pid, addr, size, mask=0):
        data = bytearray()
        for i in range(size):
            b = self.mem.get(addr + i)
            if b is None:
                return {"status": 1, "err": 5, "eax": 0, "edx": 0,
                        "size": 0, "data": b""}
            data.append(b)
        return {"status": 0, "err": 0, "eax": 0, "edx": 0, "size": size,
                "data": bytes(data)}

    def u32(self, pid, addr, mask=0):
        r = self.read(pid, addr, 4, mask)
        if not r or r["status"] != 0:
            return None
        return struct.unpack("<I", r["data"])[0]


def put_u32(mem, addr, val):
    mem.update({addr + i: b for i, b in enumerate(struct.pack("<I", val))})


class SweepTests(unittest.TestCase):
    def test_finds_hp_mp_candidates(self):
        root = 0x30000000
        mem = {}
        put_u32(mem, 0x11289C0, root)
        put_u32(mem, root + 0x6D4, 600)
        put_u32(mem, root + 0x6D8, 500)
        put_u32(mem, root + 0xD5C, 200)
        put_u32(mem, root + 0xD60, 100)
        vals, chain, alive = lr.sweep(FakeRpc(mem), 1234, {0x40: 0x11289C0},
                                     lr.kb.VITALS_OFFSETS, "t")
        self.assertTrue(alive)
        self.assertEqual(vals[0x40], root)
        self.assertEqual(chain[(0x40, "hp")], 500)
        self.assertEqual(chain[(0x40, "maxhp")], 600)
        self.assertEqual(chain[(0x40, "mp")], 100)
        self.assertEqual(chain[(0x40, "maxmp")], 200)

    def test_implausible_pointer_is_not_dereferenced(self):
        # 0xFFFFFF00 makul aralikta degil -> +ofset okumasi yapilmamali
        mem = {}
        put_u32(mem, 0x11289C0, 0xFFFFFF00)
        vals, chain, alive = lr.sweep(FakeRpc(mem), 1, {0x40: 0x11289C0},
                                     lr.kb.VITALS_OFFSETS, "t")
        self.assertTrue(alive)
        self.assertEqual(vals[0x40], 0xFFFFFF00)
        self.assertEqual(chain, {})

    def test_unmapped_offset_is_skipped(self):
        root = 0x30000000
        mem = {}
        put_u32(mem, 0x11289C0, root)
        put_u32(mem, root + 0x6D8, 42)      # yalniz hp
        _v, chain, alive = lr.sweep(FakeRpc(mem), 1, {0x40: 0x11289C0},
                                   lr.kb.VITALS_OFFSETS, "t")
        self.assertTrue(alive)
        self.assertEqual(chain.get((0x40, "hp")), 42)
        self.assertNotIn((0x40, "maxhp"), chain)

    def test_denied_access_is_counted_not_fatal(self):
        # pid gecersiz -> her okuma status=1; tarama devam eder (alive True)
        vals, chain, alive = lr.sweep(FakeRpc({}), 1, {0x40: 0x400000},
                                     lr.kb.VITALS_OFFSETS, "t")
        self.assertTrue(alive)
        self.assertEqual(vals, {})

    def test_silence_aborts(self):
        class Silent:
            def read(self, *a, **kw):
                return None

            def u32(self, *a, **kw):
                return None
        vals, chain, alive = lr.sweep(
            Silent(), 1, {i: 0x400000 + i for i in range(10)},
            lr.kb.VITALS_OFFSETS, "t")
        self.assertFalse(alive)

    def test_find_candidates(self):
        chain = {(0x40, "hp"): 500, (0x40, "maxhp"): 600,
                 (0x58, "mp"): 100, (0x58, "maxmp"): 90,   # gecersiz: 100>90
                 (0x60, "hp"): 0, (0x60, "maxhp"): 100}    # hp 0 -> elenir
        out = lr.find_candidates(chain)
        self.assertIn((0x40, "HP", 500, 600), out)
        fields = [o[0] for o in out]
        self.assertNotIn(0x58, fields)
        self.assertNotIn(0x60, fields)

    def test_is_plausible_ptr_bounds(self):
        self.assertFalse(lr.is_plausible_ptr(None))
        self.assertFalse(lr.is_plausible_ptr(0xFFF))
        self.assertTrue(lr.is_plausible_ptr(0x400000))
        self.assertTrue(lr.is_plausible_ptr(0x7FFEFFFF))
        self.assertFalse(lr.is_plausible_ptr(0x7FFF0000))


if __name__ == "__main__":
    unittest.main()
