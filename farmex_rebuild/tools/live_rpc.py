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
import hashlib
import os
import struct
import subprocess as sp
import sys
import threading
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

import damon_profile as dp
import farmex_bot as fb
import ko_bridge as kb
import manual_map as mm

LAUNCHER = r"C:\NTTGame\KnightOnlineEn\Launcher.exe"
GAME = r"C:\NTTGame\KnightOnlineEn"
TMP = os.path.join(os.environ.get("TEMP", r"C:\Temp"), "opencode")
CMD = os.path.join(TMP, "rpc_cmd.bin")
RES = os.path.join(TMP, "rpc_res.bin")
LOG = os.path.join(os.environ.get("TEMP", r"C:\Temp"), "farmex_rpc.log")
USER_READY = os.path.join(TMP, "farmex_character_ready.flag")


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

    _sequence_lock = threading.Lock()
    _sequence_base = 0

    def __init__(self, cmd=CMD, res=RES, seq=None):
        self.cmd = cmd
        self.res = res
        if seq is None:
            with Rpc._sequence_lock:
                Rpc._sequence_base = max(Rpc._sequence_base + 1,
                                         int(time.time()))
                self.seq = Rpc._sequence_base
        else:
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
        if type(size) is not int or not 0 <= size <= 0x400:
            raise ValueError("RPC read sonuc tamponu en fazla 0x400 bayt")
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


MAX_VITAL = 10_000_000


def find_candidates(chain):
    """Zincir kayitlarindan mantikli HP/MP ciftlerini secer."""
    by = {}
    for (f, n), x in chain.items():
        by.setdefault(f, {})[n] = x
    out = []
    for f, d in sorted(by.items()):
        hp, mhp = d.get("hp", 0), d.get("maxhp", 0)
        mp, mmp = d.get("mp", 0), d.get("maxmp", 0)
        if 0 < hp <= mhp <= MAX_VITAL:
            out.append((f, "HP", hp, mhp))
        if 0 < mp <= mmp <= MAX_VITAL:
            out.append((f, "MP", mp, mmp))
    return out


def find_vitals_root(rpc, ko_pid, filled):
    """HP ve MP ciftleri gecerli bir kok adayini canli RPC ile bulur.

    Yapilandirilmis adaydir; ekrandaki gercek degerlerle bagimsiz eslesme
    kaniti degildir. Tek cift veya bozuk degerler root kabul edilmez.
    """
    addrs = {off: value for off, value in filled.items()
             if value and 0x00400000 <= value < 0x02000000}
    vals, chain, alive = sweep(rpc, ko_pid, addrs, kb.VITALS_OFFSETS,
                               "root adayi")
    if not alive:
        return None
    for field, object_base in sorted(vals.items()):
        hp = chain.get((field, "hp"))
        maxhp = chain.get((field, "maxhp"))
        mp = chain.get((field, "mp"))
        maxmp = chain.get((field, "maxmp"))
        pairs = ((hp, maxhp), (mp, maxmp))
        if all(cur is not None and mx is not None and 0 < cur <= mx <= MAX_VITAL
               for cur, mx in pairs) and is_plausible_ptr(object_base):
            return {
                "field": field,
                "root_slot": filled[field],
                "object_base": object_base,
                "hp": hp, "maxhp": maxhp, "mp": mp, "maxmp": maxmp,
                "root_source": "vitals_candidate",
            }
    return None


def find_maxima_root(rpc, ko_pid, max_hp, max_mp, timeout=180):
    """maxHP ve maxHP+0x688=maxMP eslesmesinden root nesnelerini bulur.

    Current HP/MP max'tan farkli oldugunda esit-cift taramasi bos donebilir;
    bu tarama yalniz max degerleri kullanir. Doner: [root_address, ...].
    """
    bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll"])
    api = kb.kernel32_api_addresses(bases)
    agent, info = kb.build_maxima_root_agent(max_hp, max_mp, api)
    result = rpc.exec(ko_pid, agent, timeout=timeout)
    if not result or result.get("status") != 0 or not result.get("eax"):
        return []
    page = result["eax"]
    diag = (0, 0, 0, 0)
    deadline = time.time() + timeout
    while time.time() < deadline:
        response = rpc.read(ko_pid, page + info["diag_off"], 16)
        if response and response.get("status") == 0 \
                and len(response.get("data", b"")) == 16:
            diag = struct.unpack("<IIII", response["data"])
            if diag[0] == 0xAA:
                break
        time.sleep(0.1)
    if diag[0] != 0xAA or diag[3] < info["result_off"]:
        return []
    count = (diag[3] - info["result_off"]) // 8
    raw = b""
    address = page + info["result_off"]
    remaining = count * 8
    while remaining > 0:
        size = min(0x400, remaining)
        response = rpc.read(ko_pid, address, size)
        if not response or response.get("status") != 0:
            return []
        raw += response["data"]
        address += size
        remaining -= size
    records = [struct.unpack_from("<II", raw, i)
               for i in range(0, len(raw) - 7, 8)]
    return [root for index, root in records if index == 0]


