"""XIGNCODE yukleyicisini dogrudan baslatma testi.

Resmi launcher'in yaptigini biz yapiyoruz:
  xldr_KnightOnline_NA_loader_win32.exe <KO yolu>
Ek olarak ' AUTO UPGRADE' penceresi (sinif #32770) yaratiliyor
(launcher'in yaptigi gibi).

Sonuc: KO olusuyor mu? Kurulduktan sonra KO'ya yazma yapabiliyor muyuz?
"""
import ctypes
import pathlib
import struct
import subprocess as sp
import sys
import time
from ctypes import wintypes

REPO = r"C:\Users\hakan\OneDrive\Masaüstü\farmex-rebuild-inceleme\farmex_rebuild"
sys.path.insert(0, REPO)
import manual_map as mm

GAME = r"C:\NTTGame\KnightOnlineEn"
XLDR = GAME + r"\XIGNCODE\xldr_KnightOnline_NA_loader_win32.exe"
KO = GAME + r"\KnightOnLine.exe"

u = ctypes.WinDLL("user32", use_last_error=True)
WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_long, wintypes.HWND, wintypes.UINT,
                              ctypes.c_size_t, ctypes.c_ssize_t)
u.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, ctypes.c_size_t,
                              ctypes.c_ssize_t]
u.DefWindowProcW.restype = ctypes.c_long


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HICON),
                ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HANDLE),
                ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]


def make_window(title):
    def wndproc(h, m, w, l):
        return u.DefWindowProcW(h, m, w, l)
    wc = WNDCLASSW()
    wc.lpfnWndProc = WNDPROC(wndproc)
    wc.hInstance = ctypes.WinDLL("kernel32").GetModuleHandleW(None)
    wc.lpszClassName = "#32770"
    u.RegisterClassW(ctypes.byref(wc))
    hwnd = u.CreateWindowExW(0x00000080, "#32770", title, 0x10000000,
                             0, 0, 100, 60, None, None, wc.hInstance, None)
    print(f"' AUTO UPGRADE' penceresi: hwnd=0x{hwnd:x}")
    return hwnd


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
    print("XIGNCODE yukleyicisi dogrudan baslatiliyor...")
    hwnd = make_window(" AUTO UPGRADE")
    proc = sp.Popen([XLDR, KO], cwd=GAME)
    print(f"yukleyici pid={proc.pid}")
    known = set()
    for i in range(60):
        time.sleep(1)
        for pid in ko_pids():
            if pid in known:
                continue
            known.add(pid)
            print(f"[t+{i+1}s] KO olustu pid={pid}")
            time.sleep(1)
            h = mm._kernel().OpenProcess(0x1FFFFF, False, pid)
            if h:
                addr = mm._kernel().VirtualAllocEx(h, None, 0x1000, 0x3000, 0x40)
                print(f"  yazma denemesi: {'OK' if addr else 'RED (err=%d)' % ctypes.get_last_error()}")
                if addr:
                    mm._kernel().WriteProcessMemory(h, addr, b"XLDR-OK\x00", 8, None)
                    back = mm._kernel().ReadProcessMemory(h, addr, 8, None)
                    print(f"  okuma: {back!r}")
                mm._kernel().CloseHandle(h)
            return
    print("60 sn icinde KO olusmadi")
    try:
        proc.terminate()
    except Exception:
        pass


if __name__ == "__main__":
    main()
