"""Hipotez testi: KO'nun "NullParam" kontrolu ebeveynin adina mi bakıyor?

- Resmi Launcher.exe yedeklenir.
- Go test programimiz oyun klasörüne 'Launcher.exe' adiyla kopyalanir.
- Program KO'yu kendisi baslatir.
- Sonuc: NullParam diyalogu var mi? KO'ya yazma yapabiliyor muyuz?
"""
import ctypes
import os
import pathlib
import shutil
import subprocess as sp
import sys
import time
from ctypes import wintypes

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
import manual_map as mm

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


def windows_of(pid):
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
        texts = []

        def ccb(ch, _l2):
            t = ctypes.create_unicode_buffer(512)
            u.GetWindowTextW(ch, t, 512)
            if t.value:
                texts.append(t.value)
            return True

        u.EnumChildWindows(hwnd, CB(ccb), None)
        rows.append((cls.value, title.value, texts))
        return True

    u.EnumWindows(CB(cb), None)
    return rows


def main():
    if not BACKUP.exists():
        shutil.copy2(TARGET, BACKUP)
        print(f"yedeklendi: {BACKUP}")
    else:
        print(f"yedek zaten var: {BACKUP}")
    shutil.copy2(GOPROBE / "kolaunch.exe", TARGET)
    print(f"test programi {TARGET} olarak kopyalandi "
          f"({TARGET.stat().st_size} bayt)")
    print("calistiriliyor...")
    p = sp.Popen([str(TARGET)], cwd=str(GAME))
    known = set()
    for i in range(45):
        time.sleep(1)
        for pid in ko_pids():
            if pid in known:
                continue
            known.add(pid)
            print(f"[t+{i+1}s] KO pid={pid}")
            time.sleep(2)
            rows = windows_of(pid)
            for cls, title, texts in rows:
                joined = " | ".join(texts)
                flag = "NULLPARAM!" if "NullParam" in joined else ""
                print(f"   cls={cls!r} title={title!r} {flag}")
            k = mm._kernel()
            h = k.OpenProcess(0x1FFFFF, False, pid)
            if h:
                addr = k.VirtualAllocEx(h, None, 0x1000, 0x3000, 0x40)
                err = ctypes.get_last_error()
                print(f"   yazma denemesi: "
                      f"{'OK' if addr else 'RED (err=%d)' % err}")
                k.CloseHandle(h)
            return
    print("KO olusmadi")
    try:
        p.terminate()
    except Exception:
        pass


if __name__ == "__main__":
    main()
