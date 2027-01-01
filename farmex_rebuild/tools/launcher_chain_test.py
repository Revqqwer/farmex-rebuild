"""Resmi launcher -> KO zinciri: biz buyukbaba oluyoruz, KO'ya yazabilir
miyiz? (bilet resmi launcher tarafindan saglanir)

Akis:
1. Resmi Launcher.exe'yi (oyun klasorunden) baslat.
2. Yeni KnightOnLine.exe dogunca:
   - VirtualAllocEx + WriteProcessMemory ile koruma testi yap.
   - KO'nun ust surec zincirini logla.
3. Sonuclari yaz.

Log: %USERPROFILE%\\AppData\\Local\\Temp\\opencode\\launcher_chain.log
"""
import ctypes
import os
import subprocess as sp
import sys
import time
from ctypes import wintypes

LOG = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\launcher_chain.log")
LAUNCHER = r"C:\NTTGame\KnightOnlineEn\Launcher.exe"
GAME = r"C:\NTTGame\KnightOnlineEn"


def log(msg):
    ts = time.strftime("%H:%M:%S") + ".%03d" % (int(time.time() * 1000) % 1000)
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def elevate():
    if ctypes.windll.shell32.IsUserAnAdmin():
        return False
    params = " ".join(f'"{a}"' for a in [os.path.abspath(__file__)] + sys.argv[1:])
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
    return rc > 32


if elevate():
    raise SystemExit(0)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import manual_map as mm

k = mm._kernel()
k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
k.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
k.GetExitCodeProcess.restype = wintypes.BOOL
k.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                         wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]


class PE(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", wintypes.LONG),
                ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)]


def proc_list():
    snap = k.CreateToolhelp32Snapshot(2, 0)
    if not snap or snap == ctypes.c_void_p(-1).value:
        return []
    out = []
    try:
        e = PE()
        e.dwSize = ctypes.sizeof(e)
        ok = k.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out.append((e.th32ProcessID, e.szExeFile, e.cntThreads,
                        e.th32ParentProcessID))
            ok = k.Process32NextW(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    return out


def try_write(pid):
    h = k.OpenProcess(0x1FFFFF, False, pid)
    if not h:
        return False, f"OpenProcess err={ctypes.get_last_error()}"
    try:
        addr = k.VirtualAllocEx(h, None, 0x1000, 0x3000, 0x40)
        if not addr:
            return False, f"VirtualAllocEx err={ctypes.get_last_error()}"
        try:
            mm._write(k, h, addr, b"CHAIN-TEST-OK\x00")
            back = mm._read(k, h, addr, 14)
            return back.startswith(b"CHAIN-TEST-OK"), f"alloc=0x{addr:x}"
        finally:
            k.VirtualFreeEx(h, ctypes.c_void_p(addr), 0, 0x8000)
    finally:
        k.CloseHandle(h)


def main():
    log("=== resmi launcher zinciri testi ===")
    before = {p[0] for p in proc_list()}
    proc = sp.Popen([LAUNCHER], cwd=GAME)
    log(f"launcher baslatildi pid={proc.pid}")
    seen = set()
    deadline = time.time() + 150
    tested = set()
    while time.time() < deadline:
        for pid, name, nthreads, ppid in proc_list():
            if pid in seen:
                continue
            seen.add(pid)
            low = name.lower()
            if low in ("launcher.exe",) or low.startswith("xldr") or low == "knightonline.exe":
                log(f"YENI: pid={pid} name={name} threads={nthreads} ppid={ppid}")
                if low == "knightonline.exe" and pid not in tested:
                    tested.add(pid)
                    for attempt in range(6):
                        ok, detail = try_write(pid)
                        log(f"    koruma denemesi {attempt}: "
                            f"{'OK' if ok else 'FAIL'} {detail}")
                        if ok:
                            break
                        time.sleep(0.5)
        time.sleep(0.05)
    log("bitti")


if __name__ == "__main__":
    main()
