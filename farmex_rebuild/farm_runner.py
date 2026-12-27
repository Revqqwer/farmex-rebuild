# Otomatik test/ciftlik yardimcilari: kayitli ev noktasina donme, en yakin
# canavari bulma, hedef secme ve hedef olene kadar skill dongusu.
#
# Canli dogrulandi (27 Ara 2026, KO PID 20832, root 0x328FC020):
# - Aktor agaci [0x1135A28] -> +0x60 sentinel -> dugum (+0x10 ID, +0x14 aktor).
# - Canavar: [actor+0x6CC]==0xFFFFFFFF, ad [actor+0x6A4] (Lycan, Loup-Garou,
#   Gloomwing, Spoiler), durum [actor+0x6DC] != 0xFA. HP alani yeni spawn'larda
#   0 olabildigi icin filtre HP'ye dayanmaz. Konum +0x3CC/+0x3D4.
# - Hedef secimi: root+0x660 ve ctx+0x50 alanlarina hedef ID yazmak yeterli
#   (canli: en yakin Lycan 0xB771 secildi, 2 cast ile oldu).
# - Ev noktasi JSON dosyasinda; her tur basinda/sonunda move_to ile donulur.
# Karakter hedefe yurumez; sadece ev noktasina doner.

import json
import math
import os
import struct
import time
from dataclasses import dataclass

import combat_runner as cr
import movement_runner as mr
import skill_runner as sr

ACTOR_TREE_SLOT = 0x1135A28
ACTOR_NAME_OFF = 0x6A4
ACTOR_NAME_CHARS = 32
ACTOR_CLASS_OFF = 0x6CC
ACTOR_STATE_OFF = 0x6DC
ACTOR_MAXHP_OFF = 0x6D4
ACTOR_HP_OFF = 0x6D8
MONSTER_CLASS = 0xFFFFFFFF
DEAD_STATE = 0xFA
DEFAULT_MAX_NODES = 512


@dataclass(frozen=True)
class ActorInfo:
    id: int
    actor: int
    name: str
    x: float
    y: float
    distance: float


@dataclass(frozen=True)
class HomePoint:
    x: float
    y: float


@dataclass(frozen=True)
class FarmCycleResult:
    cycle: int
    status: str
    ok: bool
    target: ActorInfo | None
    casts: int
    detail: str = ""


@dataclass(frozen=True)
class FarmSummary:
    cycles: tuple
    home_ok: bool
    detail: str = ""


def _read_chunked(rpc, pid, addr, size):
    out = b""
    while len(out) < size:
        chunk = min(0x400, size - len(out))
        for _ in range(10):
            try:
                data = cr._read(rpc, pid, addr + len(out), chunk)
                break
            except OSError:
                time.sleep(0.02)
        else:
            raise RuntimeError("okuma basarisiz %#x" % (addr + len(out)))
        out += data
    return out


def _write(rpc, pid, addr, data):
    for _ in range(8):
        try:
            response = rpc.write(pid, addr, data)
        except OSError:
            time.sleep(0.02)
            continue
        return bool(response and response.get("status") == 0)
    return False


def iter_actor_nodes(rpc, pid, *, tree_slot=ACTOR_TREE_SLOT,
                     max_nodes=DEFAULT_MAX_NODES):
    """Aktor agacindan (ID, aktor_ptr) ciftlerini BFS ile okur."""
    tree = cr._u32(rpc, pid, tree_slot, what="aktor agaci")
    if not tree:
        raise RuntimeError("aktor agaci bos")
    sentinel = cr._u32(rpc, pid, (tree + 0x60) & 0xFFFFFFFF,
                       what="aktor sentinel")
    if not sentinel:
        raise RuntimeError("aktor sentinel bos")
    first = cr._u32(rpc, pid, sentinel, what="ilk dugum")
    seen = set()
    queue = [first]
    out = []
    while queue and len(out) < max_nodes:
        node = queue.pop(0)
        if not node or node == sentinel or node in seen:
            continue
        seen.add(node)
        try:
            raw = _read_chunked(rpc, pid, node, 0x18)
        except Exception:
            continue
        dw = struct.unpack("<6I", raw)
        if dw[4] and dw[5]:
            out.append((dw[4], dw[5]))
        for child in dw[:3]:
            if child and child != sentinel and child not in seen:
                queue.append(child)
    return out


