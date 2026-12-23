"""Canli RPC surucusu: oyunu BIR kez acar, sonra KO'yu dosya-RPC ile sorgular.

Akis:
  1. Lisans oturumu (profil adresleri).
  2. Resmi Launcher baslatilir; icine RPC koprusu yazilir (keep-alive ile
     launcher yasatilir) ve 'start' tiklanir.
  3. KO dogduktan sonra Python komut dosyalari yazar, kopru uygular:
       - erisim maskesi merdiveni (koruma hangi haklari veriyor?)
       - KO imaj basligi
       - profil adresleri + makul isaretciler icin HP/MP ofsetleri
     Hepsi ayni oyun oturumunda, yeniden baslatmadan.

Oyun calisiyorsa arac HICBIR sureci kapatmaz; once senin kapatman gerekir.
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
TMP = os.path.join(os.environ.get("TEMP", r"C:\Temp"), "opencode")
CMD = os.path.join(TMP, "rpc_cmd.bin")
RES = os.path.join(TMP, "rpc_res.bin")
LOG = os.path.join(os.environ.get("TEMP", r"C:\Temp"), "farmex_rpc.log")


def log(msg):
    ts = time.strftime("%H:%M:%S") + ".%03d" % (int(time.time() * 1000) % 1000)
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


class Rpc:
    """Dosya protokolu istemcisi (ko_bridge.build_rpc_bridge ile konusur)."""

    def __init__(self, cmd=CMD, res=RES, seq=0):
        self.cmd = cmd
        self.res = res
        self.seq = seq

    def call(self, op, pid, addr=0, size=0, payload=b"", mask=0, timeout=5.0):
        self.seq += 1
        buf = bytearray(0x1000)
        struct.pack_into("<IIIIII", buf, 0, kb.RPC_MAGIC, self.seq, op,
                         pid & 0xFFFFFFFF, addr & 0xFFFFFFFF, size & 0xFFFFFFFF)
        struct.pack_into("<I", buf, 0x48, mask & 0xFFFFFFFF)
        buf[kb.RPC_PAYLOAD_OFF:kb.RPC_PAYLOAD_OFF + len(payload)] = payload
        tmp = self.cmd + ".tmp"
        with open(tmp, "wb") as f:
            f.write(bytes(buf))
        os.replace(tmp, self.cmd)
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                with open(self.res, "rb") as f:
                    raw = f.read()
            except OSError:
                raw = b""
            if len(raw) >= 0x100:
                magic, rseq, status, eax, edx, err, n = \
                    struct.unpack_from("<IIIIIII", raw, 0)
                if magic == kb.RPC_MAGIC and rseq == self.seq \
                        and len(raw) >= 0x100 + n:
                    return {"status": status, "eax": eax, "edx": edx,
                            "err": err, "size": n,
                            "data": raw[0x100:0x100 + n]}
            time.sleep(0.03)
        return None

    def read(self, pid, addr, size, mask=0):
        return self.call(0, pid, addr, size, mask=mask)

    def write(self, pid, addr, data, mask=0):
        return self.call(1, pid, addr, len(data), data, mask=mask)

    def exec(self, pid, code, mask=0, timeout=5.0):
        return self.call(3, pid, size=len(code), payload=code, mask=mask,
                         timeout=timeout)

    def u32(self, pid, addr, mask=0):
        r = self.read(pid, addr, 4, mask=mask)
        if not r or r["status"] != 0 or r["size"] < 4:
            return None
        return struct.unpack("<I", r["data"][:4])[0]


PLAUSIBLE_LO = 0x10000
PLAUSIBLE_HI = 0x7FFF0000


def is_plausible_ptr(v):
    return v is not None and PLAUSIBLE_LO <= v < PLAUSIBLE_HI


def sweep(rpc, ko_pid, addrs, offs, tag):
    """Bir tarama: [A] degerleri, sonra makul isaretciler icin +ofsetler."""
    vals = {}
    silent = denied = 0
    for field, addr in sorted(addrs.items()):
        r = rpc.read(ko_pid, addr, 4)
        if r is None:
            silent += 1
            if silent >= 3:
                log(f"{tag}: RPC yanit vermiyor (3 kez), durduruldu")
                return {}, {}, False
            continue
        if r["status"] != 0:
            denied += 1
            continue
        if r["size"] >= 4:
            vals[field] = struct.unpack("<I", r["data"][:4])[0]
    ptrs = {f: v for f, v in vals.items() if is_plausible_ptr(v)}
    chain = {}
    for field, v in ptrs.items():
        for off, name in offs:
            x = rpc.u32(ko_pid, (v + off) & 0xFFFFFFFF)
            if x is not None:
                chain[(field, name)] = x
    log(f"{tag}: {len(vals)}/{len(addrs)} okundu, reddedilen={denied}, "
        f"sessiz={silent}, makul isaretci={len(ptrs)}")
    cands = find_candidates(chain)
    for f, kind, cur, mx in cands:
        log(f"  {kind} ADAYI alan +{f:#06x}: {cur}/{mx}")
    log(f"{tag}: {len(cands)} HP/MP adayi")
    return vals, chain, True


def find_candidates(chain):
    """Zincir kayitlarindan mantikli HP/MP ciftlerini secer."""
    by = {}
    for (f, n), x in chain.items():
        by.setdefault(f, {})[n] = x
    out = []
    for f, d in sorted(by.items()):
        hp, mhp = d.get("hp", 0), d.get("maxhp", 0)
        mp, mmp = d.get("mp", 0), d.get("maxmp", 0)
        if 0 < hp <= mhp:
            out.append((f, "HP", hp, mhp))
        if 0 < mp <= mmp:
            out.append((f, "MP", mp, mmp))
    return out


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--replace", action="store_true",
                    help="acik oyun/launcher varsa once kapat")
    ap.add_argument("--keep", action="store_true",
                    help="is bitince testin actigi oyunu kapatma")
    args = ap.parse_args(argv)
    if fb.elevate():
        return 0
    log("=== canli RPC surucusu ===")
    t0 = time.time()

    def rel():
        return f"+{time.time() - t0:6.2f}s"

    def running():
        return [(p, n) for p, n, _t, _pp in fb.ko_list()
                if n.lower() in ("knightonline.exe", "launcher.exe")]

    cur = running()
    if cur and not args.replace:
        log(f"HATA: oyun/launcher zaten calisiyor {cur}. Once kapat ya da "
            f"--replace kullan (bu arac normalde surecleri kapatmaz).")
        return 1
    if cur:
        import subprocess
        for p, n in cur:
            log(f"--replace: kapatiliyor {n} pid={p}")
            subprocess.run(["taskkill", "/F", "/PID", str(p)],
                           stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
        time.sleep(2)

    user_id, password = fb.read_bot_credentials()
    log(f"{rel()} kimlik okundu")
    session, addrs, entries = fb.fetch_profile(user_id, password, logger=log)
    if session is None:
        log("lisans oturumu basarisiz")
        return 1
    if not addrs:
        log("profil KO adresi icermiyor")
        return 3
    log(f"{rel()} profil hazir: {len(entries)} kayit, {len(addrs)} KO adresi")

    for p in (CMD, RES):
        if os.path.exists(p):
            os.remove(p)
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
    log(f"{rel()} launcher penceresi pid={launcher_pid}")

    bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll",
                                "user32.dll", "win32u.dll"])
    k32 = kb.kernel32_api_addresses(bases)
    u32 = kb.user32_api_addresses(bases)
    k = mm._kernel()
    h = k.OpenProcess(0x1FFFFF, False, launcher_pid)
    if not h:
        log("HATA: launcher acilamadi")
        return 1
    try:
        blob, info = kb.build_rpc_bridge(k32, CMD, RES)
        base = k.VirtualAllocEx(h, None, len(blob) + 0x1000, 0x3000, 0x40)
        mm._write(k, h, base, blob)
        stub_addr = base + len(blob)
        stub = kb.build_hang_stub(k32)
        mm._write(k, h, stub_addr, stub)
        try:
            patched = kb.patch_remote_iat(k, launcher_pid, "Launcher.exe",
                                          ("ExitProcess", "TerminateProcess"),
                                          stub_addr)
            log(f"{rel()} keep-alive: {len(patched)} IAT girdisi")
        except Exception as e:
            log(f"keep-alive hatasi: {e}")
        kb.run_code_at(launcher_pid, base, wait=False)
        log(f"{rel()} RPC koprusu baslatildi base={base:#x}")
    finally:
        k.CloseHandle(h)

    # buton etkinlesene kadar bekle ve tikla
    deadline = time.time() + 90
    while time.time() < deadline and not fb.u.IsWindowEnabled(btn):
        time.sleep(0.3)
    kb.run_code_in_process(launcher_pid, kb.build_click_shellcode(btn, u32))
    log(f"{rel()} tiklandi")

    ko_pid = None
    deadline = time.time() + 40
    while time.time() < deadline:
        for pid, name, threads, ppid in fb.ko_list():
            if name.lower() == "knightonline.exe":
                ko_pid = pid
                break
        if ko_pid:
            break
        time.sleep(0.05)
    if not ko_pid:
        log("HATA: KO dogmadi")
        return 1
    log(f"{rel()} KO pid={ko_pid} (RPC hazir)")

    rpc = Rpc()
    # 0) erisim maskesi merdiveni: koruma hangi haklari veriyor?
    sessiz = 0
    for mask in (0x1FFFFF, 0x43A, 0x42A, 0x410, 0x400, 0x028, 0x008):
        r = rpc.read(ko_pid, 0x400000, 4, mask=mask)
        if r is None:
            sessiz += 1
            log(f"  maske {mask:#x}: yanit yok (RPC sessiz)")
            if sessiz >= 2:
                log("RPC yanit vermiyor; olcum durduruldu")
                return 1
        else:
            sessiz = 0
            log(f"  maske {mask:#x}: status={r['status']} err={r['err']} "
                f"veri={r['data'].hex()}")
    # 1) KO basligi
    r = rpc.read(ko_pid, 0x400000, 0x40)
    if r and r["status"] == 0:
        log(f"KO basligi: {r['data'][:16].hex()} (MZ: {r['data'][:2] == b'MZ'})")
    else:
        log(f"KO basligi okunamadi: {r}")
    # 2) taramalar (oyun yuklendikce degerler dolar; aday cikinca dur)
    offs = kb.VITALS_OFFSETS
    for i in range(6):
        if i:
            time.sleep(5)
        _vals, _chain, alive = sweep(rpc, ko_pid, addrs, offs, f"{i + 1}. tarama")
        if not alive:
            log("RPC yanit vermiyor; tarama durduruldu")
            break
        cands = find_candidates(_chain)
        if cands:
            for f, kind, cur, mx in cands:
                log(f"  SONUC {kind} alan +{f:#06x}: {cur}/{mx}")
            break

    # 3) ayni oturumda KO icindeki fonksiyon cagrisi (EXEC + call probe)
    call_dump = os.path.join(TMP, "inko_rpc_call.bin")
    if os.path.exists(call_dump):
        os.remove(call_dump)
    call_api = kb.dll_api_addresses("kernel32.dll",
                                    ("GetCurrentProcessId",), bases)
    agent_call, _ = kb.build_call_probe_agent(
        [{"fn": call_api["GetCurrentProcessId"], "mode": "stdcall",
          "args": []}], call_dump, k32)
    r = rpc.exec(ko_pid, agent_call)
    log(f"EXEC (call probe) sonucu: {r}")
    deadline = time.time() + 5
    call_raw = b""
    while time.time() < deadline:
        if os.path.exists(call_dump):
            with open(call_dump, "rb") as f:
                call_raw = f.read()
            if len(call_raw) >= 12:
                break
        time.sleep(0.1)
    if len(call_raw) >= 12:
        got = struct.unpack_from("<I", call_raw, 0)[0]
        log(f"KO icinde GetCurrentProcessId()={got} (KO pid={ko_pid}) -> "
            f"{'DOGRU' if got == ko_pid else 'YANLIS'}")
    else:
        log("call probe ciktisi yok")

    if not args.keep:
        import subprocess
        for p, n in running():
            log(f"test oyunu kapatiliyor: {n} pid={p}")
            subprocess.run(["taskkill", "/F", "/PID", str(p)],
                           stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
    log("=== bitti ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