def find_root_signature(rpc, ko_pid, timeout=180,
                        min_vital=100, max_vital=1000000, **options):
    """Kullanici HP/MP degeri olmadan HP/MP/kok imzasindan root bulur.

    Kosul: maxHP/HP ve maxHP+0x688=maxMP yapilari makul aralikta ve
    A-0x20'de 1..16 arasi inline ad uzunlugu. Doner: [root_address, ...].
    options: allow_zero_current, min_coord, max_coord, result_capacity.
    """
    bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll"])
    api = kb.kernel32_api_addresses(bases)
    agent, info = kb.build_root_signature_agent(
        api, min_vital=min_vital, max_vital=max_vital, **options)
    result = rpc.exec(ko_pid, agent, timeout=timeout)
    if not result or result.get("status") != 0 or not result.get("eax"):
        return []
    page = result["eax"]
    diag = (0, 0, 0, 0)
    deadline = time.time() + timeout
    while time.time() < deadline:
        response = rpc.read(ko_pid, page + info["diag_off"], 16)
        if response and response.get("status") == 0 \
                and len(response.get("data", b"")) == 16:
            diag = struct.unpack("<IIII", response["data"])
            if diag[0] == 0xAA:
                break
        time.sleep(0.1)
    if diag[0] != 0xAA or diag[3] < info["result_off"]:
        return []
    count = (diag[3] - info["result_off"]) // 8
    raw = b""
    address = page + info["result_off"]
    remaining = count * 8
    while remaining > 0:
        size = min(0x400, remaining)
        response = rpc.read(ko_pid, address, size)
        if not response or response.get("status") != 0:
            return []
        raw += response["data"]
        address += size
        remaining -= size
    records = [struct.unpack_from("<II", raw, i)
               for i in range(0, len(raw) - 7, 8)]
    return [root for index, root in records if index == 0]


def validate_root_candidate(rpc, ko_pid, root,
                            min_vital=100, max_vital=1000000):
    """Bir root adayini gercek RPC okumalariyla dogrular.

    Doner: {"root", "hp", "maxhp", "mp", "maxmp", "x", "y", "name_len"}
    veya gecersizse None. Ad icerigi loglanmaz; yalniz uzunluk doner.
    """
    import math
    if not is_plausible_ptr(root):
        return None

    def u32(addr):
        value = rpc.u32(ko_pid, addr)
        return value

    maxhp = u32(root + 0x6D4)
    hp = u32(root + 0x6D8)
    maxmp = u32(root + 0xD5C)
    mp = u32(root + 0xD60)
    if any(value is None for value in (maxhp, hp, maxmp, mp)):
        return None
    if not (min_vital <= maxhp <= max_vital
            and min_vital <= maxmp <= max_vital):
        return None
    if not (0 <= hp <= maxhp and 0 <= mp <= maxmp):
        return None

    def read(addr, size):
        response = rpc.read(ko_pid, addr, size)
        if not response or response.get("status") != 0:
            return None
        data = response.get("data", b"")
        return data if len(data) == size else None

    name_blob = read(root + 0x6A4, 20)
    if name_blob is None:
        return None
    name_len = struct.unpack_from("<I", name_blob, 16)[0]
    if not 1 <= name_len <= 16:
        return None
    name = name_blob[:name_len]
    if not (0x41 <= name[0] <= 0x7A) or any(
            not 0x20 <= byte <= 0x7E for byte in name):
        return None
    xb = read(root + 0x3CC, 4)
    yb = read(root + 0x3D4, 4)
    if xb is None or yb is None:
        return None
    x = struct.unpack("<f", xb)[0]
    y = struct.unpack("<f", yb)[0]
    if not (math.isfinite(x) and math.isfinite(y)):
        return None
    if abs(x) > 100000.0 or abs(y) > 100000.0:
        return None
    return {"root": root, "hp": hp, "maxhp": maxhp, "mp": mp,
            "maxmp": maxmp, "x": x, "y": y, "name_len": name_len}


