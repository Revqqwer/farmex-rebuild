"""Hangi ebeveyn adiyla KO 'NullParam' vermiyor?

Her aday icin: programi o adla kopyala, KO'yu baslat, 12 sn pencereleri
izle, NullParam var mi diye bak. Resmi Launcher.exe yedekte (geri yuklenir).
"""
import os
import ctypes
import pathlib
import shutil
import subprocess as sp
import sys
import time
from ctypes import wintypes

GAME = pathlib.Path(r"C:\NTTGame\KnightOnlineEn")
TARGET = GAME / "Launcher.exe"
BACKUP = pathlib.Path(r"C:\Temp\official_launcher_backup.exe")
GOPROBE = pathlib.Path(os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\goprobe"))

u = ctypes.WinDLL("user32", use_last_error=True)
CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_void_p)


def ko_pids():
    out = sp.run(["tasklist", "/FI", "IMAGENAME eq KnightOnLine.exe", "/FO", "CSV", "/NH"],
                 capture_output=True, text=True, errors="replace")
    pids = []
    for line in (out.stdout or "").splitlines():
        if line.strip().startswith('"'):
            parts = [p.strip('" ') for p in line.split('","')]
            if len(parts) > 1 and parts[1].isdigit():
                pids.append(int(parts[1]))
    return pids


def texts_of(pid):
    found = []

    def cb(hwnd, _l):
        wpid = wintypes.DWORD(0)
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
        if wpid.value != pid:
            return True

        def ccb(ch, _l2):
            t = ctypes.create_unicode_buffer(512)
            u.GetWindowTextW(ch, t, 512)
            if t.value:
                found.append(t.value)
            return True

        u.EnumChildWindows(hwnd, CB(ccb), None)
        return True

    u.EnumWindows(CB(cb), None)
    return found


def try_name(name, wait=14):
    path = GAME / name
    shutil.copy2(GOPROBE / "kolaunch.exe", path)
    p = sp.Popen([str(path)], cwd=str(GAME))
    known = set()
    deadline = time.time() + wait
    verdict = "KO OLUŞMADI"
    while time.time() < deadline:
        time.sleep(1)
        for pid in ko_pids():
            if pid in known:
                continue
            known.add(pid)
            time.sleep(4)
            texts = texts_of(pid)
            joined = " ".join(texts)
            verdict = ("NULLPARAM VAR" if "NullParam" in joined
                       else "BILLET GECTI (NullParam yok)")
            sp.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
            break
        if known:
            break
    try:
        p.terminate()
    except Exception:
        pass
    sp.run(["taskkill", "/IM", name, "/F"], capture_output=True)
    print(f"  {name:28} -> {verdict}", flush=True)
    return verdict


def main():
    if not BACKUP.exists():
        shutil.copy2(TARGET, BACKUP)
        print(f"resmi Launcher.exe yedeklendi: {BACKUP}")
    for name in ("Launcher.exe", "farmex_launcher.exe", "Launcher2.exe",
                 "xldr_KnightOnline_NA_loader_win32.exe"):
        try:
            try_name(name)
        except Exception as e:
            print(f"  {name}: HATA {e}")
    # resmi launcher'i geri koy
    if BACKUP.exists():
        shutil.copy2(BACKUP, TARGET)
        print(f"resmi Launcher.exe geri yuklendi ({TARGET.stat().st_size} bayt)")


if __name__ == "__main__":
    main()
