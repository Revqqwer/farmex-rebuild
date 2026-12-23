"""Process32First/Next zincirini dogrular: her kaydin pid + ilk 8 karakteri.

Cikti dosyasi: her kayit icin 12 bayt (pid u32 + 8 bayt karakter).
"""
import ctypes
import os
import struct
import subprocess as sp
import sys
import time

REPO = r"C:\Users\hakan\OneDrive\Masaüstü\farmex-rebuild-inceleme\farmex_rebuild"
sys.path.insert(0, REPO)
import manual_map as mm
import x86_asm
import ko_bridge as kb

OUT = r"C:\Temp\botrun\entry_dump.bin"
k = mm._kernel()
PATH_OFF = 0x300
ENTRY_OFF = 0x400
WRITTEN_OFF = 0x308


def build(api):
    a = x86_asm.Asm()
    a.call_next_pop("ebx")
    # CreateFileA(path)
    a.push_imm(0)
    a.push_imm(0x80)
    a.push_imm(4)
    a.push_imm(0)
    a.push_imm(3)
    a.push_imm(0x40000000)
    a.lea_reg_base("eax", "ebx", PATH_OFF - 5)
    a.push_reg("eax")
    a.call_abs(api["CreateFileA"])
    a.mov_reg_reg("edi", "eax")
    # CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS=2, 0)
    a.push_imm(0)
    a.push_imm(2)
    a.call_abs(api["CreateToolhelp32Snapshot"])
    a.mov_reg_reg("esi", "eax")
    # entry.dwSize = 0x22C
    a.mov_mem_imm_base("ebx", ENTRY_OFF - 5, 0x22C)
    # Process32First(snap, &entry)
    a.lea_reg_base("eax", "ebx", ENTRY_OFF - 5)
    a.push_reg("eax")
    a.push_reg("esi")
    a.call_abs(api["Process32First"])
    a.mov_reg_imm("ebp", 0)
    a.label("loop")
    a.cmp_reg_imm("ebp", 10)
    a.jcc_rel("ae", "done")
    # buf[0]=pid, buf[4..12]=ilk 8 bayt (4 karakter)
    a.lea_reg_base("ecx", "ebx", ENTRY_OFF - 5)
    a.mov_reg_mem_base("eax", "ecx", 8)
    a.mov_mem_reg_base("ecx", 0, "eax")
    a.mov_reg_mem_base("eax", "ecx", 0x24)
    a.mov_mem_reg_base("ecx", 4, "eax")
    a.mov_reg_mem_base("eax", "ecx", 0x28)
    a.mov_mem_reg_base("ecx", 8, "eax")
    # WriteFile(h, buf, 12, &written, 0)
    a.push_imm(0)
    a.lea_reg_base("eax", "ebx", WRITTEN_OFF - 5)
    a.push_reg("eax")
    a.push_imm(12)
    a.push_reg("ecx")
    a.push_reg("edi")
    a.call_abs(api["WriteFile"])
    # Process32Next
    a.lea_reg_base("eax", "ebx", ENTRY_OFF - 5)
    a.push_reg("eax")
    a.push_reg("esi")
    a.call_abs(api["Process32Next"])
    a.test_reg_reg("eax")
    a.jcc_rel("nz", "loop")
    a.label("done")
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


def main():
    if os.path.exists(OUT):
        os.remove(OUT)
    bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll",
                                "user32.dll", "win32u.dll"])
    api = kb.kernel32_api_addresses(bases)
    code = build(api)
    blob = bytearray(0x600)
    blob[0:len(code)] = code
    p = OUT.encode() + b"\x00"
    blob[PATH_OFF:PATH_OFF + len(p)] = p

    victim = sp.Popen([r"C:\Windows\SysWOW64\ping.exe", "-n", "20", "127.0.0.1"],
                      stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    time.sleep(1.0)
    h = k.OpenProcess(0x1FFFFF, False, victim.pid)
    base = k.VirtualAllocEx(h, None, 0x2000, 0x3000, 0x40)
    mm._write(k, h, base, bytes(blob))
    kb.run_code_at(victim.pid, base)
    time.sleep(2)
    k.CloseHandle(h)
    try:
        victim.terminate()
    except Exception:
        pass
    if not os.path.exists(OUT):
        print("DOSYA OLUSMADI")
        return
    d = open(OUT, "rb").read()
    print("kayit sayisi:", len(d) // 12)
    for i in range(0, len(d) - 11, 12):
        pid = struct.unpack_from("<I", d, i)[0]
        nm = d[i + 4:i + 12].decode("utf-16-le", "replace").rstrip("\x00")
        safe = nm.encode("ascii", "replace").decode("ascii")
        print(f"  pid={pid:>6}  ilk={safe!r}")


if __name__ == "__main__":
    main()
