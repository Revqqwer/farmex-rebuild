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
             "CreateRemoteThread")
    return {n: 0x11110000 + i * 0x100 for i, n in enumerate(names)}


def mov_imm_targets(code):
    """Kod icindeki 'mov eax, imm32' (B8) sabitlerini doner."""
    out = []
    for ins in MD.disasm(code, 0):
        if ins.mnemonic == "mov" and ins.op_str.startswith("eax, 0x"):
            out.append(int(ins.op_str.split(", ")[1], 16))
    return out


class BridgeUnitTests(unittest.TestCase):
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


class BridgeSandboxTests(unittest.TestCase):
    """Gercek surec listesinde koprunun KO'yu isimle bulup enjekte etmesi.

    Sahte KO = KnightOnLine.exe adli ping.exe kopyasi; atas = ping.exe.
    Oyun dosyalarina dokunulmaz.
    """

    def test_bridge_finds_ko_by_name_and_injects(self):
        # Gercek KO calisiyorsa kopru once onu bulur; sandbox testi anlamsiz olur.
        if any(n.lower() == "knightonline.exe"
               for _p, n, _t, _pp in fb.ko_list()):
            self.skipTest("gercek KO calisiyor; sandbox testi atlandi")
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
            blob = kb.build_bridge_blob(api, agent)
            h = k.OpenProcess(0x1FFFFF, False, ancestor.pid)
            self.assertTrue(h, "atas surec acilamadi")
            base = k.VirtualAllocEx(h, None, len(blob) + 0x1000, 0x3000, 0x40)
            self.assertTrue(base)
            mm._write(k, h, base, blob)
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


if __name__ == "__main__":
    unittest.main()
