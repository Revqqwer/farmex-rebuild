# Menzil bekleyen, hareket etmeyen tek hedef skill dongusu.
#
# Akis: root+0x660 hedef ID -> 0x5057C0([0x1135A28], hedef_id, 1) aktor
# -> aktor +0x3CC/+0x3D4 konum -> oyuncu root+0x3CC/+0x3D4 mesafe.
# Hedef menzildeyse skill_runner.use_skill(...) cagrilir; menzil disinda
# beklenir. Bu modul hicbir hareket fonksiyonu cagirmaz ve karakteri
# hedefe yurutmez. Asil menzil denetimi oyunun 0x896F80 -> 0x895FF0
# zincirindedir; max_range burada istege bagli konservatif on filtredir.

import math
import struct
from dataclasses import dataclass

import ko_bridge as kb
import skill_runner as sr

ACTOR_TREE_SLOT = 0x1135A28
ACTOR_LOOKUP_FN = 0x5057C0
ACTOR_COORD_X_OFF = 0x3CC
ACTOR_COORD_Y_OFF = 0x3D4
PLAYER_COORD_X_OFF = 0x3CC
PLAYER_COORD_Y_OFF = 0x3D4
DEFAULT_MAX_RANGE = 40.0
MOVE_MOVING_OFF = 0x1184
MOVE_STATE_OFF = 0x140
MOVE_DEST_X_OFF = 0x1190
MOVE_DEST_Y_OFF = 0x1198
MOVE_ACTION_FN = 0x827F80
MOVE_CTX_SLOT = 0x1135ADC


@dataclass(frozen=True)
class ActorPosition:
    address: int
    x: float
    y: float


@dataclass(frozen=True)
class TargetDistance:
    target_id: int
    distance: float
    actor: ActorPosition
    player_x: float
    player_y: float


@dataclass(frozen=True)
class CombatTick:
    status: str  # no_target, out_of_range, cast_accepted, cast_rejected, timeout, error
    ok: bool
    target_id: int | None
    distance: float | None
    skill: sr.SkillUseResult | None
    detail: str = ""


@dataclass(frozen=True)
class CombatSummary:
    status: str  # max_casts, target_lost, target_changed, timeout, error, no_target
    ok: bool
    casts: tuple
    target_id: int | None
    elapsed: float
    detail: str = ""


@dataclass(frozen=True)
class MoveState:
    moving: int
    state: int
    dest_x: float
    dest_y: float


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


def _f32(rpc, pid, address, *, what="koordinat"):
    value = struct.unpack("<f", _read(rpc, pid, address, 4, what=what))[0]
    if not math.isfinite(value):
        raise RuntimeError("%s sonlu degil" % what)
    return float(value)


def _u8(rpc, pid, address, *, what="bayt"):
    return _read(rpc, pid, address, 1, what=what)[0]


def _float_bits(value):
    return struct.unpack("<I", struct.pack("<f", float(value)))[0]


def read_move_state(rpc, ko_pid, root):
    """root+0x1184/0x140/0x1190/0x1198 -> MoveState."""
    root &= 0xFFFFFFFF
    return MoveState(
        moving=_u8(rpc, ko_pid, root + MOVE_MOVING_OFF, what="moving"),
        state=_u8(rpc, ko_pid, root + MOVE_STATE_OFF, what="state"),
        dest_x=_f32(rpc, ko_pid, root + MOVE_DEST_X_OFF, what="dest_x"),
        dest_y=_f32(rpc, ko_pid, root + MOVE_DEST_Y_OFF, what="dest_y"))


def send_move_command(rpc, ko_pid, root, dest_x, dest_y, *,
                      ctx_slot=MOVE_CTX_SLOT, action_fn=MOVE_ACTION_FN,
                      timeout=10.0):
    """Atomik hareket ajanini ayni hedefe yeniden gonderir (hareketi surdurme)."""
    if not (math.isfinite(dest_x) and math.isfinite(dest_y)):
        raise ValueError("hareket hedefi sonlu olmali")
    ctx = _u32(rpc, ko_pid, ctx_slot, what="hareket baglami")
    if not ctx:
        raise RuntimeError("hareket baglami bos")
    agent, _info = kb.build_move_to_agent(
        root & 0xFFFFFFFF, _float_bits(dest_x), _float_bits(dest_y), ctx,
        action_fn)
    result = rpc.exec(ko_pid, agent, timeout=timeout)
    return bool(result and result.get("status") == 0)


