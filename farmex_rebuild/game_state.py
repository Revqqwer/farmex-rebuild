# Salt-okunur oyun durumu ozeti: karakter adi, HP/MP, koordinat, hedef,
# hareket/durum alanlari. Yalniz RPC okuma yapar; yazma/eylem yoktur.

import math
import struct
from dataclasses import dataclass

FIELD_TARGET_ID_OFFSET = 0x208
TARGET_OFFSET_FALLBACK = 0x660
TARGET_NONE_VALUES = (0, 0xFFFFFFFF)


@dataclass(frozen=True)
class GameState:
    name: str
    hp: int
    maxhp: int
    mp: int
    maxmp: int
    x: float
    y: float
    target_id: int | None
    moving: int
    state: int
    dest_x: float
    dest_y: float


def _read(rpc, pid, address, size):
    response = rpc.read(pid, address & 0xFFFFFFFF, size)
    if not response or response.get("status") != 0:
        raise RuntimeError("bellek okunamadi: %#x" % (address & 0xFFFFFFFF))
    data = response.get("data", b"")
    if len(data) != size:
        raise RuntimeError("eksik veri: %#x" % (address & 0xFFFFFFFF))
    return data


def read_game_state(rpc, ko_pid, root, filled=None):
    """root nesnesinden gozlemsel GameState uretir; hata istisna olur."""
    root &= 0xFFFFFFFF

    def u32(offset):
        return struct.unpack("<I", _read(rpc, ko_pid, root + offset, 4))[0]

    def u8(offset):
        return _read(rpc, ko_pid, root + offset, 1)[0]

    def f32(offset):
        value = struct.unpack("<f", _read(rpc, ko_pid, root + offset, 4))[0]
        if not math.isfinite(value):
            raise RuntimeError("sonlu olmayan float alani")
        return float(value)

    name_len = u32(0x6B4)
    if not 1 <= name_len <= 32:
        raise RuntimeError("gecersiz ad uzunlugu")
    name_raw = _read(rpc, ko_pid, root + 0x6A4, name_len)
    name = name_raw.decode("ascii", "replace")
    target_offset = (filled or {}).get(FIELD_TARGET_ID_OFFSET) \
        or TARGET_OFFSET_FALLBACK
    target_value = u32(target_offset)
    target_id = None if target_value in TARGET_NONE_VALUES else target_value
    hp, maxhp = u32(0x6D8), u32(0x6D4)
    mp, maxmp = u32(0xD60), u32(0xD5C)
    if not (0 <= hp <= maxhp and 0 <= mp <= maxmp):
        raise RuntimeError("HP/MP tutarsiz")
    return GameState(
        name=name, hp=hp, maxhp=maxhp, mp=mp, maxmp=maxmp,
        x=f32(0x3CC), y=f32(0x3D4), target_id=target_id,
        moving=u8(0x1184), state=u8(0x140),
        dest_x=f32(0x1190), dest_y=f32(0x1198))
