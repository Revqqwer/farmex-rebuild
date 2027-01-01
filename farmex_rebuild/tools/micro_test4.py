import ctypes
import os
import subprocess as sp
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
import manual_map as mm
import ko_bridge as kb
import x86_asm

GOPROBE = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\goprobe")
k = mm._kernel()
api = kb.kernel32_api_addresses(0x75910000)
ENTRY = 0x400 - 5


def run(name, code, pad=0x800):
    if len(code) < pad:
        code = code + b"\x00" * (pad - len(code))
    victim = sp.Popen([os.path.join(GOPROBE, "victim.exe"), "30"],
                      stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    time.sleep(0.8)
    h = k.OpenProcess(0x1FFFFF, False, victim.pid)
    base = k.VirtualAllocEx(h, None, len(code) + 0x1000, 0x3000, 0x40)
    mm._write(k, h, base, code)
    kb.run_code_at(victim.pid, base)
    time.sleep(1.5)
    ec = ctypes.c_ulong()
    hh = k.OpenProcess(0x1000, False, victim.pid)
    alive = False
    if hh:
        k.GetExitCodeProcess(hh, ctypes.byref(ec))
        alive = ec.value == 259
        k.CloseHandle(hh)
    k.CloseHandle(h)
    try:
        victim.terminate()
    except Exception:
        pass
    print(f"{name:46} -> canli={alive} exit=0x{ec.value:08X}")


def snap_first(a):
    a.call_next_pop("ebx")
    a.push_imm(0)
    a.push_imm(2)
    a.call_abs(api["CreateToolhelp32Snapshot"])
    a.mov_reg_reg("esi", "eax")
    a.lea_reg_base("eax", "ebx", ENTRY)
    a.mov_mem_imm_base("ebx", ENTRY, 0x128)
    a.push_reg("eax")
    a.push_reg("esi")
    a.call_abs(api["Process32First"])


def r_two_next():
    a = x86_asm.Asm()
    snap_first(a)
    for _ in range(2):
        a.lea_reg_base("eax", "ebx", ENTRY)
        a.push_reg("eax")
        a.push_reg("esi")
        a.call_abs(api["Process32Next"])
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


def r_next_then_read():
    a = x86_asm.Asm()
    snap_first(a)
    a.lea_reg_base("eax", "ebx", ENTRY)
    a.push_reg("eax")
    a.push_reg("esi")
    a.call_abs(api["Process32Next"])
    # entry.szExeFile ilk 4 baytini oku (yazma yok)
    a.mov_reg_mem_base("eax", "ebx", ENTRY + 0x24)
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


def r_next_write_back():
    a = x86_asm.Asm()
    snap_first(a)
    a.lea_reg_base("eax", "ebx", ENTRY)
    a.push_reg("eax")
    a.push_reg("esi")
    a.call_abs(api["Process32Next"])
    # dwSize'i geri yaz (0x128)
    a.mov_mem_imm_base("ebx", ENTRY, 0x128)
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


def r_five_next():
    a = x86_asm.Asm()
    snap_first(a)
    for _ in range(5):
        a.lea_reg_base("eax", "ebx", ENTRY)
        a.push_reg("eax")
        a.push_reg("esi")
        a.call_abs(api["Process32Next"])
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


run("r) 2 kez Process32Next (duz)", r_two_next())
run("s) 1 Next + entry oku", r_next_then_read())
run("t) 1 Next + dwSize geri yaz", r_next_write_back())
run("u) 5 kez Process32Next (duz)", r_five_next())
