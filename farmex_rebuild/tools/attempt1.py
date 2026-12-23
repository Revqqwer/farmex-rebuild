"""DENEME 1: ' AUTO UPGRADE' penceresi GORUNUR yaratilir, sonra KO dogrudan
baslatilir -> NullParam geciliyor mu?

Resmi launcher olcumleri: pencere sinifi #32770, basligi ' AUTO UPGRADE',
visible=True. Bizim onceki sahte penceremiz GORUNMEZDI (WS_EX_TOOLWINDOW).
"""
import ctypes
import struct
import subprocess as sp
import sys
import time
from ctypes import wintypes

GAME = r"C:\NTTGame\KnightOnlineEn"
KO = GAME + r"\KnightOnLine.exe"
u = ctypes.WinDLL("user32", use_last_error=True)
WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_long, wintypes.HWND, wintypes.UINT,
                              ctypes.c_size_t, ctypes.c_ssize_t)
u.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, ctypes.c_size_t,
                              ctypes.c_ssize_t]
u.DefWindowProcW.restype = ctypes.c_long
CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_void_p)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HICON),
                ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HANDLE),
                ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]


def make_visible_window():
    def wndproc(h, m, w, l):
        return u.DefWindowProcW(h, m, w, l)
    wc = WNDCLASSW()
    wc.style = 0x80CF0000          # resmi launcher benzeri: WS_VISIBLE|WS_CAPTION...
    wc.lpfnWndProc = WNDPROC(wndproc)
    wc.hInstance = ctypes.WinDLL("kernel32").GetModuleHandleW(None)
    wc.lpszClassName = "#32770"
    u.RegisterClassW(ctypes.byref(wc))
    # WS_VISIBLE (0x10000000) + WS_POPUP(0x80000000) + WS_CAPTION(0x00C00000)
    hwnd = u.CreateWindowExW(0, "#32770", " AUTO UPGRADE",
                             0x00C00000 | 0x80000000 | 0x10000000,
                             100, 100, 300, 120, None, None,
                             ctypes.c_void_p(wc.hInstance & 0xFFFFFFFF), None)
    u.ShowWindow(hwnd, 5)   # SW_SHOW
    u.UpdateWindow(hwnd)
    print(f"pencere: hwnd=0x{hwnd:x} visible={bool(u.IsWindowVisible(hwnd))}",
          flush=True)
    return hwnd


def child_texts(pid):
    found = []

    def cb(h, _l):
        wpid = wintypes.DWORD(0)
        u.GetWindowThreadProcessId(h, ctypes.byref(wpid))
        if wpid.value != pid:
            return True

        def ccb(ch, _l2):
            t = ctypes.create_unicode_buffer(512)
            u.GetWindowTextW(ch, t, 512)
            if t.value:
                found.append(t.value)
            return True

        u.EnumChildWindows(h, CB(ccb), None)
        return True

    u.EnumWindows(CB(cb), None)
    return found


def main():
    hwnd = make_visible_window()
    print("KO dogrudan baslatiliyor (komut satiri bos)...")
    # cmdline bos: lpApplicationName=KO, lpCommandLine=NULL
    import ctypes as c
    k32 = c.WinDLL("kernel32", use_last_error=True)
    k32.CreateProcessW.argtypes = [wintypes.LPCWSTR, wintypes.LPVOID,
                                   c.c_void_p, c.c_void_p, wintypes.BOOL,
                                   wintypes.DWORD, c.c_void_p, wintypes.LPCWSTR,
                                   c.c_void_p, c.c_void_p]
    k32.CreateProcessW.restype = wintypes.BOOL

    class SI(c.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("r1", c.c_void_p), ("r2", c.c_void_p),
                    ("r3", c.c_void_p), ("dwX", wintypes.DWORD),
                    ("dwY", wintypes.DWORD), ("dwXSize", wintypes.DWORD),
                    ("dwYSize", wintypes.DWORD), ("dwXC", wintypes.DWORD),
                    ("dwYC", wintypes.DWORD), ("dwFill", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD), ("wShow", wintypes.WORD),
                    ("cbR2", wintypes.WORD), ("r4", c.c_void_p),
                    ("hIn", wintypes.HANDLE), ("hOut", wintypes.HANDLE),
                    ("hErr", wintypes.HANDLE)]

    class PI(c.Structure):
        _fields_ = [("hProcess", wintypes.HANDLE), ("hThread", wintypes.HANDLE),
                    ("dwProcessId", wintypes.DWORD), ("dwThreadId", wintypes.DWORD)]

    si = SI(); si.cb = c.sizeof(si)
    pi = PI()
    ok = k32.CreateProcessW(KO, None, None, None, False, 0, None, GAME,
                             c.byref(si), c.byref(pi))
    if not ok:
        print("CreateProcess basarisiz", c.get_last_error())
        return
    pid = pi.dwProcessId
    print(f"KO pid={pid}")
    for i in range(40):
        time.sleep(1)
        texts = child_texts(pid)
        joined = " ".join(texts)
        if "NullParam" in joined:
            print(f"[t+{i+1}s] NULLPARAM VAR: {texts[:4]}")
            break
        if i % 5 == 0:
            print(f"[t+{i+1}s] pencereler: {[t for t in texts if t][:4]}")
    else:
        print("NullParam gorulmedi -> BILET GECTI")


if __name__ == "__main__":
    main()
