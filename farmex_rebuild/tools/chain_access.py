"""Zincir sureclerinin harici yazilabilirligini olcer.

Farmex Loader -> Launcher.exe -> xldr_KnightOnline_NA_loader_win32.exe
              -> xldr_KnightOnline_NA.exe -> KnightOnLine.exe

Her yeni surec dogdugunda: OpenProcess(ALL_ACCESS) + VirtualAllocEx +
kucuk bir marker yazip geri okuma (harici yazma mumkun mu?).
Sonuc hem loglanir hem de surec adina yazilir.

Ayrıca KO'nun ust surec zinciri (isimlerle) loglanir.
"""
import ctypes
import os
import subprocess as sp
import sys
import time
from ctypes import wintypes

LOG = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\chain_access.log")
STOP = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\probe_stop.flag")
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WATCH = ("launcher.exe", "xldr_knightonline_na.exe", "xldr_knightonline_na_loader_win32.exe",
         "knightonline.exe", "farmexus_st_loader.exe")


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

sys.path.insert(0, REPO)
import manual_map as mm

k = mm._kernel()
k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
k.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
k.GetExitCodeProcess.restype = wintypes.BOOL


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
            out.append((e.th32ProcessID, e.szExeFile, e.cntThreads, e.th32ParentProcessID))
            ok = k.Process32NextW(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    return out


def try_marker(pid):
    h = k.OpenProcess(0x1FFFFF, False, pid)
    if not h:
        return False, f"OpenProcess err={ctypes.get_last_error()}"
    try:
        addr = k.VirtualAllocEx(h, None, 0x1000, 0x3000, 0x40)
        if not addr:
            return False, f"VirtualAllocEx err={ctypes.get_last_error()}"
        try:
            mm._write(k, h, addr, b"FARMEX-ACCESS-OK\x00")
            back = mm._read(k, h, addr, 18)
            return back.startswith(b"FARMEX-ACCESS-OK"), f"alloc=0x{addr:x} rb={back[:17]!r}"
        finally:
            k.VirtualFreeEx(h, ctypes.c_void_p(addr), 0, 0x8000)
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"
    finally:
        k.CloseHandle(h)


def main():
    log("=== zincir erisim olcumu basladi ===")
    seen = set()
    while not os.path.exists(STOP):
        for pid, name, nthreads, ppid in proc_list():
            low = name.lower()
            if not any(low.startswith(w) for w in WATCH):
                continue
            key = (pid, name)
            if key in seen:
                continue
            seen.add(key)
            time.sleep(0.05)
            ok, detail = try_marker(pid)
            parent = proc_map().get(ppid, ("?",))[0] if ppid else "?"
            log(f"SUREC pid={pid} name={name} threads={nthreads} ppid={ppid}({parent}) "
                f"hariciYazma={'OK' if ok else 'FAIL'} {detail}")
        time.sleep(0.02)
    log("durdurma bayragi, cikiliyor")


def proc_map():
    out = sp.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace")
    m = {}
    for line in (out.stdout or "").splitlines():
        if line.strip().startswith('"'):
            parts = [p.strip('" ') for p in line.split('","')]
            if len(parts) > 1 and parts[1].isdigit():
                m[int(parts[1])] = (parts[0],)
    return m


if __name__ == "__main__":
    main()
