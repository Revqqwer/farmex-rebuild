# Damon oyun profili: tip-120 heartbeat yukunun kayitlari + alan doldurma.
#
# Kanit (Damon statik, 22 Ara 2026):
# - Tip-120 alicisi (0x5016a0): yuk [u16le sayi] + sayi x
#   [u8 anahtarUzunlugu][anahtar][u32le deger] duzenindedir
#   (ayristirici 0x4cd9e4, harita dugumu +0x28'de u32 deger saklar).
# - Yuku haritaya ekler, sonra moda gore doldurucu cagrilir:
#   mod 1 -> 0x504744 (211 alan), mod 2 -> 0x4ea91c (197 alan).
#   Doldurucu yapisi &0x55e5a4 alir; her alan icin
#   deger = harita[anahtar] (yoksa 0) yazilir (getter 0x4cf2e8/0x4cf068).
# - Mod bayti [0x55e5ae]: mod belirleyici 0x4a237c, exe dizini/
#   yolunda "steam_api.dll" kontrolu yapar (varsa 2, yoksa 1).
#   Tip-1 giristeki ilk bayt alanidir.
# - Yapidan bilinen alanlar (taban 0x55e5a4):
#   +0x40 kok (0x55e5e4), +0x44 (0x55e5e8), +0x48 baglam (0x55e5ec),
#   +0x54 islev (0x55e5f8), +0x1AC (0x55e750), +0x1B0 (0x55e754).

import hashlib
import json
import math
import os
import struct
import time

from damon_profile_keys import PROFILE_KEYS_BY_MODE
from damon_session import HeartbeatObservation
from json_documents import load_unique_json

# Profil yapisi taban VA'si (Damon tercih edilen tabani).
PROFILE_STRUCT_BASE = 0x55E5A4

# Siklikla kullanilan alan ofsetleri (tabana gore).
FIELD_ROOT = 0x40
FIELD_CTX = 0x48
FIELD_FN = 0x54
FIELD_OFF_750 = 0x1AC
FIELD_OFF_754 = 0x1B0

# 0x500ce0 heartbeat kurucusunun kullandigi KO-nesne ofsetleri.
FIELD_HEARTBEAT_GETTER_D_NUMERATOR = 0x18C
FIELD_HEARTBEAT_GETTER_D_DENOMINATOR = 0x190
FIELD_HEARTBEAT_GETTER_B = 0x198
FIELD_HEARTBEAT_GETTER_C = 0x1A4
FIELD_HEARTBEAT_DWORD_A = 0x1B4
FIELD_HEARTBEAT_GETTER_A = 0x1B8
FIELD_HEARTBEAT_DWORD_E = 0x1CC
FIELD_HEARTBEAT_DWORD_F = 0x1D4


class ProfileParseError(ValueError):
    pass


def parse_profile_payload(payload):
    """Tip-120 yukunu {anahtar: deger} haritasina cevirir.

    Duzen: [u16le kayitSayisi] (kayit = [u8 anahtarUzunlugu][anahtar]
    [u32le deger])*. Kisa veya bozuk yukte ProfileParseError firlatir;
    Damon davranisi (0x4cd9e4) sinir asiminda kaydi atlayip durur,
    burada ayni sekilde asiri kayitlar sessizce yok sayilir.
    """
    if len(payload) < 2:
        raise ProfileParseError("yuk 2 bayttan kisa")
    count = struct.unpack_from("<H", payload, 0)[0]
    entries = {}
    cursor = 2
    total = len(payload)
    for _ in range(count):
        if cursor >= total:
            break
        key_len = payload[cursor]
        cursor += 1
        if cursor + key_len + 4 > total:
            break
        key = payload[cursor:cursor + key_len].decode("ascii", "replace")
        cursor += key_len
        value = struct.unpack_from("<I", payload, cursor)[0]
        cursor += 4
        entries[key] = value
    return entries


def apply_profile(entries, mode):
    """Haritayi modun alan tablosuna uygular: {ofset: deger, ...}.

    Eksik anahtar 0 ile doldurulur (Damon getter semantigi).
    """
    table = PROFILE_KEYS_BY_MODE[mode]
    return {offset: entries.get(key, 0) for offset, key in table}


