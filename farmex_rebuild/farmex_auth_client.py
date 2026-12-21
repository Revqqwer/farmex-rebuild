# Farmex lisans sunucusuna baglanan bagimsiz istemci.
#
# Kanitlanan protokol (loader 0x400000 tabanli dump + Stephan 0x03c70000):
# - Istek duz metni: [32B rand][16B rand][u8 idLen][ID][u8 pwLen][PW]
#   (loader 0x40dd2e-0x40dec2, Stephan 0x3c871f0 bolumu).
# - Istek sifreleme: RSA-2048 OAEP (MGF1-SHA1, bos label). BCrypt tarafinda
#   BCRYPT_OAEP_PADDING_INFO.pszAlgId=L"SHA1", dwFlags=BCRYPT_PAD_OAEP(4)
#   (NOT: 4 degeri PKCS#1 degildir; BCRYPT_PAD_PKCS1=2, BCRYPT_PAD_OAEP=4.
#   Yerel BCrypt deneyi ile dogrulandi: OAEP-SHA1 cozumu duz metni birebir verir.)
#   (loader 0x40c1f0 / 0x40c221, init 0x40be18 icinde
#   BCryptImportKeyPair(RSA, RSAPUBLICBLOB @0x7685f4, 0x11b);
#   Stephan karsiligi blob @0x3c9635c, ayni modulus).
#   Cikis her zaman 256B (modulus boyutu).
# - Istek frame'i (loader): AA55 | obfLen(2) | 0x07 | ctLen u16le(256) |
#   256B CT | 55AA  (toplam 265B). Stephan tipi 0x08.
# - obfLen: uzunluk ciftse len+0x3AFC, tekse len+0x1F40 (u16le);
#   alimda tersi uygulanir (loader 0x40dfd3, Stephan 0x3c87a51).
# - Yanit frame'i: AA55 | obfLen(2) | type(1) | nonce(12) |
#   ctLen(u16le) | CT | tag(16) | 55AA  (toplam 37+ctLen)
#   (parse loader 0x404d88 / Stephan 0x3c7946c).
# - Yanit AES-GCM: anahtar=istekteki 32B rastgele, AAD=istekteki
#   16B rastgele (aadLen=16), nonce/tag frame'den
#   (cekirdek loader 0x40c274 / Stephan 0x3c83188; cagirici kaniti
#   loader 0x40e2cd, Stephan 0x3c87b61).
# - Yanit duz metni: [u16le][payload]; payload[0]==1 ise payload[1:33]
#   32B oturum anahtari, payload[33:37] u32, payload[37:39] u16.
#   Hata payload[1]: 0x66->6, 0x67->7, 0x68->8, diger->5.
# - Hedef: 185.106.209.68:19000 (loader [0x768ae4]/[0x768ae8],
#   Stephan dizesi @0x3c97814 ve port 0x4A38).
#
# Bu modul yalnizca kullanicinin kendi lisans bilgileriyle sunucuya
# baglanir; oyun surecine enjeksiyon veya anti-cheat baypas icermez.
#
# Bagimlilik: cryptography (AESGCM + RSA). Canli deneme icin internet
# erisimi ve gecerli lisans gerekir; testler sahte sunucuyla calisir.

import secrets
import socket
import struct
from dataclasses import dataclass

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicNumbers
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

SERVER_HOST = "185.106.209.68"
SERVER_PORT = 19000

# RSAPUBLICBLOB icindeki modulus (loader @0x7685f4+27, Stephan @0x3c9635c+27).
RSA_MODULUS = int(
    "d9d6b256de1e91b4e8a83e7a9c4ccfe0bc1d22d4539f388fcd5a6e355e36abe79b36a09"
    "eda240607b2a723cd764706b5e9f187e3f44399a13ee500e9027a18b19885f87d5e8a85"
    "4819b6df865eddafac8b483bcada210b33deb5d30a6ec1da39560f4d318dd05b7fad807"
    "887df07922ec76620d38f96e5c2edef46a04a7f2aa973398673f062ff226e3655aba7a"
    "4e839bddde90804a6ed50ca105ab6278634cdf3fcc5480bee2fa2b8f2ce5046eb2a0ff4"
    "0b9b2ec20ddd1b8cbcb604cf30170b9429b97ce15bc80e77f88ede790857d0e0890c7a5"
    "c5c7b7c2f80b25948c884cf00dcee9a1b00b70db3e8db9ac31cd7f8d2d194ebde8157fe"
    "12d8410728d7483f",
    16,
)
RSA_EXPONENT = 65537

MSG_TYPE_LOADER = 0x07
MSG_TYPE_STEPHAN = 0x08

ALLOWED_CHARS = frozenset(
    "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-"
)
MAX_CREDENTIAL_LEN = 0x1E

STATUS_OK = 0x0C


