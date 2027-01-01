"""Kopru mekanigi testi (yeni akis: Python pid'i yazar, worker yazar).

- Sahte hedef: 'KnightOnLine.exe' (Go, 32-bit).
- Atas: SysWOW64\\ping.exe (native 32-bit).
- Akis: worker atas surece enjekte edilir -> Python hedefin pid'ini
  calisma alanina yazar -> worker hedefe isaret yazar -> sonuc okunur.
"""
import ctypes
import os
import subprocess as sp
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOPROBE = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\goprobe")
sys.path.insert(0, REPO)

import manual_map as mm
import ko_bridge as kb

k = mm._kernel()


def main():
    victim = sp.Popen([os.path.join(GOPROBE, "KnightOnLine.exe"), "120"],
                       stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    print(f"sahte KO pid={victim.pid}", flush=True)
    time.sleep(1.0)

    ancestor = sp.Popen([r"C:\Windows\SysWOW64\ping.exe", "-n", "300", "127.0.0.1"],
                        stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    print(f"atas (native ping.exe) pid={ancestor.pid}", flush=True)
    time.sleep(1.0)

    ref = sp.Popen([r"C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe",
                    "-NoProfile", "-Command", "Start-Sleep -Seconds 30"],
                   stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    time.sleep(1.5)
    k32 = mm.remote_module_base(k, ref.pid, "kernel32.dll")
    ref.terminate()
    print(f"kernel32 (32-bit) = 0x{k32:x}", flush=True)

    info = kb.build_payload_for_ancestor(ancestor.pid, 0, b"", k32,
                                         probe_only=True)
    print(f"paket: base=0x{info['base']:x} worker=0x{info['worker_addr']:x} "
          f"scratch=0x{info['scratch_abs']:x}", flush=True)
    kb.publish_ko_pid(ancestor.pid, info["scratch_abs"], victim.pid)
    print("KO pid'i calisma alanina yazildi (worker oncesi)", flush=True)
    kb.start_worker_in_ancestor(ancestor.pid, info["worker_addr"])
    print("worker baslatildi", flush=True)
    time.sleep(0.5)
    _h = k.OpenProcess(0x1000, False, ancestor.pid)
    if _h:
        _c = ctypes.c_ulong()
        k.GetExitCodeProcess(_h, ctypes.byref(_c))
        print(f"atas exit kodu = 0x{_c.value:08X}", flush=True)
        k.CloseHandle(_h)
    else:
        print("atas surecine erisilemiyor", flush=True)
    try:
        kb.publish_ko_pid(ancestor.pid, info["scratch_abs"], victim.pid)
        print("KO pid'i calisma alanina yazildi", flush=True)
    except Exception as e:
        print(f"pid yazma hatasi: {type(e).__name__}: {e}", flush=True)

    for i in range(12):
        time.sleep(0.5)
        st = kb.read_worker_state(ancestor.pid, info["scratch_abs"])
        if st is None:
            print(f"  t+{i*0.5:.1f}s atas okunamadi (surec olmus olabilir)")
            break
        print(f"  t+{i*0.5:.1f}s kopid={st['kopid']} h=0x{st['h']:x} "
              f"remote=0x{st['remote']:x} written={st['written']}", flush=True)
        if st["remote"]:
            print("  -> BASARILI: atas surecten hedefe yazildi")
            break

    for p in (victim, ancestor):
        try:
            p.terminate()
        except Exception:
            pass


if __name__ == "__main__":
    main()
