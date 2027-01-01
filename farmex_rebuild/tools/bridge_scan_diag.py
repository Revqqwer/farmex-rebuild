"""Kopru tarama teshisi: entry tamponunu ve sonuc yuvasini okur.

Process32Next 'ilerlemiyor' mu, yoksa isim eslesmesi mi yanlis?
Entry tamponundaki ham baytlar ANSI mi UTF-16 mi gosterir.
"""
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
DUMP = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\scan_diag_agent.bin")
k = mm._kernel()


def entry_view(raw):
    dwsize, usage, pid, heap, modid, threads, ppid, prio, flags = \
        struct.unpack_from("<IIIIIIIII", raw, 0)
    name_raw = raw[36:36 + 64]
    ansi = name_raw.split(b"\x00")[0].decode("ascii", "replace")
    utf16 = name_raw.decode("utf-16-le", "replace").split("\x00")[0]
    utf16 = utf16.encode("ascii", "backslashreplace").decode("ascii")
    return (f"dwSize={dwsize:#x} pid={pid} ppid={ppid} "
            f"ansi={ansi!r} utf16={utf16!r} ham={name_raw[:24].hex()}")


def main():
    os.makedirs(GOPROBE, exist_ok=True)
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
    agent, _ = kb.build_profile_scan_agent([0x00401000], DUMP, api)
    blob = kb.build_bridge_blob(api, agent)
    print(f"kopru kodu {len(blob)} bayt (pid yuvasi {kb.BRIDGE_PID_OFF:#x})")

    h = k.OpenProcess(0x1FFFFF, False, ancestor.pid)
    base = k.VirtualAllocEx(h, None, len(blob) + 0x1000, 0x3000, 0x40)
    mm._write(k, h, base, blob)
    kb.run_code_at(ancestor.pid, base)
    print(f"kopru calistirildi base={base:#x}")

    try:
        for i in range(6):
            time.sleep(0.5)
            res = mm._read(k, h, base + kb.BRIDGE_RESULT_OFF, 32)
            vals = struct.unpack("<IIIIIIII", res)
            entry = mm._read(k, h, base + kb.BRIDGE_ENTRY_OFF, 0x22C)
            print(f"t+{(i + 1) * 0.5:.1f}s sonuc: pid_s={vals[0]} yazilan={vals[1]} "
                  f"thread={vals[2]:#x} h={vals[3]:#x} remote={vals[4]:#x} "
                  f"snap={vals[5]:#x} first={vals[6]}")
            print(f"   entry: {entry_view(entry)}")
            if os.path.exists(DUMP):
                print("AJAN CIKTI OLUSTU")
                break
    finally:
        k.CloseHandle(h)
        for p in (target, ancestor):
            try:
                p.terminate()
            except Exception:
                pass


if __name__ == "__main__":
    main()
