# Gozlemli (observed) tip-2 heartbeat oturum akisi icin saf yardimcilar.
#
# Canli dogrulanan akis:
#   tip-1 giris -> ilk keep-alive tip-6 (profil) -> RPC ile root/observation
#   -> 30 sn aralikli observed tip-2 -> tip-201 ACK (veya tip-120 profil).
#
# Bu modul dosya/soket acmaz; DamonSession benzeri bir nesne ve okuma
# saglayicilariyla calisir. Gizli veri (kimlik, oturum anahtari, ham
# bellek) loglamaz.

import time

import damon_profile as dp
import damon_session as ds

# Canli root'ta dogrulanan kisa inline ucuncu-dize ofsetleri. Sunucu
# profili bu iki anahtari gondermediginde yalnizca deneme/teshis akisinda
# kullanilir; varsayilan profil degerlerini degistirmez.
LIVE_THIRD_OFFSETS = (0x6A4, 0x6B4)


def apply_live_third_fallback(filled):
    """Eksik ucuncu-dize ofsetlerine canli dogrulanmis degeri koyar.

    Doner: (yeni_sozluk, fallback_kullanildi). Girdi sozlugu degistirilmez.
    Iki ofsetten biri bile doluysa dokunulmaz.
    """
    result = dict(filled)
    if not result.get(dp.FIELD_OFF_750) and not result.get(dp.FIELD_OFF_754):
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