def _valid_monster_name(name):
    return (len(name) >= 3
            and all(c.isalpha() or c == "-" for c in name))


def list_monsters(rpc, pid, root, *, tree_slot=ACTOR_TREE_SLOT,
                  max_nodes=DEFAULT_MAX_NODES):
    """Yakin canavarlari mesafeye gore sirali ActorInfo listesi olarak doner."""
    root &= 0xFFFFFFFF
    px = cr._f32(rpc, pid, root + cr.PLAYER_COORD_X_OFF, what="oyuncu X")
    py = cr._f32(rpc, pid, root + cr.PLAYER_COORD_Y_OFF, what="oyuncu Y")
    result = []
    for actor_id, actor in iter_actor_nodes(rpc, pid, tree_slot=tree_slot,
                                            max_nodes=max_nodes):
        if not 0x10000 <= actor <= 0xFFFFFFFF or actor == 0xFFFFFFFF:
            continue
        try:
            raw = _read_chunked(rpc, pid, actor, 0x6E0)
        except Exception:
            continue

        def u32(off):
            return struct.unpack_from("<I", raw, off)[0]

        def f32(off):
            return struct.unpack_from("<f", raw, off)[0]

        name_raw = raw[ACTOR_NAME_OFF:ACTOR_NAME_OFF + ACTOR_NAME_CHARS]
        name = name_raw.split(b"\x00", 1)[0].decode("ascii", "replace")
        cls = u32(ACTOR_CLASS_OFF)
        state = u32(ACTOR_STATE_OFF)
        if cls != MONSTER_CLASS or state == DEAD_STATE:
            continue
        if not _valid_monster_name(name):
            continue
        ax, ay = f32(0x3CC), f32(0x3D4)
        if not (math.isfinite(ax) and math.isfinite(ay)):
            continue
        result.append(ActorInfo(id=actor_id, actor=actor, name=name,
                                x=float(ax), y=float(ay),
                                distance=math.hypot(ax - px, ay - py)))
    result.sort(key=lambda m: m.distance)
    return result


def nearest_monster(rpc, pid, root, *, max_distance=None, **kwargs):
    """En yakin canavari doner; max_distance verilirse onu asani eler."""
    for monster in list_monsters(rpc, pid, root, **kwargs):
        if max_distance is not None and monster.distance > max_distance:
            return None
        return monster
    return None


def select_target(rpc, pid, root, target_id, *, ctx=None,
                  ctx_slot=sr.SKILL_CTX_SLOT,
                  ctx_offset=sr.SKILL_CTX_OFFSET):
    """root+0x660 ve ctx+0x50 alanlarina hedef ID yazar; okumayla dogrular."""
    if type(target_id) is not int or not 0 < target_id <= 0xFFFFFFFF:
        raise ValueError("hedef ID 32-bit pozitif olmali")
    root &= 0xFFFFFFFF
    if ctx is None:
        ctx = sr.read_context(rpc, pid, ctx_slot=ctx_slot,
                              ctx_offset=ctx_offset)
    ok1 = _write(rpc, pid, root + sr.TARGET_ID_OFFSET,
                 struct.pack("<I", target_id))
    ok2 = _write(rpc, pid, (ctx + 0x50) & 0xFFFFFFFF,
                 struct.pack("<I", target_id))
    return bool(ok1 and ok2
                and cr._u32(rpc, pid, root + sr.TARGET_ID_OFFSET,
                            what="hedef ID") == target_id)


