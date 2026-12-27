# Damon lisans oturumu: tip-1 girisi + AES-GCM muhurlu frame'ler.
#
# Kanitlanan duzen (Damon 0x5002e0 muhurleyici / 0x50051c acici,
# pcap farmex_login2.pcapng ile dogrulandi):
# - Muhurlu frame: AA55 | obfLen(2) | tip(1) | nonce(12) | ctLen(u16le) |
#   ciphertext | tag(16) | 55AA   (toplam 37+ctLen).
# - Duz metin: [u16le seq][payload]; seq frame'de yer almaz, yalniz
#   duz metin one kilidir (u16@17 ctLen pcap'ta dogrulandi:
#   istek 112B -> ctLen 75, yanit 60B -> ctLen 23).
# - AES-GCM anahtar/AAD cagiridan gelir (Damon'da globaller
#   0x5631ae (32B) / 0x5631ce (16B)); nonce rastgele.
# - Tip-1 giris frame'i loader ile ayni RSA-OAEP 265B duzenindedir
#   (tip=1, ctLen=0x100) ancak duz metin farklidir (kurucu 0x500684):
#   [32B anahtar][16B AAD][bayt1][bayt2]
#   [u8+str][u8+str][u8+str][u8+str][u8+str][u8+str]
#   Alanlar: global dize A/B, iki yerel dize, yerel IP, son alan.
# - Yanit ayni muhur formatindadir; duz metin [u16 seq][payload].

import secrets
import socket
import struct
import time
from dataclasses import dataclass

import farmex_auth_client as base
from farmex_auth_client import (
    AESGCM, SERVER_HOST, SERVER_PORT, obfuscate_length, deobfuscate_length,
    build_request_frame, rsa_encrypt)
from cryptography.exceptions import InvalidTag

TYPE1_LOGIN = 0x01
TYPE2_HEARTBEAT = 0x02
TYPE6 = 0x06
TYPE16 = 0x10
RESP_HEARTBEAT = 0xC9
HEARTBEAT_INTERVAL_SECONDS = 30.0


@dataclass(frozen=True)
class HeartbeatObservation:
    """Damon 0x500ce0 kurucusundaki tip-2 binary alanlari.

    KO profili/kok nesnesinden okunan degerlerdir; anlami bilinmeyen alanlara
    tahmini varsayilan verilmez. Adlar disassembly'deki yerel slotlari izler.
    """
    flag_byte: int                 # [0x562d1c]
    mode_code: int                 # [ebp-0xca], [0x56f44c] eslemesi
    submode_byte: int              # [ebp-0xcb], 0x56f5a0/4634b4 dallari
    getter_a: int                  # 0x462e18
    getter_b: int                  # 0x4633ec
    getter_c: int                  # 0x4632e8
    getter_d: int                  # 0x50b55d sonrasi AL
    dword_a: int                   # 0x463308
    word_a: int                    # kurucuda sifirlanan WORD
    dword_b: int                   # kurucuda sifirlanan DWORD
    dword_c: int                   # kurucuda sifirlanan DWORD
    dword_d: int                   # kurucuda sifirlanan DWORD
    dword_e: int                   # 0x463328
    dword_f: int                   # 0x463354
    final_flag: int                # [0x56f463] != 0
    third_text: str | bytes        # 0x464030 uzerinden uretilen dize


def _heartbeat_text(value):
    raw = value.encode("ascii") if isinstance(value, str) else bytes(value)
    if len(raw) > 255:
        raise ValueError("heartbeat dize alani 255 bayttan uzun olamaz")
    return raw


