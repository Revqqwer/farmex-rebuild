"""Buyukbaba (launcher'in atasi) olarak KO'ya yazma testi."""
import ctypes
import sys
import time
from ctypes import wintypes

REPO = r"C:\Users\hakan\OneDrive\Masaüstü\farmex-rebuild-inceleme\farmex_rebuild"
sys.path.insert(0, REPO)
import manual_map as mm

k = mm._kernel()
k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE


class PE(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260)]


def main():
    snap = k.CreateToolhelp32Snapshot(2, 0)
    e = PE()
    e.dwSize = ctypes.sizeof(e)
    ok = k.Process32FirstW(snap, ctypes.byref(e))
    while ok:
        if e.szExeFile.lower() == "knightonline.exe":
            pid = e.th32ProcessID
            print(f"KO pid={pid} ppid={e.th32ParentProcessID} threads={e.cntThreads}",
                  flush=True)
            h = k.OpenProcess(0x1FFFFF, False, pid)
            if not h:
                print(f"  OpenProcess REDDEDILDI err={ctypes.get_last_error()}")
            else:
                addr = k.VirtualAllocEx(h, None, 0x1000, 0x3000, 0x40)
                if not addr:
                    print(f"  VirtualAllocEx REDDEDILDI err={ctypes.get_last_error()}")
                else:
                    mm._write(k, h, addr, b"GRANDPARENT-OK\x00")
                    print(f"  YAZMA BASARILI addr=0x{addr:x} okuma="
                          f"{mm._read(k, h, addr, 16)!r}")
                    k.VirtualFreeEx(h, ctypes.c_void_p(addr), 0, 0x8000)
                k.CloseHandle(h)
        ok = k.Process32NextW(snap, ctypes.byref(e))
    k.CloseHandle(snap)


if __name__ == "__main__":
    main()
