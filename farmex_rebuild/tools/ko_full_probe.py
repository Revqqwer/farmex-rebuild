"""Tek seferlik canli probu (kendini yukseksege kaldirir).

Ne yapar:
1. Yonetici yetkisiyle kendini yeniden baslatir (UAC).
2. Surec listesini 5 ms ile tarar; yeni KnightOnLine.exe dogusunda
   0/30/120/400/1200/3000 ms anlarinda harici yazma (marker) dener.
3. Ilk basarili yazmada: kendi Salvatore goruntumuzu (C:\\Temp\\farmex_decrypted\\
   Salvatore.bin) gercekten eslendirir + pid yamasini yazar.
4. Tum pencere/surec/TCP akisini tek log dosyasina yazar.

Kullanim: tekrar calistirilir; UAC onayindan sonra Farmex Bot > Oyunu Baslat.
Dosya: %USERPROFILE%\\AppData\\Local\\Temp\\opencode\\ko_full_probe.log
"""
import ctypes
import os
import pathlib
import struct
import subprocess as sp
import sys
import time
from ctypes import wintypes

SELF = os.path.abspath(__file__)
LOG = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\ko_full_probe.log")
DURATION = float(sys.argv[1]) if len(sys.argv) > 1 else 900.0
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SALVATORE = r"C:\Temp\farmex_decrypted\Salvatore.bin"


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
    params = subprocess.list2cmdline([SELF] + sys.argv[1:])
    try:
        # 33 = SW_SHOWNORMAL
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable,
                                                  f'"{SELF}" {params}', None, 1)
        return rc > 32
    except Exception as e:
        log(f"yukseltme hatasi: {e}")
        return False


if os.name != "nt":
    raise SystemExit("windows only")

if elevate():
    raise SystemExit(0)

sys.path.insert(0, REPO)
import manual_map as mm

k = mm._kernel()
k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
k.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
k.GetExitCodeProcess.restype = wintypes.BOOL
k.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                         wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]

u = ctypes.WinDLL("user32", use_last_error=True)
CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_void_p)


class PE(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", wintypes.LONG),
                ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)]


def ko_list():
    snap = k.CreateToolhelp32Snapshot(2, 0)
    if not snap or snap == ctypes.c_void_p(-1).value:
        return []
    out = []
    try:
        e = PE()
        e.dwSize = ctypes.sizeof(e)
        ok = k.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if e.szExeFile.lower() == "knightonline.exe":
                out.append((e.th32ProcessID, e.cntThreads, e.th32ParentProcessID))
            ok = k.Process32NextW(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    return out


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
        rows.append((cls.value, title.value, bool(u.IsWindowVisible(hwnd))))
        return True

    u.EnumWindows(CB(cb), None)
    return rows


def try_marker(pid):
    """Harici yazma denemesi; (ok, detay) doner."""
    h = k.OpenProcess(0x1FFFFF, False, pid)
    if not h:
        return False, f"OpenProcess err={ctypes.get_last_error()}"
    try:
        addr = k.VirtualAllocEx(h, None, 0x1000, 0x3000, 0x40)
        if not addr:
            return False, f"VirtualAllocEx err={ctypes.get_last_error()}"
        try:
            mm._write(k, h, addr, b"FARMEX-PROBE-OK\x00")
            back = mm._read(k, h, addr, 16)
            return back.startswith(b"FARMEX-PROBE-OK"), f"alloc=0x{addr:x} rb={back[:15]!r}"
        finally:
            k.VirtualFreeEx(h, ctypes.c_void_p(addr), 0, 0x8000)
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"
    finally:
        k.CloseHandle(h)


def kernel32_reference():
    ref = sp.Popen([r"C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe",
                    "-NoProfile", "-Command", "Start-Sleep -Seconds 90"],
                   stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    time.sleep(1.5)
    try:
        return mm.remote_module_base(k, ref.pid, "kernel32.dll")
    except Exception:
        return None
    finally:
        ref.terminate()


def do_full_inject(pid, k32_base):
    log(f"    -> Salvatore eslemesi deneniyor (pid={pid})")
    try:
        image = pathlib.Path(SALVATORE).read_bytes()
        base = mm.manual_map(pid, image, timeout_ms=15000, kernel32_base=k32_base)
        log(f"    -> Salvatore ESLETLDI base=0x{base:x}")
        mm.patch_remote_globals(pid, base, mm.salvatore_context_patches(pid))
        log("    -> pid yamasi yazildi (RVA 0x17844)")
        return base
    except Exception as e:
        import traceback
        log(f"    -> Salvatore esleme HATASI: {type(e).__name__}: {e}")
        log(traceback.format_exc())
        return None


def main():
    log(f"=== probu basladi (sure={DURATION}s) ===")
    k32_base = kernel32_reference()
    log(f"referans kernel32 base=0x{k32_base:x}" if k32_base else "kernel32 referansi ALINAMADI")
    known = {p[0] for p in ko_list()}
    log(f"mevcut KO pid'leri: {known}")
    deadline = time.time() + DURATION
    injected = set()
    last_state = {}
    stop_flag = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\probe_stop.flag")
    while time.time() < deadline:
        if os.path.exists(stop_flag):
            log("durdurma bayragi bulundu, cikiliyor")
            break
        for pid, nthreads, ppid in ko_list():
            if pid in known:
                continue
            known.add(pid)
            log(f"YENI KO pid={pid} threads={nthreads} ppid={ppid}")
            for delay_ms in (0, 30, 120, 400, 1200, 3000):
                if delay_ms:
                    time.sleep(delay_ms / 1000.0)
                code = wintypes.DWORD(0)
                h = k.OpenProcess(0x1000, False, pid)
                alive = False
                if h:
                    k.GetExitCodeProcess(h, ctypes.byref(code))
                    alive = code.value == 259
                    k.CloseHandle(h)
                if not alive:
                    log(f"    t+{delay_ms}ms KO yasamiyor (exit={code.value})")
                    break
                ok, detail = try_marker(pid)
                log(f"    t+{delay_ms:>4}ms marker={'OK ' if ok else 'FAIL'} {detail}")
                if ok:
                    do_full_inject(pid, k32_base)
                    injected.add(pid)
                    break
        # pencere/TCP durumu (sadece degisimde yaz)
        for pid in list(known):
            h = k.OpenProcess(0x1000, False, pid)
            if not h:
                continue
            code = wintypes.DWORD(0)
            k.GetExitCodeProcess(h, ctypes.byref(code))
            buf = ctypes.create_unicode_buffer(1024)
            sz = wintypes.DWORD(1024)
            k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(sz))
            k.CloseHandle(h)
            wins = windows_of(pid)
            marker = "".join(c[0] for c in wins if c[0].startswith("Tfrm"))
            state = (code.value, marker)
            if last_state.get(pid) != state:
                last_state[pid] = state
                log(f"pid={pid} image={buf.value!r} exit={code.value} "
                    f"damonFormlari={marker!r} pencereler={len(wins)}")
        time.sleep(0.01)
    log("=== probu bitti ===")


if __name__ == "__main__":
    main()
