# Canli hareket akisi: atomik hareket ajanini calistir, koordinatlari izle,
# durma/esik/timeout durumlarini raporla. Otomatik tekrar veya relog yapmaz.

import math
import struct
import time
from dataclasses import dataclass

import ko_bridge as kb


@dataclass(frozen=True)
class MoveResult:
    status: str          # "reached", "stopped_short", "timeout", "stuck", "error"
    ok: bool
    start_x: float
    start_y: float
    target_x: float
    target_y: float
    end_x: float
    end_y: float
    remaining: float
    elapsed: float
    detail: str = ""


def read_xy(rpc, ko_pid, root):
    """root+0x3CC ve root+0x3D4 float koordinatlarini okur."""
    def one(offset):
        response = rpc.read(ko_pid, (root + offset) & 0xFFFFFFFF, 4)
        if not response or response.get("status") != 0:
            raise RuntimeError("koordinat okunamadi")
        data = response.get("data", b"")
        if len(data) != 4:
            raise RuntimeError("koordinat verisi kisa")
        value = struct.unpack("<f", data)[0]
        if not math.isfinite(value):
            raise RuntimeError("koordinat sonlu degil")
        return float(value)
    return one(0x3CC), one(0x3D4)


def _read_u8(rpc, ko_pid, address):
    response = rpc.read(ko_pid, address & 0xFFFFFFFF, 1)
    if not response or response.get("status") != 0:
        return None
    data = response.get("data", b"")
    return data[0] if len(data) == 1 else None


def _float_bits(value):
    return struct.unpack("<I", struct.pack("<f", float(value)))[0]


def move_to(rpc, ko_pid, root, target_x, target_y, *,
            timeout=None, poll=0.15, settle=0.35, reached_tolerance=0.75,
            stuck_after=3.0, sleep=time.sleep, monotonic=time.monotonic,
            moving_off=kb.MOVE_MOVING_OFF, dest_x_off=kb.MOVE_DEST_X_OFF,
            dest_y_off=kb.MOVE_DEST_Y_OFF, state_off=kb.MOVE_STATE_OFF,
            ctx_addr=0x1135ADC, action_fn=kb.MOVE_ACTION_FN):
    """Atomik hareket ajanini calistirip hedefe varisi izler.

    status:
      reached       - hareketsiz kaldi ve kalan mesafe <= reached_tolerance
      stopped_short - hareketsiz kaldi ama hedefe daha uzak
      stuck         - moving/state acik gorunurken ilerleme yok
      timeout       - sure doldu
      error         - gecersiz hedef, baglam yok veya RPC hatasi
    """
    root &= 0xFFFFFFFF
    if not (math.isfinite(target_x) and math.isfinite(target_y)):
        raise ValueError("hedef koordinat sonlu olmali")
    try:
        sx, sy = read_xy(rpc, ko_pid, root)
    except Exception as error:
        return MoveResult("error", False, 0.0, 0.0, target_x, target_y,
                          0.0, 0.0, 0.0, 0.0, type(error).__name__)
    start_distance = math.hypot(target_x - sx, target_y - sy)
    if start_distance <= reached_tolerance:
        return MoveResult("reached", True, sx, sy, target_x, target_y,
                          sx, sy, start_distance, 0.0, "already_near")
    ctx = rpc.u32(ko_pid, ctx_addr & 0xFFFFFFFF)
    if not ctx:
        return MoveResult("error", False, sx, sy, target_x, target_y,
                          sx, sy, start_distance, 0.0, "ctx_yok")
    if timeout is None:
        timeout = max(3.0, start_distance / 2.0 + 2.0)
    started = monotonic()
    try:
        agent, _info = kb.build_move_to_agent(
            root, _float_bits(target_x), _float_bits(target_y), ctx,
            action_fn, moving_off=moving_off, dest_x_off=dest_x_off,
            dest_y_off=dest_y_off, state_off=state_off)
        result = rpc.exec(ko_pid, agent, timeout=min(10.0, timeout))
    except Exception as error:
        return MoveResult("error", False, sx, sy, target_x, target_y,
                          sx, sy, start_distance, monotonic() - started,
                          type(error).__name__)
    if not result or result.get("status") != 0:
        return MoveResult("error", False, sx, sy, target_x, target_y,
                          sx, sy, start_distance, monotonic() - started,
                          "exec_basarisiz")

    last_x, last_y = sx, sy
    last_progress = started
    stationary_since = None
    while True:
        sleep(poll)
        now = monotonic()
        elapsed = now - started
        try:
            x, y = read_xy(rpc, ko_pid, root)
        except Exception as error:
            return MoveResult("error", False, sx, sy, target_x, target_y,
                              last_x, last_y,
                              math.hypot(target_x - last_x,
                                         target_y - last_y),
                              elapsed, type(error).__name__)
        moved = math.hypot(x - last_x, y - last_y) > 0.02
        if moved:
            last_x, last_y = x, y
            last_progress = now
        moving = _read_u8(rpc, ko_pid, root + moving_off)
        state = _read_u8(rpc, ko_pid, root + state_off)
        remaining = math.hypot(target_x - x, target_y - y)
        idle = moving == 0 and state == 0
        if idle:
            if stationary_since is None:
                stationary_since = now
            if now - stationary_since >= settle:
                status = "reached" if remaining <= reached_tolerance \
                    else "stopped_short"
                return MoveResult(status, status == "reached", sx, sy,
                                  target_x, target_y, x, y, remaining,
                                  elapsed, "moving=0,state=0")
        else:
            stationary_since = None
            if now - last_progress >= stuck_after:
                return MoveResult("stuck", False, sx, sy, target_x,
                                  target_y, x, y, remaining, elapsed,
                                  "ilerleme yok moving=%r state=%r"
                                  % (moving, state))
        if elapsed >= timeout:
            return MoveResult("timeout", False, sx, sy, target_x, target_y,
                              x, y, remaining, elapsed, "sure doldu")


def move_route(rpc, ko_pid, root, points, **kwargs):
    """Noktalari sirayla yurutur; ilk basarisizlikta durur (tekrar yok)."""
    results = []
    for point in points:
        if len(point) != 2:
            raise ValueError("rota noktasi (x, y) olmali")
        result = move_to(rpc, ko_pid, root, float(point[0]),
                         float(point[1]), **kwargs)
        results.append(result)
        if not result.ok:
            break
    return results
