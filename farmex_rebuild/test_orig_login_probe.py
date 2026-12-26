"""tools/orig_login_probe.py ayristiricilari icin birim testleri.

Sentetik bellek kullanilir; gercek surec, ag veya kimlik bilgisi gerekmez.
"""
import importlib.util
import json
import os
import unittest

import damon_session
import farmex_auth_client as base


def load_probe():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools",
                        "orig_login_probe.py")
    spec = importlib.util.spec_from_file_location("orig_login_probe_mod", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


probe = load_probe()


class Type1PlaintextTests(unittest.TestCase):
    def test_finds_layout_flags_and_field_classes_without_plaintext(self):
        key = bytes(range(32))
        aad = bytes(range(32, 48))
        fields = ["testuser", "testpass", "Undefined", "Undefined",
                  "192.168.1.20", ""]
        plain = damon_session.build_type1_plaintext(key, aad, 1, 1, fields)
        buf = b"\x90" * 17 + plain + b"\x00" * 9
        found = probe.find_type1_candidates(buf, "testuser", "testpass", 0x1000)
        self.assertEqual(len(found), 1)
        item = found[0]
        self.assertEqual(item["offset"], 0x1000 + 17)
        self.assertEqual((item["b1"], item["b2"]), (1, 1))
        self.assertEqual(item["key32_sha256"], probe.sha256_short(key))
        self.assertEqual(item["aad16_sha256"], probe.sha256_short(aad))
        self.assertEqual(
            [(f["kind"], f["len"]) for f in item["fields"]],
            [("id", 8), ("pw", 8), ("undefined", 9), ("undefined", 9),
             ("ipv4", 12), ("empty", 0)])
        serialized = json.dumps(item)
        self.assertNotIn("testuser", serialized)
        self.assertNotIn("testpass", serialized)
        self.assertNotIn(key.hex(), serialized)

    def test_rejects_wrong_password_and_short_prefix(self):
        plain = damon_session.build_type1_plaintext(
            bytes(32), bytes(16), 1, 0, ["testuser", "testpass"])
        self.assertEqual(
            probe.find_type1_candidates(plain, "testuser", "wrongpass"), [])
        self.assertEqual(probe.find_type1_candidates(b"testuser", "testuser", "x"), [])


class FrameCandidateTests(unittest.TestCase):
    def test_request_and_sealed_response_shapes(self):
        request = base.build_request_frame(bytes(range(256)), base.MSG_TYPE_LOADER)
        response = base.build_response_frame(
            b"\x01" + bytes(38), bytes(range(32)), bytes(range(16)),
            bytes(range(12)), frame_type=101)
        buf = b"junk" + request + b"gap" + response
        found = probe.iter_frame_candidates(buf, 0x2000)
        self.assertEqual(len(found), 2)
        req, resp = found
        self.assertEqual(req["offset"], 0x2000 + 4)
        self.assertEqual(req["kind"], "rsa_login_request")
        self.assertEqual(req["frame_type"], 7)
        self.assertEqual(req["total_len"], 265)
        self.assertEqual(resp["kind"], "sealed_frame")
        self.assertEqual(resp["frame_type"], 101)
        self.assertEqual(resp["ct_len"], 41)
        self.assertEqual(resp["sha256"], probe.sha256_short(response))

    def test_bad_trailer_and_unknown_type_are_ignored(self):
        request = bytearray(base.build_request_frame(bytes(256), 7))
        request[-1] = 0
        self.assertEqual(probe.iter_frame_candidates(bytes(request)), [])
        unknown = bytearray(base.build_request_frame(bytes(256), 7))
        unknown[4] = 0x55
        self.assertEqual(probe.iter_frame_candidates(bytes(unknown)), [])


if __name__ == "__main__":
    unittest.main()
