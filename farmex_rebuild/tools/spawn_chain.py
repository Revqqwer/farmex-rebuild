"""Launcher/XIGNCODE/KO sureclerini dogus aninda yakalar ve komut satirini alir.

Farmex loader -> Launcher.exe -> xldr_*(XIGNCODE) -> KnightOnLine.exe
zincirinde, Launcher'in NASIL cagrildigini (komut satiri, yol, ust surec)
kaydetmek icin.
"""
import os
import ctypes
import subprocess as sp
import time
from ctypes import wintypes

DURATION = float(__import__("sys").argv[1]) if len(__import__("sys").argv) > 1 else 300.0
LOG_PATH = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\spawn_chain.log")
WATCH = ("launcher.exe", "xldr_knightonline_na.exe", "xldr_knightonline_na_loader_win32.exe",
         "knightonline.exe", "farmexus_st_loader.exe")


def log(msg):
    ts = time.strftime("%H:%M:%S") + ".%03d" % (int(time.time() * 1000) % 1000)
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def tasklist_map():
    out = sp.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace")
    names = {}
    for line in (out.stdout or "").splitlines():
        if line.strip().startswith('"'):
            parts = [p.strip('" ') for p in line.split('","')]
            if len(parts) > 1 and parts[1].isdigit():
                names[int(parts[1])] = parts[0]
    return names


def cim_for(names):
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.Name -match "
          "'Launcher|KnightOnLine|xldr|Farmex' } | ForEach-Object { "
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
                k, v = part.split("=", 1)
                d[k.strip()] = v.strip()
        rows.append(d)
    return rows


def windows_of(pid):
    import ctypes
    from ctypes import wintypes
    u = ctypes.WinDLL("user32", use_last_error=True)
    CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_void_p)
    rows = []

    def cb(hwnd, _l):
        wpid = wintypes.DWORD(0)
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
        if wpid.value != pid:
            return True
        title = ctypes.create_unicode_buffer(512)
        u.GetWindowTextW(hwnd, title, 512)
        cls = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(hwnd, cls, 256)
        rows.append((cls.value, title.value, bool(u.IsWindowVisible(hwnd))))
        return True

    u.EnumWindows(CB(cb), None)
    return rows


def main():
    log(f"zincir gozlemcisi basladi ({DURATION}s)")
    seen = set()
    win_seen = set()
    deadline = time.time() + DURATION
    while time.time() < deadline:
        names = tasklist_map()
        fresh = []
        for pid, nm in names.items():
            low = nm.lower()
            if any(low.startswith(w) for w in WATCH) and pid not in seen:
                seen.add(pid)
                fresh.append((pid, nm))
        if fresh:
            time.sleep(0.15)
            for d in cim_for(names):
                if any(d.get("NAME", "").lower().startswith(w) for w in WATCH):
                    log(f"SUREC PID={d.get('PID')} PPID={d.get('PPID')} NAME={d.get('NAME')} "
                        f"PATH={d.get('PATH')} CMD={d.get('CMD')!r}")
        for pid, nm in names.items():
            if not any(nm.lower().startswith(w) for w in WATCH):
                continue
            try:
                for cls, title, vis in windows_of(pid):
                    key = (pid, cls, title)
                    if key in win_seen:
                        continue
                    win_seen.add(key)
                    mark = "   <<<< AUTO UPGRADE" if "UPGRADE" in title.upper() else ""
                    log(f"PENCERE pid={pid}({nm}) cls={cls!r} title={title!r} vis={vis}{mark}")
            except Exception:
                pass
        time.sleep(0.05)
    log("bitti")


if __name__ == "__main__":
    main()
