import socket
import struct
import threading
import unittest

from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.asymmetric.rsa import generate_private_key

from farmex_auth_client import oaep_sha1_padding
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

import farmex_auth_client as c


class FarmexAuthClientTests(unittest.TestCase):
    def test_validate_credentials_rules(self):
        self.assertEqual(c.validate_credentials("", "x"), 1)
        self.assertEqual(c.validate_credentials("x", ""), 2)
        self.assertEqual(c.validate_credentials("kötü!", "x"), 3)
        self.assertEqual(c.validate_credentials("x" * 31, "x"), 3)
        self.assertEqual(c.validate_credentials("ok", "şifre!"), 4)
        self.assertEqual(c.validate_credentials("ok", "y" * 31), 4)
        self.assertEqual(c.validate_credentials("Kullanici-1", "Sifre-2"), 0)

    def test_plaintext_layout_deterministic(self):
        r32 = bytes(range(32))
        r16 = bytes(range(16))
        pt = c.build_plaintext("abc", "de", r32, r16)
        self.assertEqual(pt, r32 + r16 + b"\x03abc\x02de")
        self.assertEqual(len(pt), 32 + 16 + 1 + 3 + 1 + 2)

    def test_request_frame_known_vector(self):
        ct = bytes(range(256))
        frame = c.build_request_frame(ct, c.MSG_TYPE_LOADER)
        self.assertEqual(len(frame), 265)
        self.assertEqual(frame[:2], b"\xaa\x55")
        # 265 tek -> obf = 265 + 0x1F40 = 0x2049
        self.assertEqual(struct.unpack_from("<H", frame, 2)[0], 0x2049)
        self.assertEqual(frame[4], 0x07)
        self.assertEqual(struct.unpack_from("<H", frame, 5)[0], 0x0100)
        self.assertEqual(frame[7:263], ct)
        self.assertEqual(frame[263:], b"\x55\xaa")

    def test_obfuscation_parity_roundtrip(self):
        for n in (60, 112, 265, 512):
            self.assertEqual(c.deobfuscate_length(c.obfuscate_length(n)), n)

    def test_rsa_roundtrip_with_own_keypair(self):
        priv = generate_private_key(65537, 2048)
        pt = c.build_plaintext("kullanici", "sifre123",
                               bytes(range(32)), bytes(range(16)))
        ct = c.rsa_encrypt(pt, priv.public_key())
        self.assertEqual(len(ct), 256)
        opened = priv.decrypt(ct, oaep_sha1_padding())
        self.assertEqual(opened, pt)

    def test_default_public_key_is_embedded_modulus(self):
        numbers = c.default_public_key().public_numbers()
        self.assertEqual(numbers.e, 65537)
        self.assertEqual(numbers.n, c.RSA_MODULUS)
        self.assertEqual(numbers.n.bit_length(), 2048)

    def test_response_parse_success(self):
        key32 = bytes(range(32))
        aad16 = bytes(range(16, 32))
        nonce = bytes(range(12))
        session = bytes(range(32, 64))
        payload = b"\x01" + session + struct.pack("<IH", 0x11223344, 0x5566)
        frame = c.build_response_frame(payload, key32, aad16, nonce,
                                       plain_word=0)
        result = c.parse_response(frame, key32, aad16)
        self.assertEqual(result.status, c.STATUS_OK)
        self.assertEqual(result.session_key, session)
        self.assertEqual(result.field_dword, 0x11223344)
        self.assertEqual(result.field_word, 0x5566)

    def test_response_parse_errors(self):
        key32 = bytes(range(32))
        aad16 = bytes(range(16, 32))
        nonce = bytes(range(12))
        for err, status in ((0x66, 6), (0x67, 7), (0x68, 8), (0x01, 5)):
            frame = c.build_response_frame(bytes([0, err]), key32, aad16,
                                           nonce)
            result = c.parse_response(frame, key32, aad16)
            self.assertEqual(result.status, status)
            self.assertEqual(result.error_byte, err)
        # Yanlis AAD / key -> 5
        frame = c.build_response_frame(b"\x01" + bytes(38), key32, aad16,
                                       nonce)
        self.assertEqual(c.parse_response(frame, key32, bytes(16)).status, 5)
        self.assertEqual(c.parse_response(frame, bytes(32), aad16).status, 5)
        # Bozuk magic -> 5
        self.assertEqual(c.parse_response(b"\x00\x00" + frame[2:], key32,
                                          aad16).status, 5)

    def test_login_end_to_end_with_fake_server(self):
        priv = generate_private_key(65537, 2048)
        expected_user, expected_pw = "kullanici-1", "sifre123"
        server_sock, client_sock = socket.socketpair()

        def serve_once():
            with server_sock:
                data = b""
                while len(data) < 265:
                    chunk = server_sock.recv(265 - len(data))
                    if not chunk:
                        break
                    data += chunk
                self.assertEqual(data[:2], b"\xaa\x55")
                self.assertEqual(data[4], c.MSG_TYPE_LOADER)
                ct = data[7:263]
                pt = priv.decrypt(ct, oaep_sha1_padding())
                key32, aad16 = pt[:32], pt[32:48]
                id_len = pt[48]
                uid = pt[49:49 + id_len].decode()
                pw_len = pt[49 + id_len]
                pw = pt[50 + id_len:50 + id_len + pw_len].decode()
                nonce = bytes(range(12))
                if (uid, pw) == (expected_user, expected_pw):
                    payload = (b"\x01" + bytes(range(32, 64))
                               + struct.pack("<IH", 42, 7))
                else:
                    payload = b"\x00\x67"
                frame = c.build_response_frame(payload, key32, aad16, nonce)
                server_sock.sendall(frame)

        thread = threading.Thread(target=serve_once)
        thread.start()
        try:
            ok = c.login(expected_user, expected_pw,
                         public_key=priv.public_key(), sock=client_sock)
        finally:
            thread.join(timeout=5)
            client_sock.close()
        self.assertEqual(ok.status, c.STATUS_OK)
        self.assertEqual(ok.session_key, bytes(range(32, 64)))
        self.assertEqual(ok.field_dword, 42)
        self.assertEqual(ok.field_word, 7)

    def test_login_validation_skips_network(self):
        result = c.login("kötü!", "x")
        self.assertEqual(result.status, 3)


if __name__ == "__main__":
    unittest.main()