def save_home(path, rpc, pid, root):
    """Karakterin su anki X/Y koordinatini JSON ev noktasi olarak kaydeder."""
    root &= 0xFFFFFFFF
    x = cr._f32(rpc, pid, root + cr.PLAYER_COORD_X_OFF, what="oyuncu X")
    y = cr._f32(rpc, pid, root + cr.PLAYER_COORD_Y_OFF, what="oyuncu Y")
    document = {"version": 1, "x": x, "y": y}
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as stream:
        json.dump(document, stream, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    return HomePoint(x=float(x), y=float(y))


def load_home(path):
    with open(path, encoding="utf-8") as stream:
        document = json.loads(stream.read())
    if not isinstance(document, dict):
        raise ValueError("ev noktasi nesne degil")
    x, y = document.get("x"), document.get("y")
    if not (isinstance(x, (int, float)) and isinstance(y, (int, float))
            and math.isfinite(x) and math.isfinite(y)):
        raise ValueError("ev noktasi koordinati gecersiz")
    return HomePoint(x=float(x), y=float(y))


def return_home(rpc, pid, root, home, *, tolerance=1.0, move=None):
    """Ev noktasina uzaksa move_to ile yurutur; yakin ise dokunmaz."""
    move = mr.move_to if move is None else move
    root &= 0xFFFFFFFF
    px = cr._f32(rpc, pid, root + cr.PLAYER_COORD_X_OFF, what="oyuncu X")
    py = cr._f32(rpc, pid, root + cr.PLAYER_COORD_Y_OFF, what="oyuncu Y")
    if math.hypot(home.x - px, home.y - py) <= tolerance:
        return True
    result = move(rpc, pid, root, home.x, home.y)
    if result is None or not getattr(result, "ok", False):
        return False
    return True


def farm_cycles(rpc, pid, root, action_id, home, *, cycles,
                max_range=cr.DEFAULT_MAX_RANGE, search_retries=10,
                retry_sleep=0.3, cast_loop=None, move=None,
                sleep=time.sleep, cast_kwargs=None):
    """Her turda eve doner, en yakin canavari secer ve oldurur.

    Canavar yoksa veya menzilde canavar kalmadiysa dongu durur.
    cast_loop varsayilan combat_runner.cast_loop'dur (hareket etmez).
    """
    if type(cycles) is not int or cycles < 1:
        raise ValueError("cycles en az 1 tamsayi olmali")
    cast_loop = cr.cast_loop if cast_loop is None else cast_loop
    cast_kwargs = dict(cast_kwargs or {})
    results = []
    detail = ""
    for cycle in range(1, cycles + 1):
        if not return_home(rpc, pid, root, home, move=move):
            results.append(FarmCycleResult(cycle, "home_failed", False, None, 0))
            detail = "home_failed"
            break
        monster = None
        for attempt in range(max(1, search_retries)):
            monster = nearest_monster(rpc, pid, root, max_distance=max_range)
            if monster is not None:
                break
            if attempt + 1 < search_retries:
                sleep(retry_sleep)
        if monster is None:
            results.append(FarmCycleResult(cycle, "no_monster", False, None, 0))
            detail = "no_monster"
            break
        if not select_target(rpc, pid, root, monster.id):
            results.append(FarmCycleResult(cycle, "select_failed", False,
                                           monster, 0))
            detail = "select_failed"
            break
        summary = cast_loop(rpc, pid, root, action_id, max_range=max_range,
                            **cast_kwargs)
        ok = bool(summary.status == "target_lost" and summary.ok)
        results.append(FarmCycleResult(
            cycle, summary.status, ok, monster, len(summary.casts),
            summary.detail))
        if not ok:
            detail = summary.status
            break
    home_ok = return_home(rpc, pid, root, home, move=move)
    if not home_ok and not detail:
        detail = "home_failed"
    return FarmSummary(tuple(results), home_ok, detail)
