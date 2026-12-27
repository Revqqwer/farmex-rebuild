"""Kopru (ko_bridge) regresyon testleri.

2026-12-23'te bulunan uc hata kilitlenir:
  1. Kopru ANSI Process32First/Next cagiriyordu ama isimleri UTF-16LE
     DWORD'larla karsilastiriyordu -> hicbir surec eslesmiyordu.
     Duzeltme: Process32FirstW/NextW.
  2. Tarama yolunun buldugu pid, got_pid etiketinde pid yuvasi (0)
     yeniden okunarak EZILIYORDU. Duzeltme: tarama have_pid'e atlar.
  3. Tarama dongusu find_loop'a donup pid yuvasini bir daha okumuyordu;
     gec yazilan pid kayboluyordu. Duzeltme: wait_pid'e doner.
"""
import ctypes
import os
import shutil
import struct
import subprocess as sp
import time
import unittest
from ctypes import wintypes
from unittest import mock

import ko_bridge as kb
import manual_map as mm
import farmex_bot as fb
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

MD = Cs(CS_ARCH_X86, CS_MODE_32)
MD.detail = True
MD.skipdata = True


def sentinel_api():
    names = ("CreateToolhelp32Snapshot", "Process32FirstW", "Process32NextW",
             "Process32First", "Process32Next", "CloseHandle", "Sleep",
             "OpenProcess", "VirtualAllocEx", "WriteProcessMemory",
             "CreateRemoteThread", "CreateFileA", "WriteFile", "GetLastError",
             "ReadFile")
    return {n: 0x11110000 + i * 0x100 for i, n in enumerate(names)}


def mov_imm_targets(code):
    """Kod icindeki 'mov eax, imm32' (B8) sabitlerini doner."""
    out = []
    for ins in MD.disasm(code, 0):
        if ins.mnemonic == "mov" and ins.op_str.startswith("eax, 0x"):
            out.append(int(ins.op_str.split(", ")[1], 16))
    return out


def build_minimal_test_dll():
    """DllMain(base,1,0) kendi imajina (RVA 0x1800) 0xDEADBEEF yazan 32-bit PE.

    PIC: call/pop ile kendi konumunu bulur, ImageBase'e bagimli degildir.
    Import/reloc dizinleri sifir dolu (stub donguleri hemen biter).
    """
    dos = bytearray(0x80)
    dos[:2] = b"MZ"
    struct.pack_into("<I", dos, 0x3C, 0x80)
    coff = struct.pack("<HHIIIHH", 0x14C, 1, 0, 0, 0, 0xE0, 0x2102)
    opt = bytearray(0xE0)
    struct.pack_into("<H", opt, 0, 0x10B)          # PE32
    struct.pack_into("<I", opt, 16, 0x1000)        # AddressOfEntryPoint
    struct.pack_into("<I", opt, 28, 0x10000000)    # ImageBase
    struct.pack_into("<I", opt, 32, 0x1000)        # SectionAlignment
    struct.pack_into("<I", opt, 36, 0x200)         # FileAlignment
    struct.pack_into("<I", opt, 56, 0x2000)        # SizeOfImage
    struct.pack_into("<I", opt, 60, 0x200)         # SizeOfHeaders
    struct.pack_into("<H", opt, 68, 2)             # Subsystem = GUI
    struct.pack_into("<I", opt, 92, 16)            # NumberOfRvaAndSizes
    # Import (1) ve reloc (5) dizinleri: sifir dolu -> stub donguleri hemen biter
    struct.pack_into("<I", opt, 96 + 1 * 8, 0x1100)
    struct.pack_into("<I", opt, 96 + 1 * 8 + 4, 0x28)
    struct.pack_into("<I", opt, 96 + 5 * 8, 0x1120)
    struct.pack_into("<I", opt, 96 + 5 * 8 + 4, 0x8)
    sec = bytearray(40)
    sec[:6] = b".text\x00"
    struct.pack_into("<IIII", sec, 8, 0x200, 0x1000, 0x200, 0x200)
    struct.pack_into("<I", sec, 36, 0x60000020)    # CODE|EXECUTE|READ
    headers = bytes(dos) + b"PE\x00\x00" + coff + bytes(opt) + bytes(sec)
    # DllMain (PIC): call $+5; pop ecx; add ecx, delta; mov [ecx], magic;
    #                mov eax,1; ret 0xC
    # DllMain imajda RVA 0x1000'de calisir: pop sonrasi ecx = base+0x1005.
    pop_at = 0x1000 + 5                           # call/pop'tan sonraki ofset
    delta = 0x1800 - pop_at
    dllmain = (b"\xe8\x00\x00\x00\x00"            # call $+5
               + b"\x59"                          # pop ecx
               + b"\x81\xc1" + struct.pack("<i", delta)  # add ecx, delta
               + b"\xc7\x01\xef\xbe\xad\xde"       # mov [ecx], 0xDEADBEEF
               + b"\xb8\x01\x00\x00\x00"           # mov eax,1
               + b"\xc2\x0c\x00")                  # ret 0xC
    text = dllmain.ljust(0x200, b"\x00")
    return headers.ljust(0x200, b"\x00") + text


