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
    print(f"{name:44} -> canli={alive} exit=0x{ec.value:08X}")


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


def k_no_branch():
    a = x86_asm.Asm()
    head(a)
    for off, expect in ((0x24, 0x006E006B), (0x28, 0x00670069),
                        (0x2C, 0x00740068), (0x30, 0x006E006F)):
        a.mov_reg_mem_base("eax", "ebx", ENTRY + off)
        a.or_reg_imm("eax", 0x00200020)
        a.cmp_reg_imm("eax", expect)
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


def k_bounded_loop():
    a = x86_asm.Asm()
    head(a)
    a.mov_reg_imm("ecx", 3)
    a.label("lp")
    a.lea_reg_base("eax", "ebx", ENTRY)
    a.push_reg("eax")
    a.push_reg("esi")
    a.call_abs(api["Process32Next"])
    a.test_reg_reg("eax")
    a.jcc_rel("nz", "lp")
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


def k_loop_with_counter():
    """counter ile sinirli dongu (ecx azaltma)."""
    a = x86_asm.Asm()
    head(a)
    a.mov_reg_imm("ecx", 3)
    a.label("lp")
    a.lea_reg_base("eax", "ebx", ENTRY)
    a.push_reg("eax")
    a.push_reg("esi")
    a.call_abs(api["Process32Next"])
    a.sub_reg_imm("ecx", 1)
    a.jcc_rel("nz", "lp")
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


def k_single_next_nojump():
    a = x86_asm.Asm()
    head(a)
    a.lea_reg_base("eax", "ebx", ENTRY)
    a.push_reg("eax")
    a.push_reg("esi")
    a.call_abs(api["Process32Next"])
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


run("k) 4 karsilastirma, DALLANMASIZ", k_no_branch())
run("l) 1 Process32Next, dallanma yok", k_single_next_nojump())
run("m) dongu (ecx=3, jnz)", k_bounded_loop())
run("n) dongu (ecx sayaci ile)", k_loop_with_counter())
