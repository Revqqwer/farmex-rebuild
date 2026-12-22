# KO'yu askida baslatip manual-map enjeksiyondan sonra devam ettiren
# baslatici. Tasarim Stephan 0x3c7f458/0x3c7f3a4 ile aynidir:
# CreateProcess(CREATE_SUSPENDED) -> enjekte -> ResumeThread.
# Calisan (korumali) surece harici VM islemi reddedildigi icin
# enjeksiyon yalniz askidaki surece yapilir.

import ctypes
import subprocess
import time
from ctypes import wintypes

import manual_map as mm

CREATE_SUSPENDED = 0x4
REFERENCE_EXE = r"C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe"


def build_command_line(exe_path, args=""):
    cmd = f'"{exe_path}"'
    if args:
        cmd += " " + args
    return cmd


def reference_kernel32_base():
    """Calisan bir WOW64 surecin kernel32 tabanini odunc alir.

    Askidaki surecin modul listesi henuz kurulmadigi icin taban buradan
    alinir; sistem DLL tabanlari ayni acilista ortaktir.
    """
    ref = subprocess.Popen(
        [REFERENCE_EXE, "-NoProfile", "-Command", "Start-Sleep -Seconds 120"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(2)
        k = mm._kernel()
        return mm.remote_module_base(k, ref.pid, "kernel32.dll")
    finally:
        try:
            ref.terminate()
        except Exception:
            pass


class _StartupInfo(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("lpReserved", wintypes.LPWSTR),
                ("lpDesktop", wintypes.LPWSTR), ("lpTitle", wintypes.LPWSTR),
                ("dwX", wintypes.DWORD), ("dwY", wintypes.DWORD),
                ("dwXSize", wintypes.DWORD), ("dwYSize", wintypes.DWORD),
                ("dwXCountChars", wintypes.DWORD), ("dwYCountChars", wintypes.DWORD),
                ("dwFillAttribute", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("wShowWindow", wintypes.WORD), ("cbReserved2", wintypes.WORD),
                ("lpReserved2", ctypes.POINTER(ctypes.c_ubyte)),
                ("hStdInput", wintypes.HANDLE), ("hStdOutput", wintypes.HANDLE),
                ("hStdError", wintypes.HANDLE)]


class _ProcessInformation(ctypes.Structure):
    _fields_ = [("hProcess", wintypes.HANDLE), ("hThread", wintypes.HANDLE),
                ("dwProcessId", wintypes.DWORD), ("dwThreadId", wintypes.DWORD)]


def _setup_create_process(k):
    k.CreateProcessW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_void_p,
                                 ctypes.c_void_p, wintypes.BOOL, wintypes.DWORD,
                                 ctypes.c_void_p, wintypes.LPCWSTR,
                                 ctypes.POINTER(_StartupInfo), ctypes.POINTER(_ProcessInformation)]
    k.CreateProcessW.restype = wintypes.BOOL
    k.ResumeThread.argtypes = [wintypes.HANDLE]
    k.ResumeThread.restype = wintypes.DWORD
    k.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]


class SuspendedProcess:
    def __init__(self, exe_path, cwd, args=""):
        self._k = mm._kernel()
        _setup_create_process(self._k)
        si = _StartupInfo()
        si.cb = ctypes.sizeof(si)
        self._pi = _ProcessInformation()
        cmdline = ctypes.create_unicode_buffer(build_command_line(exe_path, args))
        ok = self._k.CreateProcessW(exe_path, cmdline, None, None, False,
                                    CREATE_SUSPENDED, None, cwd,
                                    ctypes.byref(si), ctypes.byref(self._pi))
        if not ok:
            raise mm.ManualMapError(ctypes.get_last_error(), "CreateProcess basarisiz")
        self.pid = self._pi.dwProcessId
        self.handle = self._pi.hProcess
        self.thread_handle = self._pi.hThread

    def resume(self):
        return self._k.ResumeThread(self.thread_handle)

    def terminate(self, code=0):
        self._k.TerminateProcess(self.handle, code)

    def close(self):
        self._k.CloseHandle(self.thread_handle)
        self._k.CloseHandle(self.handle)

    def is_alive(self):
        h = self._k.OpenProcess(0x1000, False, self.pid)
        if h:
            self._k.CloseHandle(h)
            return True
        return False


def launch_and_inject(exe_path, cwd, image_bytes, args="", kernel32_base="auto"):
    """Askida baslat -> manual-map -> resume. (process, uzak_taban) doner."""
    process = SuspendedProcess(exe_path, cwd, args)
    try:
        base_hint = reference_kernel32_base() if kernel32_base == "auto" else kernel32_base
        remote_base = mm.manual_map(process.pid, image_bytes, kernel32_base=base_hint)
        process.resume()
        return process, remote_base
    except Exception:
        try:
            process.terminate(1)
            process.close()
        except Exception:
            pass
        raise


def launch_resume_first(exe_path, cwd, image_bytes, args="", delay=2.0,
                        kernel32_base="auto"):
    """Askida baslat -> resume -> bekle -> enjekte (canli gozlemli yol).

    Askida dogrudan enjeksiyon pencere olusumunu kilitledigi icin
    once surecin kendi baslangicini yapmasi beklenir.
    """
    import time as _time
    process = SuspendedProcess(exe_path, cwd, args)
    try:
        process.resume()
        _time.sleep(delay)
        base_hint = reference_kernel32_base() if kernel32_base == "auto" else kernel32_base
        remote_base = mm.manual_map(process.pid, image_bytes, kernel32_base=base_hint)
        return process, remote_base
    except Exception:
        try:
            process.terminate(1)
            process.close()
        except Exception:
            pass
        raise


def enumerate_windows(pid):
    """Surecin pencerelerini (hwnd, sinif, baslik, [alt metinler]) doner."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.EnumWindows.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.EnumChildWindows.argtypes = [wintypes.HWND, ctypes.c_void_p, ctypes.c_void_p]
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_void_p)
    found = []

    def _text(hwnd):
        buf = ctypes.create_unicode_buffer(512)
        user32.GetWindowTextW(hwnd, buf, 512)
        return buf.value

    def cb(hwnd, _lp):
        wpid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
        if wpid.value == pid:
            cls_buf = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, cls_buf, 256)
            child_texts = []

            def ccb(chwnd, _lp2):
                t = _text(chwnd)
                if t:
                    child_texts.append(t)
                return True

            user32.EnumChildWindows(hwnd, callback_type(ccb), None)
            found.append((hwnd, cls_buf.value, _text(hwnd), child_texts))
        return True

    user32.EnumWindows(callback_type(cb), None)
    return found


def dismiss_dialog(hwnd):
    """WM_COMMAND/IDOK gonderir (yalniz Salvatore diyalogu icin kullanilir)."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT,
                                    ctypes.c_void_p, ctypes.c_void_p]
    return bool(user32.PostMessageW(hwnd, 0x0111, 1, 0))


