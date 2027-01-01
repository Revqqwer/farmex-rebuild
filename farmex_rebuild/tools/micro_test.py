"""Kopru shellcode: mikro testler (hangi API cagrisi olduruyor?)."""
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


def run(name, code, pad_to=0x600):
    if len(code) < pad_to:
        code = code + b"\x00" * (pad_to - len(code))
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
    print(f"{name:34} -> canli={alive} exit=0x{ec.value:08X}")
    return alive


def code_pic():
    a = x86_asm.Asm()
    a.call_next_pop("ebx")
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


def code_call(api_name, args=()):
    a = x86_asm.Asm()
    a.call_next_pop("ebx")
    for arg in args:
        a.push_imm(arg)
    a.call_abs(api[api_name])
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


def code_snapshot():
    a = x86_asm.Asm()
    a.call_next_pop("ebx")
    a.push_imm(0)
    a.push_imm(2)
    a.call_abs(api["CreateToolhelp32Snapshot"])
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


def code_snapshot_first():
    a = x86_asm.Asm()
    a.call_next_pop("ebx")
    a.push_imm(0)
    a.push_imm(2)
    a.call_abs(api["CreateToolhelp32Snapshot"])
    a.mov_reg_reg("esi", "eax")
    a.lea_reg_base("eax", "ebx", 0x3fb)
    a.mov_mem_imm_base("ebx", 0x3fb, 0x128)
    a.push_reg("eax")
    a.push_reg("esi")
    a.call_abs(api["Process32First"])
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


run("a) PIC + ret", code_pic())
run("b) GetTickCount cagrisi", code_call("GetTickCount"))
run("c) Sleep(1) cagrisi", code_call("Sleep", (1,)))
run("d) CloseHandle(0)", code_call("CloseHandle", (0,)))
run("e) snapshot (arg'lar ters)", code_snapshot())
run("f) snapshot + Process32First", code_snapshot_first())
