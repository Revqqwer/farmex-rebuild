"""Devre disi 'start' butonunu zorla etkinlestirip oyunu baslatmayi dener.

Girdi: Launcher.exe PID (veya 0 = otomatik bul).
"""
import ctypes
import subprocess as sp
import sys
import time
from ctypes import wintypes

u = ctypes.WinDLL("user32", use_last_error=True)
CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_void_p)
BM_CLICK = 0x00F5
u.EnableWindow.argtypes = [wintypes.HWND, wintypes.BOOL]
u.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                           wintypes.LPARAM]
u.GetDlgCtrlID.argtypes = [wintypes.HWND]
u.GetDlgCtrlID.restype = ctypes.c_int
u.IsWindowEnabled.argtypes = [wintypes.HWND]
u.IsWindowEnabled.restype = wintypes.BOOL


def find():
    out = []

    def cb(hwnd, _l):
        t = ctypes.create_unicode_buffer(512)
        u.GetWindowTextW(hwnd, t, 512)
        c = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(hwnd, c, 256)
        if "UPGRADE" in t.value.upper():
            btns = []

            def ccb(ch, _l2):
                bt = ctypes.create_unicode_buffer(128)
                u.GetWindowTextW(ch, bt, 128)
                bc = ctypes.create_unicode_buffer(64)
                u.GetClassNameW(ch, bc, 256 and 64)
                if bc.value == "Button":
                    btns.append((ch, bt.value, bool(u.IsWindowEnabled(ch))))
                return True

            u.EnumChildWindows(hwnd, CB(ccb), None)
            out.append((hwnd, t.value, btns))
        return True

    u.EnumWindows(CB(cb), None)
    return out


def main():
    for hwnd, title, btns in find():
        print(f"pencere {title!r}")
        for bh, btext, enabled in btns:
            print(f"   buton {btext!r} enabled={enabled} id={u.GetDlgCtrlID(bh)}")
            if btext.strip().lower() == "start":
                if not enabled:
                    u.EnableWindow(bh, True)
                    print(f"      -> EnableWindow TRUE, enabled={u.IsWindowEnabled(bh)}")
                u.SendMessageW(bh, BM_CLICK, 0, 0)
                print("      -> BM_CLICK gonderildi")
    for i in range(40):
        time.sleep(1)
        out = sp.run(["tasklist", "/FI", "IMAGENAME eq KnightOnLine.exe", "/FO", "CSV", "/NH"],
                     capture_output=True, text=True, errors="replace")
        if "KnightOnLine" in (out.stdout or ""):
            print(f"[t+{i+1}s] KO olustu!")
            for line in (out.stdout or "").splitlines():
                if line.strip():
                    print("   ", line.strip())
            return
    print("KO olusmadi")


if __name__ == "__main__":
    main()
