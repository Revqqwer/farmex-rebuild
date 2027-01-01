"""Animasyonsuz skill cast — Farmex'in Dark Pursuer (Rogue) yöntemi (dört paket).

Farmex, animasyonsuz modda (paket modu, oturum +0x64==0) oyunun cast fonksiyonunu
(0x896F80) ÇAĞIRMAZ; dört ham paketi doğrudan 0xC7620 kuyruğuna koyar. Bu yüzden
yerel cast animasyonu başlamaz ve karakter durmaz.

Dark Pursuer (208570, skill 570=0x23A) Rogue koluna aittir (sınıf 208):
  D63C → E4098 → E5E88 → E5690 (config +0x1C açık) veya E3E78 → E5348 (kapalı).

Dört paket (gecikme 0), ortak dword alanları [2] skill / [6] oyuncuID / [A] hedef:
  1. 31 01 (48B): [2A]=0x0D
  2. 31 02 (34B)
  3. 31 03 (34B)
  4. 31 04 (38B): [1A]=0xFFFFFF9B (-101); 0xE5348 ayrıca hedef konumunu [E]/[12]/[16] yazar

skill ID = class*1000 + 570 = 208570 (getter 0x4632E8 = class code).
"""
import struct

import event_join_live as ejl

SKILL_DARK_PURSUER = 208570
CAST_BYTE_31_01 = 0x0D
CAST_DWORD_31_04 = -101 & 0xFFFFFFFF  # 0xFFFFFF9B


def build_cast_packets(skill, char_id, target, x=0, y=0, z=0):
    """Dark Pursuer'ın dört paketini kurar. Dönen: (pkt1..pkt4) bytes."""
    def common(buf, opcode):
        buf[0:2] = opcode
        struct.pack_into("<I", buf, 2, skill & 0xFFFFFFFF)
        struct.pack_into("<I", buf, 6, char_id & 0xFFFFFFFF)
        struct.pack_into("<I", buf, 0xA, target & 0xFFFFFFFF)

    pkt1 = bytearray(48)
    common(pkt1, b"\x31\x01")
    struct.pack_into("<I", pkt1, 0x2A, CAST_BYTE_31_01)

    pkt2 = bytearray(34)
    common(pkt2, b"\x31\x02")

    pkt3 = bytearray(34)
    common(pkt3, b"\x31\x03")

    # İki Rogue kurucusu: 0x4E5690 (config +0x1C açık) 38 bayt, koordinatsız;
    # 0x4E5348 (config +0x1C kapalı) 42 bayt, hedef konumunu [E]/[12]/[16] yazar.
    if x or y or z:
        pkt4 = bytearray(42)          # 0x4E5348: koordinatlı varyant
        common(pkt4, b"\x31\x04")
        struct.pack_into("<I", pkt4, 0xE, x & 0xFFFFFFFF)
        struct.pack_into("<I", pkt4, 0x12, y & 0xFFFFFFFF)
        struct.pack_into("<I", pkt4, 0x16, z & 0xFFFFFFFF)
        struct.pack_into("<I", pkt4, 0x1A, CAST_DWORD_31_04)
    else:
        pkt4 = bytearray(38)          # 0x4E5690: koordinatsız varyant
        common(pkt4, b"\x31\x04")
        struct.pack_into("<I", pkt4, 0x1A, CAST_DWORD_31_04)

    return bytes(pkt1), bytes(pkt2), bytes(pkt3), bytes(pkt4)


def send_animationless_cast(rpc, pid, skill, char_id, target, x=0, y=0, z=0,
                            *, conn=None, timeout=10.0):
    """Dört paketi (31 01..31 04) sırayla gönderir (gecikme 0)."""
    pkts = build_cast_packets(skill, char_id, target, x, y, z)
    results = []
    for pkt in pkts:
        results.append(ejl.send_packet(rpc, pid, pkt, conn=conn, timeout=timeout))
    return results
