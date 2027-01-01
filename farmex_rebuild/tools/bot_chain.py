"""Bot akisi gozlemcisi: zincir sureclerinin yazilabilirligi + komut satirlari.

Bot akisi: Farmex Loader -> Launcher.exe -> xldr_* -> KnightOnLine.exe

Her yeni surec dogusunda:
- harici yazma denenir (VirtualAllocEx + WriteProcessMemory)
- komut satiri / yol / ust surec CIM ile okunur
- sureclerin pencereleri (ozellikle ' AUTO UPGRADE') izlenir

Log: %USERPROFILE%\\AppData\\Local\\Temp\\opencode\\bot_chain.log
"""
import ctypes
import os
import subprocess as sp
import sys
import time
from ctypes import wintypes

LOG = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\bot_chain.log")
STOP = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\probe_stop.flag")
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WATCH = ("launcher.exe", "xldr_knightonline_na.exe",
         "xldr_knightonline_na_loader_win32.exe", "knightonline.exe",
         "farmexus_st_loader.exe", "loader.exe")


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

u = ctypes.WinDLL("user32", use_last_error=True)
CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_void_p)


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


def cim_rows():
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.Name -match "
          "'Launcher|KnightOnLine|xldr|Farmex|Loader' } | ForEach-Object { "
          "'PID={0};PPID={1};NAME={2};PATH={3};CMD={4}' -f $_.ProcessId, "
          "$_.ParentProcessId, $_.Name, $_.ExecutablePath, $_.CommandLine }")
    out = sp.run(["powershell.exe", "-NoProfile", "-Command", ps],
                 capture_output=True, text=True, errors="replace")
    rows = []
    for line in (out.stdout or "").splitlines():
        line = line.strip()
        if not line.startswith("PID="):
            continue
        d = {}
        for part in line.split(";"):
            if "=" in part:
                kk, vv = part.split("=", 1)
                d[kk.strip()] = vv.strip()
        rows.append(d)
    return rows


def try_marker(pid):
    h = k.OpenProcess(0x1FFFFF, False, pid)
    if not h:
        return False, f"OpenProcess err={ctypes.get_last_error()}"
    try:
        addr = k.VirtualAllocEx(h, None, 0x1000, 0x3000, 0x40)
        if not addr:
            return False, f"VirtualAllocEx err={ctypes.get_last_error()}"
        try:
            mm._write(k, h, addr, b"BOTCHAIN-OK\x00")
            back = mm._read(k, h, addr, 12)
            return back.startswith(b"BOTCHAIN-OK"), f"alloc=0x{addr:x}"
        finally:
            k.VirtualFreeEx(h, ctypes.c_void_p(addr), 0, 0x8000)
    finally:
        k.CloseHandle(h)


def windows_of(pid):
    rows = []

    def cb(hwnd, _l):
        wpid = wintypes.DWORD(0)
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
        if wpid.value != pid:
            return True
        t = ctypes.create_unicode_buffer(512)
        u.GetWindowTextW(hwnd, t, 512)
        c = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(hwnd, cls_buf := c)
        if t.value:
            rows.append((c.value, t.value))
        return True

    u.EnumWindows(CB(cb), None)
    return rows


def main():
    log("=== bot zincir gozlemcisi ===")
    seen = set()
    win_seen = set()
    while not os.path.exists(STOP):
        for pid, name, nthreads, ppid in proc_list():
            low = name.lower()
            if not any(low.startswith(w) for w in WATCH):
                continue
            if pid in seen:
                continue
            seen.add(pid)
            ok, detail = try_marker(pid)
            log(f"YENI pid={pid} name={name} threads={nthreads} ppid={ppid} "
                f"hariciYazma={'OK' if ok else 'FAIL'} {detail}")
            time.sleep(0.1)
            for d in cim_rows():
                if d.get("NAME", "").lower() in (name.lower(),):
                    log(f"    CIM PID={d.get('PID')} PPID={d.get('PPID')} "
                        f"PATH={d.get('PATH')!r} CMD={d.get('CMD')!r}")
        for pid, name, _t, _p in proc_list():
            if not any(name.lower().startswith(w) for w in WATCH):
                continue
            try:
                for cls, title in windows_of(pid):
                    key = (pid, cls, title)
                    if key in win_seen:
                        continue
                    win_seen.add(key)
                    mark = "  <<<" if "UPGRADE" in title.upper() else ""
                    log(f"    PENCERE pid={pid} cls={cls!r} title={title!r}{mark}")
            except Exception:
                pass
        time.sleep(0.05)
    log("durdurma bayragi")


if __name__ == "__main__":
    main()
