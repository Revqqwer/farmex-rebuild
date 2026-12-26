"""Orijinal Farmex botunun lisans giris semasini salt-okunur gozlemler.

K1 kanali: kullanici orijinal botla giris yaptiktan sonra bu arac bot
surecinin bellegini ReadProcessMemory ile okur. Hicbir yazma, enjeksiyon,
ag baglantisi veya yeniden deneme dongusu yapmaz.

Aranan kanitlar:
  * tip-1 isteginin duz metni: [32B key][16B AAD][b1][b2][u8+ID]...
    (alan sirasi, b1/b2 ve diger alanlarin uzunluk/siniflari),
  * AA55...55AA frame'leri: istek (tip 1/7/8/9/10, 265B) ve muhurlu
    yanit/heartbeat tipleri (101/104/105/106/120/0xc9 vb.).

Gizlilik: ID/PW, 32B anahtar, 16B AAD ve diger alanlarin DUZ METNI rapora
yazilmaz; yalniz uzunluk, sinif ve SHA-256 ozetleri kaydedilir. Ham bellek
anlik goruntusu diske yazilmaz.

Kullanim (yönetici terminal, bot giris yapmis durumdayken):
  python tools/orig_login_probe.py --name farmex
  python tools/orig_login_probe.py --pid 1234
  python tools/orig_login_probe.py --list
"""
import argparse
import ctypes
import hashlib
import json
import os
import struct
import sys
import time
from ctypes import wintypes

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

import farmex_auth_client as base

# Muhurlu/istek frame tipleri; rapor gurultusunu sinirlar.
KNOWN_FRAME_TYPES = frozenset((
    0x01, 0x02, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x10,
    0x65, 0x66, 0x67, 0x68, 0x69, 0x6A, 0x78, 0xC9,
))
REQUEST_TYPES = frozenset((0x01, 0x07, 0x08, 0x09, 0x0A))

MEM_COMMIT = 0x1000
PAGE_GUARD = 0x100
READABLE_PROTECTIONS = frozenset((0x02, 0x04, 0x08, 0x20, 0x40, 0x80))
MAX_32BIT_ADDRESS = 0x7FFF0000


def sha256_short(data):
    return hashlib.sha256(data).hexdigest()


def iter_frame_candidates(buf, offset=0):
    """Bellek tamponundaki gecerli AA55...55AA frame adaylarini verir.

    Yalniz yapilandirilmis ozet doner; frame'in kendisi donmez.
    """
    out = []
    start = 0
    while True:
        i = buf.find(b"\xaa\x55", start)
        if i < 0:
            break
        start = i + 1
        if i + 7 > len(buf):
            continue
        try:
            total = base.deobfuscate_length(struct.unpack_from("<H", buf, i + 2)[0])
        except Exception:
            continue
        if total < 7 or total > 0x3000 or i + total > len(buf):
            continue
        if buf[i + total - 2:i + total] != b"\x55\xaa":
            continue
        frame_type = buf[i + 4]
        if frame_type not in KNOWN_FRAME_TYPES:
            continue
        frame = buf[i:i + total]
        item = {
            "offset": offset + i,
            "frame_type": frame_type,
            "total_len": total,
            "sha256": sha256_short(frame),
        }
        if frame_type in REQUEST_TYPES and total == 265 and \
                struct.unpack_from("<H", frame, 5)[0] == 0x100:
            item["kind"] = "rsa_login_request"
            item["ct_len"] = 0x100
        elif total >= 37:
            ct_len = struct.unpack_from("<H", frame, 17)[0]
            if 19 + ct_len + 18 == total:
                item["kind"] = "sealed_frame"
                item["ct_len"] = ct_len
            else:
                item["kind"] = "other_frame"
        else:
            item["kind"] = "other_frame"
        out.append(item)
    return out


def classify_field(raw, user_id=None, password=None):
    if user_id is not None and raw == user_id:
        return "id"
    if password is not None and raw == password:
        return "pw"
    if raw == b"Undefined":
        return "undefined"
    if not raw:
        return "empty"
    parts = raw.split(b".")
    if len(parts) == 4 and all(p.isdigit() and len(p) <= 3 for p in parts):
        return "ipv4"
    return "other"


def parse_length_fields(buf, pos, count, user_id, password):
    """pos'tan itibaren `count` adet [u8 len][bytes] alanini ayristirir."""
    fields = []
    for _ in range(count):
        if pos >= len(buf):
            return None
        size = buf[pos]
        pos += 1
        if pos + size > len(buf):
            return None
        raw = buf[pos:pos + size]
        fields.append({
            "len": size,
            "kind": classify_field(raw, user_id, password),
            "sha256": sha256_short(raw),
        })
        pos += size
    return fields, pos


def find_type1_candidates(buf, user_id, password, offset=0):
    """[32B key][16B AAD][b1][b2] + 6 alan duzenini arar.

    user_id/password yalniz arama ve siniflandirma icin kullanilir; rapora
    duz metin olarak yazilmaz.
    """
    uid = user_id.encode("ascii") if isinstance(user_id, str) else bytes(user_id)
    pw = password.encode("ascii") if isinstance(password, str) else bytes(password)
    if not uid or len(uid) > 255:
        return []
    out = []
    needle = bytes([len(uid)]) + uid
    start = 0
    while True:
        j = buf.find(needle, start)
        if j < 0:
            break
        start = j + 1
        key_pos = j - 50
        if key_pos < 0:
            continue
        parsed = parse_length_fields(buf, j + 1 + len(uid), 5, uid, pw)
        if parsed is None:
            continue
        tail, _end = parsed
        fields = [{
            "len": len(uid), "kind": "id", "sha256": sha256_short(uid),
        }] + tail
        if fields[1]["kind"] != "pw" or fields[1]["sha256"] != sha256_short(pw):
            continue
        out.append({
            "offset": offset + key_pos,
            "b1": buf[j - 2],
            "b2": buf[j - 1],
            "key32_sha256": sha256_short(buf[key_pos:key_pos + 32]),
            "aad16_sha256": sha256_short(buf[key_pos + 32:key_pos + 48]),
            "fields": fields,
        })
    return out


