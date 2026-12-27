# Skill kaydi arama ve hedefe skill uygulama: Farmex'in canli profildeki
# +0x80 (lookup) ve +0xA8 (dispatch) islev zinciriyle ayni cagri.
#
# Canli dogrulandi (27 Ara 2026, KO PID 35788, root 0x3234D028):
# - 0x5066B0(action_id) -> skill kaydi (ilk DWORD action_id, +4 ad).
# - 0x896F80(ECX=ctx, args=(hedef_ID, skill_kaydi)) -> AL=1 istek kabul.
# - Dark Pursuer'da action ID prefix*1000+skill'dir: Archer icin
#   prefix 208 -> 208570 -> kayit 0x32CA24C4 ("Dark pursuer", 350 SP).
#   108570 (prefix 108) ayni adli farkli bir kayittir; sunucu reddeder
#   ("Casting failed"). Prefix, manuel tus basiminda root+0x1170'e yazilan
#   degerden okunmustur (208570 = 0x32EBA).
# Bu modul yalniz dogrulanmis hedefe tek cagri yapar; otomatik tekrar,
# relog veya hedefe yurume yoktur. Menzil denetimi oyunun kendi icindedir:
# 0x896F80 -> 0x895FF0 hedef mesafesini olcer; menzil disinda AL=0 doner
# ve paket gonderilmez (karakter hedefe yaklasmaz). Cagiran, hedef menzile
# girinceye kadar use_skill'i yoklayabilir; reddedilen cagri yan etkisizdir.

import struct
from dataclasses import dataclass

import ko_bridge as kb

SKILL_LOOKUP_FN = 0x5066B0
SKILL_DISPATCH_FN = 0x896F80
SKILL_CTX_SLOT = 0x1135ADC
SKILL_CTX_OFFSET = 0x4A8
TARGET_ID_OFFSET = 0x660
TARGET_NONE_VALUES = (0, 0xFFFFFFFF)
SKILL_NAME_CHARS = 32

ARCHER_PREFIX = 208
DARK_PURSUER_NUMBER = 570
DARK_PURSUER_ACTION_ID = 208570


@dataclass(frozen=True)
class SkillRecord:
    address: int
    action_id: int
    name: str


@dataclass(frozen=True)
class SkillUseResult:
    status: str          # accepted, rejected, no_target, lookup_failed, error
    ok: bool
    action_id: int
    target_id: int
    record: SkillRecord | None
    eax: int
    edx: int
    detail: str = ""


def skill_action_id(prefix, skill_number):
    """prefix*1000 + skill (or. 208, 570 -> 208570). Degerleri dogrular."""
    if type(prefix) is not int or not 0 <= prefix <= 0xFFFFFFFF:
        raise ValueError("prefix negatif olmayan tamsayi olmali")
    if type(skill_number) is not int or not 0 <= skill_number <= 999:
        raise ValueError("skill numarasi 0..999 olmali")
    value = prefix * 1000 + skill_number
    if value > 0xFFFFFFFF:
        raise ValueError("action ID 32-bit siniri asiyor")
    return value


def _read(rpc, pid, address, size, *, what="bellek"):
    response = rpc.read(pid, address & 0xFFFFFFFF, size)
    if not response or response.get("status") != 0:
        raise RuntimeError("%s okunamadi: %#x" % (what, address & 0xFFFFFFFF))
    data = response.get("data", b"")
    if len(data) != size:
        raise RuntimeError("%s verisi kisa" % what)
    return data


def _u32(rpc, pid, address, *, what="bellek"):
    return struct.unpack("<I", _read(rpc, pid, address, 4, what=what))[0]


def _call_remote(rpc, pid, fn, *, ecx=0, args=(), timeout=10.0):
    """Tek uzak cagri; EAX/EDX sonucunu okur. Hata durumunda istisna atar."""
    agent, info = kb.build_remote_call_agent(fn, ecx=ecx, args=args)
    result = rpc.exec(pid, agent, timeout=timeout)
    if not result or result.get("status") != 0:
        raise RuntimeError("uzak cagri basarisiz")
    page = result.get("eax") or 0
    if not page:
        raise RuntimeError("uzak cagri sayfasi yok")
    eax = rpc.u32(pid, page + info["eax_off"])
    edx = rpc.u32(pid, page + info["edx_off"])
    if eax is None or edx is None:
        raise RuntimeError("uzak cagri sonucu okunamadi")
    return eax, edx


