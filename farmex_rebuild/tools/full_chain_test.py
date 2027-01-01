"""TAM MIMARI TESTI:
1. Resmi Launcher.exe'yi biz baslatiyoruz.
2. Onun ' AUTO UPGRADE' penceresindeki 'start' butonuna basiyoruz.
3. KO dogunca (biz buyukbaba oluyoruz) bellek yazma testi yapiyoruz.

Bu, yeniden yapimin butun zincirini dogrular:
   Launcher (bizim cocugumuz) -> KO (launcher'in cocugu)
   biz = buyukbaba -> koruma bize izin vermeli
"""
import ctypes
import os
import subprocess as sp
import sys
import time
from ctypes import wintypes

LOG = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\full_chain.log")
LAUNCHER = r"C:\NTTGame\KnightOnlineEn\Launcher.exe"
GAME = r"C:\NTTGame\KnightOnlineEn"

u = ctypes.WinDLL("user32", use_last_error=True)
CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_void_p)
BM_CLICK = 0x00F5
WM_COMMAND = 0x0111
u.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                           wintypes.LPARAM]
u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                           wintypes.LPARAM]
u.GetDlgCtrlID.argtypes = [wintypes.HWND]
u.GetDlgCtrlID.restype = ctypes.c_int


def log(msg):
    ts = time.strftime("%H:%M:%S") + ".%03d" % (int(time.time() * 1000) % 1000)
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def elevate():
    if ctypes.windll.shell32.IsUserAnAdmin():
        return False
    params = " ".join(f'"{a}"' for a in [os.path.abspath(__file__)] + sys.argv[1:])
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
    return rc > 32


if elevate():
    raise SystemExit(0)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import manual_map as mm

k = mm._kernel()
k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE


class PE(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", wintypes.LONG),
                ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)]


def proc_list():
    snap = k.CreateToolhelp32Snapshot(2, 0)
    if not snap or snap == ctypes.c_void_p(-1).value:
        return []
    out = []
    try:
        e = PE()
        e.dwSize = ctypes.sizeof(e)
        ok = k.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out.append((e.th32ProcessID, e.szExeFile, e.cntThreads,
                        e.th32ParentProcessID))
            ok = k.Process32NextW(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    return out


def find_upgrade_window():
    """' AUTO UPGRADE' penceresini, 'start' butonunu ve durum metnini bulur."""
    found = []

    def cb(hwnd, _l):
        title = ctypes.create_unicode_buffer(512)
        u.GetWindowTextW(hwnd, title, 512)
        cls = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(hwnd, cls, 256)
        if "UPGRADE" in title.value.upper():
            btn = None
            statics = []

            def ccb(ch, _l2):
                t = ctypes.create_unicode_buffer(256)
                u.GetWindowTextW(ch, t, 256)
                c = ctypes.create_unicode_buffer(64)
                u.GetClassNameW(ch, c, 64)
                if c.value == "Button" and t.value.strip().lower() == "start":
                    nonlocal btn
                    btn = ch
                elif c.value == "Static" and t.value.strip():
                    statics.append(t.value)
                return True

            u.EnumChildWindows(hwnd, CB(ccb), None)
            enabled = bool(u.IsWindowEnabled(btn)) if btn else False
            found.append((hwnd, title.value, btn, enabled, statics))
        return True

    u.EnumWindows(CB(cb), None)
    return found


def try_write(pid):
    h = k.OpenProcess(0x1FFFFF, False, pid)
    if not h:
        return False, f"OpenProcess err={ctypes.get_last_error()}"
    try:
        addr = k.VirtualAllocEx(h, None, 0x1000, 0x3000, 0x40)
        if not addr:
            return False, f"VirtualAllocEx err={ctypes.get_last_error()}"
        try:
            mm._write(k, h, addr, b"FULL-CHAIN-OK\x00")
            back = mm._read(k, h, addr, 14)
            return back.startswith(b"FULL-CHAIN-OK"), f"alloc=0x{addr:x}"
        finally:
            k.VirtualFreeEx(h, ctypes.c_void_p(addr), 0, 0x8000)
    finally:
        k.CloseHandle(h)


def main():
    log("=== TAM MIMARI TESTI ===")
    proc = sp.Popen([LAUNCHER], cwd=GAME)
    log(f"launcher baslatildi pid={proc.pid}")
    known = {p[0] for p in proc_list()}
    last_click = 0.0
    last_status = None
    deadline = time.time() + 180
    while time.time() < deadline:
        # 'start' butonunu etkinse ve 2 sn'de bir tikla
        for hwnd, title, btn, enabled, statics in find_upgrade_window():
            status = (enabled, statics[0] if statics else "")
            if status != last_status:
                log(f"pencere {title!r} start_enabled={enabled} durum={status[1]!r}")
                last_status = status
            if btn and enabled and (time.time() - last_click) > 2.0:
                cid = u.GetDlgCtrlID(btn)
                u.SendMessageW(btn, BM_CLICK, 0, 0)
                log(f"    'start' tiklandi (id={cid})")
                last_click = time.time()
        # KO dogdu mu?
        for pid, name, nthreads, ppid in proc_list():
            if pid in known:
                continue
            known.add(pid)
            log(f"YENI SUREC pid={pid} name={name} threads={nthreads} ppid={ppid}")
            if name.lower() == "knightonline.exe":
                for attempt in range(8):
                    ok, detail = try_write(pid)
                    log(f"    KO koruma denemesi {attempt}: {'OK' if ok else 'FAIL'} {detail}")
                    if ok:
                        log("    -> BUYUKBABA YAZMASI BASARILI: tam mimari dogrulandi")
                        break
                    time.sleep(0.5)
        time.sleep(0.05)
    log("bitti")


if __name__ == "__main__":
    main()
