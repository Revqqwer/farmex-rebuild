"""Tum sureclerin pencerelerini 200 ms ile izler; yeni pencereleri kaydeder.

Amac: basarili akista ' AUTO UPGRADE' penceresini KIM olusturuyor
(loader sureci mi, gomulu launcher in-process mi, ayri surec mi?)
ve KO dogdugunda hangi pencereler beliriyor.
"""
import os
import ctypes
import subprocess as sp
import sys
import time
from ctypes import wintypes

DURATION = float(sys.argv[1]) if len(sys.argv) > 1 else 240.0
LOG_PATH = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\win_watch.log")

u = ctypes.WinDLL("user32", use_last_error=True)
CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_void_p)


def log(msg):
    ts = time.strftime("%H:%M:%S") + ".%03d" % (int(time.time() * 1000) % 1000)
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def proc_names():
    out = sp.run(["tasklist", "/FO", "CSV", "/NH"],
                 capture_output=True, text=True, errors="replace")
    names = {}
    for line in (out.stdout or "").splitlines():
        if line.strip().startswith('"'):
            parts = [p.strip('" ') for p in line.split('","')]
            if len(parts) > 1 and parts[1].isdigit():
                names[int(parts[1])] = parts[0]
    return names


def windows():
    rows = []

    def cb(hwnd, _l):
        pid = wintypes.DWORD(0)
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        title = ctypes.create_unicode_buffer(512)
        u.GetWindowTextW(hwnd, title, 512)
        cls = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(hwnd, cls, 256)
        rows.append((hwnd, pid.value, cls.value, title.value,
                     bool(u.IsWindowVisible(hwnd))))
        return True

    u.EnumWindows(CB(cb), None)
    return rows


def main():
    seen = set()
    known_pids = set()
    log(f"pencere izleyici basladi ({DURATION}s)")
    deadline = time.time() + DURATION
    while time.time() < deadline:
        names = proc_names()
        for pid in names:
            if pid not in known_pids:
                known_pids.add(pid)
                log(f"yeni surec: pid={pid} name={names[pid]}")
        for hwnd, pid, cls, title, vis in windows():
            if hwnd in seen:
                continue
            seen.add(hwnd)
            if not title and not cls.startswith("Tfrm"):
                continue
            mark = ""
            if "UPGRADE" in title.upper():
                mark = "   <<<<<< AUTO UPGRADE PENCERESI"
            log(f"PENCERE pid={pid}({names.get(pid,'?')}) cls={cls!r} title={title!r} "
                f"visible={vis}{mark}")
        time.sleep(0.2)
    log("bitti")


if __name__ == "__main__":
    main()