def find_root_auto(rpc, ko_pid, timeout=180, min_vital=100,
                   max_vital=1000000):
    """Otomatik root: once dar imza, sonra gevsek yedek tarama + dogrulama.

    Dar tarama: HP/MP>0, |koordinat| 10..10000, 512 sonuc.
    Gevsek yedek: HP/MP=0 kabul, |koordinat| 0..100000, 1024 sonuc.
    Her aday validate_root_candidate ile gercek okumalarla suzulur.
    """
    def run(options):
        candidates = find_root_signature(
            rpc, ko_pid, timeout=timeout, min_vital=min_vital,
            max_vital=max_vital, **options)
        valid = []
        for root in candidates:
            if root in valid:
                continue
            info = validate_root_candidate(
                rpc, ko_pid, root, min_vital=min_vital,
                max_vital=max_vital)
            if info is not None:
                valid.append(root)
        return valid

    primary = run({})
    if primary:
        return primary
    return run({"allow_zero_current": True, "min_coord": 0.0,
                "max_coord": 100000.0, "result_capacity": 1024})


def scan_roots_for_values(rpc, ko_pid, filled, values, span=0x1000, stats=None):
    """Profil root nesnelerinde gercek degerleri sinirli alanda arar.

    Doner: [{field, root_slot, object_base, address, value, width}].
    """
    patterns = {}
    for value in values:
        patterns[(value, 4)] = struct.pack("<I", value)
        patterns[(value, 2)] = struct.pack("<H", value & 0xFFFF)
    addrs = {off: value for off, value in filled.items()
             if value and 0x00400000 <= value < 0x02000000}
    if stats is not None:
        stats.update({"root_candidates": len(addrs), "objects_read": 0,
                      "read_calls": 0, "read_errors": 0, "bytes_scanned": 0})
    hits = []
    for field, root_slot in sorted(addrs.items()):
        object_base = rpc.u32(ko_pid, root_slot)
        if not is_plausible_ptr(object_base):
            continue
        if stats is not None:
            stats["objects_read"] += 1
        for offset in range(0, span, 0x400):
            address = object_base + offset
            if stats is not None:
                stats["read_calls"] += 1
            response = rpc.read(ko_pid, address, min(0x400, span - offset))
            if not response or response["status"] != 0:
                if stats is not None:
                    stats["read_errors"] += 1
                continue
            data = response["data"]
            if stats is not None:
                stats["bytes_scanned"] += len(data)
            for (value, width), pattern in patterns.items():
                start = 0
                while True:
                    found = data.find(pattern, start)
                    if found < 0:
                        break
                    hits.append({
                        "field": field, "root_slot": root_slot,
                        "object_base": object_base,
                        "address": address + found,
                        "value": value, "width": width,
                    })
                    start = found + 1
    return hits


def find_third_text_root(rpc, ko_pid, filled):
    """third_text pointer/uzunlugu gecerli bir kok adayini RPC'de bulur."""
    addrs = {off: value for off, value in filled.items()
             if value and 0x00400000 <= value < 0x02000000}
    for field, root_slot in sorted(addrs.items()):
        object_base = rpc.u32(ko_pid, root_slot)
        if not is_plausible_ptr(object_base):
            continue
        pointer = rpc.u32(ko_pid, object_base + filled[dp.FIELD_OFF_750])
        length = rpc.u32(ko_pid, object_base + filled[dp.FIELD_OFF_754])
        if is_plausible_ptr(pointer) and length is not None and 16 <= length <= 255:
            return {
                "field": field,
                "root_slot": root_slot,
                "object_base": object_base,
                "third_pointer": pointer,
                "third_length": length,
                "root_source": "third_text_candidate",
            }
    return None


def discover_heartbeat(filled, rpc, ko_pid, user_id, password,
                       root_slot_override=None, root_object_override=None):
    """Kesif ozetini RPC'den uretir; heartbeat gondermez ve metin sizmaz."""
    parts = dp.heartbeat_parts_from_rpc(
        filled, rpc, ko_pid, root_slot_override=root_slot_override,
        root_object_override=root_object_override)
    third = parts["third_text"]
    result = {key: value for key, value in parts.items() if key != "third_text"}
    ct_len = 38 + len(user_id.encode("ascii")) + len(password.encode("ascii")) + len(third)
    result.update({
        "third_text_len": len(third),
        "third_text_sha256": hashlib.sha256(third).hexdigest(),
        "expected_ct_len": ct_len,
        "expected_frame_total": 37 + ct_len,
    })
    return result


