# Gozlemli (observed) tip-2 heartbeat oturum akisi icin saf yardimcilar.
#
# Canli dogrulanan akis:
#   tip-1 giris -> ilk keep-alive tip-6 (profil) -> RPC ile root/observation
#   -> 30 sn aralikli observed tip-2 -> tip-201 ACK (veya tip-120 profil).
#
# Bu modul dosya/soket acmaz; DamonSession benzeri bir nesne ve okuma
# saglayicilariyla calisir. Gizli veri (kimlik, oturum anahtari, ham
# bellek) loglamaz.

import math
import time

import damon_profile as dp
import damon_session as ds

# Canli root'ta dogrulanan kisa inline ucuncu-dize ofsetleri. Sunucu
# profili bu iki anahtari gondermediginde yalnizca deneme/teshis akisinda
# kullanilir; varsayilan profil degerlerini degistirmez.
LIVE_THIRD_OFFSETS = (0x6A4, 0x6B4)

# Koordinat getter zinciri: eski global 0x554008 -> yeni profil alani
# +0x1CC (X ofseti); eski 0x554010 -> +0x1D4 (Y ofseti). Canli profilde
# +0x1D4 gelmediginde Y, X ofsetinin +8'inde dogrulandi (log19:
# root+0x3CC=834.1648559570312, root+0x3D4=480.7931213378906; +0x408/+0x410
# ayni cift). 08:47 ekran dogrulamasinda yeni root 0x3215B020'de
# root+0x3CC=837.9259643554688, root+0x3D4=491.2377319335938 okundu;
# kullanici ekrani El Morad 837,491 bildirdi. Bu bir canli gozlem
# varsayilanidir; alanlar geldiyse onlar kullanilir.
FIELD_COORD_X = 0x1CC
FIELD_COORD_Y = 0x1D4

# Hedef ID getter zinciri (eski 0x462630): root + profil +0x208 ofseti.
# 0 veya 0xFFFFFFFF "hedef yok" kabul edilir.
FIELD_TARGET_ID_OFFSET = 0x208
TARGET_NONE_VALUES = (0, 0xFFFFFFFF)


def read_target_id(filled, read_dword, root_object_base):
    """Profil +0x208 hedef-ofseti uzerinden hedef ID'sini okur.

    Hedef yoksa (alan 0 veya deger 0/0xFFFFFFFF) None doner.
    Okuma hatasi cagirana iletilir.
    """
    field = filled.get(FIELD_TARGET_ID_OFFSET, 0)
    if not field:
        return None
    value = read_dword((root_object_base + field) & 0xFFFFFFFF)
    if value in TARGET_NONE_VALUES:
        return None
    return value
COORD_X_FALLBACK = 0x3CC
COORD_Y_DELTA = 8


def read_current_coordinates(filled, read_float, root_object_base):
    """Profil ofsetlerinden X/Y float koordinatlarini okur.

    Doner: {"x", "y", "x_offset", "y_offset", "y_fallback"}.
    Sonlu olmayan float degerleri reddedilir. Okuma hatasi cagirana iletilir.
    """
    x_offset = filled.get(FIELD_COORD_X) or COORD_X_FALLBACK
    y_field = filled.get(FIELD_COORD_Y) or 0
    y_fallback = not bool(y_field)
    y_offset = y_field if y_field else (x_offset + COORD_Y_DELTA) & 0xFFFFFFFF
    x = read_float((root_object_base + x_offset) & 0xFFFFFFFF)
    y = read_float((root_object_base + y_offset) & 0xFFFFFFFF)
    if not (math.isfinite(x) and math.isfinite(y)):
        raise ValueError("koordinat degeri sonlu degil")
    return {"x": float(x), "y": float(y), "x_offset": x_offset,
            "y_offset": y_offset, "y_fallback": y_fallback}


def apply_live_third_fallback(filled):
    """Eksik ucuncu-dize ofsetlerine canli dogrulanmis degeri koyar.

    Doner: (yeni_sozluk, fallback_kullanildi). Girdi sozlugu degistirilmez.
    Iki ofsetten biri bile eksikse canli dogrulanmis cift kullanilir.
    """
    result = dict(filled)
    if not result.get(dp.FIELD_OFF_750) or not result.get(dp.FIELD_OFF_754):
        result[dp.FIELD_OFF_750], result[dp.FIELD_OFF_754] = \
            LIVE_THIRD_OFFSETS
        return result, True
    return result, False


def build_observed_observation(filled, *, read_dword, read_qword, read_float,
                               read_text, root_object_override,
                               flag_byte=1, mode_code=1, submode_byte=0x35,
                               final_flag=0, third_fallback=True):
    """Profil ofsetlerinden HeartbeatObservation kurar.

    Doner: (observation, fallback_kullanildi). Kurucu hatasi (ornegin
    ucuncu-dize uzunlugu hala okunamiyorsa) yutulmaz.
    """
    prepared = dict(filled)
    used_fallback = False
    if third_fallback:
        prepared, used_fallback = apply_live_third_fallback(prepared)
    observation = dp.heartbeat_observation_from_profile(
        prepared,
        flag_byte=flag_byte, mode_code=mode_code,
        submode_byte=submode_byte, final_flag=final_flag,
        read_dword=read_dword, read_qword=read_qword,
        read_float=read_float, read_text=read_text,
        root_object_override=root_object_override)
    return observation, used_fallback


def run_observed_heartbeats(session, observation, count, *,
                            response_timeout=40.0, sleep=time.sleep,
                            on_result=None):
    """Aralik korumali `count` observed heartbeat calistirir.

    Her tur session.keepalive_cycle(wait=True, ...) cagirir; yaniti
    classify_heartbeat_response ile siniflandirir. "profile" (120) ve
    "ack" (201) basaridir; "ret" veya acilamayan yanit donguyu durdurur.
    Basarisiz turda tekrar deneme yapmaz; cagiran yeni giris kararini verir.
    Her basarili tur icin HeartbeatResult listesi dondurur.
    """
    if type(count) is not int or count < 1:
        raise ValueError("count en az 1 tamsayi olmali")
    if not callable(sleep):
        raise ValueError("sleep cagrilabilir olmali")
    session.heartbeat_observation = observation
    results = []
    for index in range(1, count + 1):
        frame = session.keepalive_cycle(
            wait=True, sleep=sleep, response_timeout=response_timeout)
        result = ds.classify_heartbeat_response(frame)
        if result is None or result.kind == "ret":
            break
        results.append(result)
        if on_result is not None:
            on_result(index, result)
    return results
