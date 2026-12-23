"""Canli KO icinde: uzak cagri + self manual-map deneyi.

Zincir: bot (yonetici) -> resmi Launcher (keep-alive) -> KO
Kopru, Launcher icinde calisir ve KO dogunca bir "dispatcher" ajanini
KO'ya yazar. Dispatcher sirayla:
  1) call probe: KO icinden kernel32!GetCurrentProcessId ve
     GetModuleHandleA(NULL) cagirir -> inko_call.bin
  2) self map: kucuk bir test DLL'ini KO'nun KENDI icinde esler,
     DllMain calisir -> inko_map.bin

Oyun dosyalarina dokunulmaz; yalnizca KO surec belleğine zararsiz bir
test DLL'i eslenir.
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
import x86_asm

LAUNCHER = r"C:\NTTGame\KnightOnlineEn\Launcher.exe"
GAME = r"C:\NTTGame\KnightOnlineEn"
TMP = os.path.join(os.environ.get("TEMP", r"C:\Temp"), "opencode")
CALL_DUMP = os.path.join(TMP, "inko_call.bin")
MAP_DUMP = os.path.join(TMP, "inko_map.bin")
LOG = os.path.join(os.environ.get("TEMP", r"C:\Temp"), "farmex_inko.log")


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


def build_dispatcher(offsets):
    """Alt ajanlari sirayla cagiran PIC kod (her biri kendi tabanini bulur)."""
    a = x86_asm.Asm()
    a.call_next_pop("ebx")
    for off in offsets:
        a.push_reg("ebx")
        a.lea_reg_base("eax", "ebx", off - 5)
        a.call_reg("eax")
        a.pop_reg("ebx")
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


def main():
    if fb.elevate():
        return 0
    log("=== canli KO-ici cagri + self-map deneyi ===")
    t0 = time.time()

    def rel():
        return f"+{time.time() - t0:6.2f}s"

    for p in (CALL_DUMP, MAP_DUMP):
        if os.path.exists(p):
            os.remove(p)
    # Onceki testlerden kalan launcher/KO (keep-alive) surecleri temizle:
    # eski Launcher tek-ornek kilidini tutup yenisini kapatabilir.
    import subprocess
    out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True,
                         text=True, errors="replace").stdout
    for row in out.splitlines():
        parts = [x.strip('" ') for x in row.split('","')]
        if len(parts) > 1 and parts[0].lower() in ("launcher.exe",
                                                 "knightonline.exe") and parts[1].isdigit():
            log(f"eski surec kapatiliyor: {parts[0]} pid={parts[1]}")
            subprocess.run(["taskkill", "/F", "/PID", parts[1]],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.5)
    known_ko = {p for p, n, _t, _pp in fb.ko_list()
                if n.lower() == "knightonline.exe"}
    if known_ko:
        log(f"UYARI: calisan KO var {sorted(known_ko)}; once kapat")

    proc = sp.Popen([LAUNCHER], cwd=GAME)
    log(f"{rel()} launcher baslatildi pid={proc.pid}")
    btn = None
    launcher_pid = proc.pid
    deadline = time.time() + 60
    while time.time() < deadline and btn is None:
        for pid, _h, _t, b in fb.find_launcher_dialog():
            btn, launcher_pid = b, pid
            break
        if btn is None:
            time.sleep(0.3)
    if btn is None:
        log("HATA: start butonu bulunamadi")
        return 1
    log(f"{rel()} start butonu bulundu (launcher={launcher_pid})")

    bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll",
                                "user32.dll", "win32u.dll"])
    log(f"{rel()} modul tabanlari: {bases}")
    u32 = kb.user32_api_addresses(bases)
    k32 = kb.kernel32_api_addresses(bases)
    k32.update(kb.dll_api_addresses(
        "kernel32.dll", ("LoadLibraryA", "GetProcAddress"), bases))

    # --- alt ajan 1: KO icinden fonksiyon cagrisi ---
    call_api = kb.dll_api_addresses(
        "kernel32.dll", ("GetCurrentProcessId", "GetModuleHandleA"), bases)
    calls = [
        {"fn": call_api["GetCurrentProcessId"], "mode": "stdcall", "args": []},
        {"fn": call_api["GetModuleHandleA"], "mode": "stdcall", "args": [0]},
    ]
    agent_call, _ = kb.build_call_probe_agent(calls, CALL_DUMP, k32)
    # --- alt ajan 2: self manual-map (test DLL) ---
    import test_ko_bridge as tk
    agent_map, _info = kb.build_self_manual_map_agent(
        tk.build_minimal_test_dll(), MAP_DUMP, k32, verify_rva=0x1800)

    probe = build_dispatcher([0x100, 0x100])
    off1 = (len(probe) + 0xF) & ~0xF
    off2 = (off1 + len(agent_call) + 0xF) & ~0xF
    disp = build_dispatcher([off1, off2])
    assert len(disp) == len(probe)
    combined = bytearray(off2 + len(agent_map))
    combined[0:len(disp)] = disp
    combined[off1:off1 + len(agent_call)] = agent_call
    combined[off2:off2 + len(agent_map)] = agent_map
    log(f"{rel()} birlesik ajan {len(combined)} B (call@{off1:#x}, map@{off2:#x})")

    # --- kopru+ajan+keep-alive'i launcher'a yaz ---
    k = mm._kernel()
    h = k.OpenProcess(0x1FFFFF, False, launcher_pid)
    if not h:
        log("HATA: launcher acilamadi")
        return 1
    blob = kb.build_bridge_blob(k32, bytes(combined))
    base = k.VirtualAllocEx(h, None, len(blob) + 0x1000, 0x3000, 0x40)
    mm._write(k, h, base, blob)
    stub = kb.build_hang_stub(k32)
    stub_addr = base + len(blob)
    mm._write(k, h, stub_addr, stub)
    try:
        patched = kb.patch_remote_iat(k, launcher_pid, "Launcher.exe",
                                      ("ExitProcess", "TerminateProcess"),
                                      stub_addr)
        log(f"{rel()} keep-alive: {len(patched)} IAT girdisi")
    except Exception as e:
        log(f"keep-alive hatasi: {e}")
    kb.run_code_at(launcher_pid, base, wait=False)
    log(f"{rel()} kopru baslatildi base={base:#x}")

    # --- buton etkinlesene kadar bekle, tikla ---
    deadline = time.time() + 90
    while time.time() < deadline and not fb.u.IsWindowEnabled(btn):
        time.sleep(0.3)
    kb.run_code_in_process(launcher_pid, kb.build_click_shellcode(btn, u32))
    log(f"{rel()} tiklandi")

    # --- KO'yu bekle ---
    ko_pid = None
    deadline = time.time() + 40
    while time.time() < deadline:
        for pid, name, threads, ppid in fb.ko_list():
            if name.lower() == "knightonline.exe" and pid not in known_ko:
                ko_pid = pid
                log(f"{rel()} KO dogdu pid={pid} ppid={ppid} threads={threads}")
                break
        if ko_pid:
            break
        time.sleep(0.05)
    if not ko_pid:
        log("HATA: KO dogmadi")
        return 1
    try:
        mm._write(k, h, base + kb.BRIDGE_PID_OFF, struct.pack("<I", ko_pid))
        log(f"{rel()} pid yuvaya yazildi")
    except Exception as e:
        log(f"pid yuvasi yazilamadi ({e}) - kopru isimle tarayacak")

    # --- dump'lari bekle ---
    deadline = time.time() + 20
    call_raw = map_raw = b""
    while time.time() < deadline:
        if os.path.exists(CALL_DUMP):
            with open(CALL_DUMP, "rb") as f:
                call_raw = f.read()
        if os.path.exists(MAP_DUMP):
            with open(MAP_DUMP, "rb") as f:
                map_raw = f.read()
        if len(call_raw) >= 24 and len(map_raw) >= 12:
            break
        time.sleep(0.2)
    k.CloseHandle(h)

    if len(call_raw) >= 24:
        a1, d1, _ = struct.unpack_from("<III", call_raw, 0)
        a2, d2, _ = struct.unpack_from("<III", call_raw, 12)
        log(f"CAGRI SONUCU: GetCurrentProcessId()={a1} (KO pid={ko_pid} -> "
            f"{'DOGRU' if a1 == ko_pid else 'YANLIS'}), "
            f"GetModuleHandleA(0)={a2:#x}")
    else:
        log(f"CAGRI SONUCU YOK ({len(call_raw)} bayt)")
    if len(map_raw) >= 12:
        mbase, mret, mverify = struct.unpack("<III", map_raw)
        log(f"MAP SONUCU: taban={mbase:#x} DllMain_donus={mret} "
            f"dogrulama={mverify:#x} -> "
            f"{'BASARILI' if mverify == 0xDEADBEEF else 'BASARISIZ'}")
    else:
        log(f"MAP SONUCU YOK ({len(map_raw)} bayt)")
    log(f"=== bitti ({time.time() - t0:.1f} sn); oyun acik birakildi ===")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception:
        import traceback
        log("HATA:\n" + traceback.format_exc())
        raise