def run_salvatore_flow(exe_path, cwd, image_bytes, settings_source=None,
                       delay=2.0, observe_seconds=60, poll_interval=3.0,
                       on_snapshot=None):
    """Resume-first Salvatore akisi: ini kopyasi + enjeksiyon + dialog kapatma.

    on_snapshot(pencereler) her turda cagrilir; surec ayakta birakilir.
    Donus: (process, uzak_taban). Ayar dosyasi gecici kopyalanir ve
    is bitince silinir (salvatore_flow.settings_ini_copy).
    """
    import time as _time

    import salvatore_flow as sf

    ctx = sf.settings_ini_copy(settings_source, cwd) if settings_source else None
    if ctx is not None:
        ctx.__enter__()
    try:
        process, remote_base = launch_resume_first(
            exe_path, cwd, image_bytes, delay=delay)
        deadline = _time.time() + observe_seconds
        while _time.time() < deadline:
            windows = enumerate_windows(process.pid)
            if on_snapshot is not None:
                on_snapshot(windows)
            simplified = [(cls, title, texts) for _h, cls, title, texts in windows]
            for idx in sf.next_actions(simplified):
                dismiss_dialog(windows[idx][0])
            _time.sleep(poll_interval)
        return process, remote_base
    finally:
        if ctx is not None:
            ctx.__exit__(None, None, None)