class _MBI(ctypes.Structure):
    _fields_ = [
        ("BaseAddress", ctypes.c_void_p),
        ("AllocationBase", ctypes.c_void_p),
        ("AllocationProtect", wintypes.DWORD),
        ("PartitionId", wintypes.WORD),
        ("RegionSize", ctypes.c_size_t),
        ("State", wintypes.DWORD),
        ("Protect", wintypes.DWORD),
        ("Type", wintypes.DWORD),
    ]


def find_processes(name_part=None):
    import farmex_bot as fb
    rows = fb.ko_list()
    if name_part is None:
        return rows
    needle = name_part.casefold()
    return [r for r in rows if needle in r[1].casefold()]


def scan_process(pid, user_id, password, max_bytes=256 * 1024 * 1024,
                 chunk_size=1024 * 1024):
    """Sureci tek gecis tarar; yalniz ozet JSON doner."""
    import manual_map as mm
    k = mm._kernel()
    k.VirtualQueryEx.argtypes = [
        wintypes.HANDLE, ctypes.c_void_p, ctypes.POINTER(_MBI), ctypes.c_size_t]
    k.VirtualQueryEx.restype = ctypes.c_size_t
    h = k.OpenProcess(0x0010 | 0x0400, False, pid)  # VM_READ | QUERY_INFORMATION
    if not h:
        raise mm.ManualMapError(ctypes.get_last_error(), "OpenProcess basarisiz")
    report = {
        "pid": pid,
        "scanned_bytes": 0,
        "readable_regions": 0,
        "read_errors": 0,
        "type1_candidates": [],
        "frames": [],
        "truncated": False,
    }
    try:
        addr = 0x10000
        while addr < MAX_32BIT_ADDRESS:
            mbi = _MBI()
            got = k.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi),
                                   ctypes.sizeof(mbi))
            if not got:
                break
            region = int(mbi.RegionSize or 0)
            base_addr = int(mbi.BaseAddress or addr)
            if region <= 0:
                break
            readable = (mbi.State == MEM_COMMIT and
                        (mbi.Protect & 0xFF) in READABLE_PROTECTIONS and
                        not (mbi.Protect & PAGE_GUARD))
            if readable and report["scanned_bytes"] < max_bytes:
                report["readable_regions"] += 1
                pos = 0
                while pos < region and report["scanned_bytes"] < max_bytes:
                    size = min(chunk_size, region - pos,
                               max_bytes - report["scanned_bytes"])
                    at = base_addr + pos
                    try:
                        data = mm._read(k, h, at, size)
                    except mm.ManualMapError:
                        report["read_errors"] += 1
                        break
                    report["scanned_bytes"] += len(data)
                    for item in iter_frame_candidates(data, at):
                        report["frames"].append(item)
                    for item in find_type1_candidates(data, user_id, password, at):
                        report["type1_candidates"].append(item)
                    pos += size
            addr = base_addr + region
        if report["scanned_bytes"] >= max_bytes:
            report["truncated"] = True
    finally:
        k.CloseHandle(h)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pid", type=int)
    parser.add_argument("--name", default="farmex",
                        help="surec exe adinda aranacak parca (varsayilan farmex)")
    parser.add_argument("--list", action="store_true",
                        help="eslesen surecleri listele, bellek okuma")
    parser.add_argument("--settings", default=None,
                        help="Settings.ini yolu (ID/PW yalniz arama icin)")
    parser.add_argument("--max-mb", type=int, default=256)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)

    if args.pid is None:
        matches = find_processes(args.name)
        print("eslesen surecler:",
              [(pid, name) for pid, name, _t, _pp in matches])
        if args.list:
            return 0
        if len(matches) != 1:
            print("tek bir hedef gerekli; --pid ver veya --name daralt")
            return 2
        pid = matches[0][0]
    else:
        pid = args.pid
        if args.list:
            print("pid:", pid)
            return 0

    import farmex_bot as fb
    settings = args.settings or fb.DEFAULT_SETTINGS
    user_id, password = fb.read_bot_credentials(settings)
    print(f"hedef pid={pid}; salt-okunur tarama basliyor (kimlik yazilmaz)")
    report = scan_process(pid, user_id, password,
                          max_bytes=max(1, args.max_mb) * 1024 * 1024)
    report["process_name"] = args.name
    report["scanned_at_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    report["privacy"] = "no plaintext credentials, keys or raw memory written"
    out = args.out or os.path.join(
        os.environ.get("TEMP", r"C:\Temp"), "opencode",
        "orig_login_probe_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("okunan bayt:", report["scanned_bytes"],
          "bolge:", report["readable_regions"],
          "okuma hatasi:", report["read_errors"])
    print("tip-1 adayi:", len(report["type1_candidates"]),
          "frame adayi:", len(report["frames"]))
    for item in report["type1_candidates"][:5]:
        print("tip-1:", hex(item["offset"]), "b1=", item["b1"], "b2=", item["b2"],
              "alanlar=", [(f["kind"], f["len"]) for f in item["fields"]])
    for item in report["frames"][:12]:
        print("frame:", hex(item["offset"]), item["kind"],
              "tip=", item["frame_type"], "toplam=", item["total_len"])
    print("rapor:", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
