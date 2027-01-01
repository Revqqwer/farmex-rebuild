"""Hizli dogurma yakalayici: askidaki KO'yu yakalayip enjeksiyon denemesi.

Farmex Bot (ya da resmi Launcher) oyunu baslattiginda yeni
KnightOnLine.exe sureci dogar. Bekleme penceresi (protection) cok
kisa oldugu icin surec listesi YUKSEK FREKANSLA taranir ve surec
dogar dogmaz VirtualAllocEx + WriteProcessMemory denenir.

Cikti: surec PID, surec durumu (suspended/resumed), tahsis/yazma sonucu,
gecikmeler.
"""
import os
import ctypes
import struct
import sys
import time
from ctypes import wintypes

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import manual_map as mm

LOG_PATH = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\ko_spawn_watch.log")


def log(msg):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass

k = mm._kernel()
k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
k.Thread32First.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
k.Thread32First.restype = wintypes.BOOL
k.Thread32Next.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
k.Thread32Next.restype = wintypes.BOOL

k.CreateProcessW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_void_p,
                             ctypes.c_void_p, wintypes.BOOL, wintypes.DWORD,
                             ctypes.c_void_p, wintypes.LPCWSTR,
                             ctypes.c_void_p, ctypes.c_void_p]
k.CreateProcessW.restype = wintypes.BOOL


class THREADENTRY32(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                ("th32ThreadID", wintypes.DWORD), ("th32OwnerProcessID", wintypes.DWORD),
                ("tpBasePri", wintypes.LONG), ("tpDeltaPri", wintypes.LONG),
                ("dwFlags", wintypes.DWORD)]


def ko_pids():
    snap = k.CreateToolhelp32Snapshot(2, 0)  # SNAPPROCESS
    if not snap or snap == ctypes.c_void_p(-1).value:
        return []
    out = []
    try:
        class PE(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                        ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", wintypes.LONG),
                        ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)]
        e = PE()
        e.dwSize = ctypes.sizeof(e)
        ok = k.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if e.szExeFile.lower() == "knightonline.exe":
                out.append((e.th32ProcessID, e.cntThreads, e.th32ParentProcessID))
            ok = k.Process32NextW(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    return out


def suspended(pid):
    """Birincil is parcaciginin askida olup olmadigini sezerek."""
    snap = k.CreateToolhelp32Snapshot(4, 0)  # SNAPTHREAD
    if not snap or snap == ctypes.c_void_p(-1).value:
        return None
    try:
        t = THREADENTRY32()
        t.dwSize = ctypes.sizeof(t)
        ok = k.Thread32First(snap, ctypes.byref(t))
        while ok:
            if t.th32OwnerProcessID == pid:
                return t.th32ThreadID
            ok = k.Thread32Next(snap, ctypes.byref(t))
    finally:
        k.CloseHandle(snap)
    return None


def try_inject(pid, tag):
    """Tahsis + yazma dener; (sonuc, ayrinti) doner."""
    t0 = time.time()
    try:
        h = k.OpenProcess(0x1FFFFF, False, pid)
        if not h:
            return False, f"OpenProcess err={ctypes.get_last_error()}"
        try:
            addr = k.VirtualAllocEx(h, None, 0x1000, 0x3000, 0x40)
            if not addr:
                return False, f"VirtualAllocEx err={ctypes.get_last_error()}"
            try:
                mm._write(k, h, addr, b"FARMEX-TEST-OK\x00")
                back = mm._read(k, h, addr, 14)
                ok = back.startswith(b"FARMEX-TEST-OK")
                return ok, f"alloc=0x{addr:x} readback={back[:14]!r}"
            finally:
                k.VirtualFreeEx(h, ctypes.c_void_p(addr), 0, 0x8000)
        finally:
            k.CloseHandle(h)
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"


def main():
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 180.0
    deadline = time.time() + duration
    known = {p[0] for p in ko_pids()}
    log(f"izleyici basladi ({duration}s), mevcut KO: {known}")
    while time.time() < deadline:
        now = ko_pids()
        for pid, nthreads, ppid in now:
            if pid in known:
                continue
            known.add(pid)
            log(f"YENI KO pid={pid} threads={nthreads} ppid={ppid}")
            # 0 ms: aninda dene
            for delay_ms in (0, 30, 120, 400, 1200):
                if delay_ms:
                    time.sleep(delay_ms / 1000.0)
                tid = suspended(pid)
                ok, detail = try_inject(pid, delay_ms)
                log(f"    t+{delay_ms:>4}ms thread={tid} inject={'OK ' if ok else 'FAIL'} {detail}")
                if ok:
                    log(f"    -> {delay_ms} ms sonra enjeksiyon MUMKIN")
                    break
        time.sleep(0.005)
    log("bitti")


if __name__ == "__main__":
    main()
