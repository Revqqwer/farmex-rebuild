"""Kopruyu sandbox'ta dogrular: yuvaya pid yazilir, ajan hedefe yazilir.

- 'hedef' = sahte KnightOnLine.exe (32-bit Go) — ajan onun bellegini
  dosyaya doker.
- 'atas'  = sahte victim.exe (32-bit Go) — kopru burada calisir.
"""
import ctypes
import os
import struct
import subprocess as sp
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
import manual_map as mm
import ko_bridge as kb

GOPROBE = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\goprobe")
DUMP = r"C:\Temp\botrun\sandbox_agent.bin"
k = mm._kernel()


def main():
    if os.path.exists(DUMP):
        os.remove(DUMP)
    target = sp.Popen([os.path.join(GOPROBE, "KnightOnLine.exe"), "90"],
                       stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    ancestor = sp.Popen([os.path.join(GOPROBE, "victim.exe"), "90"],
                         stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    time.sleep(1.2)
    print(f"hedef={target.pid} atas={ancestor.pid}")

    bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll",
                                "user32.dll", "win32u.dll"])
    api = kb.kernel32_api_addresses(bases)
    agent, _ = kb.build_dump_agent(0x400000, 0x1000, DUMP, api)
    blob = kb.build_bridge_blob(api, agent)

    h = k.OpenProcess(0x1FFFFF, False, ancestor.pid)
    base = k.VirtualAllocEx(h, None, len(blob) + 0x1000, 0x3000, 0x40)
    mm._write(k, h, base, blob)
    kb.run_code_at(ancestor.pid, base)
    print(f"kopru calistirildi (base={base:#x}); hedef pid yaziliyor...")
    time.sleep(0.3)
    mm._write(k, h, base + kb.BRIDGE_PID_OFF, struct.pack("<I", target.pid))
    k.CloseHandle(h)
    print("pid yazildi")

    for i in range(10):
        time.sleep(1)
        if os.path.exists(DUMP):
            size = os.path.getsize(DUMP)
            print(f"  t+{i+1}s AJAN CIKTI: {size} bayt -> {DUMP}")
            break
        print(f"  t+{i+1}s henuz cikti yok")
    else:
        print("AJAN CIKTI YOK")

    for p in (target, ancestor):
        try:
            p.terminate()
        except Exception:
            pass


if __name__ == "__main__":
    main()
