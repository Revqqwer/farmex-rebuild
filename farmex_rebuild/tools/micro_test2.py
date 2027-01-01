"""Kopru: dongu kismini adim adim test eder."""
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
ENTRY = kb.BRIDGE_ENTRY_OFF - 5


def run(name, code, pad=0x600):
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
    print(f"{name:38} -> canli={alive} exit=0x{ec.value:08X}")
    return alive


def head(a):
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


def code_one_cmp():
    a = x86_asm.Asm()
    head(a)
    a.mov_reg_mem_base("eax", "ebx", ENTRY + 0x24)
    a.or_reg_imm("eax", 0x00200020)
    a.cmp_reg_imm("eax", 0x006E006B)
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


def code_four_cmp():
    a = x86_asm.Asm()
    head(a)
    for off, expect in ((0x24, 0x006E006B), (0x28, 0x00670069),
                        (0x2C, 0x00740068), (0x30, 0x006E006F)):
        a.mov_reg_mem_base("eax", "ebx", ENTRY + off)
        a.or_reg_imm("eax", 0x00200020)
        a.cmp_reg_imm("eax", expect)
        a.jcc_rel("nz", "skip")
        a.label("skip")
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


def code_next_once():
    a = x86_asm.Asm()
    head(a)
    a.lea_reg_base("eax", "ebx", ENTRY)
    a.push_reg("eax")
    a.push_reg("esi")
    a.call_abs(api["Process32Next"])
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


def code_next_loop():
    a = x86_asm.Asm()
    head(a)
    a.label("lp")
    a.lea_reg_base("eax", "ebx", ENTRY)
    a.push_reg("eax")
    a.push_reg("esi")
    a.call_abs(api["Process32Next"])
    a.test_reg_reg("eax")
    a.jcc_rel("nz", "lp")
    a.push_reg("esi")
    a.call_abs(api["CloseHandle"])
    a.push_imm(50)
    a.call_abs(api["Sleep"])
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


run("g) snapshot+first+1 karsilastirma", code_one_cmp())
run("h) +4 karsilastirma", code_four_cmp())
run("i) +1 Process32Next", code_next_once())
run("j) Process32Next dongusu", code_next_loop())
