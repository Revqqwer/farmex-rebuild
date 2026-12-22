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

import struct

from damon_profile_keys import PROFILE_KEYS_BY_MODE

# Profil yapisi taban VA'si (Damon tercih edilen tabani).
PROFILE_STRUCT_BASE = 0x55E5A4

# Siklikla kullanilan alan ofsetleri (tabana gore).
FIELD_ROOT = 0x40
FIELD_CTX = 0x48
FIELD_FN = 0x54
FIELD_OFF_750 = 0x1AC
FIELD_OFF_754 = 0x1B0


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


def profile_global_values(entries, mode):
    """{Damon_global_VA: deger} ozeti uretir (kok/baglam/islev/offsetler)."""
    filled = apply_profile(entries, mode)
    return {
        PROFILE_STRUCT_BASE + off: val
        for off, val in filled.items()
    }
