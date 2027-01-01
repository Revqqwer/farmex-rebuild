"""Wall hack — 0x561f5c mode DWORD (Farmex'in duvar-arkası-görme anahtarı).

Çözülen zincir (canlı, 31 Ara):
- 0x561f5c = Farmex DLL'inin .data bölgesinde "mode DWORD" (Monster Stone modu=1).
- Farmex, "chwh" (wall hack) checkbox'ı işaretlenince 0x561f5c'ye 1 yazar; MS moduyla
  birlikte açılır. mode değerleri: 0=genel, 1=MS/wallhack, 2=target, vs.

KRİTİK SINIR: 0x561f5c Farmex DLL VERİSİDİR (canlı KO'da NOP-padding: `0f 1f 40 00`).
KO'nun kendi render fonksiyonu bu adresi OKUMAZ; Farmex okuyup KO render'ını yamalar.
Bu yüzden Farmex'siz bu modül KO render'ını ETKİLEMEZ — yalnızca Farmex yüklüyken
anlamlıdır. KO render mekanizması (duvar arkasını gösterme) opaque kalmıştır; wall hack'i
tam Farmex'siz reproduce etmek için KO render fonksiyonu ayrıca reverse-engineer edilmeli.
"""
import struct

WALLHACK_MODE_ADDR = 0x561F5C

MODE_GENERAL = 0
MODE_MS_WALLHACK = 1
MODE_TARGET = 2


def set_wallhack(rpc, pid, enabled):
    """0x561f5c mode DWORD'üne 1 (aç) / 0 (kapat) yaz.

    NOT: Farmex yüklü değilken KO render'ını etkilemez (bkz. modül docstring).
    """
    value = MODE_MS_WALLHACK if enabled else MODE_GENERAL
    rpc.write(pid, WALLHACK_MODE_ADDR, struct.pack("<I", value))
    return {"status": "ok", "enabled": bool(enabled), "addr": WALLHACK_MODE_ADDR}


def read_wallhack(rpc, pid):
    """0x561f5c'nin güncel değerini oku (1=wallhack/MS açık)."""
    r = rpc.read(pid, WALLHACK_MODE_ADDR, 4)
    if not r or r.get("status") != 0 or r.get("size", 0) < 4:
        return {"status": "read_failed"}
    value = struct.unpack("<I", r["data"][:4])[0]
    return {"status": "ok", "value": value,
            "wallhack_on": value == MODE_MS_WALLHACK}
