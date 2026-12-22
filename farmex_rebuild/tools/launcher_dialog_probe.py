"""Resmi Launcher'in ' AUTO UPGRADE' penceresini ayrintili inceler:
- pencerenin cocuk kontrolleri (metin)
- TCP/HTTP baglantilari
- oyun dizininde degisen dosyalar
"""
import ctypes
import os
import pathlib
import subprocess as sp
import time
from ctypes import wintypes

LAUNCHER = r"C:\NTTGame\KnightOnlineEn\Launcher.exe"
GAME = r"C:\NTTGame\KnightOnlineEn"
u = ctypes.WinDLL("user32", use_last_error=True)
CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_void_p)


def snapshot():
    rows = []

    def cb(hwnd, _l):
        pid = wintypes.DWORD(0)
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        title = ctypes.create_unicode_buffer(512)
        u.GetWindowTextW(hwnd, title, 512)
        cls = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(hwnd, cls, 256)
        if "UPGRADE" in title.value.upper() or cls.value == "#32770":
            texts = []

            def ccb(ch, _l2):
                t = ctypes.create_unicode_buffer(512)
                u.GetWindowTextW(ch, t, 512)
                c = ctypes.create_unicode_buffer(256)
                u.GetClassNameW(ch, c, 256)
                if t.value:
                    texts.append((c.value, t.value))
                return True

            u.EnumChildWindows(hwnd, CB(ccb), None)
            rows.append((pid.value, cls.value, title.value, texts))
        return True

    u.EnumWindows(CB(cb), None)
    return rows


def netstat():
    out = sp.run(["netstat", "-ano"], capture_output=True, text=True, errors="replace")
    return [l.strip() for l in (out.stdout or "").splitlines()
            if "ESTABLISHED" in l or "SYN_SENT" in l]


def main():
    before = {p.name: p.stat().st_mtime for p in pathlib.Path(GAME).iterdir()}
    proc = sp.Popen([LAUNCHER], cwd=GAME)
    print(f"launcher pid={proc.pid}", flush=True)
    seen = set()
    for i in range(25):
        time.sleep(1)
        for pid, cls, title, texts in snapshot():
            if title in seen:
                continue
            seen.add(title)
            print(f"[{time.strftime('%H:%M:%S')}] pid={pid} cls={cls!r} title={title!r}",
                  flush=True)
            for ccls, t in texts:
                print(f"    child [{ccls}] {t!r}", flush=True)
        rows = netstat()
        interesting = [r for r in rows if "192.168.1.2" in r]
        if interesting and i % 5 == 0:
            print(f"  net: {interesting}", flush=True)
    print("\n--- degisen dosyalar ---", flush=True)
    for p in pathlib.Path(GAME).iterdir():
        st = p.stat()
        if before.get(p.name) != st.st_mtime:
            print(f"  {p.name} mtime={time.strftime('%H:%M:%S', time.localtime(st.st_mtime))}",
                  flush=True)
    proc.terminate()


if __name__ == "__main__":
    main()
