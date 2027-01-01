"""Koprunun surec tarama yolunu dogrular.

Hedef: 'KnightOnLine.exe' adli bir ping.exe kopyasi (kopru isimle
bulacak). Ata: baska bir ping.exe.
"""
import ctypes
import os
import shutil
import struct
import subprocess as sp
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
import manual_map as mm
import ko_bridge as kb

GOPROBE = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\goprobe")
FAKE = os.path.join(GOPROBE, "KnightOnLine.exe")
DUMP = r"C:\Temp\botrun\scan_agent.bin"
k = mm._kernel()


def main():
    if os.path.exists(FAKE):
        os.remove(FAKE)
    shutil.copy(r"C:\Windows\SysWOW64\ping.exe", FAKE)
    if os.path.exists(DUMP):
        os.remove(DUMP)

    target = sp.Popen([FAKE, "-n", "60", "127.0.0.1"], stdin=sp.DEVNULL,
                       stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    ancestor = sp.Popen([r"C:\Windows\SysWOW64\ping.exe", "-n", "60", "127.0.0.1"],
                        stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    time.sleep(1.2)
    print(f"hedef (sahte KO) pid={target.pid}, atas pid={ancestor.pid}")

    bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll",
                                "user32.dll", "win32u.dll"])
    api = kb.kernel32_api_addresses(bases)
    agent, _ = kb.build_profile_scan_agent([0x00401000 + i * 16 for i in range(8)],
                                           DUMP, api)
    blob = kb.build_bridge_blob(api, agent)

    h = k.OpenProcess(0x1FFFFF, False, ancestor.pid)
    base = k.VirtualAllocEx(h, None, len(blob) + 0x1000, 0x3000, 0x40)
    mm._write(k, h, base, blob)
    kb.run_code_at(ancestor.pid, base)
    print(f"kopru calistirildi (base={base:#x}) - tarama yolu")

    for i in range(12):
        time.sleep(0.5)
        try:
            res = mm._read(k, h, base + kb.BRIDGE_RESULT_OFF, 24)
            pid_s, written, thread, hproc, remote = struct.unpack("<IIIII", res[:20])
        except Exception:
            pid_s = written = thread = hproc = remote = None
        exists = os.path.exists(DUMP)
        print(f"  t+{i*0.5:.1f}s pid={pid_s} h=0x{(hproc or 0):x} "
              f"remote=0x{(remote or 0):x} yazilan={written} "
              f"thread=0x{(thread or 0):x} dump={exists}")
        if exists:
            print(f"  AJAN CIKTI: {os.path.getsize(DUMP)} bayt")
            break
    k.CloseHandle(h)
    for p in (target, ancestor):
        try:
            p.terminate()
        except Exception:
            pass


if __name__ == "__main__":
    main()
