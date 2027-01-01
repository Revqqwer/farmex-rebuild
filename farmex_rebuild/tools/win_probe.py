"""Farmex loader (veya resmi launcher) acilirken pencerelerini dinle.

Amaç: ' AUTO UPGRADE' penceresini KIM olusturuyor? (bot loader mi,
resmi launcher mi?)
"""
import os
import ctypes
import subprocess as sp
import sys
import time
from ctypes import wintypes

TARGET = sys.argv[1]
LOG_PATH = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\win_probe.log")

u = ctypes.WinDLL("user32", use_last_error=True)
CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_void_p)


def log(msg):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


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
    before = {w[0] for w in windows()}
    proc = sp.Popen([TARGET])
    log(f"baslatildi: {TARGET} pid={proc.pid}")
    seen = set()
    for _ in range(20):
        time.sleep(1)
        for hwnd, pid, cls, title, vis in windows():
            if hwnd in before:
                continue
            key = (pid, cls, title)
            if key in seen:
                continue
            seen.add(key)
            mark = "  <<< AUTO UPGRADE" if "UPGRADE" in title.upper() else ""
            log(f"WIN pid={pid} cls={cls!r} title={title!r} visible={vis}{mark}")
    log("kapatiliyor")
    try:
        proc.terminate()
    except Exception:
        pass
    log("bitti")


if __name__ == "__main__":
    main()