@dataclass(frozen=True)
class AuthResult:
    status: int                      # 0x0C basari; 1..8 hata (loader 0x40e584)
    session_key: bytes | None = None # 32B, yalniz basarida
    field_dword: int | None = None   # payload[33:37] u32le
    field_word: int | None = None    # payload[37:39] u16le
    error_byte: int | None = None    # hata payload[1]
    frame_type: int | None = None    # yanit frame type bayti (offset 4)
    plain_word: int | None = None    # yanit duz metni ilk u16


def validate_credentials(user_id, password):
    """Loader 0x40da70/Stephan 0x3c871f0 dogrulama kurallarini aynen uygular."""
    if not user_id:
        return 1
    if not password:
        return 2
    if len(user_id) > MAX_CREDENTIAL_LEN or any(
        c not in ALLOWED_CHARS for c in user_id
    ):
        return 3
    if len(password) > MAX_CREDENTIAL_LEN or any(
        c not in ALLOWED_CHARS for c in password
    ):
        return 4
    return 0


def build_plaintext(user_id, password, rand32=None, rand16=None):
    """[32B rand][16B rand][u8 idLen][ID][u8 pwLen][PW] kurar."""
    if rand32 is None:
        rand32 = secrets.token_bytes(32)
    if rand16 is None:
        rand16 = secrets.token_bytes(16)
    if len(rand32) != 32 or len(rand16) != 16:
        raise ValueError("rand32 32, rand16 16 bayt olmali")
    uid = user_id.encode("ascii")
    pw = password.encode("ascii")
    return rand32 + rand16 + bytes([len(uid)]) + uid + bytes([len(pw)]) + pw


def default_public_key():
    return RSAPublicNumbers(RSA_EXPONENT, RSA_MODULUS).public_key()


def rsa_encrypt(plaintext, public_key=None):
    """RSA-2048 OAEP-SHA1 (MGF1-SHA1, bos label); BCrypt PAD_OAEP ile ayni sema; cikis 256B."""
    key = public_key if public_key is not None else default_public_key()
    return key.encrypt(plaintext, oaep_sha1_padding())


def oaep_sha1_padding():
    """BCrypt BCRYPT_PAD_OAEP + pszAlgId=L"SHA1" karsiligi (MGF1-SHA1, label bos)."""
    return padding.OAEP(mgf=padding.MGF1(hashes.SHA1()),
                        algorithm=hashes.SHA1(), label=None)


def obfuscate_length(length):
    return (length + 0x3AFC) if length % 2 == 0 else (length + 0x1F40)


def deobfuscate_length(obfuscated):
    if obfuscated % 2 == 0:
        return obfuscated - 0x3AFC
    return obfuscated - 0x1F40


def build_request_frame(ciphertext, msg_type=MSG_TYPE_LOADER):
    if len(ciphertext) != 256:
        raise ValueError("istek CT tam 256 bayt olmali")
    body = (
        b"\xaa\x55\x00\x00"
        + bytes([msg_type])
        + struct.pack("<H", len(ciphertext))
        + ciphertext
        + b"\x55\xaa"
    )
    obf = obfuscate_length(len(body)) & 0xFFFF
    return body[:2] + struct.pack("<H", obf) + body[4:]


def build_response_frame(plaintext, key32, aad16, nonce, frame_type=0x07,
                         plain_word=0):
    """Test/sahte sunucu yardimcisi: gercek sunucu yanit frame'inin aynisi."""
    raw = struct.pack("<H", plain_word) + plaintext
    sealed = AESGCM(key32).encrypt(nonce, raw, aad16)
    ct, tag = sealed[:-16], sealed[-16:]
    body = (
        b"\xaa\x55\x00\x00"
        + bytes([frame_type])
        + nonce
        + struct.pack("<H", len(ct))
        + ct
        + tag
        + b"\x55\xaa"
    )
    obf = obfuscate_length(len(body)) & 0xFFFF
    return body[:2] + struct.pack("<H", obf) + body[4:]


def parse_response(frame, key32, aad16):
    """Yanit frame'ini cozup AuthResult doner (loader 0x404d88 aynisi)."""
    if len(frame) < 0x25 or frame[0] != 0xAA or frame[1] != 0x55:
        return AuthResult(status=5)
    frame_type = frame[4]
    nonce = frame[5:17]
    ct_len = struct.unpack_from("<H", frame, 17)[0]
    if 19 + ct_len + 0x12 > len(frame):
        return AuthResult(status=5, frame_type=frame_type)
    ct = frame[19:19 + ct_len]
    tag = frame[19 + ct_len:35 + ct_len]
    try:
        plain = AESGCM(key32).decrypt(nonce, ct + tag, aad16)
    except Exception:
        return AuthResult(status=5, frame_type=frame_type)
    if len(plain) < 2:
        return AuthResult(status=5, frame_type=frame_type)
    plain_word = struct.unpack_from("<H", plain, 0)[0]
    payload = plain[2:]
    return evaluate_payload(payload, frame_type=frame_type,
                            plain_word=plain_word)