def actor_position(rpc, ko_pid, target_id, *, tree_slot=ACTOR_TREE_SLOT,
                   lookup_fn=ACTOR_LOOKUP_FN, timeout=10.0):
    """0x5057C0([0x1135A28], hedef_id, 1) -> ActorPosition veya None."""
    if type(target_id) is not int or not 0 < target_id <= 0xFFFFFFFF:
        raise ValueError("hedef ID 32-bit pozitif olmali")
    tree = _u32(rpc, ko_pid, tree_slot, what="aktor agaci")
    if not tree:
        raise RuntimeError("aktor agaci bos")
    address, _edx = sr._call_remote(rpc, ko_pid, lookup_fn, ecx=tree,
                                    args=(target_id, 1), timeout=timeout)
    if not address:
        return None
    address &= 0xFFFFFFFF
    return ActorPosition(
        address=address,
        x=_f32(rpc, ko_pid, address + ACTOR_COORD_X_OFF, what="aktor X"),
        y=_f32(rpc, ko_pid, address + ACTOR_COORD_Y_OFF, what="aktor Y"))


def target_distance(rpc, ko_pid, root, *, target_id=None,
                    offset=sr.TARGET_ID_OFFSET, tree_slot=ACTOR_TREE_SLOT,
                    lookup_fn=ACTOR_LOOKUP_FN, timeout=10.0):
    """Hedef seciliyse ve aktoru bulunuyorsa TargetDistance, yoksa None."""
    root &= 0xFFFFFFFF
    if target_id is None:
        target_id = sr.read_target_id(rpc, ko_pid, root, offset=offset)
    if target_id is None:
        return None
    actor = actor_position(rpc, ko_pid, target_id, tree_slot=tree_slot,
                           lookup_fn=lookup_fn, timeout=timeout)
    if actor is None:
        return None
    player_x = _f32(rpc, ko_pid, root + PLAYER_COORD_X_OFF, what="oyuncu X")
    player_y = _f32(rpc, ko_pid, root + PLAYER_COORD_Y_OFF, what="oyuncu Y")
    return TargetDistance(
        target_id=target_id,
        distance=math.hypot(actor.x - player_x, actor.y - player_y),
        actor=actor, player_x=player_x, player_y=player_y)


def combat_tick(rpc, ko_pid, root, action_id, *, max_range=DEFAULT_MAX_RANGE,
                ctx=None, offset=sr.TARGET_ID_OFFSET,
                tree_slot=ACTOR_TREE_SLOT, lookup_fn=ACTOR_LOOKUP_FN,
                skill_lookup_fn=sr.SKILL_LOOKUP_FN,
                dispatch_fn=sr.SKILL_DISPATCH_FN, timeout=10.0):
    """Tek karar turu: hedef yok / menzil disi / skill cagrisi. Hareket yok."""
    try:
        info = target_distance(rpc, ko_pid, root, offset=offset,
                               tree_slot=tree_slot, lookup_fn=lookup_fn,
                               timeout=timeout)
    except Exception as error:
        return CombatTick("error", False, None, None, None,
                          type(error).__name__)
    if info is None:
        return CombatTick("no_target", False, None, None, None, "hedef_yok")
    if max_range is not None and info.distance > max_range:
        return CombatTick("out_of_range", False, info.target_id,
                          info.distance, None, "")
    skill = sr.use_skill(rpc, ko_pid, info.target_id, action_id, ctx=ctx,
                         lookup_fn=skill_lookup_fn, dispatch_fn=dispatch_fn,
                         timeout=timeout)
    status = {"accepted": "cast_accepted",
              "rejected": "cast_rejected"}.get(skill.status, skill.status)
    return CombatTick(status, skill.ok, info.target_id, info.distance, skill,
                      skill.detail)


def wait_and_cast(rpc, ko_pid, root, action_id, *, max_range=DEFAULT_MAX_RANGE,
                  timeout=30.0, poll=0.25, max_attempts=None, ctx=None,
                  offset=sr.TARGET_ID_OFFSET, tree_slot=ACTOR_TREE_SLOT,
                  lookup_fn=ACTOR_LOOKUP_FN,
                  skill_lookup_fn=sr.SKILL_LOOKUP_FN,
                  dispatch_fn=sr.SKILL_DISPATCH_FN, timeout_per_call=10.0,
                  sleep=None, monotonic=None):
    """Hedef menzile girince tek skill cagrisi yapar; yurume yoktur.

    no_target/error/lookup_failed/cast_accepted durumlarinda hemen doner.
    out_of_range/cast_rejected durumunda poll araligiyla timeout veya
    max_attempts'e kadar bekler. Suren dolunca status='timeout' doner.
    """
    import time as _time
    sleep = _time.sleep if sleep is None else sleep
    monotonic = _time.monotonic if monotonic is None else monotonic
    if poll <= 0:
        raise ValueError("poll pozitif olmali")
    deadline = monotonic() + timeout
    attempts = 0
    while True:
        tick = combat_tick(rpc, ko_pid, root, action_id, max_range=max_range,
                           ctx=ctx, offset=offset, tree_slot=tree_slot,
                           lookup_fn=lookup_fn,
                           skill_lookup_fn=skill_lookup_fn,
                           dispatch_fn=dispatch_fn,
                           timeout=timeout_per_call)
        attempts += 1
        if tick.status in ("cast_accepted", "no_target", "error",
                           "lookup_failed"):
            return tick
        if max_attempts is not None and attempts >= max_attempts:
            return tick
        now = monotonic()
        if now >= deadline:
            return CombatTick("timeout", False, tick.target_id, tick.distance,
                              tick.skill, tick.status)
        sleep(min(poll, max(0.0, deadline - now)))


