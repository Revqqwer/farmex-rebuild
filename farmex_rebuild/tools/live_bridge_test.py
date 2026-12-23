"""Canli kopru testi: Launcher icindeki kopru KO'yu bulup ajan enjekte ediyor mu?

Yeni olculen kurallar (23 Aralik):
  - Gercek KO'ya bellek yazma YALNIZCA dogrudan ebeveyne (yaratici surece)
    izinli; torun (grandparent) REDDEDILIYOR (err=5).
  - Resmi Launcher KO'yu dogrudan kendisi yaratiyor (ppid = Launcher) ve
    KO tam acildiktan sonra da yasamaya devam ediyor (>= 25 sn olculdu).
  - Kopru Launcher icinde calisiyor => KO'nun dogrudan ebeveyni => izinli.

Bu betik:
  1. Launcher'i baslatir, 'start' butonunu bekler.
  2. Launcher'a kopru + dump ajanini yazar, kopruyu calistirir.
  3. start'a tiklar (kanitlanmis click shellcode).
  4. KO dogunca pid'i kopru yuvasina yazar (kopru zaten isimle de tarar).
  5. Sonuc yuvasini ve dump dosyasini izler: ajan KO icinde calisti mi?
"""
import ctypes
import os
import struct
import subprocess as sp
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

import farmex_bot as fb
import ko_bridge as kb
import manual_map as mm

LAUNCHER = r"C:\NTTGame\KnightOnlineEn\Launcher.exe"
GAME = r"C:\NTTGame\KnightOnlineEn"
DUMP = os.path.join(os.environ.get("TEMP", r"C:\Temp"),
                    "opencode", "ko_head_dump.bin")
LOG = os.path.join(os.environ.get("TEMP", r"C:\Temp"), "farmex_live_bridge.log")


def log(msg):
    ts = time.strftime("%H:%M:%S") + ".%03d" % (int(time.time() * 1000) % 1000)
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def start_thread(h, addr):
    k = mm._kernel()
    tid = mm.wintypes.DWORD(0)
    ht = k.CreateRemoteThread(h, None, 0, ctypes.c_void_p(addr), None, 0,
                              ctypes.byref(tid))
    if not ht:
        raise RuntimeError(f"CreateRemoteThread err={ctypes.get_last_error()}")
    k.CloseHandle(ht)