class BridgeUnitTests(unittest.TestCase):
    def test_module_bases_32_reaps_temporary_reference_process(self):
        ref = mock.Mock(pid=1234)
        expected = {"kernel32.dll": 0x76000000}
        with mock.patch.object(sp, "Popen", return_value=ref), \
                mock.patch.object(kb, "_collect_bases", return_value=expected), \
                mock.patch.object(kb.time, "sleep"):
            self.assertEqual(kb.module_bases_32(["kernel32.dll"]), expected)
        ref.terminate.assert_called_once_with()
        ref.wait.assert_called_once_with(timeout=5)

    def test_api_resolution_includes_w_enumeration(self):
        bases = {"kernel32.dll": 0x76000000, "kernelbase.dll": 0x75000000}
        api = kb.kernel32_api_addresses(bases)
        self.assertIn("Process32FirstW", api)
        self.assertIn("Process32NextW", api)
        self.assertTrue(api["Process32FirstW"])
        self.assertTrue(api["Process32NextW"])

    def test_bridge_calls_w_enumeration_not_ansi(self):
        api = sentinel_api()
        code = kb.build_bridge_shellcode(api, 0x100)
        imms = mov_imm_targets(code)
        self.assertIn(api["Process32FirstW"], imms,
                      "kopru Process32FirstW cagirmali")
        self.assertIn(api["Process32NextW"], imms,
                      "kopru Process32NextW cagirmali")
        self.assertNotIn(api["Process32First"], imms,
                         "ANSI Process32First kullanilmamali")
        self.assertNotIn(api["Process32Next"], imms,
                         "ANSI Process32Next kullanilmamali")

    def test_utf16_name_constants_spell_knighton(self):
        # Koprunun karsilastirdigi 4 DWORD, UTF-16LE "knighton" olmali.
        dwordlar = (0x006E006B, 0x00670069, 0x00740068, 0x006E006F)
        ad = b"".join(struct.pack("<I", d) for d in dwordlar).decode("utf-16-le")
        self.assertEqual(ad, "knighton")
        self.assertTrue("knightonline.exe".startswith(ad))

    def test_bridge_blob_layout(self):
        api = sentinel_api()
        agent = b"\x90" * 64
        blob = kb.build_bridge_blob(api, agent)
        self.assertEqual(blob[kb.BRIDGE_AGENT_OFF:kb.BRIDGE_AGENT_OFF + 64],
                         agent)
        self.assertLess(len(blob), kb.BRIDGE_AGENT_OFF + 64 + 1)
        # pid yuvasi ajan kodundan once, giris tamponu arada
        self.assertLess(kb.BRIDGE_PID_OFF, kb.BRIDGE_ENTRY_OFF)
        self.assertLess(kb.BRIDGE_ENTRY_OFF, kb.BRIDGE_AGENT_OFF)

    def test_scan_match_does_not_reread_pid_slot(self):
        # Tarama eslesmesinden sonraki jmp, pid yuvasi okumasindan
        # (mov eax,[ebx+0x2FB]) SONRAKI bir hedefe gitmeli (have_pid).
        api = sentinel_api()
        code = kb.build_bridge_shellcode(api, 0x100)
        insns = list(MD.disasm(code, 0))
        pid_off = kb.BRIDGE_PID_OFF - 5
        slot_reads = [i.address for i in insns
                      if i.mnemonic == "mov"
                      and i.op_str == f"eax, dword ptr [ebx + 0x{pid_off:x}]"]
        self.assertGreaterEqual(len(slot_reads), 2,
                                "wait_pid ve got_pid yuva okumalari olmali")
        got_pid_read = slot_reads[1]
        # scan_next etiketindeki NextW cagrisindan sonraki kosulsuz jmp
        # (tarama eslesmesi) got_pid yuva okumasindan sonraya gitmeli.
        jmps = [i for i in insns if i.mnemonic == "jmp"]
        self.assertTrue(any(int(i.op_str, 16) > got_pid_read for i in jmps),
                        "tarama eslesmesi yuva okumasini atlamali (have_pid)")

    def test_hang_stub_sleeps_forever(self):
        api = sentinel_api()
        code = kb.build_hang_stub(api)
        self.assertIn(api["Sleep"], mov_imm_targets(code))
        self.assertTrue(any(i.mnemonic == "jmp"
                            for i in MD.disasm(code, 0)),
                        "hang stub sonsuz dongu olmali")

    def test_bridge_code_does_not_overlap_data_areas(self):
        # 23 Ara hatasi: kod ~0x3F0 bayta cikip 0x300'deki pid yuvasini
        # eziyordu. Buyuk ajan + izleme ile tum alanlar kodun disinda olmali.
        api = sentinel_api()
        code = kb.build_bridge_shellcode(api, 0xE00, trace=True)
        self.assertLess(len(code), kb.BRIDGE_PID_OFF,
                        "kopru kodu pid yuvasina girmemeli")
        self.assertLess(kb.BRIDGE_PID_OFF + 4, kb.BRIDGE_ENTRY_OFF)
        self.assertLess(kb.BRIDGE_ENTRY_OFF + kb.PROCESSENTRY32_SIZE,
                        kb.BRIDGE_RESULT_OFF)
        self.assertLess(kb.BRIDGE_RESULT_OFF + 0x40, kb.BRIDGE_AGENT_OFF)
        self.assertLess(kb.BRIDGE_AGENT_OFF, kb.BRIDGE_TRACE_PATH_OFF)
        self.assertLess(kb.BRIDGE_TRACE_BUF_OFF + 8, kb.BRIDGE_TRACE_H_OFF)

    def test_dump_agent_base_store_uses_pic_correction(self):
        # base_off -5 olmali; aksi halde magic isareti bozulur.
        api = sentinel_api()
        api["GetModuleHandleA"] = 0x22220000
        api["CreateFileA"] = 0x22220100
        api["WriteFile"] = 0x22220200
        blob, path_off = kb.build_dump_agent(0, 0x1000, "C:\\x.bin", api)
        path_bytes = b"C:\\x.bin\x00"
        # blob = [kod][written 4][base 4][magic 8][yol]; written_off oradan
        written_off = len(blob) - 4 - 4 - 8 - len(path_bytes)
        expected_disp = written_off + 4 - 5          # base_off - 5
        insns = list(MD.disasm(blob, 0))
        stores = [i for i in insns
                  if i.mnemonic == "mov"
                  and i.op_str.startswith("dword ptr [ebx + 0x")
                  and i.op_str.endswith(", eax")]
        self.assertTrue(stores, "taban kaydi mov [ebx+disp], eax olmali")
        mem = stores[0].op_str.split(", ")[0]      # "dword ptr [ebx + 0xa3]"
        disp = int(mem.split("+ ")[1].rstrip("]"), 16)
        self.assertEqual(disp, expected_disp,
                         "base store disp = base_off - 5 olmali")


    def test_build_remote_call_agent_layout_and_validation(self):
        blob, info = kb.build_remote_call_agent(
            0x827F80, ecx=0x327E3AB0, args=(1, 1))
        self.assertEqual(len(blob), 0x1000)
        self.assertEqual(info, {"esp_off": 0x800, "eax_off": 0x808,
                                "edx_off": 0x80C})
        self.assertEqual(blob[:5], b"\xe8\x00\x00\x00\x00")
        self.assertIn(struct.pack("<I", 0x827F80), blob)
        self.assertIn(struct.pack("<I", 0x327E3AB0), blob)
        blob2, _ = kb.build_remote_call_agent(
            0x827F80, ecx=0xFFFFFFFF, args=(-1, 0x80000000))
        self.assertEqual(len(blob2), 0x1000)
        for bad in (0, -1, 0x100000000, True):
            with self.assertRaises(ValueError):
                kb.build_remote_call_agent(bad)
        with self.assertRaises(ValueError):
            kb.build_remote_call_agent(0x827F80, ecx=-1)
        with self.assertRaises(ValueError):
            kb.build_remote_call_agent(0x827F80, args=(0x100000000,))


    def test_build_move_to_agent_layout_and_validation(self):
        xbits = struct.unpack("<I", struct.pack("<f", 579.7051391601562))[0]
        ybits = struct.unpack("<I", struct.pack("<f", 557.3294677734375))[0]
        blob, info = kb.build_move_to_agent(
            0x3234D028, xbits, ybits, 0x31F2CE38, 0x827F80)
        self.assertEqual(len(blob), 0x1000)
        self.assertEqual(info["eax_off"], 0x808)
        self.assertEqual(info["edx_off"], 0x80C)
        # moving=1 yazimi: C6 05 <root+0x1184> 01
        self.assertEqual(blob[:5], b"\xe8\x00\x00\x00\x00")
        self.assertIn(b"\xc6\x05" + struct.pack("<I", 0x3234D028 + 0x1184)
                      + b"\x01", blob)
        self.assertIn(struct.pack("<I", xbits), blob)
        self.assertIn(struct.pack("<I", ybits), blob)
        self.assertIn(struct.pack("<I", 0x827F80), blob)
        self.assertIn(struct.pack("<I", 0x31F2CE38), blob)
        for bad_root, bad_x in ((-1, xbits), (0x3234D028, 0x100000000),
                                (0x3234D028, True)):
            with self.assertRaises(ValueError):
                kb.build_move_to_agent(bad_root, bad_x, ybits,
                                       0x31F2CE38, 0x827F80)
        with self.assertRaises(ValueError):
            kb.build_move_to_agent(0x3234D028, xbits, ybits,
                                   0x31F2CE38, 0x827F80, moving_off=-1)