def evaluate_payload(payload, frame_type=None, plain_word=None):
    if not payload:
        return AuthResult(status=5, frame_type=frame_type,
                          plain_word=plain_word)
    if payload[0] == 1:
        if len(payload) < 0x27:
            return AuthResult(status=5, frame_type=frame_type,
                              plain_word=plain_word)
        return AuthResult(
            status=STATUS_OK,
            session_key=payload[1:33],
            field_dword=struct.unpack_from("<I", payload, 0x21)[0],
            field_word=struct.unpack_from("<H", payload, 0x25)[0],
            frame_type=frame_type,
            plain_word=plain_word,
        )
    err = payload[1] if len(payload) >= 2 else 0
    status = {0x66: 6, 0x67: 7, 0x68: 8}.get(err, 5)
    return AuthResult(status=status, error_byte=err,
                      frame_type=frame_type, plain_word=plain_word)


def _recv_exact(sock, n):
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("sunucu baglantiyi kapatti")
        buf += chunk
    return buf


def login(user_id, password, host=SERVER_HOST, port=SERVER_PORT,
          msg_type=MSG_TYPE_LOADER, timeout=5.0, public_key=None,
          sock=None):
    """Tek login denemesi yapar. sock verilirse (test) o kullanilir."""
    code = validate_credentials(user_id, password)
    if code:
        return AuthResult(status=code)
    rand32 = secrets.token_bytes(32)
    rand16 = secrets.token_bytes(16)
    plaintext = build_plaintext(user_id, password, rand32, rand16)
    try:
        ciphertext = rsa_encrypt(plaintext, public_key)
    except Exception:
        return AuthResult(status=5)
    frame = build_request_frame(ciphertext, msg_type)
    own_sock = sock is None
    try:
        if own_sock:
            sock = socket.create_connection((host, port), timeout=timeout)
        sock.settimeout(timeout)
        sock.sendall(frame)
        header = _recv_exact(sock, 4)
        if header[0] != 0xAA or header[1] != 0x55:
            return AuthResult(status=5)
        obf = struct.unpack_from("<H", header, 2)[0]
        total = deobfuscate_length(obf)
        if not (4 < total <= 0x200):
            return AuthResult(status=5)
        body = _recv_exact(sock, total - 4)
    except Exception:
        return AuthResult(status=5)
    finally:
        if own_sock and sock is not None:
            try:
                sock.close()
            except Exception:
                pass
    return parse_response(header + body, rand32, rand16)


STATUS_MESSAGES = {
    1: "Kullanici Adi Bos",
    2: "Sifre Bos",
    3: "Kullanici Adi Desteklenmeyen Karakterler",
    4: "Sifre Desteklenmeyen Karakterler",
    5: "Baglanti Hatasi",
    6: "Kullanici Bulunamadi",
    7: "Sifre Hatali",
    8: "Hesabinizda Sure Kalmadi",
    STATUS_OK: "Giris Basarili",
}


def main(argv=None):
    import argparse
    import getpass
    import os

    parser = argparse.ArgumentParser(
        description="Farmex lisans sunucusuna kendi hesabinla baglan")
    parser.add_argument("--kullanici", required=True)
    parser.add_argument("--sifre-env", default="FARMEX_PW",
                        help="sifreyi okuyacak ortam degiskeni adi "
                             "(varsayilan FARMEX_PW; yoksa gizli sorulur)")
    parser.add_argument("--tip", choices=("loader", "stephan"),
                        default="loader")
    parser.add_argument("--host", default=SERVER_HOST)
    parser.add_argument("--port", type=int, default=SERVER_PORT)
    parser.add_argument("--oturum-anahtari", action="store_true",
                        help="basarida 32B oturum anahtarini hex bas")
    args = parser.parse_args(argv)

    password = os.environ.get(args.sifre_env)
    if not password:
        password = getpass.getpass("Sifre: ")
    msg_type = MSG_TYPE_STEPHAN if args.tip == "stephan" else MSG_TYPE_LOADER
    result = login(args.kullanici, password, host=args.host,
                   port=args.port, msg_type=msg_type)
    print(f"Durum {result.status}: "
          f"{STATUS_MESSAGES.get(result.status, 'Bilinmeyen Hata')}")
    if result.status == STATUS_OK:
        if result.field_dword is not None:
            print(f"Alan(dword)={result.field_dword} "
                  f"Alan(word)={result.field_word}")
        if args.oturum_anahtari and result.session_key:
            print(f"OturumAnahtari={result.session_key.hex()}")
    return 0 if result.status == STATUS_OK else 1


if __name__ == "__main__":
    raise SystemExit(main())
