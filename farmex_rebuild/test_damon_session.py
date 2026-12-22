import socket
import struct
import threading
import unittest

from cryptography.hazmat.primitives.asymmetric.rsa import generate_private_key
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

import damon_session as d
import farmex_auth_client as base
from farmex_auth_client import oaep_sha1_padding


class DamonSessionTests(unittest.TestCase):
    def test_seal_open_roundtrip(self):
        key = bytes(range(32))
        aad = bytes(range(16))
        frame = d.seal_frame(key, aad, seq=42, frame_type=d.TYPE2_HEARTBEAT,
                             payload=b"hello", nonce=bytes(12))
        opened = d.open_frame(frame, key, aad)
        self.assertIsNotNone(opened)
        self.assertEqual(opened.frame_type, 2)
        self.assertEqual(opened.seq, 42)
        self.assertEqual(opened.payload, b"hello")
        self.assertIsNone(d.open_frame(frame, bytes(32), aad))
        self.assertIsNone(d.open_frame(frame[:-1] + b"\x00", key, aad))

    def test_seal_matches_pcap_sizes(self):
        # 112B istek: ctLen=75 -> payload 73; 60B yanit: ctLen=23 -> payload 21
        key, aad = bytes(32), bytes(16)
        req = d.seal_frame(key, aad, seq=1, frame_type=2, payload=bytes(73))
        resp = d.seal_frame(key, aad, seq=1, frame_type=0xC9, payload=bytes(21))
        self.assertEqual(len(req), 112)
        self.assertEqual(len(resp), 60)
        self.assertEqual(struct.unpack_from("<H", req, 17)[0], 75)
        self.assertEqual(struct.unpack_from("<H", resp, 17)[0], 23)

    def test_type1_plaintext_layout(self):
        pt = d.build_type1_plaintext(bytes(range(32)), bytes(range(16, 32)),
                                     1, 0, ["ab", "cd", ""])
        self.assertEqual(pt[:32], bytes(range(32)))
        self.assertEqual(pt[32:48], bytes(range(16, 32)))
        self.assertEqual(pt[48], 1)
        self.assertEqual(pt[49], 0)
        self.assertEqual(pt[50:], b"\x02ab\x02cd\x00")

    def test_type6_type16_seal_roundtrip(self):
        session = d.DamonSession(bytes(range(32)), bytes(range(16)))
        f6 = session.seal_type6(123456)
        o6 = session.open(f6)
        self.assertIsNotNone(o6)
        self.assertEqual(o6.frame_type, d.TYPE6)
        self.assertEqual(o6.payload, struct.pack("<Q", 123456))
        f16 = session.seal_type16(2, 6, 0, "ver1")
        o16 = session.open(f16)
        self.assertIsNotNone(o16)
        self.assertEqual(o16.frame_type, d.TYPE16)
        self.assertEqual(o16.payload, bytes([2, 6, 0, 4]) + b"ver1")

    def test_heartbeat_once_fake_server(self):
        session = d.DamonSession(bytes(range(32)), bytes(range(16)))
        server_sock, client_sock = socket.socketpair()

        def serve():
            with server_sock:
                header = server_sock.recv(4)
                total = base.deobfuscate_length(struct.unpack_from("<H", header, 2)[0])
                body = b""
                while len(body) < total - 4:
                    body += server_sock.recv(total - 4 - len(body))
                opened = d.open_frame(header + body, session.key, session.aad)
                self.assertIsNotNone(opened)
                self.assertEqual(opened.frame_type, d.TYPE2_HEARTBEAT)
                resp = d.seal_frame(session.key, session.aad, seq=9,
                                    frame_type=120, payload=bytes(21),
                                    nonce=bytes(12))
                server_sock.sendall(resp)

        thread = threading.Thread(target=serve)
        thread.start()
        try:
            resp = session.heartbeat_once(client_sock, ["kullanici", "sifre"])
        finally:
            thread.join(timeout=5)
            client_sock.close()
        self.assertIsNotNone(resp)
        self.assertEqual(resp.frame_type, 120)
        self.assertEqual(len(resp.payload), 21)

    def test_heartbeat_loop_fake_server(self):
        session = d.DamonSession(bytes(range(32)), bytes(range(16)))
        server_sock, client_sock = socket.socketpair()

        def serve():
            with server_sock:
                for _i in range(2):
                    header = server_sock.recv(4)
                    total = base.deobfuscate_length(struct.unpack_from("<H", header, 2)[0])
                    body = b""
                    while len(body) < total - 4:
                        body += server_sock.recv(total - 4 - len(body))
                    resp = d.seal_frame(session.key, session.aad, seq=9,
                                        frame_type=120, payload=bytes(21),
                                        nonce=bytes(12))
                    server_sock.sendall(resp)

        thread = threading.Thread(target=serve)
        thread.start()
        try:
            results = session.heartbeat_loop(client_sock, ["kullanici", "sifre"], 2)
        finally:
            thread.join(timeout=5)
            client_sock.close()
        self.assertEqual(len(results), 2)
        self.assertTrue(all(r is not None and r.frame_type == 120 for r in results))
        self.assertEqual(session.seq, 2)

    def test_login_type1_end_to_end_fake_server(self):
        priv = generate_private_key(65537, 2048)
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
                self.assertEqual(data[4], d.TYPE1_LOGIN)
                ct = data[7:263]
                pt = priv.decrypt(ct, oaep_sha1_padding())
                key32, aad16 = pt[:32], pt[32:48]
                self.assertEqual(pt[48], 1)
                self.assertEqual(pt[49], 0)
                fields = []
                pos = 50
                for _ in range(6):
                    ln = pt[pos]
                    fields.append(pt[pos + 1:pos + 1 + ln].decode())
                    pos += 1 + ln
                self.assertEqual(fields[0], "kullanici")
                self.assertEqual(fields[1], "sifre")
                payload = b"\x01" + bytes(range(32, 64))
                frame = d.seal_frame(key32, aad16, seq=7, frame_type=1,
                                     payload=payload, nonce=bytes(12))
                server_sock.sendall(frame)

        thread = threading.Thread(target=serve_once)
        thread.start()
        try:
            result = d.login_type1(
                "kullanici", "sifre", public_key=priv.public_key(),
                sock_factory=lambda: client_sock)
        finally:
            thread.join(timeout=5)
            client_sock.close()
        self.assertEqual(result.status, base.STATUS_OK)
        self.assertEqual(result.session_key, bytes(range(32, 64)))
        self.assertEqual(result.frame_type, 1)

    def test_establish_session_end_to_end_fake_server(self):
        priv = generate_private_key(65537, 2048)
        server_sock, client_sock = socket.socketpair()

        def serve():
            with server_sock:
                data = b""
                while len(data) < 265:
                    chunk = server_sock.recv(265 - len(data))
                    if not chunk:
                        break
                    data += chunk
                self.assertEqual(data[4], d.TYPE1_LOGIN)
                pt = priv.decrypt(data[7:263], oaep_sha1_padding())
                key32, aad16 = pt[:32], pt[32:48]
                login_resp = d.seal_frame(key32, aad16, seq=3, frame_type=101,
                                          payload=bytes(21), nonce=bytes(12))
                server_sock.sendall(login_resp)
                hb_len = struct.unpack_from  # noqa - frame uzunlugu headerdan
                header = server_sock.recv(4)
                total = base.deobfuscate_length(struct.unpack_from("<H", header, 2)[0])
                body = b""
                while len(body) < total - 4:
                    body += server_sock.recv(total - 4 - len(body))
                opened = d.open_frame(header + body, key32, aad16)
                self.assertIsNotNone(opened)
                self.assertEqual(opened.frame_type, d.TYPE2_HEARTBEAT)
                self.assertTrue(opened.payload.startswith(b"\x09kullanici"))
                hb_resp = d.seal_frame(key32, aad16, seq=4, frame_type=120,
                                       payload=b"\x78" + bytes(100),
                                       nonce=bytes(12))
                server_sock.sendall(hb_resp)

        thread = threading.Thread(target=serve)
        thread.start()
        try:
            session, status, hb_payload = d.establish_session(
                "kullanici", "sifre", public_key=priv.public_key(),
                sock_factory=lambda: client_sock)
        finally:
            thread.join(timeout=5)
            client_sock.close()
        self.assertEqual(status, base.STATUS_OK)
        self.assertIsNotNone(session)
        self.assertEqual(len(hb_payload), 101)
        self.assertEqual(hb_payload[0], 0x78)


if __name__ == "__main__":
    unittest.main()