class BridgeSandboxTests(unittest.TestCase):
    """Gercek surec listesinde koprunun KO'yu isimle bulup enjekte etmesi.

    Sahte KO = KnightOnLine.exe adli ping.exe kopyasi; atas = ping.exe.
    Oyun dosyalarina dokunulmaz.
    """

    def test_bridge_finds_ko_by_name_and_injects(self):
        # Gercek KO calisiyorsa isim taramasi once onu bulur; o durumda
        # kopruyu pid yuvasi yolundan sinariz (yuva once yazilir).
        real_ko = any(n.lower() == "knightonline.exe"
                      for _p, n, _t, _pp in fb.ko_list())
        probe = os.path.join(os.environ.get("TEMP", r"C:\Temp"),
                             "farmex_bridge_test")
        os.makedirs(probe, exist_ok=True)
        fake = os.path.join(probe, "KnightOnLine.exe")
        if os.path.exists(fake):
            try:
                os.remove(fake)
            except OSError:
                self.skipTest("sahte KO kilitli")
        shutil.copy(r"C:\Windows\SysWOW64\ping.exe", fake)
        target = ancestor = None
        k = mm._kernel()
        h = None
        try:
            target = sp.Popen([fake, "-n", "30", "127.0.0.1"],
                              stdin=sp.DEVNULL, stdout=sp.DEVNULL,
                              stderr=sp.DEVNULL)
            ancestor = sp.Popen([r"C:\Windows\SysWOW64\ping.exe",
                                 "-n", "30", "127.0.0.1"],
                                stdin=sp.DEVNULL, stdout=sp.DEVNULL,
                                stderr=sp.DEVNULL)
            time.sleep(1.0)
            bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll",
                                        "user32.dll", "win32u.dll"])
            api = kb.kernel32_api_addresses(bases)
            agent, _ = kb.build_profile_scan_agent([0x00401000],
                                                   os.path.join(probe, "a.bin"),
                                                   api)
            trace = os.path.join(probe, "bridge_trace.bin")
            if os.path.exists(trace):
                os.remove(trace)
            blob = kb.build_bridge_blob(api, agent, trace_path=trace)
            h = k.OpenProcess(0x1FFFFF, False, ancestor.pid)
            self.assertTrue(h, "atas surec acilamadi")
            base = k.VirtualAllocEx(h, None, len(blob) + 0x1000, 0x3000, 0x40)
            self.assertTrue(base)
            mm._write(k, h, base, blob)
            if real_ko:
                # isim taramasi gercek KO'ya giderdi; pid yuvasini kullan
                mm._write(k, h, base + kb.BRIDGE_PID_OFF,
                          struct.pack("<I", target.pid))
            tid = mm.wintypes.DWORD(0)
            ht = k.CreateRemoteThread(h, None, 0, mm.ctypes.c_void_p(base),
                                      None, 0, mm.ctypes.byref(tid))
            self.assertTrue(ht, "kopru is parcacigi olusturulamadi")
            k.CloseHandle(ht)
            # sonuc yuvasini oku: pid/h/remote/thread dolmali
            vals = None
            deadline = time.time() + 8
            while time.time() < deadline:
                raw = mm._read(k, h, base + kb.BRIDGE_RESULT_OFF, 20)
                vals = struct.unpack("<IIIII", raw)
                if vals[3] and vals[4] and vals[2]:
                    break
                time.sleep(0.2)
            pid_s, written, thread, hproc, remote = vals
            self.assertEqual(pid_s, target.pid,
                             "kopru sahte KO'yu isimle bulmali")
            self.assertTrue(hproc, "OpenProcess basarili olmali")
            self.assertTrue(remote, "VirtualAllocEx basarili olmali")
            self.assertEqual(written, 1, "WriteProcessMemory TRUE donmeli")
            self.assertTrue(thread, "CreateRemoteThread basarili olmali")
            # izleme: en azindan KO bulundu ve thread olusturuldu asamalari
            with open(trace, "rb") as f:
                tdata = f.read()
            stages = {struct.unpack_from("<I", tdata, i)[0]
                      for i in range(0, len(tdata) - 7, 8)}
            self.assertIn(kb.TRACE_FOUND, stages)
            self.assertIn(kb.TRACE_OPEN_OK, stages)
            self.assertIn(kb.TRACE_ALLOC_OK, stages)
            self.assertIn(kb.TRACE_WPM_OK, stages)
            self.assertIn(kb.TRACE_THREAD_OK, stages)
        finally:
            if h:
                k.CloseHandle(h)
            for p in (target, ancestor):
                if p is not None:
                    try:
                        p.terminate()
                        p.wait(timeout=5)
                    except Exception:
                        pass

    def test_profile_scan_agent_reads_target_memory(self):
        """Ajan gecerli adresi okur, gecersiz adreste KO'yu cokertmez.

        Kayit bicimi: [kok adres][deger][ikinci seviye] 12 bayt.
        Deger 0x400000..0x2000000 araligindaysa [deger] okunur.
        """
        probe = os.path.join(os.environ.get("TEMP", r"C:\Temp"),
                             "farmex_bridge_test")
        os.makedirs(probe, exist_ok=True)
        fake = os.path.join(probe, "KnightOnLine.exe")
        if os.path.exists(fake):
            try:
                os.remove(fake)
            except OSError:
                self.skipTest("sahte KO kilitli")
        shutil.copy(r"C:\Windows\SysWOW64\ping.exe", fake)
        dump = os.path.join(probe, "agent_records.bin")
        if os.path.exists(dump):
            os.remove(dump)
        target = None
        k = mm._kernel()
        h = None
        try:
            target = sp.Popen([fake, "-n", "30", "127.0.0.1"],
                              stdin=sp.DEVNULL, stdout=sp.DEVNULL,
                              stderr=sp.DEVNULL)
            time.sleep(1.0)
            base_mod = mm.remote_module_base(k, target.pid, "KnightOnLine.exe")
            h = k.OpenProcess(0x1FFFFF, False, target.pid)
            self.assertTrue(h)

            # deterministik senaryo: header'in bos alanina isaretci yaz
            # (base 0x400000..0x2000000 araligindaysa)
            k.VirtualProtectEx.argtypes = [
                wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t,
                wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
            k.VirtualProtectEx.restype = wintypes.BOOL
            old = wintypes.DWORD(0)
            self.assertTrue(k.VirtualProtectEx(
                h, ctypes.c_void_p(base_mod + 0x100), 8, 0x40,
                ctypes.byref(old)))
            in_range = 0x400000 <= base_mod < 0x2000000
            inner_val = base_mod + 0x104 if in_range else base_mod + 0x40
            mm._write(k, h, base_mod + 0x100,
                      struct.pack("<II", inner_val, 0xCAFEBABE))
            v_lfanew = struct.unpack("<I", mm._read(k, h, base_mod + 0x3C, 4))[0]

            addrs = [base_mod + 0x3C, base_mod + 0x100, 0x7FFF0000]
            exp_value = [v_lfanew, inner_val, 0]
            if in_range:
                exp_inner = [0, 0xCAFEBABE, 0]
            else:
                exp_inner = [0, 0, 0]

            bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll"])
            api = kb.kernel32_api_addresses(bases)
            agent, _ = kb.build_profile_scan_agent(addrs, dump, api)
            remote = k.VirtualAllocEx(h, None, len(agent) + 0x100, 0x3000, 0x40)
            self.assertTrue(remote)
            mm._write(k, h, remote, agent)
            tid = mm.wintypes.DWORD(0)
            ht = k.CreateRemoteThread(h, None, 0, mm.ctypes.c_void_p(remote),
                                      None, 0, mm.ctypes.byref(tid))
            self.assertTrue(ht)
            k.CloseHandle(ht)
            raw = b""
            deadline = time.time() + 8
            while time.time() < deadline:
                if os.path.exists(dump):
                    with open(dump, "rb") as f:
                        raw = f.read()
                    if len(raw) >= len(addrs) * 12:
                        break
                time.sleep(0.1)
            self.assertEqual(len(raw), len(addrs) * 12,
                             "ajan her adres icin 12 bayt yazmali")
            rows = [struct.unpack_from("<III", raw, i)
                    for i in range(0, len(raw), 12)]
            for i, a in enumerate(addrs):
                self.assertEqual(rows[i][0], a)
                self.assertEqual(rows[i][1], exp_value[i], f"deger {a:#x}")
                self.assertEqual(rows[i][2], exp_inner[i],
                                 f"ikinci seviye {a:#x}")
            self.assertEqual(rows[2], (0x7FFF0000, 0, 0),
                             "gecersiz adres 0 donmeli")
            self.assertIsNone(target.poll(), "KO cokmemeli (RPM guvenli)")
        finally:
            if h:
                k.CloseHandle(h)
            if target is not None:
                try:
                    target.terminate()
                    target.wait(timeout=5)
                except Exception:
                    pass

    def test_call_probe_agent_invokes_functions_inside_target(self):
        """Hedef surec icinde stdcall/register cagrilari gercekten calisir.

        Sahte KO (ping kopyasi) icinde GetCurrentProcessId / GetModuleHandleA
        / GetTickCount cagrilir; eax sonuclari hedefin gercek pid/taban
        degerleriyle karsilastirilir.
        """
        probe = os.path.join(os.environ.get("TEMP", r"C:\Temp"),
                             "farmex_bridge_test")
        os.makedirs(probe, exist_ok=True)
        fake = os.path.join(probe, "KnightOnLine.exe")
        if os.path.exists(fake):
            try:
                os.remove(fake)
            except OSError:
                self.skipTest("sahte KO kilitli")
        shutil.copy(r"C:\Windows\SysWOW64\ping.exe", fake)
        dump = os.path.join(probe, "call_probe.bin")
        if os.path.exists(dump):
            os.remove(dump)
        target = None
        k = mm._kernel()
        h = None
        try:
            target = sp.Popen([fake, "-n", "30", "127.0.0.1"],
                              stdin=sp.DEVNULL, stdout=sp.DEVNULL,
                              stderr=sp.DEVNULL)
            time.sleep(1.0)
            mod_base = mm.remote_module_base(k, target.pid, "KnightOnLine.exe")
            bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll"])
            k32 = kb.dll_api_addresses(
                "kernel32.dll",
                ("CreateFileA", "WriteFile", "GetCurrentProcessId",
                 "GetModuleHandleA", "GetTickCount"), bases)
            calls = [
                {"fn": k32["GetCurrentProcessId"], "mode": "stdcall", "args": []},
                {"fn": k32["GetModuleHandleA"], "mode": "stdcall", "args": [0]},
                {"fn": k32["GetTickCount"], "mode": "stdcall", "args": []},
            ]
            agent, _ = kb.build_call_probe_agent(calls, dump, k32)
            h = k.OpenProcess(0x1FFFFF, False, target.pid)
            self.assertTrue(h)
            remote = k.VirtualAllocEx(h, None, len(agent) + 0x100,
                                     0x3000, 0x40)
            self.assertTrue(remote)
            mm._write(k, h, remote, agent)
            tid = mm.wintypes.DWORD(0)
            ht = k.CreateRemoteThread(h, None, 0,
                                      mm.ctypes.c_void_p(remote),
                                      None, 0, mm.ctypes.byref(tid))
            self.assertTrue(ht)
            k.CloseHandle(ht)
            raw = b""
            deadline = time.time() + 8
            while time.time() < deadline:
                if os.path.exists(dump):
                    with open(dump, "rb") as f:
                        raw = f.read()
                    if len(raw) >= len(calls) * 12:
                        break
                time.sleep(0.1)
            self.assertEqual(len(raw), len(calls) * 12,
                             "her cagrinin 12 baytlik sonucu yazilmali")
            pid_got, mod_got, tick_got = [
                struct.unpack_from("<III", raw, i)[0]
                for i in range(0, len(raw), 12)]
            self.assertEqual(pid_got, target.pid,
                             "GetCurrentProcessId hedef pid'i donmeli")
            self.assertEqual(mod_got, mod_base,
                             "GetModuleHandleA(0) hedef modul tabanini donmeli")
            self.assertGreater(tick_got, 0, "GetTickCount sifirdan buyuk olmali")
            self.assertIsNone(target.poll(), "hedef cokmemeli")
        finally:
            if h:
                k.CloseHandle(h)
            if target is not None:
                try:
                    target.terminate()
                    target.wait(timeout=5)
                except Exception:
                    pass

    def test_memory_sampler_agent_captures_target_bytes(self):
        """Ornekleyici ajan gecerli adresin baytlarini, gecersizde 0 yazar."""
        probe = os.path.join(os.environ.get("TEMP", r"C:\Temp"),
                             "farmex_bridge_test")
        os.makedirs(probe, exist_ok=True)
        fake = os.path.join(probe, "KnightOnLine.exe")
        if os.path.exists(fake):
            try:
                os.remove(fake)
            except OSError:
                self.skipTest("sahte KO kilitli")
        shutil.copy(r"C:\Windows\SysWOW64\ping.exe", fake)
        dump = os.path.join(probe, "sampler.bin")
        if os.path.exists(dump):
            os.remove(dump)
        target = None
        k = mm._kernel()
        h = None
        size = 16
        rec = 4 + size
        try:
            target = sp.Popen([fake, "-n", "30", "127.0.0.1"],
                              stdin=sp.DEVNULL, stdout=sp.DEVNULL,
                              stderr=sp.DEVNULL)
            time.sleep(1.0)
            base_mod = mm.remote_module_base(k, target.pid, "KnightOnLine.exe")
            addrs = [base_mod, 0x7FFF0000]
            h = k.OpenProcess(0x1FFFFF, False, target.pid)
            self.assertTrue(h)
            api = kb.kernel32_api_addresses(
                kb.module_bases_32(["kernel32.dll", "kernelbase.dll"]))
            agent, _ = kb.build_memory_sampler_agent(addrs, dump, api, size=size)
            remote = k.VirtualAllocEx(h, None, len(agent) + 0x100, 0x3000, 0x40)
            self.assertTrue(remote)
            mm._write(k, h, remote, agent)
            tid = mm.wintypes.DWORD(0)
            ht = k.CreateRemoteThread(h, None, 0, mm.ctypes.c_void_p(remote),
                                      None, 0, mm.ctypes.byref(tid))
            self.assertTrue(ht)
            k.CloseHandle(ht)
            raw = b""
            deadline = time.time() + 8
            while time.time() < deadline:
                if os.path.exists(dump):
                    with open(dump, "rb") as f:
                        raw = f.read()
                    if len(raw) >= 2 * rec:
                        break
                time.sleep(0.1)
            self.assertGreaterEqual(len(raw), 2 * rec)
            addr0, addr1 = struct.unpack_from("<I", raw, 0)[0], \
                struct.unpack_from("<I", raw, rec)[0]
            self.assertEqual(addr0, base_mod)
            self.assertEqual(addr1, 0x7FFF0000)
            got0 = raw[4:4 + size]
            want0 = mm._read(k, h, base_mod, size)
            self.assertEqual(got0, want0, "gecerli adres baytlari ayni olmali")
            got1 = raw[rec + 4:rec + 4 + size]
            self.assertEqual(got1, b"\x00" * size, "gecersiz adres 0 olmali")
            self.assertIsNone(target.poll(), "hedef cokmemeli")
        finally:
            if h:
                k.CloseHandle(h)
            if target is not None:
                try:
                    target.terminate()
                    target.wait(timeout=5)
                except Exception:
                    pass

    def test_value_scan_agent_finds_actual_values(self):
        """KO ici tarayici, hedef bellekteki gercek DWORD degerlerini bulur."""
        probe = os.path.join(os.environ.get("TEMP", r"C:\Temp"),
                             "farmex_bridge_test")
        os.makedirs(probe, exist_ok=True)
        fake = os.path.join(probe, "KnightOnLine.exe")
        if os.path.exists(fake):
            try:
                os.remove(fake)
            except OSError:
                self.skipTest("sahte KO kilitli")
        shutil.copy(r"C:\Windows\SysWOW64\ping.exe", fake)
        target = None
        k = mm._kernel()
        h = None
        try:
            target = sp.Popen([fake, "-n", "30", "127.0.0.1"],
                              stdin=sp.DEVNULL, stdout=sp.DEVNULL,
                              stderr=sp.DEVNULL)
            time.sleep(1.0)
            h = k.OpenProcess(0x1FFFFF, False, target.pid)
            self.assertTrue(h)
            page = k.VirtualAllocEx(h, None, 0x1000, 0x3000, 0x40)
            self.assertTrue(page)
            mm._write(k, h, page + 0x120, struct.pack("<II", 2481, 3027))
            bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll"])
            api = kb.kernel32_api_addresses(bases)
            agent, info = kb.build_value_scan_agent(
                {2481, 3027}, api,
                start_address=page, end_address=page + 0x1000)
            remote = k.VirtualAllocEx(h, None, len(agent) + 0x100,
                                      0x3000, 0x40)
            self.assertTrue(remote)
            mm._write(k, h, remote, agent)
            tid = wintypes.DWORD(0)
            ht = k.CreateRemoteThread(h, None, 0, ctypes.c_void_p(remote),
                                      None, 0, ctypes.byref(tid))
            self.assertTrue(ht)
            k.CloseHandle(ht)
            diag = (0, 0, 0, 0)
            deadline = time.time() + 10
            while time.time() < deadline:
                diag = struct.unpack(
                    "<IIII", mm._read(k, h, remote + info["diag_off"], 16))
                if diag[0] == 0xAA:
                    break
                time.sleep(0.05)
            self.assertEqual(diag[0], 0xAA)
            self.assertGreater(diag[1], 0)
            self.assertEqual(diag[2], 0)
            result_off = info["result_off"]
            self.assertEqual(diag[3], result_off + 16)
            raw = mm._read(k, h, remote + result_off, diag[3] - result_off)
            records = {struct.unpack_from("<II", raw, i)
                       for i in range(0, len(raw), 8)}
            self.assertIn((2481, page + 0x120), records)
            self.assertIn((3027, page + 0x124), records)
        finally:
            if h:
                k.CloseHandle(h)
            if target is not None:
                try:
                    target.terminate()
                    target.wait(timeout=5)
                except Exception:
                    pass

    def test_pair_scan_agent_finds_adjacent_hp_mp_pairs(self):
        probe = os.path.join(os.environ.get("TEMP", r"C:\Temp"),
                             "farmex_bridge_test")
        os.makedirs(probe, exist_ok=True)
        fake = os.path.join(probe, "KnightOnLine.exe")
        if os.path.exists(fake):
            try:
                os.remove(fake)
            except OSError:
                self.skipTest("sahte KO kilitli")
        shutil.copy(r"C:\Windows\SysWOW64\ping.exe", fake)
        target = None
        k = mm._kernel()
        h = None
        try:
            target = sp.Popen([fake, "-n", "30", "127.0.0.1"],
                              stdin=sp.DEVNULL, stdout=sp.DEVNULL,
                              stderr=sp.DEVNULL)
            time.sleep(1.0)
            h = k.OpenProcess(0x1FFFFF, False, target.pid)
            self.assertTrue(h)
            page = k.VirtualAllocEx(h, None, 0x1000, 0x3000, 0x40)
            self.assertTrue(page)
            mm._write(k, h, page + 0x120, struct.pack("<II", 2731, 2731))
            mm._write(k, h, page + 0x7A8, struct.pack("<II", 3027, 3027))
            bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll"])
            api = kb.kernel32_api_addresses(bases)
            agent, info = kb.build_pair_scan_agent(
                [(2731, 2731), (3027, 3027)], api,
                start_address=page, end_address=page + 0x1000)
            remote = k.VirtualAllocEx(h, None, len(agent) + 0x100,
                                      0x3000, 0x40)
            self.assertTrue(remote)
            mm._write(k, h, remote, agent)
            tid = wintypes.DWORD(0)
            ht = k.CreateRemoteThread(h, None, 0, ctypes.c_void_p(remote),
                                      None, 0, ctypes.byref(tid))
            self.assertTrue(ht)
            k.CloseHandle(ht)
            diag = (0, 0, 0, 0)
            deadline = time.time() + 10
            while time.time() < deadline:
                diag = struct.unpack(
                    "<IIII", mm._read(k, h, remote + info["diag_off"], 16))
                if diag[0] == 0xAA:
                    break
                time.sleep(0.05)
            self.assertEqual(diag[0], 0xAA)
            result_off = info["result_off"]
            self.assertEqual(diag[3], result_off + 16)
            raw = mm._read(k, h, remote + result_off, diag[3] - result_off)
            records = {struct.unpack_from("<II", raw, i)
                       for i in range(0, len(raw), 8)}
            self.assertIn((0, page + 0x120), records)
            self.assertIn((1, page + 0x7A8), records)
            hp_addresses = [a for i, a in records if i == 0]
            mp_addresses = [a for i, a in records if i == 1]
            self.assertTrue(any(mp - hp == 0x688
                                for hp in hp_addresses for mp in mp_addresses))
        finally:
            if h:
                k.CloseHandle(h)
            if target is not None:
                try:
                    target.terminate()
                    target.wait(timeout=5)
                except Exception:
                    pass

    def test_maxima_root_agent_uses_maxhp_and_cross_page_maxmp(self):
        """maxHP + 0x688 = maxMP; current HP/MP farkli ve MP sonraki sayfada."""
        probe = os.path.join(os.environ.get("TEMP", r"C:\Temp"),
                             "farmex_bridge_test")
        os.makedirs(probe, exist_ok=True)
        fake = os.path.join(probe, "KnightOnLine.exe")
        if os.path.exists(fake):
            try:
                os.remove(fake)
            except OSError:
                self.skipTest("sahte KO kilitli")
        shutil.copy(r"C:\Windows\SysWOW64\ping.exe", fake)
        target = None
        k = mm._kernel()
        h = None
        try:
            target = sp.Popen([fake, "-n", "30", "127.0.0.1"],
                              stdin=sp.DEVNULL, stdout=sp.DEVNULL,
                              stderr=sp.DEVNULL)
            time.sleep(1.0)
            h = k.OpenProcess(0x1FFFFF, False, target.pid)
            self.assertTrue(h)
            page = k.VirtualAllocEx(h, None, 0x2000, 0x3000, 0x40)
            self.assertTrue(page)
            root = page + 0x82C
            mm._write(k, h, root + 0x6D4, struct.pack(
                "<II", 2481, 2311))
            mm._write(k, h, root + 0xD5C, struct.pack(
                "<II", 3027, 2062))
            bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll"])
            api = kb.kernel32_api_addresses(bases)
            agent, info = kb.build_maxima_root_agent(
                2481, 3027, api, start_address=page,
                end_address=page + 0x2000)
            remote = k.VirtualAllocEx(h, None, len(agent) + 0x100,
                                      0x3000, 0x40)
            self.assertTrue(remote)
            mm._write(k, h, remote, agent)
            tid = wintypes.DWORD(0)
            ht = k.CreateRemoteThread(h, None, 0, ctypes.c_void_p(remote),
                                      None, 0, ctypes.byref(tid))
            self.assertTrue(ht)
            k.CloseHandle(ht)
            diag = (0, 0, 0, 0)
            deadline = time.time() + 10
            while time.time() < deadline:
                diag = struct.unpack(
                    "<IIII", mm._read(k, h, remote + info["diag_off"], 16))
                if diag[0] == 0xAA:
                    break
                time.sleep(0.05)
            self.assertEqual(diag[0], 0xAA)
            result_off = info["result_off"]
            raw = mm._read(k, h, remote + result_off,
                           diag[3] - result_off)
            records = {struct.unpack_from("<II", raw, i)
                       for i in range(0, len(raw), 8)}
            self.assertIn((0, root), records)
        finally:
            if h:
                k.CloseHandle(h)
            if target is not None:
                try:
                    target.terminate()
                    target.wait(timeout=5)
                except Exception:
                    pass

    def test_root_signature_agent_finds_root_without_vital_values(self):
        probe = os.path.join(os.environ.get("TEMP", r"C:\Temp"),
                             "farmex_bridge_test")
        os.makedirs(probe, exist_ok=True)
        fake = os.path.join(probe, "KnightOnLine.exe")
        if os.path.exists(fake):
            try:
                os.remove(fake)
            except OSError:
                self.skipTest("sahte KO kilitli")
        shutil.copy(r"C:\Windows\SysWOW64\ping.exe", fake)
        target = None
        k = mm._kernel()
        h = None
        try:
            target = sp.Popen([fake, "-n", "30", "127.0.0.1"],
                              stdin=sp.DEVNULL, stdout=sp.DEVNULL,
                              stderr=sp.DEVNULL)
            time.sleep(1.0)
            h = k.OpenProcess(0x1FFFFF, False, target.pid)
            self.assertTrue(h)
            page = k.VirtualAllocEx(h, None, 0x2000, 0x3000, 0x40)
            self.assertTrue(page)
            root = page
            mm._write(k, h, root + 0x6A4, b"TestChar\x00" + bytes(7))
            mm._write(k, h, root + 0x6B4, struct.pack("<I", 10))
            mm._write(k, h, root + 0x6D4, struct.pack("<II", 4603, 3000))
            mm._write(k, h, root + 0xD5C, struct.pack("<II", 3246, 2500))
            mm._write(k, h, root + 0x3CC, struct.pack("<f", 576.7))
            mm._write(k, h, root + 0x3D4, struct.pack("<f", 557.3))
            bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll"])
            api = kb.kernel32_api_addresses(bases)
            agent, info = kb.build_root_signature_agent(
                api, start_address=page, end_address=page + 0x2000)
            remote = k.VirtualAllocEx(h, None, len(agent) + 0x100,
                                      0x3000, 0x40)
            self.assertTrue(remote)
            mm._write(k, h, remote, agent)
            tid = wintypes.DWORD(0)
            ht = k.CreateRemoteThread(h, None, 0, ctypes.c_void_p(remote),
                                      None, 0, ctypes.byref(tid))
            self.assertTrue(ht)
            k.CloseHandle(ht)
            diag = (0, 0, 0, 0)
            deadline = time.time() + 10
            while time.time() < deadline:
                diag = struct.unpack(
                    "<IIII", mm._read(k, h, remote + info["diag_off"], 16))
                if diag[0] == 0xAA:
                    break
                time.sleep(0.05)
            self.assertEqual(diag[0], 0xAA)
            result_off = info["result_off"]
            raw = mm._read(k, h, remote + result_off,
                           diag[3] - result_off)
            records = [struct.unpack_from("<II", raw, i)
                       for i in range(0, len(raw), 8)]
            self.assertIn((0, root), records)

            # Gevsek ikincil tarama: HP=MP=0 (olu) ve negatif koordinatlar.
            mm._write(k, h, root + 0x6D4, struct.pack("<II", 1500, 0))
            mm._write(k, h, root + 0xD5C, struct.pack("<II", 800, 0))
            mm._write(k, h, root + 0x3CC, struct.pack("<f", -123.5))
            mm._write(k, h, root + 0x3D4, struct.pack("<f", -45.25))
            agent2, info2 = kb.build_root_signature_agent(
                api, allow_zero_current=True, min_coord=0.0,
                max_coord=100000.0, result_capacity=1024,
                start_address=page, end_address=page + 0x2000)
            remote2 = k.VirtualAllocEx(h, None, len(agent2) + 0x100,
                                       0x3000, 0x40)
            self.assertTrue(remote2)
            mm._write(k, h, remote2, agent2)
            ht = k.CreateRemoteThread(h, None, 0, ctypes.c_void_p(remote2),
                                      None, 0, ctypes.byref(tid))
            self.assertTrue(ht)
            k.CloseHandle(ht)
            diag = (0, 0, 0, 0)
            deadline = time.time() + 10
            while time.time() < deadline:
                diag = struct.unpack(
                    "<IIII", mm._read(k, h, remote2 + info2["diag_off"], 16))
                if diag[0] == 0xAA:
                    break
                time.sleep(0.05)
            self.assertEqual(diag[0], 0xAA)
            raw = mm._read(k, h, remote2 + info2["result_off"],
                           diag[3] - info2["result_off"])
            records = [struct.unpack_from("<II", raw, i)
                       for i in range(0, len(raw), 8)]
            self.assertIn((0, root), records)
        finally:
            if h:
                k.CloseHandle(h)
            if target is not None:
                try:
                    target.terminate()
                    target.wait(timeout=5)
                except Exception:
                    pass

    def test_vitals_probe_agent_reads_pointer_chain(self):
        """HP/MP zinciri: [kok slot] -> nesne -> +0x6d8 vb. KO cokmeden."""
        probe = os.path.join(os.environ.get("TEMP", r"C:\Temp"),
                             "farmex_bridge_test")
        os.makedirs(probe, exist_ok=True)
        fake = os.path.join(probe, "KnightOnLine.exe")
        if os.path.exists(fake):
            try:
                os.remove(fake)
            except OSError:
                self.skipTest("sahte KO kilitli")
        shutil.copy(r"C:\Windows\SysWOW64\ping.exe", fake)
        dump = os.path.join(probe, "vitals_probe.bin")
        if os.path.exists(dump):
            os.remove(dump)
        target = None
        k = mm._kernel()
        h = None
        try:
            target = sp.Popen([fake, "-n", "30", "127.0.0.1"],
                              stdin=sp.DEVNULL, stdout=sp.DEVNULL,
                              stderr=sp.DEVNULL)
            time.sleep(1.0)
            h = k.OpenProcess(0x1FFFFF, False, target.pid)
            self.assertTrue(h)
            obj = k.VirtualAllocEx(h, None, 0x1000, 0x3000, 0x40)
            slot = k.VirtualAllocEx(h, None, 0x1000, 0x3000, 0x40)
            self.assertTrue(obj and slot)
            mm._write(k, h, slot, struct.pack("<I", obj))
            mm._write(k, h, obj + 0x6D4, struct.pack("<I", 0x2222))
            mm._write(k, h, obj + 0x6D8, struct.pack("<I", 0x1111))
            mm._write(k, h, obj + 0xD5C, struct.pack("<I", 0x4444))
            mm._write(k, h, obj + 0xD60, struct.pack("<I", 0x3333))
            api = kb.kernel32_api_addresses(
                kb.module_bases_32(["kernel32.dll", "kernelbase.dll"]))
            agent, nrec = kb.build_vitals_probe_agent(
                [slot, 0x7FFF0000], dump, api)
            self.assertEqual(nrec, 5)
            remote = k.VirtualAllocEx(h, None, len(agent) + 0x100, 0x3000, 0x40)
            self.assertTrue(remote)
            mm._write(k, h, remote, agent)
            tid = mm.wintypes.DWORD(0)
            ht = k.CreateRemoteThread(h, None, 0, mm.ctypes.c_void_p(remote),
                                      None, 0, mm.ctypes.byref(tid))
            self.assertTrue(ht)
            k.CloseHandle(ht)
            raw = b""
            deadline = time.time() + 8
            while time.time() < deadline:
                if os.path.exists(dump):
                    with open(dump, "rb") as f:
                        raw = f.read()
                    if len(raw) >= 2 * nrec * 12:
                        break
                time.sleep(0.1)
            self.assertGreaterEqual(len(raw), 2 * nrec * 12)
            recs = [struct.unpack_from("<III", raw, i)
                    for i in range(0, nrec * 12, 12)]
            self.assertEqual(recs[0], (slot, 0x0, obj))
            self.assertEqual(recs[1], (slot, 0x6D4, 0x2222))
            self.assertEqual(recs[2], (slot, 0x6D8, 0x1111))
            self.assertEqual(recs[3], (slot, 0xD5C, 0x4444))
            self.assertEqual(recs[4], (slot, 0xD60, 0x3333))
            bad = [struct.unpack_from("<III", raw, nrec * 12 + i)
                   for i in range(0, nrec * 12, 12)]
            self.assertTrue(all(b[0] == 0x7FFF0000 and b[2] == 0
                                for b in bad),
                            "gecersiz kok slotta zincir degerleri 0 olmali")
            self.assertIsNone(target.poll(), "hedef cokmemeli")
        finally:
            if h:
                k.CloseHandle(h)
            if target is not None:
                try:
                    target.terminate()
                    target.wait(timeout=5)
                except Exception:
                    pass

    def test_rpc_bridge_read_write_and_error_codes(self):
        """Dosya tabanli RPC koprusu: oku, yaz, hata kodunu bildir."""
        probe = os.path.join(os.environ.get("TEMP", r"C:\Temp"),
                             "farmex_bridge_test")
        os.makedirs(probe, exist_ok=True)
        fake = os.path.join(probe, "KnightOnLine.exe")
        if os.path.exists(fake):
            try:
                os.remove(fake)
            except OSError:
                self.skipTest("sahte KO kilitli")
        shutil.copy(r"C:\Windows\SysWOW64\ping.exe", fake)
        cmd = os.path.join(probe, "rpc_cmd.bin")
        res = os.path.join(probe, "rpc_res.bin")
        for f in (cmd, res):
            if os.path.exists(f):
                os.remove(f)
        target = ancestor = None
        k = mm._kernel()
        h = None
        t_handle = None
        try:
            target = sp.Popen([fake, "-n", "30", "127.0.0.1"],
                              stdin=sp.DEVNULL, stdout=sp.DEVNULL,
                              stderr=sp.DEVNULL)
            ancestor = sp.Popen([r"C:\Windows\SysWOW64\ping.exe",
                                 "-n", "30", "127.0.0.1"],
                                stdin=sp.DEVNULL, stdout=sp.DEVNULL,
                                stderr=sp.DEVNULL)
            time.sleep(1.0)
            api = kb.kernel32_api_addresses(
                kb.module_bases_32(["kernel32.dll", "kernelbase.dll"]))
            blob, _info = kb.build_rpc_bridge(api, cmd, res)
            h = k.OpenProcess(0x1FFFFF, False, ancestor.pid)
            self.assertTrue(h)
            base = k.VirtualAllocEx(h, None, len(blob) + 0x100, 0x3000, 0x40)
            self.assertTrue(base)
            mm._write(k, h, base, blob)
            tid = mm.wintypes.DWORD(0)
            ht = k.CreateRemoteThread(h, None, 0, mm.ctypes.c_void_p(base),
                                      None, 0, mm.ctypes.byref(tid))
            self.assertTrue(ht)
            k.CloseHandle(ht)

            # Gercek istemciyi (tools/live_rpc.py: Rpc) kullan - taklit degil.
            import importlib.util
            _path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "tools", "live_rpc.py")
            _spec = importlib.util.spec_from_file_location("live_rpc_mod",
                                                          _path)
            _mod = importlib.util.module_from_spec(_spec)
            _spec.loader.exec_module(_mod)
            rpc = _mod.Rpc(cmd, res)

            base_mod = mm.remote_module_base(k, target.pid, "KnightOnLine.exe")
            t_handle = k.OpenProcess(0x1FFFFF, False, target.pid)
            self.assertTrue(t_handle)
            r = rpc.read(target.pid, base_mod, 16)
            self.assertEqual(r["status"], 0, f"okuma basarili olmali {r}")
            self.assertEqual(r["data"], mm._read(k, t_handle, base_mod, 16))

            page = k.VirtualAllocEx(t_handle, None, 0x1000, 0x3000, 0x40)
            self.assertTrue(page)
            r = rpc.write(target.pid, page, b"FARMEX42")
            self.assertEqual(r["status"], 0, f"yazma basarili olmali {r}")
            self.assertEqual(mm._read(k, t_handle, page, 8), b"FARMEX42")

            r = rpc.read(0xFFFFFF, 0x400000, 4)
            self.assertEqual(r["status"], 1, "gecersiz pid'de OpenProcess hatasi")
            self.assertNotEqual(r["err"], 0)

            # EXEC: KO'da kucuk bir kod calistir (marker sayfasina yazar)
            marker = k.VirtualAllocEx(t_handle, None, 0x1000, 0x3000, 0x40)
            self.assertTrue(marker)
            code = (b"\xb9" + struct.pack("<I", marker)      # mov ecx, marker
                    + b"\xc7\x01\xfe\xca\x00\x00"            # mov [ecx], 0xcafe
                    + b"\xc3")                               # ret
            r = rpc.exec(target.pid, code)
            self.assertIsNotNone(r, "EXEC yaniti gelmeli")
            self.assertEqual(r["status"], 0, f"EXEC basarili olmali {r}")
            val = None
            deadline = time.time() + 5
            while time.time() < deadline:
                val = struct.unpack("<I", mm._read(k, t_handle, marker, 4))[0]
                if val == 0xCAFE:
                    break
                time.sleep(0.05)
            self.assertEqual(val, 0xCAFE, "EXEC ile gonderilen kod calismali")
            self.assertIsNone(target.poll(), "hedef cokmemeli")
            k.CloseHandle(t_handle)
            t_handle = None
        finally:
            if t_handle:
                k.CloseHandle(t_handle)
            if h:
                k.CloseHandle(h)
            for p in (target, ancestor):
                if p is not None:
                    try:
                        p.terminate()
                        p.wait(timeout=5)
                    except Exception:
                        pass

    def test_self_manual_map_agent_maps_and_calls_dllmain(self):
        """Hedef surecin kendi icinde PE esleyip DllMain calistirmasi.

        DllMain (PIC) kendi eslenmis imajina RVA 0x1800'e 0xDEADBEEF yazar;
        ajan sonuc kaydinda bu degeri geri okur. Salvatore stub'i (432 B)
        import/reloc cozumu ve DllMain'i hedefin kendi icinde yapar.
        """
        probe = os.path.join(os.environ.get("TEMP", r"C:\Temp"),
                             "farmex_bridge_test")
        os.makedirs(probe, exist_ok=True)
        fake = os.path.join(probe, "KnightOnLine.exe")
        if os.path.exists(fake):
            try:
                os.remove(fake)
            except OSError:
                self.skipTest("sahte KO kilitli")
        shutil.copy(r"C:\Windows\SysWOW64\ping.exe", fake)
        dump = os.path.join(probe, "selfmap.bin")
        if os.path.exists(dump):
            os.remove(dump)
        target = None
        k = mm._kernel()
        h = None
        try:
            target = sp.Popen([fake, "-n", "30", "127.0.0.1"],
                              stdin=sp.DEVNULL, stdout=sp.DEVNULL,
                              stderr=sp.DEVNULL)
            time.sleep(1.0)
            h = k.OpenProcess(0x1FFFFF, False, target.pid)
            self.assertTrue(h)
            dll = build_minimal_test_dll()
            bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll"])
            api = kb.dll_api_addresses(
                "kernel32.dll",
                ("CreateFileA", "WriteFile", "VirtualAlloc",
                 "LoadLibraryA", "GetProcAddress"), bases)
            agent, info = kb.build_self_manual_map_agent(
                dll, dump, api, verify_rva=0x1800)
            self.assertEqual(info["image_size"], 0x2000)
            remote = k.VirtualAllocEx(h, None, len(agent) + 0x100,
                                      0x3000, 0x40)
            self.assertTrue(remote)
            mm._write(k, h, remote, agent)
            tid = mm.wintypes.DWORD(0)
            ht = k.CreateRemoteThread(h, None, 0,
                                      mm.ctypes.c_void_p(remote),
                                      None, 0, mm.ctypes.byref(tid))
            self.assertTrue(ht)
            k.CloseHandle(ht)
            raw = b""
            deadline = time.time() + 8
            while time.time() < deadline:
                if os.path.exists(dump):
                    with open(dump, "rb") as f:
                        raw = f.read()
                    if len(raw) >= 12:
                        break
                time.sleep(0.1)
            self.assertEqual(len(raw), 12, "12 baytlik sonuc yazilmali")
            base_got, ret_got, verify_got = struct.unpack("<III", raw)
            self.assertTrue(base_got, "VirtualAlloc tabani donmeli")
            self.assertEqual(ret_got, 1, "DllMain TRUE donmeli")
            self.assertEqual(verify_got, 0xDEADBEEF,
                             "DllMain imaja yazmali (gercekten calisti)")
            self.assertIsNone(target.poll(), "hedef cokmemeli")
        finally:
            if h:
                k.CloseHandle(h)
            if target is not None:
                try:
                    target.terminate()
                    target.wait(timeout=5)
                except Exception:
                    pass


if __name__ == "__main__":
    unittest.main()
