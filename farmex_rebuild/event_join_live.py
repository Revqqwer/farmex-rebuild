"""Oto join FT — KO'nun kendi paket gönderim fonksiyonu (0x708700) ile canlı gönderim.

Farmex DLL'si GEREKTİRMEZ: connection objesi (0x1135af4) ve send fonksiyonu (0x708700)
KO'nun kendi kodu/verisidir (canlı disasm ile doğrulandı, 31 Ara).

Çözülen zincir:
- connection = [0x1135af4]  (KO globali; socket +0x14 bağlıyken gönderilir)
- FT paketi  = 55 00 0e "13015_Iris.lua" (17 bayt)  -> opcode 0x55 + script adı
- 0x708700(ECX=connection, arg1=paket_ptr, arg2=boyut) -> encrypt (0x8eb620) +
  header (0xaa55/0x55aa) + socket send().

NOT: Bu modül yalnızca gönderim çağrısı yapar; sunucunun kabul etmesi (event aktif,
hedef hazır vb.) ayrıca izlenmelidir. Farmex'in queue/enqueue'sine (0xc7620, 0x56f3ec)
gerek yoktur — 0x708700 ham paketi doğrudan encrypt+header+send eder.
"""
import struct

import skill_runner as sr

CONN_SLOT = 0x1135AF4
SEND_FN = 0x708700
VIRTUAL_ALLOC = 0x75FA65F0          # kernel32!VirtualAlloc (32-bit WOW64, oturum sabiti)

FT_PACKET = bytes.fromhex("55000e") + b"13015_Iris.lua"   # 17 bayt
UTC_PACKET = bytes.fromhex("55000f") + b"29190_Ereya.lua"  # 18 bayt


def _alloc_buffer(rpc, pid, size, timeout=10.0):
    """KO belleğinde RWX tampon ayır; adresi döndür (0 ise başarısız)."""
    addr, _ = sr._call_remote(rpc, pid, VIRTUAL_ALLOC, ecx=0,
                              args=(0, size, 0x3000, 0x40), timeout=timeout)
    return addr


def send_packet(rpc, pid, payload, *, conn=None, timeout=10.0):
    """Ham paketi (opcode+veri) KO send fonksiyonuyla gönder.

    Dönen: {"status": ..., "eax": ..., "edx": ...}
    - no_connection: connection objesi boş.
    - alloc_failed: tampon ayrılamadı.
    - ok: çağrı yapıldı (eax=0 gönderim reddedildi, eax!=0 kabul anlamına gelmez).
    """
    if conn is None:
        conn = sr._u32(rpc, pid, CONN_SLOT, what="connection objesi")
    if not conn or conn < 0x10000:
        return {"status": "no_connection", "conn": conn}
    buf = _alloc_buffer(rpc, pid, max(len(payload), 0x100), timeout=timeout)
    if not buf:
        return {"status": "alloc_failed"}
    rpc.write(pid, buf, payload)
    eax, edx = sr._call_remote(rpc, pid, SEND_FN, ecx=conn,
                               args=(buf, len(payload)), timeout=timeout)
    return {"status": "ok", "eax": eax, "edx": edx, "buf": buf}


def send_ft_join(rpc, pid, *, conn=None, timeout=10.0):
    """FT (Forgotten Temple) katılım paketini gönder."""
    return send_packet(rpc, pid, FT_PACKET, conn=conn, timeout=timeout)


def send_utc_join(rpc, pid, *, conn=None, timeout=10.0):
    """UTC (Under The Castle) katılım paketini gönder."""
    return send_packet(rpc, pid, UTC_PACKET, conn=conn, timeout=timeout)