def _game_identity(game_path):
    with open(game_path, "rb") as stream:
        data = stream.read()
    return {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def save_profile_cache(entries, cache_path, game_path):
    """Iyi profili oyun kimligiyle atomik saklar; kimlik alani icermez."""
    identity = _game_identity(game_path)
    document = {
        "version": 1,
        "mode": 1,
        "game_path": os.path.abspath(game_path),
        "game_size": identity["size"],
        "game_sha256": identity["sha256"],
        "saved_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "entries": entries,
    }
    os.makedirs(os.path.dirname(os.path.abspath(cache_path)), exist_ok=True)
    temporary = cache_path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as stream:
        json.dump(document, stream, sort_keys=True)
        stream.write("\n")
    os.replace(temporary, cache_path)


def load_profile_cache(cache_path, game_path):
    """Ayni oyun kimligindeki profili okur; eski/bozuk kaydi reddeder."""
    identity = _game_identity(game_path)
    with open(cache_path, encoding="utf-8") as stream:
        document = load_unique_json(stream.read(), "Damon profil onbellegi")
    if not isinstance(document, dict):
        raise ValueError("profil onbellegi nesne degil")
    if (document.get("version") != 1 or document.get("mode") != 1
            or document.get("game_size") != identity["size"]
            or document.get("game_sha256") != identity["sha256"]
            or os.path.normcase(os.path.abspath(document.get("game_path", "")))
            != os.path.normcase(os.path.abspath(game_path))):
        raise ValueError("profil onbellegi oyun kimligiyle uymuyor")
    entries = document.get("entries")
    if not isinstance(entries, dict) or not entries:
        raise ValueError("profil onbellegi bos")
    for key, value in entries.items():
        if (type(key) is not str or not 0 <= len(key) <= 255
                or type(value) is not int or not 0 <= value <= 0xFFFFFFFF):
            raise ValueError("profil onbellegi gecersiz kayit iceriyor")
    return entries


def profile_global_values(entries, mode):
    """{Damon_global_VA: deger} ozeti uretir (kok/baglam/islev/offsetler)."""
    filled = apply_profile(entries, mode)
    return {
        PROFILE_STRUCT_BASE + off: val
        for off, val in filled.items()
    }


def heartbeat_mode_code(selector):
    """0x500e0b-0x500e58: [0x56f44c] secicisini heartbeat baytina cevirir."""
    return {0: 1, 1: 2, 2: 3, 3: 4}.get(selector, 0xFF)


def heartbeat_submode_code(probe_is_one, global_56f5a0,
                           global_56f454, global_56f460):
    """0x500E58-0x500EE1: heartbeat ikinci baytini statik dallarla hesaplar."""
    values = (probe_is_one, global_56f5a0, global_56f454, global_56f460)
    if any(type(value) is not bool for value in values):
        raise ValueError("submode kosullari bool olmali")
    if not probe_is_one:
        return 0x33 if global_56f5a0 else 0x0A
    if global_56f454:
        if global_56f460:
            return 0x01
        return 0x34 if global_56f5a0 else 0x02
    return 0x35 if global_56f5a0 else 0x09


def _signed_qword(value):
    if type(value) is not int or not 0 <= value <= 0xFFFFFFFFFFFFFFFF:
        raise ValueError("QWORD 0..0xFFFFFFFFFFFFFFFF olmali")
    return value - 0x10000000000000000 if value & 0x8000000000000000 else value


def heartbeat_getter_d_from_qwords(numerator, denominator):
    """0x500d14-0x500d34: signed A / (signed B * 100), AL.

    _llmul dusuk 64 biti korur; _lldiv sifira dogru keser. Bolen sifirsa
    deger uydurulmaz.
    """
    a = _signed_qword(numerator)
    b = _signed_qword(denominator)
    divisor = _signed_qword((b * 100) & 0xFFFFFFFFFFFFFFFF)
    if divisor == 0:
        raise ValueError("getter_d boleni sifir")
    quotient = abs(a) // abs(divisor)
    if (a < 0) != (divisor < 0):
        quotient = -quotient
    if not -0x8000000000000000 <= quotient <= 0x7FFFFFFFFFFFFFFF:
        raise ValueError("getter_d isaretli 64-bit bolum tasmasti")
    return quotient & 0xFF


def _heartbeat_int32(value):
    """0x45eca4 float okuma + 0x50efae donusumu icin sinirli model."""
    if not math.isfinite(value):
        raise ValueError("heartbeat float alani sonlu olmali")
    result = int(value)  # Delphi ftol: sifira dogru kesme
    if not -0x80000000 <= result <= 0x7FFFFFFF:
        raise ValueError("heartbeat float donusumu isaretli 32-bit aralikta degil")
    return result & 0xFFFFFFFF


def heartbeat_parts_from_profile(
        filled, *, read_dword, read_qword, read_float, read_text,
        root_slot_override=None, root_object_override=None):
    """Kesif amacli ham heartbeat alanlarini okur; runtime flag gerekmez.

    Donen sozluk third_text ham verisini de icerir; raporlarken yalniz
    uzunluk/hash kullanilmalidir. Okuma hatasinda deger uydurulmaz.
    """
    root_slot = (filled[FIELD_ROOT] if root_slot_override is None
                 else root_slot_override)
    if root_object_override is not None:
        object_base = root_object_override
        if not 0x10000 <= object_base < 0xFFFF0000:
            raise ValueError("kok nesne tabani gecersiz")
    else:
        if root_slot == 0:
            raise ValueError("kok slot 0; profilde root anahtari yok")
        object_base = read_dword(root_slot)
        if object_base == 0:
            raise ValueError(f"kok nesne tabani 0 (root_slot={root_slot:#x})")

    def dword_at(field):
        return read_dword(object_base + filled.get(field, 0))

    def low_byte_at(field):
        return dword_at(field) & 0xFF

    def float_dword_at(field):
        return _heartbeat_int32(read_float(object_base + filled.get(field, 0)))

    getter_d_value = heartbeat_getter_d_from_qwords(
        read_qword(object_base + filled.get(
            FIELD_HEARTBEAT_GETTER_D_NUMERATOR, 0)),
        read_qword(object_base + filled.get(
            FIELD_HEARTBEAT_GETTER_D_DENOMINATOR, 0)))

    third_pointer = dword_at(FIELD_OFF_750)
    third_length = dword_at(FIELD_OFF_754)
    if third_length < 16:
        # Orijinal 0x464150 dali: pointer degeri degil, kok+ofset adresinden
        # en fazla 0xFF bayt okunur; AnsiString'e donusumde ilk NUL'da biter.
        third_text = read_text(object_base + filled[FIELD_OFF_750], 0xFF)
        third_raw = (third_text.encode("latin-1")
                     if isinstance(third_text, str) else bytes(third_text))
        third_raw = third_raw.split(b"\x00", 1)[0]
    else:
        if third_length > 255:
            raise ValueError("third_text u8 uzunluk alanina sigmiyor")
        third_text = read_text(third_pointer, third_length)
        third_raw = (third_text.encode("latin-1")
                     if isinstance(third_text, str) else bytes(third_text))
        if len(third_raw) != third_length:
            raise ValueError("third_text okunan ve bildirilen uzunluklar farkli")
    return {
        "getter_a": low_byte_at(FIELD_HEARTBEAT_GETTER_A),
        "getter_b": low_byte_at(FIELD_HEARTBEAT_GETTER_B),
        "getter_c": low_byte_at(FIELD_HEARTBEAT_GETTER_C),
        "getter_d": getter_d_value,
        "dword_a": dword_at(FIELD_HEARTBEAT_DWORD_A),
        "word_a": 0,
        "dword_b": 0,
        "dword_c": 0,
        "dword_d": 0,
        "dword_e": float_dword_at(FIELD_HEARTBEAT_DWORD_E),
        "dword_f": float_dword_at(FIELD_HEARTBEAT_DWORD_F),
        "third_text": third_raw,
    }


def heartbeat_observation_from_profile(
        filled, *, flag_byte, mode_code, submode_byte, final_flag,
        read_dword, read_qword, read_float, read_text,
        root_slot_override=None, root_object_override=None):
    """KO profilindeki ofsetlerden gozlemli heartbeat alanlarini uretir.

    filled: apply_profile ciktisi; degerler dogrudan heartbeat degeri degil,
    kok nesnedeki alan ofsetleridir. read_dword(adres) orijinal 0x45eb30,
    read_qword(adres) 0x45eaf8, read_float(adres) 0x45eca4,
    read_text(adres, uzunluk) uzak dize okuma saglayicisidir.
    Okuma hatasinda deger uydurulmaz; saglayici hatasi
    cagirana iletilir. third_text <16 bayt oldugunda kok+ofsetten
    NUL sonlandirmali inline dize okunur.
    """
    parts = heartbeat_parts_from_profile(
        filled, read_dword=read_dword, read_qword=read_qword,
        read_float=read_float, read_text=read_text,
        root_slot_override=root_slot_override,
        root_object_override=root_object_override)
    return HeartbeatObservation(
        flag_byte=flag_byte, mode_code=mode_code,
        submode_byte=submode_byte, final_flag=final_flag,
        **parts,
    )


def heartbeat_observation_from_rpc(filled, rpc, pid, **runtime_observations):
    """RpcMemoryReader uzerinden profil-gozlem baglantisini tek cagrida kurar.

    runtime_observations: flag_byte, mode_code ve final_flag.
    getter_d, profildeki iki QWORD alanindan hesaplanir.
    """
    from rpc_memory import RpcMemoryReader
    reader = RpcMemoryReader(rpc, pid)
    return heartbeat_observation_from_profile(
        filled,
        read_dword=reader.read_dword,
        read_qword=reader.read_qword,
        read_float=reader.read_float,
        read_text=reader.read_text,
        **runtime_observations,
    )


def heartbeat_parts_from_rpc(filled, rpc, pid, root_slot_override=None,
                             root_object_override=None):
    """Kesif icin runtime flag olmadan RPC ile ham profil alanlarini okur."""
    from rpc_memory import RpcMemoryReader
    reader = RpcMemoryReader(rpc, pid)
    return heartbeat_parts_from_profile(
        filled,
        read_dword=reader.read_dword,
        read_qword=reader.read_qword,
        read_float=reader.read_float,
        read_text=reader.read_text,
        root_slot_override=root_slot_override,
        root_object_override=root_object_override,
    )
