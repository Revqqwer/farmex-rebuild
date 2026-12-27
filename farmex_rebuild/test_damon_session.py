import socket
import struct
import threading
import unittest
from unittest import mock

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

    def test_observed_heartbeat_layout_matches_live_108_byte_frame(self):
        observation = d.HeartbeatObservation(
            flag_byte=1, mode_code=2, submode_byte=7, getter_a=3, getter_b=4,
            getter_c=5, getter_d=6, dword_a=0x11223344,
            word_a=0x7788, dword_b=0x11, dword_c=0x22,
            dword_d=0x33, dword_e=0x44, dword_f=0x55,
            final_flag=9, third_text=b"T" * 16)
        session = d.DamonSession(
            bytes(32), bytes(16), heartbeat_observation=observation)
        payload = session._heartbeat_payload(["123456789", "12345678"])
        self.assertEqual(len(payload), 70)
        self.assertEqual(payload[:13], b"\x01\x09123456789\x02\x07")
        self.assertEqual(payload[13:17], b"\x03\x04\x05\x06")
        self.assertEqual(struct.unpack_from("<I", payload, 17)[0], 0x11223344)
        self.assertEqual(struct.unpack_from("<H", payload, 21)[0], 0x7788)
        self.assertEqual(struct.unpack_from("<IIIII", payload, 23),
                         (0x11, 0x22, 0x33, 0x44, 0x55))
        self.assertEqual(payload[43:45], b"\x09\x08")
        self.assertEqual(payload[45:53], b"12345678")
        self.assertEqual(payload[53:], b"\x10" + b"T" * 16)
        frame = session.seal(d.TYPE2_HEARTBEAT, payload)
        self.assertEqual(len(frame), 109)
        self.assertEqual(struct.unpack_from("<H", frame, 17)[0], 72)

    def test_type6_once_fake_server_with_interval_guard(self):
        now = [100.0]
        session = d.DamonSession(
            bytes(range(32)), bytes(range(16)), heartbeat_interval=30.0,
            clock=lambda: now[0])
        server_sock, client_sock = socket.socketpair()
        server_sock.settimeout(5)
        session.sock = client_sock
        session.last_heartbeat_at = 100.0
        seen = []

        def serve():
            with server_sock:
                opened = d.open_frame(
                    d._recv_frame(server_sock), session.key, session.aad)
                seen.append(opened)
                server_sock.sendall(d.seal_frame(
                    session.key, session.aad, seq=8, frame_type=120,
                    payload=b"\x78" + bytes(20), nonce=bytes(12)))

        thread = threading.Thread(target=serve)
        thread.start()
        try:
            with self.assertRaises(RuntimeError):
                session.type6(123456)
            now[0] = 130.0
            response = session.type6(123456)
        finally:
            session.close()
            thread.join(timeout=5)
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].frame_type, d.TYPE6)
        self.assertEqual(seen[0].payload, struct.pack("<Q", 123456))
        self.assertEqual(response.frame_type, 120)
        self.assertEqual(response.payload, b"\x78" + bytes(20))
        self.assertEqual(session.last_heartbeat_at, 130.0)
        with self.assertRaises(RuntimeError):
            session.type6(123456)

    def test_send_type6_fire_and_forget_updates_clock(self):
        now = [100.0]
        sent = []

        class CaptureSock:
            def sendall(self, data):
                sent.append(data)

        session = d.DamonSession(
            bytes(range(32)), bytes(range(16)), sock=CaptureSock(),
            heartbeat_interval=30.0, clock=lambda: now[0])
        session.last_heartbeat_at = 100.0
        with self.assertRaises(RuntimeError):
            session.send_type6(30000)
        self.assertEqual(sent, [])
        now[0] = 130.0
        frame = session.send_type6(30000)
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0], frame)
        opened = session.open(frame)
        self.assertEqual(opened.frame_type, d.TYPE6)
        self.assertEqual(opened.payload, struct.pack("<Q", 30000))
        self.assertEqual(session.last_heartbeat_at, 130.0)
        now[0] = 131.0
        with self.assertRaises(RuntimeError):
            session.send_type6(31000)

    def test_parse_type201_payload_fields_and_short_guard(self):
        payload = struct.pack("<IQ", 82000, 0x1122334455667788) + bytes(9)
        ack = d.parse_type201_payload(payload)
        self.assertEqual(ack.time_ms, 82000)
        self.assertEqual(ack.counter_value, 0x1122334455667788)
        self.assertEqual((ack.counter_low, ack.counter_high),
                         (0x55667788, 0x11223344))
        for length in (0, 11):
            with self.assertRaises(ValueError):
                d.parse_type201_payload(bytes(length))

    def test_type201_counter_high_quarter_seconds_estimate(self):
        first = d.HeartbeatAck(743657125, 0x00FE58C900000001)
        second = d.HeartbeatAck(743687172, 0x00FE1CC900000001)
        self.assertEqual(first.counter_low, 1)
        self.assertEqual(first.counter_high, 0x00FE58C9)
        self.assertAlmostEqual(first.remaining_seconds_estimate,
                               0x00FE58C9 / 256.0)
        self.assertAlmostEqual(
            first.remaining_seconds_estimate
            - second.remaining_seconds_estimate, 60.0)

    def test_heartbeat_returns_type201_ack_frame(self):
        session = d.DamonSession(bytes(range(32)), bytes(range(16)))
        server_sock, client_sock = socket.socketpair()
        payload = struct.pack("<IQ", 3600, 123456789) + bytes(9)

        def serve():
            with server_sock:
                opened = d.open_frame(
                    d._recv_frame(server_sock), session.key, session.aad)
                self.assertEqual(opened.frame_type, d.TYPE2_HEARTBEAT)
                server_sock.sendall(d.seal_frame(
                    session.key, session.aad, seq=9, frame_type=201,
                    payload=payload, nonce=bytes(12)))

        thread = threading.Thread(target=serve)
        thread.start()
        try:
            response = session.heartbeat_once(client_sock,
                                              ["kullanici", "sifre"])
        finally:
            thread.join(timeout=5)
            client_sock.close()
        self.assertEqual(response.frame_type, 201)
        self.assertEqual(response.payload, payload)
        ack = d.parse_type201_payload(response.payload)
        self.assertEqual(ack.time_ms, 3600)

    def test_classify_heartbeat_response_kinds(self):
        ack_payload = struct.pack("<IQ", 82000, 99) + bytes(9)
        ack = d.classify_heartbeat_response(
            d.SealedFrame(201, 7, ack_payload))
        self.assertEqual((ack.kind, ack.frame_type, ack.payload_len, ack.seq),
                         ("ack", 201, 21, 7))
        self.assertEqual(ack.ack.time_ms, 82000)
        profile = d.classify_heartbeat_response(
            d.SealedFrame(120, 8, bytes(21)))
        self.assertEqual((profile.kind, profile.ack), ("profile", None))
        ret = d.classify_heartbeat_response(d.SealedFrame(105, 9, b""))
        self.assertEqual((ret.kind, ret.frame_type), ("ret", 105))
        short = d.classify_heartbeat_response(
            d.SealedFrame(201, 10, b"abc"))
        self.assertEqual((short.kind, short.ack), ("ack", None))
        self.assertIsNone(d.classify_heartbeat_response(None))

    def test_keepalive_cycle_restores_timeout_and_returns_ack(self):
        now = [130.0]
        session = d.DamonSession(
            bytes(range(32)), bytes(range(16)), heartbeat_interval=30.0,
            clock=lambda: now[0])
        server_sock, client_sock = socket.socketpair()
        server_sock.settimeout(5)
        session.sock = client_sock
        session.last_heartbeat_at = 100.0
        payload = struct.pack("<IQ", 742606235, 77) + bytes(9)

        def serve():
            with server_sock:
                d._recv_frame(server_sock)
                server_sock.sendall(d.seal_frame(
                    session.key, session.aad, seq=11, frame_type=201,
                    payload=payload, nonce=bytes(12)))

        thread = threading.Thread(target=serve)
        thread.start()
        try:
            response = session.keepalive_cycle(
                wait=False, response_timeout=2.0)
        finally:
            thread.join(timeout=5)
            session.close()
        result = d.classify_heartbeat_response(response)
        self.assertEqual(result.kind, "ack")
        self.assertEqual(result.ack.time_ms, 742606235)
        self.assertEqual(result.ack.counter_value, 77)
        self.assertEqual(session.last_heartbeat_at, 130.0)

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

    def test_establish_session_type6_first_returns_profile_update(self):
        priv = generate_private_key(65537, 2048)
        server_sock, client_sock = socket.socketpair()
        server_sock.settimeout(5)
        seen = []

        def serve():
            with server_sock:
                data = b""
                while len(data) < 265:
                    data += server_sock.recv(265 - len(data))
                pt = priv.decrypt(data[7:263], oaep_sha1_padding())
                key32, aad16 = pt[:32], pt[32:48]
                server_sock.sendall(d.seal_frame(
                    key32, aad16, seq=3, frame_type=101,
                    payload=bytes(21), nonce=bytes(12)))
                opened = d.open_frame(
                    d._recv_frame(server_sock), key32, aad16)
                seen.append(opened)
                server_sock.sendall(d.seal_frame(
                    key32, aad16, seq=4, frame_type=120,
                    payload=b"\x78" + bytes(100), nonce=bytes(12)))

        thread = threading.Thread(target=serve)
        thread.start()
        session = None
        try:
            session, status, profile_payload = d.establish_session(
                "kullanici", "sifre", public_key=priv.public_key(),
                sock_factory=lambda: client_sock, keep_alive=True,
                first_frame="type6")
        finally:
            if session is not None:
                session.close()
            else:
                client_sock.close()
            thread.join(timeout=5)
        self.assertEqual(status, base.STATUS_OK)
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].frame_type, d.TYPE6)
        self.assertEqual(seen[0].payload, struct.pack("<Q", 0))
        self.assertEqual(len(profile_payload), 101)
        self.assertEqual(profile_payload[0], 0x78)
        with self.assertRaises(ValueError):
            d.establish_session("kullanici", "sifre", first_frame="bad")

    def test_establish_session_keep_alive_supports_heartbeat_and_close(self):
        priv = generate_private_key(65537, 2048)
        server_sock, client_sock = socket.socketpair()
        server_sock.settimeout(5)

        def serve():
            with server_sock:
                data = b""
                while len(data) < 265:
                    data += server_sock.recv(265 - len(data))
                pt = priv.decrypt(data[7:263], oaep_sha1_padding())
                key32, aad16 = pt[:32], pt[32:48]
                server_sock.sendall(d.seal_frame(
                    key32, aad16, seq=3, frame_type=101,
                    payload=bytes(21), nonce=bytes(12)))
                for seq, response_type in ((4, 120), (5, 201)):
                    opened = d.open_frame(d._recv_frame(server_sock), key32, aad16)
                    self.assertIsNotNone(opened)
                    self.assertEqual(opened.frame_type, d.TYPE2_HEARTBEAT)
                    payload = b"\x78" + bytes(100) if response_type == 120 \
                        else bytes(21)
                    server_sock.sendall(d.seal_frame(
                        key32, aad16, seq=seq, frame_type=response_type,
                        payload=payload, nonce=bytes(12)))

        thread = threading.Thread(target=serve)
        thread.start()
        session = None
        try:
            session, status, hb_payload = d.establish_session(
                "kullanici", "sifre", public_key=priv.public_key(),
                sock_factory=lambda: client_sock, keep_alive=True)
            self.assertEqual(status, base.STATUS_OK)
            self.assertEqual(len(hb_payload), 101)
            self.assertIs(session.sock, client_sock)
            self.assertIsNotNone(session.last_heartbeat_at)
            self.assertIsNone(session.heartbeat_interval)
            followup = session.heartbeat()
        finally:
            if session is not None:
                session.close()
            else:
                client_sock.close()
            thread.join(timeout=5)
        self.assertFalse(thread.is_alive())
        self.assertEqual(followup.frame_type, 201)
        self.assertIsNone(session.sock)
        with self.assertRaises(RuntimeError):
            session.heartbeat()

    def test_heartbeat_interval_guard_with_fake_clock(self):
        now = [100.0]
        sent = []
        session = d.DamonSession(
            bytes(32), bytes(16), sock=object(), heartbeat_interval=30.0,
            clock=lambda: now[0])
        session.last_heartbeat_at = 100.0
        session.heartbeat_once = lambda sock, fields: (
            sent.append(now[0]) or d.SealedFrame(120, 0, b"profile"))
        self.assertEqual(session.seconds_until_heartbeat(), 30.0)
        with self.assertRaises(RuntimeError):
            session.heartbeat()
        self.assertEqual(sent, [])
        now[0] = 129.999
        self.assertAlmostEqual(session.seconds_until_heartbeat(), 0.001)
        now[0] = 130.0
        response = session.heartbeat()
        self.assertEqual(response.frame_type, 120)
        self.assertEqual(sent, [130.0])
        self.assertEqual(session.last_heartbeat_at, 130.0)
        now[0] = 131.0
        sleeps = []

        def fake_sleep(seconds):
            sleeps.append(seconds)
            now[0] += seconds

        response = session.heartbeat(wait=True, sleep=fake_sleep)
        self.assertEqual(response.frame_type, 120)
        self.assertEqual(sleeps, [29.0])
        self.assertEqual(sent, [130.0, 160.0])
        self.assertEqual(session.seconds_until_heartbeat(), 30.0)

    def test_heartbeat_interval_validation(self):
        for value in (-1, "30", True):
            with self.assertRaises(ValueError):
                d.DamonSession(bytes(32), bytes(16), heartbeat_interval=value)
        with self.assertRaises(RuntimeError):
            d.DamonSession(bytes(32), bytes(16)).heartbeat()

    def test_establish_session_preserves_reject_frame_type(self):
        priv = generate_private_key(65537, 2048)
        server_sock, client_sock = socket.socketpair()
        server_sock.settimeout(5)

        def serve():
            with server_sock:
                data = b""
                while len(data) < 265:
                    data += server_sock.recv(265 - len(data))
                pt = priv.decrypt(data[7:263], oaep_sha1_padding())
                key32, aad16 = pt[:32], pt[32:48]
                server_sock.sendall(d.seal_frame(
                    key32, aad16, seq=3, frame_type=104,
                    payload=bytes(21), nonce=bytes(12)))

        thread = threading.Thread(target=serve)
        thread.start()
        try:
            session, status, payload = d.establish_session(
                "kullanici", "sifre", public_key=priv.public_key(),
                sock_factory=lambda: client_sock)
        finally:
            thread.join(timeout=5)
            client_sock.close()
        self.assertIsNone(session)
        self.assertEqual(status, 104)
        self.assertEqual(payload, b"")

    def test_establish_session_closes_owned_socket_on_login_failure(self):
        class FailingSocket:
            def __init__(self):
                self.closed = False

            def settimeout(self, timeout):
                pass

            def sendall(self, data):
                pass

            def recv(self, size):
                raise ConnectionError("baglanti koptu")

            def close(self):
                self.closed = True

        sock = FailingSocket()
        with mock.patch.object(d.socket, "create_connection", return_value=sock):
            session, status, payload = d.establish_session("kullanici", "sifre")
        self.assertIsNone(session)
        self.assertEqual(status, 5)
        self.assertEqual(payload, b"")
        self.assertTrue(sock.closed)


if __name__ == "__main__":
    unittest.main()
