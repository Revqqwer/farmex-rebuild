"""Tarama tefhisi: Process32First sonrasi entry tamponunu dosyaya doker.

Shellcode: snapshot -> Process32First -> entry'nin ilk 64 baytini yaz.
Boylece API'nin gercekten ne dondurdugunu goruruz.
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


def build(api):
    a = x86_asm.Asm()
    a.call_next_pop("ebx")
    # CreateFileA
    a.push_imm(0)
    a.push_imm(0x80)
    a.push_imm(4)
    a.push_imm(0)
    a.push_imm(3)
    a.push_imm(0x40000000)
    a.lea_reg_base("eax", "ebx", 0x300 - 5)
    a.push_reg("eax")
    a.call_abs(api["CreateFileA"])
    a.mov_reg_reg("edi", "eax")
    # CreateToolhelp32Snapshot(2, 0)
    a.push_imm(0)
    a.push_imm(2)
    a.call_abs(api["CreateToolhelp32Snapshot"])
    a.mov_reg_reg("esi", "eax")
    # entry.dwSize = 0x22C
    a.mov_mem_imm_base("ebx", 0x400 - 5, 0x22C)
    # Process32First(snap, &entry)
    a.lea_reg_base("eax", "ebx", 0x400 - 5)
    a.push_reg("eax")
    a.push_reg("esi")
    a.call_abs(api["Process32First"])
    a.mov_mem_reg_base("ebx", 0x310 - 5, "eax")   # donus degerini kaydet
    # 12 kez Process32Next: her adimda pid + ilk 8 karakteri yaz
    a.mov_reg_imm("ebp", 0)
    a.label("loop")
    a.cmp_reg_imm("ebp", 12)
    a.jcc_rel("ae", "loop_done")
    a.lea_reg_base("eax", "ebx", 0x400 - 5)
    a.push_reg("eax")
    a.push_reg("esi")
    a.call_abs(api["Process32Next"])
    a.test_reg_reg("eax")
    a.jcc_rel("z", "loop_done")
    # buf: pid + ilk 8 karakter
    a.lea_reg_base("ecx", "ebx", 0x400 - 5)
    a.mov_reg_mem_base("eax", "ecx", 8)
    a.mov_mem_reg_base("ecx", 0, "eax")          # pid
    a.mov_reg_mem_base("eax", "ecx", 0x24)
    a.mov_mem_reg_base("ecx", 4, "eax")          # ilk 4 bayt (2 karakter)
    a.mov_reg_mem_base("eax", "ecx", 0x28)
    a.mov_mem_reg_base("ecx", 8, "eax")          # sonraki 4 bayt
    # WriteFile(h, buf, 12, &written, 0)
    a.push_imm(0)
    a.lea_reg_base("eax", "ebx", 0x308 - 5)
    a.push_reg("eax")
    a.push_imm(12)
    a.push_reg("ecx")
    a.push_reg("edi")
    a.call_abs(api["WriteFile"])
    a.add_reg_imm("ebp", 1)
    a.jmp_rel("loop")
    a.label("loop_done")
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
    blob = bytearray(0x500)
    blob[0:len(code)] = code
    path_b = OUT.encode() + b"\x00"
    blob[0x300:0x300 + len(path_b)] = path_b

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
    if os.path.exists(OUT):
        d = open(OUT, "rb").read()
        print("entry tamponu (ilk 96 bayt):", d[:96].hex())
        name = d[0x24:0x24 + 52].decode("utf-16-le", "replace").split("\x00")[0]
        pid = struct.unpack_from("<I", d, 8)[0]
        print(f"th32ProcessID={pid}  szExeFile={name!r}")
    else:
        print("DOSYA OLUSMADI (CreateFileA veya WriteFile basarisiz)")


if __name__ == "__main__":
    main()
