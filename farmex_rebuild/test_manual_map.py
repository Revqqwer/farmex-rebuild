import struct
import unittest

import manual_map as mm


def build_minimal_pe():
    dos = bytearray(0x80)
    dos[:2] = b"MZ"
    struct.pack_into("<I", dos, 0x3C, 0x80)
    coff = struct.pack("<HHIIIHH", 0x14C, 1, 0, 0, 0, 0xE0, 0x2102)
    opt = bytearray(0xE0)
    struct.pack_into("<H", opt, 0, 0x10B)
    struct.pack_into("<I", opt, 16, 0x1000)
    struct.pack_into("<I", opt, 28, 0x400000)
    struct.pack_into("<I", opt, 32, 0x1000)
    struct.pack_into("<I", opt, 36, 0x200)
    struct.pack_into("<I", opt, 56, 0x2000)
    struct.pack_into("<I", opt, 60, 0x200)
    struct.pack_into("<I", opt, 104, 0x1100)        # import RVA
    struct.pack_into("<I", opt, 96 + 40, 0x1200)    # reloc RVA
    sec = bytearray(40)
    sec[:6] = b".text\x00"
    struct.pack_into("<IIII", sec, 8, 0xA, 0x1000, 0x200, 0x200)
    headers = bytes(dos) + b"PE\x00\x00" + coff + bytes(opt) + bytes(sec)
    return headers.ljust(0x200, b"\x00") + bytes(0x200)


class ManualMapTests(unittest.TestCase):
    def test_parse_pe(self):
        machine, size_image, size_headers, sections, imp, rel, nt = mm.parse_pe(build_minimal_pe())
        self.assertEqual(machine, 0x14C)
        self.assertEqual(size_image, 0x2000)
        self.assertEqual(size_headers, 0x200)
        self.assertEqual(sections, [(0x1000, 0xA, 0x200, 0x200)])
        self.assertEqual(imp, 0x1100)
        self.assertEqual(rel, 0x1200)
        self.assertEqual(nt, 0x80)

    def test_build_ctx_layout(self):
        ctx = mm.build_ctx(0x10000000, 0x1100, 0x1200, 0x80, 0x75930000, 0x75931000)
        vals = struct.unpack("<IIIIII", ctx)
        self.assertEqual(vals, (0x10000000, 0x10000080, 0x10001200,
                                0x10001100, 0x75930000, 0x75931000))
        self.assertEqual(len(ctx), 24)

    def test_stub_sizes(self):
        self.assertEqual(len(mm.MANUAL_MAP_STUB), 432)
        self.assertEqual(len(mm.REMOTE_CALL_TEMPLATE), 26)
        self.assertEqual(mm.REMOTE_CALL_TEMPLATE[:3], b"\x60\x8b\x0d")

    def test_reference_wow64_module_base_closes_non_wow64_handles(self):
        class Api:
            def __init__(self, func):
                self.func = func
                self.argtypes = None
                self.restype = None

            def __call__(self, *args):
                return self.func(*args)

        class FakeKernel:
            def __init__(self):
                self.closed = []
                self.Process32FirstW = Api(self.first)
                self.Process32NextW = Api(self.next)

            def CreateToolhelp32Snapshot(self, flags, pid):
                return 123

            def first(self, snap, ptr):
                entry = ptr._obj
                entry.th32ProcessID = 42
                entry.cntThreads = 1
                return 1

            def next(self, snap, ptr):
                return 0

            def OpenProcess(self, access, inherit, pid):
                return 555

            def IsWow64Process(self, handle, flag):
                flag._obj.value = 0
                return 1

            def CloseHandle(self, handle):
                self.closed.append(handle)

        kernel = FakeKernel()
        with self.assertRaises(mm.ManualMapError):
            mm._reference_wow64_module_base(kernel, "kernel32.dll")
        self.assertEqual(kernel.closed.count(555), 1)
        self.assertIn(123, kernel.closed)


if __name__ == "__main__":
    unittest.main()
