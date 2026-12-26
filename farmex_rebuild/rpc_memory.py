"""Dosya-RPC bellek okumasini Damon okuma turlerine baglar.

tools/live_rpc.Rpc benzeri read(pid, adres, boyut) API'si beklenir. RPC
sessizligi, erisim reddi veya kisa veri basari olarak yorumlanmaz; cagirana
RpcMemoryError firlatilir. Oyun baglantisi bu modulde acilmaz.
"""
import struct


class RpcMemoryError(RuntimeError):
    def __init__(self, message, *, address=None, status=None, err=None):
        super().__init__(message)
        self.address = address
        self.status = status
        self.err = err


def _address(value):
    if type(value) is not int or not 0 <= value <= 0xFFFFFFFF:
        raise ValueError("32-bit bellek adresi gerekli")
    return value


class RpcMemoryReader:
    """Damon 0x45eb30/0x45eca4/uzak-dize okuyucularinin RPC karsiligi."""

    def __init__(self, rpc, pid):
        if type(pid) is not int or not 0 <= pid <= 0xFFFFFFFF:
            raise ValueError("gecerli hedef PID gerekli")
        self.rpc = rpc
        self.pid = pid

    def _read(self, address, size):
        if type(size) is not int or not 0 <= size <= 0x400:
            raise ValueError("RPC read sonuc tamponu en fazla 0x400 bayt")
        address = _address(address)
        response = self.rpc.read(self.pid, address, size)
        if response is None:
            raise RpcMemoryError("RPC yanit vermedi", address=address)
        status = response.get("status")
        err = response.get("err")
        if status != 0:
            raise RpcMemoryError(
                f"RPC bellek okuma reddedildi (status={status}, err={err})",
                address=address, status=status, err=err)
        data = response.get("data", b"")
        reported = response.get("size", len(data))
        if reported != size or len(data) != size:
            raise RpcMemoryError(
                f"RPC kisa/uyumsuz veri (beklenen={size}, "
                f"rapor={reported}, gercek={len(data)})",
                address=address, status=status, err=err)
        return bytes(data)

    def read_dword(self, address):
        """0x45eb30: NULL adres 0, aksi halde kucuk-endian DWORD."""
        address = _address(address)
        if address == 0:
            return 0
        return struct.unpack("<I", self._read(address, 4))[0]

    def read_qword(self, address):
        """0x45eaf8: NULL adres 0, aksi halde kucuk-endian QWORD."""
        address = _address(address)
        if address == 0:
            return 0
        return struct.unpack("<Q", self._read(address, 8))[0]

    def read_float(self, address):
        """0x45eca4: NULL adres 0.0, aksi halde kucuk-endian float32."""
        address = _address(address)
        if address == 0:
            return 0.0
        return struct.unpack("<f", self._read(address, 4))[0]

    def read_text(self, address, length):
        """Tam `length` bayt okur; NUL veya diger veri sonradan silinmez."""
        if type(length) is not int or not 0 <= length <= 255:
            raise ValueError("metin uzunlugu 0..255 olmali")
        address = _address(address)
        if length == 0:
            return b""
        if address == 0:
            raise RpcMemoryError("NULL metin isaretcisi", address=address)
        return self._read(address, length)