def build_observed_heartbeat_payload(observation, user_id, password):
    """Damon 0x500ce0-0x501311 alan sirasiyla tip-2 yuku kurar.

    Duzen: flag, ID, mode, 4 bayt, DWORD, WORD, 5 DWORD, final bayt,
    PW ve third_text. Her dize [u8 uzunluk][ham bayt] olarak yazilir.
    """
    uid = _heartbeat_text(user_id)
    pw = _heartbeat_text(password)
    third = _heartbeat_text(observation.third_text)
    byte_values = (
        observation.flag_byte, observation.mode_code, observation.submode_byte,
        observation.getter_a, observation.getter_b,
        observation.getter_c, observation.getter_d,
        observation.final_flag,
    )
    if any(type(v) is not int or not 0 <= v <= 0xFF for v in byte_values):
        raise ValueError("heartbeat bayt alanlari 0..255 olmali")
    if type(observation.word_a) is not int or not 0 <= observation.word_a <= 0xFFFF:
        raise ValueError("heartbeat WORD alani 0..65535 olmali")
    dwords = (observation.dword_a, observation.dword_b,
              observation.dword_c, observation.dword_d,
              observation.dword_e, observation.dword_f)
    if any(type(v) is not int or not 0 <= v <= 0xFFFFFFFF for v in dwords):
        raise ValueError("heartbeat DWORD alanlari 0..0xFFFFFFFF olmali")
    return b"".join((
        bytes((observation.flag_byte, len(uid))), uid,
        bytes((observation.mode_code, observation.submode_byte,
               observation.getter_a, observation.getter_b,
               observation.getter_c,
               observation.getter_d)),
        struct.pack("<I", observation.dword_a),
        struct.pack("<H", observation.word_a),
        struct.pack("<IIIII", observation.dword_b, observation.dword_c,
                    observation.dword_d, observation.dword_e,
                    observation.dword_f),
        bytes((observation.final_flag, len(pw))), pw,
        bytes((len(third),)), third,
    ))


@dataclass(frozen=True)
class HeartbeatAck:
    """Tip-201 (0xC9) yanitinin ilk 12 bayti.

    Damon 0x501BB7 dali: [u32 sayac][u64 deger]; ilk alan > 0 ise
    0x5631EC'e yazilir, 60/3600'e bolunerek iki turetilmis alan guncellenir.
    Canli dort yanitta bu alan her 30 sn'de ~30000 artti; yani artan bir
    milisaniye sayacidir, kalan lisans suresi degildir. Ikinci QWORD'un
    canli anlami henuz cozulmedi; yalniz tasinir, yorumlanmaz.
    """
    time_ms: int
    counter_value: int

    @property
    def counter_low(self):
        return self.counter_value & 0xFFFFFFFF

    @property
    def counter_high(self):
        return (self.counter_value >> 32) & 0xFFFFFFFF

    @property
    def remaining_seconds_estimate(self):
        """Ust 32 biti Q8.8 kalan saniye kabul eden guclu canli tahmin.

        log17: ust 32 bit 0x00fe58c9 -> 0x00fe1cc9 -> 0x00fde0c9 ->
        0x00fda4c9; her ~60 sn'de 0x3c00 (=60*256) azalir. 0x00fe58c9/256
        ~65113 sn (~18.1 saat) ENDDATE'e yakin. Statik olarak kesin
        isimlendirilmedi; yalniz teshis gostergesidir.
        """
        return self.counter_high / 256.0


def parse_type201_payload(payload):
    if len(payload) < 12:
        raise ValueError("tip-201 yuku en az 12 bayt olmali")
    time_ms, counter_value = struct.unpack_from("<IQ", payload, 0)
    return HeartbeatAck(time_ms=time_ms, counter_value=counter_value)


@dataclass(frozen=True)
class HeartbeatResult:
    """Bir keep-alive yanitinin siniflandirilmis ozeti."""
    kind: str                 # "profile", "ack" veya "ret"
    frame_type: int
    payload_len: int
    seq: int
    ack: HeartbeatAck | None = None


def classify_heartbeat_response(frame):
    """Tip-120 profili, tip-201 ACK'i ve diger ret tiplerini ayirir."""
    if frame is None:
        return None
    ack = None
    if frame.frame_type == 120:
        kind = "profile"
    elif frame.frame_type == 201:
        kind = "ack"
        if len(frame.payload) >= 12:
            ack = parse_type201_payload(frame.payload)
    else:
        kind = "ret"
    return HeartbeatResult(kind=kind, frame_type=frame.frame_type,
                           payload_len=len(frame.payload), seq=frame.seq,
                           ack=ack)


@dataclass(frozen=True)
class SealedFrame:
    frame_type: int
    seq: int
    payload: bytes


