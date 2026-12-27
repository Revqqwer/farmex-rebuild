"""tools/live_rpc.py tarama mantigi icin birim testleri (oyun gerekmez).

Gercek RPC koprusu yerine bellek sozlugu uzerinden calisan FakeRpc
kullanilir; HP/MP aday tespiti, makul-isaretci filtresi ve sessizlikte
durdurma dogrulanir.
"""
import hashlib
import importlib.util
import os
import struct
import tempfile
import unittest
from unittest import mock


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


def put_bytes(mem, addr, data):
    mem.update({addr + i: b for i, b in enumerate(data)})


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

    def test_find_candidates_rejects_implausibly_large_values(self):
        # Canli taramada gorulen bozuk isaretci degerleri aday sayilmamali.
        chain = {
            (0x1B0, "mp"): 264275216, (0x1B0, "maxmp"): 608471860,
            (0x1C0, "hp"): 3435986943, (0x1C0, "maxhp"): 3709659511,
            (0x40, "hp"): 500, (0x40, "maxhp"): 10000000,
            (0x48, "mp"): 100, (0x48, "maxmp"): 10000001,
        }
        out = lr.find_candidates(chain)
        self.assertEqual(out, [(0x40, "HP", 500, 10000000)])

    def test_discover_heartbeat_reports_expected_108_without_raw_text(self):
        dp = lr.dp
        filled = {
            dp.FIELD_ROOT: 0x1000,
            dp.FIELD_HEARTBEAT_GETTER_A: 0x20,
            dp.FIELD_HEARTBEAT_GETTER_B: 0x24,
            dp.FIELD_HEARTBEAT_GETTER_C: 0x28,
            dp.FIELD_HEARTBEAT_DWORD_A: 0x2C,
            dp.FIELD_HEARTBEAT_DWORD_E: 0x30,
            dp.FIELD_HEARTBEAT_DWORD_F: 0x34,
            dp.FIELD_OFF_750: 0x38,
            dp.FIELD_OFF_754: 0x3C,
            dp.FIELD_HEARTBEAT_GETTER_D_NUMERATOR: 0x40,
            dp.FIELD_HEARTBEAT_GETTER_D_DENOMINATOR: 0x48,
        }
        mem = {}
        for address, value in (
                (0x1000, 0x2000), (0x2020, 0xA1), (0x2024, 0xB2),
                (0x2028, 0xC3), (0x202C, 0x11223344),
                (0x2038, 0x4000), (0x203C, 16)):
            put_u32(mem, address, value)
        put_bytes(mem, 0x2030, struct.pack("<f", 12.75))
        put_bytes(mem, 0x2034, struct.pack("<f", 15.9))
        put_bytes(mem, 0x2040, struct.pack("<Q", 700))
        put_bytes(mem, 0x2048, struct.pack("<Q", 1))
        put_bytes(mem, 0x4000, b"T" * 16)
        summary = lr.discover_heartbeat(
            filled, FakeRpc(mem), 4321, "123456789", "12345678")
        self.assertEqual(summary["third_text_len"], 16)
        self.assertEqual(summary["expected_ct_len"], 71)
        self.assertEqual(summary["expected_frame_total"], 108)
        self.assertEqual(summary["getter_d"], 7)
        self.assertEqual(summary["third_text_sha256"],
                         hashlib.sha256(b"T" * 16).hexdigest())
        self.assertNotIn("third_text", summary)
        self.assertNotIn("T" * 16, str(summary))

    def test_find_vitals_root_requires_hp_and_mp_pairs(self):
        root_slot = 0x11289C0
        root = 0x30000000
        mem = {}
        put_u32(mem, root_slot, root)
        put_u32(mem, root + 0x6D4, 165)
        put_u32(mem, root + 0x6D8, 165)
        put_u32(mem, root + 0xD5C, 380)
        put_u32(mem, root + 0xD60, 380)
        found = lr.find_vitals_root(FakeRpc(mem), 1234, {0x8C: root_slot})
        self.assertEqual(found["root_slot"], root_slot)
        self.assertEqual(found["object_base"], root)
        self.assertEqual(found["root_source"], "vitals_candidate")
        put_u32(mem, root + 0xD5C, 0)
        put_u32(mem, root + 0xD60, 0)
        self.assertIsNone(lr.find_vitals_root(
            FakeRpc(mem), 1234, {0x8C: root_slot}))

    def test_find_third_text_root_skips_invalid_pointer(self):
        dp = lr.dp
        root_a, root_b = 0x11289C0, 0x11289C4
        object_a, object_b = 0x30000000, 0x40000000
        mem = {}
        put_u32(mem, root_a, object_a)
        put_u32(mem, root_b, object_b)
        put_u32(mem, object_a + 0x38, 0x8E)
        put_u32(mem, object_a + 0x3C, 162)
        put_u32(mem, object_b + 0x38, 0x500000)
        put_u32(mem, object_b + 0x3C, 16)
        filled = {0x40: root_a, 0x44: root_b,
                  dp.FIELD_OFF_750: 0x38, dp.FIELD_OFF_754: 0x3C}
        found = lr.find_third_text_root(FakeRpc(mem), 1234, filled)
        self.assertEqual(found["root_slot"], root_b)
        self.assertEqual(found["object_base"], object_b)
        self.assertEqual(found["third_pointer"], 0x500000)
        self.assertEqual(found["third_length"], 16)
        self.assertEqual(found["root_source"], "third_text_candidate")

    def test_scan_roots_for_values_finds_actual_vitals(self):
        root_slot, root = 0x11289C0, 0x30000000
        mem = {address: 0 for address in range(root, root + 0x1000)}
        put_u32(mem, root_slot, root)
        put_u32(mem, root + 0x123, 2481)
        put_u32(mem, root + 0x456, 3027)
        stats = {}
        hits = lr.scan_roots_for_values(
            FakeRpc(mem), 1234, {0x40: root_slot}, {2481, 3027}, stats=stats)
        self.assertEqual(
            {(hit["address"], hit["value"], hit["width"]) for hit in hits},
            {(root + 0x123, 2481, 4), (root + 0x123, 2481, 2),
             (root + 0x456, 3027, 4), (root + 0x456, 3027, 2)})
        self.assertTrue(all(hit["root_slot"] == root_slot for hit in hits))
        self.assertEqual(stats["read_calls"], 4)
        self.assertEqual(stats["bytes_scanned"], 0x1000)
        self.assertEqual(stats["read_errors"], 0)
        self.assertEqual(stats["objects_read"], 1)

    def test_rpc_sequence_is_unique_and_monotonic(self):
        first = lr.Rpc()
        second = lr.Rpc()
        self.assertGreater(first.seq, 0)
        self.assertGreater(second.seq, first.seq)

    def test_rpc_read_rejects_result_buffer_overflow(self):
        with self.assertRaises(ValueError):
            lr.Rpc().read(1234, 0x400000, 0x401)

    def test_wait_for_character_ready_uses_user_flag(self):
        with tempfile.TemporaryDirectory() as folder:
            flag = os.path.join(folder, "ready.flag")

            def create_flag(_seconds):
                with open(flag, "wb"):
                    pass

            with mock.patch.object(lr.time, "sleep", side_effect=create_flag):
                lr.wait_for_character_ready(flag, poll=0)
            self.assertTrue(os.path.exists(flag))

    def test_wait_for_character_ready_detects_launcher_exit(self):
        class ClosedProcess:
            def poll(self):
                return 0

        with tempfile.TemporaryDirectory() as folder:
            flag = os.path.join(folder, "ready.flag")
            with self.assertRaises(RuntimeError):
                lr.wait_for_character_ready(flag, ClosedProcess(), poll=0)

    def test_find_maxima_root_parses_records_with_mocked_agent(self):
        page = 0x500000
        root = 0x3252CA60
        mem = {}
        put_u32(mem, page + 0, 0xAA)
        put_u32(mem, page + 4, 0)
        put_u32(mem, page + 8, 0)
        put_u32(mem, page + 12, 16 + 16)
        put_u32(mem, page + 16, 0)
        put_u32(mem, page + 20, root)
        put_u32(mem, page + 24, 0)
        put_u32(mem, page + 28, root + 0x1000)
        rpc = FakeRpc(mem)
        rpc.exec = lambda pid, agent, timeout=0: {
            "status": 0, "eax": page, "err": 0}
        info = {"diag_off": 0, "result_off": 16, "result_capacity": 128}
        with mock.patch.object(lr.kb, "module_bases_32", return_value={}), \
                mock.patch.object(lr.kb, "kernel32_api_addresses",
                                  return_value={}), \
                mock.patch.object(lr.kb, "build_maxima_root_agent",
                                  return_value=(b"", info)):
            roots = lr.find_maxima_root(rpc, 1234, 2481, 3027, timeout=1)
        self.assertEqual(roots, [root, root + 0x1000])

    def test_find_root_signature_parses_records_with_mocked_agent(self):
        page = 0x500000
        root = 0x3234D028
        mem = {}
        put_u32(mem, page + 0, 0xAA)
        put_u32(mem, page + 4, 0)
        put_u32(mem, page + 8, 0)
        put_u32(mem, page + 12, 16 + 8)
        put_u32(mem, page + 16, 0)
        put_u32(mem, page + 20, root)
        rpc = FakeRpc(mem)
        rpc.exec = lambda pid, agent, timeout=0: {
            "status": 0, "eax": page, "err": 0}
        info = {"diag_off": 0, "result_off": 16, "result_capacity": 128}
        with mock.patch.object(lr.kb, "module_bases_32", return_value={}), \
                mock.patch.object(lr.kb, "kernel32_api_addresses",
                                  return_value={}), \
                mock.patch.object(lr.kb, "build_root_signature_agent",
                                  return_value=(b"", info)):
            roots = lr.find_root_signature(rpc, 1234, timeout=1)
        self.assertEqual(roots, [root])

    def test_is_plausible_ptr_bounds(self):
        self.assertFalse(lr.is_plausible_ptr(None))
        self.assertFalse(lr.is_plausible_ptr(0xFFF))
        self.assertTrue(lr.is_plausible_ptr(0x400000))
        self.assertTrue(lr.is_plausible_ptr(0x7FFEFFFF))
        self.assertFalse(lr.is_plausible_ptr(0x7FFF0000))


if __name__ == "__main__":
    unittest.main()
