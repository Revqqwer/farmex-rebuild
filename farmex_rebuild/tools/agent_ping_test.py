"""Ajanı dogrudan native bir 32-bit hedefe enjekte eder (izole test)."""
import ctypes
import os
import subprocess as sp
import sys
import time
from ctypes import wintypes

REPO = r"C:\Users\hakan\OneDrive\Masaüstü\farmex-rebuild-inceleme\farmex_rebuild"
sys.path.insert(0, REPO)
import manual_map as mm
import ko_bridge as kb

DUMP = r"C:\Temp\botrun\agent_ping.bin"
STATUS = r"C:\Temp\botrun\agent_ping_status.txt"
k = mm._kernel()


def main():
    for f in (DUMP, STATUS):
        if os.path.exists(f):
            os.remove(f)
    target = sp.Popen([r"C:\Windows\SysWOW64\ping.exe", "-n", "60", "127.0.0.1"],
                      stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    time.sleep(1.2)
    print(f"hedef pid={target.pid}")

    bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll",
                                "user32.dll", "win32u.dll"])
    api = kb.kernel32_api_addresses(bases)
    agent, off = kb.build_dump_agent(0, 0x20000, DUMP, api)
    print(f"ajan {len(agent)} bayt (yol ofseti {off})")

    h = k.OpenProcess(0x1FFFFF, False, target.pid)
    if not h:
        print("OpenProcess basarisiz")
        return
    addr = k.VirtualAllocEx(h, None, 0x10000, 0x3000, 0x40)
    print(f"alan=0x{addr:x}")
    mm._write(k, h, addr, agent)
    kb.run_code_at(target.pid, addr)
    print("ajan enjekte edildi")
    for i in range(8):
        time.sleep(1)
        if os.path.exists(DUMP):
            print(f"  t+{i+1}s AJAN CIKTI: {os.path.getsize(DUMP)} bayt")
            break
    else:
        print("  ajan cikti yok")
    k.CloseHandle(h)
    try:
        target.terminate()
    except Exception:
        pass


if __name__ == "__main__":
    main()