def wait_for_character_ready(path, launcher_proc=None, poll=0.5):
    """Sure siniri olmadan kullanici bayragini bekler; erken kapanisi bildirir."""
    while not os.path.exists(path):
        if launcher_proc is not None and launcher_proc.poll() is not None:
            raise RuntimeError("kullanici hazir olmadan launcher kapandi")
        time.sleep(poll)


def discovery_error_text(error):
    address = getattr(error, "address", None)
    suffix = f" adres={address:#x}" if type(address) is int else ""
    return f"{type(error).__name__}: {error}{suffix}"


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--replace", action="store_true",
                    help="acik oyun/launcher varsa once kapat")
    ap.add_argument("--keep", action="store_true",
                    help="is bitince testin actigi oyunu kapatma")
    ap.add_argument("--discover-heartbeat", action="store_true",
                    help="profil alanlarini kesfet; heartbeat GONDERME")
    ap.add_argument("--wait-for-user", action="store_true",
                    help="kesiften once kullanici bayragini suresiz bekle")
    ap.add_argument("--attach-launcher", action="store_true",
                    help="acik launcher'a baglan; Start'a kullanici basar")
    args = ap.parse_args(argv)
    if args.wait_for_user:
        try:
            os.remove(USER_READY)
        except OSError:
            pass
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
    if args.attach_launcher and any(n.lower() == "knightonline.exe" for _p, n in cur):
        log("HATA: KO zaten acik; attach icin yalniz Launcher acik olmali")
        return 1
    if cur and not args.replace and not args.attach_launcher:
        log(f"HATA: oyun/launcher zaten calisiyor {cur}. Once kapat ya da "
            f"--replace kullan (bu arac normalde surecleri kapatmaz).")
        return 1
    if cur and not args.attach_launcher:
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
    import atexit
    atexit.register(session.close)
    if not addrs:
        log("profil KO adresi icermiyor")
        return 3
    log(f"{rel()} profil hazir: {len(entries)} kayit, {len(addrs)} KO adresi")

    for p in (CMD, RES):
        if os.path.exists(p):
            os.remove(p)
    proc = None
    btn = None
    launcher_pid = None
    if args.attach_launcher:
        log(f"{rel()} acik launcher araniyor (Start'a henuz basma)")
    else:
        proc = sp.Popen([LAUNCHER], cwd=GAME)
        launcher_pid = proc.pid
        log(f"{rel()} launcher baslatildi pid={proc.pid}")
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

    if args.attach_launcher:
        log(f"{rel()} RPC hazir; Start'a sen bas, KO bekleniyor")
    else:
        # buton etkinlesene kadar bekle ve tikla
        deadline = time.time() + 90
        while time.time() < deadline and not fb.u.IsWindowEnabled(btn):
            time.sleep(0.3)
        kb.run_code_in_process(launcher_pid, kb.build_click_shellcode(btn, u32))
        log(f"{rel()} tiklandi")

    ko_pid = None
    deadline = None if args.attach_launcher and args.wait_for_user else time.time() + 40
    while deadline is None or time.time() < deadline:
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

    discovery_ok = True
    if args.discover_heartbeat:
        if args.wait_for_user:
            log(f"KULLANICI BEKLENIYOR: karaktere girince hazir bayragi "
                f"olusturulacak: {USER_READY}")
            wait_for_character_ready(USER_READY, launcher_proc=proc)
            log("kullanici hazir; heartbeat kesfi tek sefer yapiliyor")
        discovery_deadline = time.time() + 120
        waiting = True
        while True:
            try:
                filled = dp.apply_profile(entries, 1)
                summary = discover_heartbeat(filled, rpc, ko_pid,
                                             user_id, password)
                for key, value in summary.items():
                    log(f"  heartbeat kesif {key}={value}")
                log("heartbeat kesfi tamam; mode/final icin yeni heartbeat GONDERILMEDI")
                break
            except Exception as error:
                if args.wait_for_user:
                    discovery_ok = False
                    log(f"heartbeat kesfi basarisiz: {discovery_error_text(error)}")
                    break
                if waiting:
                    log(f"kesif verisi bekleniyor (en fazla 120 sn): "
                        f"{discovery_error_text(error)}")
                    waiting = False
                if time.time() >= discovery_deadline:
                    discovery_ok = False
                    log(f"heartbeat kesfi basarisiz: {discovery_error_text(error)}")
                    break
                time.sleep(5)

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
    return 0 if discovery_ok else 4


if __name__ == "__main__":
    raise SystemExit(main())