@dataclass(frozen=True)
class DamonLoginResult:
    status: int            # 0x0C basari kabul edilir; digerleri hata kodu olarak islenir
    session_key: bytes | None = None
    payload_prefix: bytes = b""   # hata ayriminda ilk 4 bayt (gunluge basilmaz)
    frame_type: int | None = None


def seal_frame(key32, aad16, seq, frame_type, payload, nonce=None):
    """Damon 0x5002e0 ile ayni muhur: duz metin [u16 seq][payload]."""
    if nonce is None:
        nonce = secrets.token_bytes(12)
    plain = struct.pack("<H", seq & 0xFFFF) + payload
    sealed = AESGCM(key32).encrypt(nonce, plain, aad16)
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


def open_frame(frame, key32, aad16):
    """Damon 0x50051c ile ayni acma. Basarisizda None doner."""
    if len(frame) < 0x25 or frame[0] != 0xAA or frame[1] != 0x55:
        return None
    if frame[-2:] != b"\x55\xaa":
        return None
    frame_type = frame[4]
    nonce = frame[5:17]
    ct_len = struct.unpack_from("<H", frame, 17)[0]
    if 19 + ct_len + 0x12 != len(frame):
        return None
    ct = frame[19:19 + ct_len]
    tag = frame[19 + ct_len:35 + ct_len]
    try:
        plain = AESGCM(key32).decrypt(nonce, ct + tag, aad16)
    except (InvalidTag, ValueError):
        return None
    if len(plain) < 2:
        return None
    seq = struct.unpack_from("<H", plain, 0)[0]
    return SealedFrame(frame_type=frame_type, seq=seq, payload=plain[2:])


def local_ip_string():
    """Damon 0x50002d yardimcisi: gethostname->gethostbyname->inet_ntoa."""
    import socket as _s
    try:
        host = _s.gethostname()
        ip = _s.gethostbyname(host)
        return ip
    except Exception:
        return "127.0.0.1"


def build_type1_plaintext(key32, aad16, byte1, byte2, fields):
    """[32B key][16B aad][b1][b2]([u8len][bytes])* duzenini kurar."""
    if len(key32) != 32 or len(aad16) != 16:
        raise ValueError("key32 32, aad16 16 bayt olmali")
    out = bytearray(key32 + aad16)
    out.append(byte1 & 0xFF)
    out.append(byte2 & 0xFF)
    for f in fields:
        b = f.encode("ascii") if isinstance(f, str) else bytes(f)
        if len(b) > 255:
            raise ValueError("alan 255 bayttan uzun olamaz")
        out.append(len(b))
        out += b
    return bytes(out)


def _recv_exact(sock, n):
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("sunucu baglantiyi kapatti")
        buf += chunk
    return buf


def login_type1(user_id, password, mode_byte=1, flag_byte=0, fields_tail=None,
                host=SERVER_HOST, port=SERVER_PORT, timeout=5.0,
                public_key=None, sock_factory=None):
    """Tip-1 RSA girisi. fields_tail verilmezse Damon varsayilanlari:
    [ID][PW]["Undefined"]["Undefined"][yerelIP][""].
    Yanit muhur frame'i istek anahtari/AAD'si ile acilir."""
    key32 = secrets.token_bytes(32)
    aad16 = secrets.token_bytes(16)
    if fields_tail is None:
        fields_tail = ["Undefined", "Undefined", local_ip_string(), ""]
    fields = [user_id, password] + list(fields_tail)
    plain = build_type1_plaintext(key32, aad16, mode_byte, flag_byte, fields)
    try:
        ct = rsa_encrypt(plain, public_key)
    except Exception:
        return DamonLoginResult(status=5)
    frame = build_request_frame(ct, TYPE1_LOGIN)
    own = sock_factory is None
    sock = None
    try:
        sock = socket.create_connection((host, port), timeout=timeout) if own \
            else sock_factory()
        sock.settimeout(timeout)
        sock.sendall(frame)
        header = _recv_exact(sock, 4)
        if header[0] != 0xAA or header[1] != 0x55:
            return DamonLoginResult(status=5)
        total = deobfuscate_length(struct.unpack_from("<H", header, 2)[0])
        if not (4 < total <= 0x200):
            return DamonLoginResult(status=5)
        body = _recv_exact(sock, total - 4)
    except Exception:
        return DamonLoginResult(status=5)
    finally:
        if own and sock is not None:
            try:
                sock.close()
            except Exception:
                pass
    opened = open_frame(header + body, key32, aad16)
    if opened is None:
        return DamonLoginResult(status=5)
    payload = opened.payload
    if payload and payload[0] == 1 and len(payload) >= 33:
        return DamonLoginResult(
            status=base.STATUS_OK, session_key=payload[1:33],
            payload_prefix=payload[:1], frame_type=opened.frame_type)
    # Canli gozlem (21 Ara): dogru alanlarda yanit frame tipi 101 ve
    # 21 bayt yuk doner; oturum heartbeat ile dogrulanir (tip 120).
    # session_key bu yolda istek anahtarinin kendisidir.
    if opened.frame_type == 101:
        return DamonLoginResult(
            status=base.STATUS_OK, session_key=key32,
            payload_prefix=payload[:4], frame_type=opened.frame_type)
    if opened.frame_type != TYPE1_LOGIN:
        return DamonLoginResult(
            status=opened.frame_type, payload_prefix=payload[:4],
            frame_type=opened.frame_type)
    err = payload[1] if len(payload) >= 2 else None
    status = {0x66: 6, 0x67: 7, 0x68: 8}.get(err, 5)
    return DamonLoginResult(status=status, payload_prefix=payload[:4],
                            frame_type=opened.frame_type)