def main():
    if fb.elevate():
        return 0
    log("=== canli kopru testi basladi ===")
    t0 = time.time()

    def rel():
        return f"+{time.time() - t0:6.2f}s"

    if os.path.exists(DUMP):
        os.remove(DUMP)
    # onceki testten kalan KO varsa kapat (yoneticiyiz)
    known_ko = {p for p, _n, _t, _pp in fb.ko_list()
                if _n.lower() == "knightonline.exe"}
    for old in known_ko:
        log(f"eski KO kapatiliyor pid={old}")
        sp.run(["taskkill", "/F", "/PID", str(old)],
               stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    if known_ko:
        time.sleep(1.5)
    known_ko = set()

    proc = sp.Popen([LAUNCHER], cwd=GAME)
    launcher_pid = proc.pid
    log(f"{rel()} launcher baslatildi pid={launcher_pid} (bizim cocugumuz)")

    # --- start butonunu bul ---
    btn = None
    deadline = time.time() + 60
    while time.time() < deadline and btn is None:
        for pid, _h, _t, b in fb.find_launcher_dialog():
            btn = b
            launcher_pid = pid
            break
        if btn is None:
            time.sleep(0.3)
    if btn is None:
        log("HATA: start butonu bulunamadi")
        return 1
    log(f"{rel()} start butonu bulundu (launcher pid={launcher_pid})")

    # --- 32-bit API adresleri ---
    bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll",
                                "user32.dll", "win32u.dll"])
    log(f"{rel()} 32-bit modul tabanlari: {bases}")
    k32 = kb.kernel32_api_addresses(bases)
    u32 = kb.user32_api_addresses(bases)

    # --- kopru + dump ajanini launcher'a yaz ---
    agent, _p = kb.build_dump_agent(0, 0x4000, DUMP, k32)
    blob = kb.build_bridge_blob(k32, agent)
    k = mm._kernel()
    h = k.OpenProcess(0x1FFFFF, False, launcher_pid)
    if not h:
        log(f"HATA: launcher acilamadi err={ctypes.get_last_error()}")
        return 1
    base = k.VirtualAllocEx(h, None, len(blob) + 0x1000, 0x3000, 0x40)
    if not base:
        log(f"HATA: launcher'da bellek ayrilamadi err={ctypes.get_last_error()}")
        return 1
    mm._write(k, h, base, blob)
    log(f"{rel()} kopru+ajan yazildi base={base:#x} boyut={len(blob)} "
        f"(kopru kodu ~{kb.BRIDGE_AGENT_OFF} B, ajan {len(agent)} B)")
    start_thread(h, base)
    log(f"{rel()} kopru is parcacigi baslatildi (pid yuvasi={base + kb.BRIDGE_PID_OFF:#x})")

    # --- buton etkinlesene kadar bekle ---
    enabled_deadline = time.time() + 90
    while time.time() < enabled_deadline:
        if bool(fb.u.IsWindowEnabled(btn)):
            break
        time.sleep(0.3)
    log(f"{rel()} buton etkin, durum={fb.launcher_status_text()!r} -> tikleniyor")

    # --- tikla ---
    click = kb.build_click_shellcode(btn, u32)
    kb.run_code_in_process(launcher_pid, click)
    log(f"{rel()} tiklandi")

    # --- KO'yu bekle, pid'i kopru yuvasina yaz ---
    ko_pid = None
    ko_birth = None
    deadline = time.time() + 40
    while time.time() < deadline:
        for pid, name, threads, ppid in fb.ko_list():
            if name.lower() == "knightonline.exe" and pid not in known_ko:
                ko_pid = pid
                ko_birth = time.time()
                log(f"{rel()} KO dogdu pid={pid} ppid={ppid} threads={threads}")
                break
        if ko_pid:
            break
        time.sleep(0.05)
    if not ko_pid:
        log("HATA: KO dogmadi")
        return 1
    try:
        mm._write(k, h, base + kb.BRIDGE_PID_OFF,
                  struct.pack("<I", ko_pid & 0xFFFFFFFF))
        log(f"{rel()} KO pid={ko_pid} kopru yuvasina yazildi")
    except Exception as e:
        log(f"pid yuvasi yazilamadi ({e}); kopru isimle tarayacak")

    # --- sonuc yuvasini ve dump'u izle ---
    dump_seen = False
    for i in range(40):
        time.sleep(0.25)
        rcode = proc.poll()
        if rcode is not None:
            log(f"{rel()} LAUNCHER OLDU exit_code={rcode} ({rcode:#x}) "
                f"(KO dogumundan {time.time() - ko_birth:.2f} sn sonra)")
        try:
            raw = mm._read(k, h, base + kb.BRIDGE_RESULT_OFF, 32)
            vals = struct.unpack("<IIIIIIII", raw)
            pid_s, written, thread, hproc, remote, snap, first = vals[:7]
        except Exception as e:
            log(f"{rel()} sonuc yuvasi okunamadi: {e}")
            pid_s = written = thread = hproc = remote = snap = first = 0
        dsize = os.path.getsize(DUMP) if os.path.exists(DUMP) else -1
        log(f"{rel()} sonuc: pid={pid_s} h={hproc:#x} remote={remote:#x} "
            f"yazilan={written} thread={thread:#x} snap={snap:#x} first={first} "
            f"dump={dsize} launcher={'yasiyor' if rcode is None else 'OLU'}")
        if dsize >= 16 + 4:
            dump_seen = True
            break
        if rcode is not None:
            break
    k.CloseHandle(h)

    if dump_seen:
        data = open(DUMP, "rb").read()
        head = data[:16]
        body = data[16:]
        log(f"BASARILI: ajan KO icinde calisti! dump={len(data)} bayt; "
            f"header={head.hex()} govde_ilk={body[:4].hex()} "
            f"(MZ mi: {body[:2] == b'MZ'})")
    else:
        log("BASARISIZ: dump dosyasi olusmadi (ajan calismadi)")
    log(f"=== bitti ({time.time() - t0:.1f} sn). Oyun acik birakildi; kapatmak "
        f"istersen pencereyi kapat. Log: {LOG} ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
