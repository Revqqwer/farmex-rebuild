"""Bilet testi: kendimiz baslattigimiz KO'da NullParam diyalogu olusuyor mu?

kolaunch.exe (Go, 32-bit) KO'yu normal baslatir; biz pencereleri 60 sn
izleyip 'Please execute ... (NullParam)' diyalogunu arariz.
"""
import os
import ctypes
import subprocess as sp
import time
from ctypes import wintypes

u = ctypes.WinDLL("user32", use_last_error=True)
CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_void_p)
PROBE = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\goprobe\kolaunch.exe")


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
    p = sp.Popen([PROBE])
    print(f"kolaunch pid={p.pid}", flush=True)
    seen_pids = set()
    deadline = time.time() + 70
    while time.time() < deadline:
        for pid in ko_pids():
            if pid in seen_pids:
                continue
            seen_pids.add(pid)
            print(f"[{time.strftime('%H:%M:%S')}] KO pid={pid}", flush=True)
        for pid in list(seen_pids):
            rows = windows_of(pid)
            for cls, title, texts in rows:
                joined = " | ".join(texts)
                if "NullParam" in joined or "Please execute" in joined:
                    print(f"  !!! BILET HATASI (pid={pid}) cls={cls!r} "
                          f"title={title!r} texts={texts}", flush=True)
                elif title or texts:
                    print(f"  pencereler (pid={pid}) cls={cls!r} title={title!r} "
                          f"texts={texts}", flush=True)
        time.sleep(1.0)
    for pid in seen_pids:
        sp.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
    try:
        p.terminate()
    except Exception:
        pass
    print("bitti", flush=True)


if __name__ == "__main__":
    main()