class DamonSession:
    """Kurulmus Damon oturumu: tip 2/6/0x10 muhurleri + 0xc9 yanit acma."""

    def __init__(self, key32, aad16=None, sock=None, fields=None,
                 heartbeat_observation=None, heartbeat_interval=None,
                 clock=time.monotonic):
        # Tip-1 yanit anahtari yeni oturum anahtaridir; AAD tip-1
        # istegindeki 16B rastgele degerden turetilir (cagirici verir).
        self.key = key32
        self.aad = aad16 if aad16 is not None else bytes(16)
        self.seq = 0
        self.sock = sock
        self.fields = tuple(fields) if fields is not None else ()
        self.heartbeat_observation = heartbeat_observation
        if heartbeat_interval is not None and not (
                isinstance(heartbeat_interval, (int, float))
                and not isinstance(heartbeat_interval, bool)
                and heartbeat_interval >= 0):
            raise ValueError("heartbeat_interval negatif olamaz")
        self.heartbeat_interval = heartbeat_interval
        self._clock = clock
        self.last_heartbeat_at = None

    def next_seq(self):
        self.seq = (self.seq + 1) & 0xFFFF
        return self.seq

    def seal(self, frame_type, payload):
        return seal_frame(self.key, self.aad, self.next_seq(), frame_type, payload)

    def open(self, frame):
        return open_frame(frame, self.key, self.aad)

    def seal_type6(self, elapsed_ms):
        """Tip-6 zamanlayici mesaji (kurucu 0x5013e4: gecen sure)."""
        return self.seal(TYPE6, struct.pack("<Q", elapsed_ms & 0xFFFFFFFFFFFFFFFF))

    def seal_type16(self, byte0=2, byte1=6, byte2=0, text=""):
        """Tip-0x10 mesaji: [b0][b1][b2][u8 len][dize] (kurucu 0x5014d0)."""
        raw = text.encode("ascii") if isinstance(text, str) else bytes(text)
        if len(raw) > 255:
            raise ValueError("metin 255 bayttan uzun olamaz")
        payload = bytes([byte0 & 0xFF, byte1 & 0xFF, byte2 & 0xFF, len(raw)]) + raw
        return self.seal(TYPE16, payload)

    def heartbeat_payload(self, fields):
        """Onceki canli-uyumlu alti-dize modeli (legacy)."""
        return b"".join(bytes([len(f.encode())]) + f.encode() for f in fields)

    def _heartbeat_payload(self, fields):
        if self.heartbeat_observation is not None:
            if len(fields) < 2:
                raise ValueError("gozlemli heartbeat icin ID/PW alanlari gerekli")
            return build_observed_heartbeat_payload(
                self.heartbeat_observation, fields[0], fields[1])
        return self.heartbeat_payload(fields)

    def heartbeat_once(self, sock, fields):
        """Tip-2 heartbeat gonderir, yaniti acar. Basari: tip 120."""
        frame = self.seal(TYPE2_HEARTBEAT, self._heartbeat_payload(fields))
        sock.sendall(frame)
        resp = self.open(_recv_frame(sock))
        if resp is None:
            return None
        return resp

    def heartbeat_loop(self, sock, fields, count):
        """count kez heartbeat gonderir; yanit listesi doner (biri acilamazsa o None)."""
        results = []
        for _i in range(count):
            results.append(self.heartbeat_once(sock, fields))
        return results

    def type6_once(self, sock, elapsed_ms):
        """Tip-6 zamanlayici frame'ini gonderir ve yanitini acar.

        Damon 0x501384/0x5046F6 yolu: profil haritasi henuz hazir degilken
        veya getter_d pozitif degilken 30 saniyelik zamanlayici frame'i
        gonderilir. Yanit tipi (ornegin 120 profil guncellemesi) degistirilmez.
        """
        sock.sendall(self.seal_type6(elapsed_ms))
        return self.open(_recv_frame(sock))

    def seconds_until_heartbeat(self):
        """Istege bagli 30 saniyelik araliga kalan sureyi dondurur (0 = hazir)."""
        if self.heartbeat_interval is None or self.last_heartbeat_at is None:
            return 0.0
        elapsed = self._clock() - self.last_heartbeat_at
        return max(0.0, float(self.heartbeat_interval) - elapsed)

    def _wait_interval(self, wait, sleep):
        remaining = self.seconds_until_heartbeat()
        if remaining > 0:
            if not wait:
                raise RuntimeError("heartbeat araligi henuz dolmadi")
            sleep(remaining)
        self.last_heartbeat_at = self._clock()

    def heartbeat(self, *, wait=False, sleep=time.sleep):
        """keep_alive ile tasinan baglantida bir heartbeat yapar.

        heartbeat_interval verilmediyse eski davranis korunur. Verildiyse
        son heartbeat'ten bu yana yeterli sure gecmeden gonderim yapilmaz;
        wait=True ise kalan sure uyunur. Zaman damgasi gonderimden once
        yazilir; boylece basarisiz gonderim hemen ardindan tekrar denenmez.
        """
        if self.sock is None:
            raise RuntimeError("oturum soketi kapali veya bu oturuma tasinmamis")
        self._wait_interval(wait, sleep)
        return self.heartbeat_once(self.sock, self.fields)

    def type6(self, elapsed_ms, *, wait=False, sleep=time.sleep):
        """Ayni aralik korumasiyla tip-6 zamanlayici frame'i gonderir."""
        if self.sock is None:
            raise RuntimeError("oturum soketi kapali veya bu oturuma tasinmamis")
        self._wait_interval(wait, sleep)
        return self.type6_once(self.sock, elapsed_ms)

    def send_type6(self, elapsed_ms, *, wait=False, sleep=time.sleep):
        """Tip-6 frame'ini gonderir; yaniti bloklayarak beklemez.

        Damon 0x504680 dongusu gibi calisir: yanit ayri okunur. Gonderim
        zaman damgasini gunceller; basarisiz gonderim hemen tekrar edilmez.
        """
        if self.sock is None:
            raise RuntimeError("oturum soketi kapali veya bu oturuma tasinmamis")
        self._wait_interval(wait, sleep)
        frame = self.seal_type6(elapsed_ms)
        self.sock.sendall(frame)
        return frame

    def keepalive_cycle(self, *, wait=True, sleep=time.sleep,
                        response_timeout=None):
        """Aralik korumali tek heartbeat gonderir ve ham yaniti dondurur.

        response_timeout verilirse yalniz bu gonderim/alim sirasinda soket
        zaman asimi degistirilir, sonra eski deger geri yuklenir. Siniflandirma
        icin classify_heartbeat_response kullanilir.
        """
        if self.sock is None:
            raise RuntimeError("oturum soketi kapali veya bu oturuma tasinmamis")
        old_timeout = None
        timeout_changed = False
        if response_timeout is not None:
            try:
                old_timeout = self.sock.gettimeout()
                self.sock.settimeout(response_timeout)
                timeout_changed = True
            except (AttributeError, OSError):
                timeout_changed = False
        try:
            return self.heartbeat(wait=wait, sleep=sleep)
        finally:
            if timeout_changed:
                try:
                    self.sock.settimeout(old_timeout)
                except OSError:
                    pass

    def close(self):
        """keep_alive ile bu oturuma devredilen soketi kapatir."""
        sock, self.sock = self.sock, None
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass


def _recv_frame(sock):
    header = _recv_exact(sock, 4)
    if header[0] != 0xAA or header[1] != 0x55:
        raise ConnectionError("kotu frame basligi")
    total = deobfuscate_length(struct.unpack_from("<H", header, 2)[0])
    if not (4 < total <= 0x2000 + 37):
        raise ConnectionError("kotu frame uzunlugu")
    return header + _recv_exact(sock, total - 4)


def establish_session(user_id, password, mode_byte=1, flag_byte=1,
                      host=SERVER_HOST, port=SERVER_PORT, timeout=5.0,
                      public_key=None, sock_factory=None, keep_alive=False,
                      heartbeat_observation=None, heartbeat_interval=None,
                      clock=time.monotonic, first_frame="type2",
                      first_elapsed_ms=0):
    """Ayni baglantida tip-1 giris + ilk keep-alive frame'i ile oturum kurar.

    Donus: (DamonSession|None, durum_kodu, ilk yanit yuku).
    Basari olcutu: ilk keep-alive yaniti tip 120 (0x78) ile acilabilir.
    keep_alive=True ise soket kapatilmaz; sahiplik DamonSession'a gecer ve
    session.heartbeat()/type6()/close() ile ayni baglanti surdurulur.
    Otomatik heartbeat veya yeniden giris dongusu baslatilmaz.
    first_frame="type2" (varsayilan): eski model; observation verilirse
    Damon 0x500ce0 binary semasi, yoksa alti-dize (legacy) heartbeat.
    first_frame="type6": Damon 0x5046F6 ara yolundaki gibi ilk zamanlayici
    frame'i (u64 elapsed_ms, ilk cagrida 0) gonderilir; yanit tip-120
    profil guncellemesi beklenir. heartbeat_interval verilirse ilk frame
    zamani kaydedilir ve sonraki frame'ler bu aralik dolmadan gonderilmez.
    """
    if first_frame not in ("type2", "type6"):
        raise ValueError("first_frame type2 veya type6 olmali")
    key32 = secrets.token_bytes(32)
    aad16 = secrets.token_bytes(16)
    fields = [user_id, password, "Undefined", "Undefined", local_ip_string(), ""]
    plain = build_type1_plaintext(key32, aad16, mode_byte, flag_byte, fields)
    try:
        ct = rsa_encrypt(plain, public_key)
    except Exception:
        return None, 5, b""
    frame = build_request_frame(ct, TYPE1_LOGIN)
    own = sock_factory is None
    sock = None
    try:
        try:
            sock = socket.create_connection((host, port), timeout=timeout) if own \
                else sock_factory()
            sock.settimeout(timeout)
            sock.sendall(frame)
            login_frame = _recv_frame(sock)
        except Exception:
            return None, 5, b""
        session = DamonSession(
            key32, aad16, heartbeat_observation=heartbeat_observation,
            heartbeat_interval=heartbeat_interval, clock=clock)
        opened = session.open(login_frame)
        if opened is None:
            return None, 5, b""
        if opened.frame_type != 101:
            return None, opened.frame_type, b""
        if first_frame == "type6":
            first_sealed = session.seal_type6(first_elapsed_ms)
        else:
            hb_payload = session._heartbeat_payload(fields)
            first_sealed = session.seal(TYPE2_HEARTBEAT, hb_payload)
        try:
            sock.sendall(first_sealed)
            hb_frame = _recv_frame(sock)
        except Exception:
            return None, 5, b""
        hb = session.open(hb_frame)
        if hb is None:
            return None, 5, b""
        if hb.frame_type != 120:
            return None, hb.frame_type, b""
        session.last_heartbeat_at = session._clock()
        if keep_alive:
            session.sock = sock
            session.fields = tuple(fields)
            sock = None  # sahiplik oturuma gecti; finally kapatmamali
        return session, base.STATUS_OK, hb.payload
    finally:
        if own and sock is not None:
            try:
                sock.close()
            except Exception:
                pass