def cast_loop(rpc, ko_pid, root, action_id, *, max_range=DEFAULT_MAX_RANGE,
              max_casts=None, timeout=60.0, poll=0.25, cast_gap=1.8,
              stop_on_target_change=True, resume_move=False, resume_delay=1.0,
              ctx=None, offset=sr.TARGET_ID_OFFSET,
              tree_slot=ACTOR_TREE_SLOT, lookup_fn=ACTOR_LOOKUP_FN,
              skill_lookup_fn=sr.SKILL_LOOKUP_FN,
              dispatch_fn=sr.SKILL_DISPATCH_FN, timeout_per_call=10.0,
              sleep=None, monotonic=None):
    """Secili hedefe menzilde ve bekleme suresi dolunca skill atar.

    Varsayilan olarak hareket çağırmaz; resume_move=True ise cast oncesi
    karakter yuruyorsa (moving=1 veya state=2) cast sonrasi resume_delay
    kadar beklenip ayni hedefe hareket komutu yeniden gonderilir; hemen
    hareket cast'i iptal edebildigi icin gecikme onemlidir.
    Varsayilan max_casts=None: hedef olene/kaybolana kadar (veya sure
    dolana kadar) cast_gap araligiyla tekrar atar. max_casts sayisina
    ulasilirsa 'max_casts', hedef kaybolursa 'target_lost' (hic cast yoksa
    'no_target'), hedef degisirse 'target_changed', sure dolarsa 'timeout',
    hata olursa 'error' doner.
    """
    import time as _time
    sleep = _time.sleep if sleep is None else sleep
    monotonic = _time.monotonic if monotonic is None else monotonic
    if max_casts is not None and (type(max_casts) is not int or max_casts < 1):
        raise ValueError("max_casts None veya en az 1 tamsayi olmali")
    if timeout <= 0:
        raise ValueError("timeout pozitif olmali")
    if poll <= 0:
        raise ValueError("poll pozitif olmali")
    if cast_gap < 0:
        raise ValueError("cast_gap negatif olamaz")
    if resume_delay < 0:
        raise ValueError("resume_delay negatif olamaz")
    started = monotonic()
    deadline = started + timeout
    casts = []
    target = None
    while True:
        now = monotonic()
        if now >= deadline:
            return CombatSummary("timeout", bool(casts), tuple(casts), target,
                                 now - started, "timeout")
        moving_before = None
        if resume_move:
            try:
                ms = read_move_state(rpc, ko_pid, root)
            except Exception:
                ms = None
            if ms is not None and (ms.moving == 1 or ms.state == 2):
                moving_before = (ms.dest_x, ms.dest_y)
        tick = combat_tick(rpc, ko_pid, root, action_id, max_range=max_range,
                           ctx=ctx, offset=offset, tree_slot=tree_slot,
                           lookup_fn=lookup_fn,
                           skill_lookup_fn=skill_lookup_fn,
                           dispatch_fn=dispatch_fn,
                           timeout=timeout_per_call)
        if tick.status == "no_target":
            status = "target_lost" if casts else "no_target"
            return CombatSummary(status, bool(casts), tuple(casts), target,
                                 monotonic() - started, "hedef_yok")
        if tick.status == "error":
            return CombatSummary("error", bool(casts), tuple(casts),
                                 tick.target_id, monotonic() - started,
                                 tick.detail)
        if tick.target_id is not None:
            if target is None:
                target = tick.target_id
            elif tick.target_id != target and stop_on_target_change:
                return CombatSummary("target_changed", bool(casts),
                                     tuple(casts), target,
                                     monotonic() - started, "hedef_degisti")
        if tick.status == "cast_accepted":
            casts.append(tick)
            waited = 0.0
            if resume_move and moving_before is not None:
                delay = min(max(0.0, resume_delay),
                            max(0.0, deadline - monotonic()))
                if delay > 0:
                    sleep(delay)
                    waited = delay
                try:
                    send_move_command(rpc, ko_pid, root, moving_before[0],
                                      moving_before[1])
                except Exception:
                    pass
            if max_casts is not None and len(casts) >= max_casts:
                return CombatSummary("max_casts", True, tuple(casts), target,
                                     monotonic() - started, "max_casts")
            now = monotonic()
            wait_s = min(max(0.0, cast_gap - waited),
                         max(0.0, deadline - now))
            if wait_s > 0:
                sleep(wait_s)
            continue
        now = monotonic()
        if now >= deadline:
            return CombatSummary("timeout", bool(casts), tuple(casts), target,
                                 now - started, "timeout")
        sleep(min(poll, max(0.0, deadline - now)))
