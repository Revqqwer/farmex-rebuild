"""Yeniden yapim akisi: resmi launcher -> KO -> kendi bot kodumuzun enjekte
edilmesi.

Akis:
1. Resmi launcher'i (oyun klasorundeki Launcher.exe) biz baslatiriz.
   Boylece:
     - KO'nun "launcher'dan baslatildim" kontrolu dogru yanit alir
       (bilet resmi launcher tarafindan saglanir),
     - biz launcher'in atasi (buyukbaba) oluruz; XIGNCODE korumasi
       ata zincirindeki sureclere yazma izni verir (22 Ara olcumu).
2. Resmi launcher KO'yu baslatinca, yeni KnightOnLine.exe olusur.
3. Bu KO'ya kendi bot gorselimizi (Salvatore/Damon) manuel-map ile
   esleriz ve Damon's kimlik/profil alanlarini yameriz.
4. Lisans oturumu kendi surecimizde acilir (damon_session), tip-120
   profil haritasi alinir ve profile uygulanir (damon_profile).

Modulle API:
    start_launcher()              -> (proc, log)
    wait_for_ko(timeout)          -> pid | None
    inject_bot(ko_pid, image)     -> uzak taban adresi
"""
import ctypes
import pathlib
import subprocess as sp
import time
from ctypes import wintypes

import manual_map as mm
import ko_bridge as kb

LAUNCHER = r"C:\NTTGame\KnightOnlineEn\Launcher.exe"
GAME_DIR = r"C:\NTTGame\KnightOnlineEn"
KO_EXE = r"C:\NTTGame\KnightOnlineEn\KnightOnLine.exe"


class _PE(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260)]


def _kernel():
    k = mm._kernel()
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    return k


def process_list():
    k = _kernel()
    snap = k.CreateToolhelp32Snapshot(2, 0)
    if not snap or snap == ctypes.c_void_p(-1).value:
        return []
    out = []
    try:
        e = _PE()
        e.dwSize = ctypes.sizeof(e)
        ok = k.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out.append((e.th32ProcessID, e.szExeFile, e.cntThreads,
                        e.th32ParentProcessID))
            ok = k.Process32NextW(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    return out


def start_launcher():
    """Resmi launcher'i baslatir (KO'yu o baslatacak)."""
    return sp.Popen([LAUNCHER], cwd=GAME_DIR)


def wait_for_ko(timeout=120.0, poll=0.05, known=None):
    """Yeni KnightOnLine.exe olusmasini bekler; pid doner."""
    known = set(known) if known else set()
    deadline = time.time() + timeout
    while time.time() < deadline:
        for pid, name, _threads, _ppid in process_list():
            if name.lower() == "knightonline.exe" and pid not in known:
                return pid
        time.sleep(poll)
    return None


def inject_salvatore(ko_pid, salvatore_path, kernel32_base=None):
    """KO'ya Salvatore goruntusunu esler ve pid globalini yamalar.

    Donen: uzak taban adresi.
    """
    image = pathlib.Path(salvatore_path).read_bytes()
    base = mm.manual_map(ko_pid, image, timeout_ms=20000,
                         kernel32_base=kernel32_base)
    mm.patch_remote_globals(ko_pid, base,
                            mm.salvatore_context_patches(ko_pid))
    return base
