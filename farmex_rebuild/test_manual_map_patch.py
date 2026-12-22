import struct
import unittest

import manual_map as mm


class ManualMapPatchTests(unittest.TestCase):
    def test_salvatore_context_patch_layout(self):
        patches = mm.salvatore_context_patches(0x1234)
        self.assertEqual(set(patches), {0x17844})
        self.assertEqual(struct.unpack("<I", patches[0x17844])[0], 0x1234)

    def test_ansi_string_blob_layout(self):
        blob = mm.build_ansi_string_blob(b"hello")
        refcount, length = struct.unpack_from("<iI", blob, 0)
        self.assertGreater(refcount, 0)
        self.assertEqual(length, 5)
        self.assertEqual(blob[8:13], b"hello")
        self.assertEqual(blob[13:], b"\x00")

    def test_ansi_string_blob_accepts_str(self):
        blob = mm.build_ansi_string_blob("AB")
        self.assertEqual(blob[8:], b"AB\x00")

    def test_plan_damon_credential_patches(self):
        patches = mm.plan_damon_credential_patches(0x1000, 0x2000)
        self.assertEqual(struct.unpack("<I", patches[mm.DAMON_ID_RVA])[0], 0x1000)
        self.assertEqual(struct.unpack("<I", patches[mm.DAMON_PW_RVA])[0], 0x2000)
        self.assertEqual(patches[mm.DAMON_FLAG2_RVA], b"\x01")

    def test_damon_rva_constants_match_vas(self):
        self.assertEqual(0x400000 + mm.DAMON_ID_RVA, 0x562D14)
        self.assertEqual(0x400000 + mm.DAMON_PW_RVA, 0x562D18)
        self.assertEqual(0x400000 + mm.DAMON_FLAG2_RVA, 0x562D1C)
        self.assertEqual(0x400000 + mm.SALVATORE_PID_RVA, 0x417844)


if __name__ == "__main__":
    unittest.main()