def lookup_skill(rpc, ko_pid, action_id, *, lookup_fn=SKILL_LOOKUP_FN,
                 timeout=10.0):
    """0x5066B0(action_id) -> SkillRecord; kayit yoksa None."""
    if type(action_id) is not int or not 0 <= action_id <= 0xFFFFFFFF:
        raise ValueError("action ID 32-bit olmali")
    address, _edx = _call_remote(rpc, ko_pid, lookup_fn, ecx=0,
                                 args=(action_id,), timeout=timeout)
    if not address:
        return None
    action = _u32(rpc, ko_pid, address, what="skill kaydi")
    raw = _read(rpc, ko_pid, (address + 4) & 0xFFFFFFFF, SKILL_NAME_CHARS,
                what="skill adi")
    name = raw.split(b"\x00", 1)[0].decode("ascii", "replace")
    return SkillRecord(address=address & 0xFFFFFFFF, action_id=action,
                       name=name)


def read_context(rpc, ko_pid, *, ctx_slot=SKILL_CTX_SLOT,
                 ctx_offset=SKILL_CTX_OFFSET):
    """Profil kok slotu + baglam ofseti -> ctx. Bos deger istisnadir."""
    root_object = _u32(rpc, ko_pid, ctx_slot, what="profil kok slotu")
    if not root_object:
        raise RuntimeError("profil kok slotu bos")
    ctx = _u32(rpc, ko_pid, (root_object + ctx_offset) & 0xFFFFFFFF,
               what="baglam isaretcisi")
    if not ctx:
        raise RuntimeError("baglam isaretcisi bos")
    return ctx


def read_target_id(rpc, ko_pid, root, *, offset=TARGET_ID_OFFSET):
    """root+offset hedef ID; 0 veya 0xFFFFFFFF ise None."""
    value = _u32(rpc, ko_pid, (root + offset) & 0xFFFFFFFF, what="hedef ID")
    return None if value in TARGET_NONE_VALUES else value


def use_skill(rpc, ko_pid, target_id, action_id, *, ctx=None,
              ctx_slot=SKILL_CTX_SLOT, ctx_offset=SKILL_CTX_OFFSET,
              lookup_fn=SKILL_LOOKUP_FN, dispatch_fn=SKILL_DISPATCH_FN,
              timeout=10.0):
    """0x896F80(ctx, hedef_ID, skill_kaydi) tek cagri yapar.

    status: accepted (AL!=0, istek kabul), rejected (AL==0),
    no_target, lookup_failed veya error. Basari donusu sunucu yanitini
    garanti etmez; cagiran MP/gorunur etkiyi ayrica izlemelidir.
    """
    if type(target_id) is not int or not 0 <= target_id <= 0xFFFFFFFF:
        return SkillUseResult("error", False, action_id, target_id or 0,
                              None, 0, 0, "gecersiz_hedef")
    if target_id in TARGET_NONE_VALUES:
        return SkillUseResult("no_target", False, action_id, target_id,
                              None, 0, 0, "hedef_yok")
    try:
        record = lookup_skill(rpc, ko_pid, action_id, lookup_fn=lookup_fn,
                              timeout=timeout)
        if record is None:
            return SkillUseResult("lookup_failed", False, action_id,
                                  target_id, None, 0, 0, "kayit_yok")
        if ctx is None:
            ctx = read_context(rpc, ko_pid, ctx_slot=ctx_slot,
                               ctx_offset=ctx_offset)
        eax, edx = _call_remote(rpc, ko_pid, dispatch_fn, ecx=ctx,
                                args=(target_id, record.address),
                                timeout=timeout)
    except Exception as error:
        return SkillUseResult("error", False, action_id, target_id, None,
                              0, 0, type(error).__name__)
    ok = (eax & 0xFF) != 0
    return SkillUseResult("accepted" if ok else "rejected", ok, action_id,
                          target_id, record, eax, edx)
