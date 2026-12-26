r"""Canli zincir olcumu: resmi launcher -> tik -> KO dogumu + erisim zaman cizelgesi.

Amac:
  1. Tam surec agacini kaydet (kim kimi doguruyor, ppid'ler, thread sayilari).
  2. Launcher'in KO dogduktan sonra yasayip yasamadigini goster.
  3. Bot'un (ata) KO'ya yazma erisiminin zaman icinde ne zaman OK/FAIL oldugunu goster.

Oyun dosyalarina dokunulmaz. Sadece surecler izlenir; marker yazma
alloc+write+free ile yapilir (0440 bellek, dosya degil).

Kullanim (yonetici sart):
  python tools\live_chain_measure.py
from farmex_bot import icindeki kanitlanmis tiklama shellcode'unu kullanir.
"""
import ctypes
import os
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
LOG = os.path.join(os.environ.get("TEMP", r"C:\Temp"), "farmex_live_chain.log")


def log(msg):
    ts = time.strftime("%H:%M:%S") + ".%03d" % (int(time.time() * 1000) % 1000)
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def chain_list():
    """Zincirle ilgili surecleri doner: (pid, ad, threads, ppid)."""
    watch = ("launcher", "xldr", "knight")
    out = []
    for pid, name, threads, ppid in fb.ko_list():
        if any(w in name.lower() for w in watch):
            out.append((pid, name, threads, ppid))
    return out


def is_alive(pid):
    k = mm._kernel()
    h = k.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
    if h:
        k.CloseHandle(h)
        return True
    return ctypes.get_last_error() != 87    # ERROR_INVALID_PARAMETER = yok


def main():
    if fb.elevate():
        log("yukseltme istendi, cikiliyor (yeni surec baslayacak)")
        return 0
    log("=== canli zincir olcumu basladi ===")
    t0 = time.time()

    def rel():
        return f"+{time.time() - t0:6.2f}s"

    proc = sp.Popen([LAUNCHER], cwd=GAME)
    launcher_pid = proc.pid
    log(f"{rel()} resmi launcher baslatildi pid={launcher_pid}")

    bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll",
                                "user32.dll", "win32u.dll"])
    log(f"{rel()} 32-bit modul tabanlari: {bases}")
    api = kb.user32_api_addresses(bases)

    # --- start butonunu bul, etkinlesmesini bekle, shellcode ile tikla ---
    btn = None
    launcher_seen_pid = None
    deadline = time.time() + 90
    while time.time() < deadline and btn is None:
        for pid, _h, _t, b in fb.find_launcher_dialog():
            btn = b
            launcher_seen_pid = pid
            break
        if btn is None:
            time.sleep(0.3)
    if btn is None:
        log("HATA: launcher 'start' butonu bulunamadi")
        return 1
    log(f"{rel()} start butonu bulundu (launcher pid={launcher_seen_pid})")

    # agaci izlerken butonun etkinlesmesini bekle (en cok 60 sn), sonra zorla tikla
    seen = {}
    ko_pid = None
    clicked_at = None
    enabled_deadline = time.time() + 60
    while time.time() < enabled_deadline:
        for pid, name, threads, ppid in chain_list():
            key = (pid, name)
            if key not in seen:
                seen[key] = (ppid, threads)
                log(f"{rel()} YENI pid={pid} {name} threads={threads} ppid={ppid}")
            elif seen[key][1] != threads:
                seen[key] = (ppid, threads)
        enabled = bool(fb.u.IsWindowEnabled(btn))
        status = fb.launcher_status_text()
        if enabled:
            log(f"{rel()} buton etkinlesti, durum={status!r}")
            break
        time.sleep(0.2)
    else:
        log(f"{rel()} buton 60 sn icinde etkinlesmedi, zorla tiklanacak")

    code = kb.build_click_shellcode(btn, api)
    kb.run_code_in_process(launcher_seen_pid, code)
    clicked_at = time.time()
    log(f"{rel()} tiklama shellcode'u calistirildi ({len(code)} bayt)")

    # --- KO dogumunu ve erisim zaman cizelgesini izle ---
    ko_birth = None
    last_access_log = 0.0
    deadline = time.time() + 60
    while time.time() < deadline:
        rows = chain_list()
        for pid, name, threads, ppid in rows:
            key = (pid, name)
            if key not in seen:
                seen[key] = (ppid, threads)
                log(f"{rel()} YENI pid={pid} {name} threads={threads} ppid={ppid}")
                if name.lower() == "knightonline.exe":
                    ko_pid = pid
                    ko_birth = time.time()
                    info = fb.proc_info_by_pid(pid)
                    ok, detail = fb.try_marker(pid)
                    log(f"{rel()} KO dogdu pid={pid} ppid={ppid} "
                        f"calisma={info} anindaYazma={'OK' if ok else 'FAIL'} {detail}")
        if ko_pid is not None:
            # her 2 sn'de bir erisim + launcher yasiyor mu?
            if time.time() - last_access_log >= 2.0:
                last_access_log = time.time()
                ok, detail = fb.try_marker(ko_pid)
                l_alive = is_alive(launcher_seen_pid)
                th = next((t for p, _n, t, _pp in rows if p == ko_pid), -1)
                log(f"{rel()} KO erisim pid={ko_pid} threads={th} "
                    f"launcherYasiyor={l_alive} yazma={'OK' if ok else 'FAIL'} {detail}")
                # KO tam acildiyse (cok thread) ve 10 sn yazma OK olduysa bitir
                if th > 10 and (time.time() - ko_birth) > 15:
                    log("KO tam acildi ve olcum penceresi doldu, bitiriliyor")
                    break
        time.sleep(0.05)

    if ko_pid is None:
        log("UYARI: 60 sn icinde KO dogmadi")
    else:
        ok, detail = fb.try_marker(ko_pid)
        log(f"SON erisim testi pid={ko_pid}: {'OK' if ok else 'FAIL'} {detail}")
    log(f"=== olcum bitti (sure: {time.time() - t0:.1f} sn). KO calismaya devam ediyor; "
        f"kapatmak istersen oyunu kendin kapat. Log: {LOG} ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
