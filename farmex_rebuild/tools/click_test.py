"""Launcher icine tiklama shellcode'u enjekte edip oyunu baslatmayi dener.

1. Calisan Launcher.exe'yi bul (pencere ' AUTO UPGRADE').
2. 'start' butonunun HWND'sini al.
3. Shellcode'u launcher'in icine enjekte et: EnableWindow(btn, TRUE) +
   SendMessageW(btn, BM_CLICK).
4. Butonun etkinlesmesini ve KO'nun dogmasini izle.
"""
import ctypes
import subprocess as sp
import sys
import time
from ctypes import wintypes

REPO = r"C:\Users\hakan\OneDrive\Masaüstü\farmex-rebuild-inceleme\farmex_rebuild"
sys.path.insert(0, REPO)

import manual_map as mm
import ko_bridge as kb

u = ctypes.WinDLL("user32", use_last_error=True)
CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_void_p)
u.IsWindowEnabled.argtypes = [wintypes.HWND]
u.IsWindowEnabled.restype = wintypes.BOOL
USER32_BASE = 0x75290000


def find_launcher():
    out = []

    def cb(hwnd, _l):
        pid = wintypes.DWORD(0)
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        t = ctypes.create_unicode_buffer(512)
        u.GetWindowTextW(hwnd, t, 512)
        c = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(hwnd, c, 256)
        if "UPGRADE" in t.value.upper():
            btn = None

            def ccb(ch, _l2):
                bt = ctypes.create_unicode_buffer(128)
                u.GetWindowTextW(ch, bt, 128)
                bc = ctypes.create_unicode_buffer(64)
                u.GetClassNameW(ch, bc, 64)
                if bc.value == "Button" and bt.value.strip().lower() == "start":
                    nonlocal btn
                    btn = ch
                return True

            u.EnumChildWindows(hwnd, CB(ccb), None)
            out.append((pid.value, hwnd, t.value, btn))
        return True

    u.EnumWindows(CB(cb), None)
    return out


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


def main():
    before = set(ko_pids())
    print(f"mevcut KO: {before}")
    found = find_launcher()
    if not found:
        print("' AUTO UPGRADE' penceresi bulunamadi (launcher calisiyor mu?)")
        return
    for pid, hwnd, title, btn in found:
        print(f"launcher pid={pid} pencere=0x{hwnd:x} {title!r} "
              f"btn={'yok' if not btn else hex(btn)}")
        if not btn:
            continue
        print(f"   buton enabled(once)={bool(u.IsWindowEnabled(btn))}")
        api = kb.user32_api_addresses(USER32_BASE)
        code = kb.build_click_shellcode(btn, api)
        print(f"   shellcode {len(code)} bayt enjekte ediliyor...")
        try:
            kb.run_code_in_process(pid, code)
            print("   enjekte edildi")
        except Exception as e:
            print(f"   HATA: {type(e).__name__}: {e}")
            continue
        time.sleep(1.0)
        print(f"   buton enabled(sonra)={bool(u.IsWindowEnabled(btn))}")
        for i in range(45):
            time.sleep(1)
            now = set(ko_pids())
            new = now - before
            if new:
                print(f"   [t+{i+1}s] YENI KO: {new}")
                break
        else:
            print("   KO dogmadi")


if __name__ == "__main__":
    main()
