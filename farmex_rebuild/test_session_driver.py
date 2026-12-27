import struct
import time
import unittest
from unittest import mock

import damon_session as ds
import session_driver as sd


class FakeRpc:
    def __init__(self, mem):
        self.mem = mem

    def read(self, pid, addr, size, mask=0):
        data = bytearray()
        for i in range(size):
            value = self.mem.get(addr + i)
            if value is None:
                return {"status": 1, "err": 5, "data": b""}
            data.append(value)
        return {"status": 0, "err": 0, "size": size, "data": bytes(data)}

    def u32(self, pid, addr, mask=0):
        response = self.read(pid, addr, 4)
        if response.get("status") != 0:
            return None
        return struct.unpack("<I", response["data"])[0]


def put_u32(mem, addr, value):
    for i, byte in enumerate(struct.pack("<I", value)):
        mem[addr + i] = byte


def put_f32(mem, addr, value):
    for i, byte in enumerate(struct.pack("<f", value)):
        mem[addr + i] = byte


class FakeSession:
    def __init__(self, frames=None, until=0.0):
        self.frames = list(frames) if frames is not None else []
        self.until = until
        self.calls = []
        self.closed = False
        self.heartbeat_observation = None

    def seconds_until_heartbeat(self):
        return self.until

    def keepalive_cycle(self, *, wait, sleep, response_timeout):
        self.calls.append((wait, response_timeout))
        item = self.frames.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item

    def close(self):
        self.closed = True


class SessionDriverTests(unittest.TestCase):
    ROOT = 0x3234D028

    def make_rpc(self, hp=100, maxhp=200, mp=50, maxmp=100,
                 x=100.5, y=200.25):
        mem = {}
        put_u32(mem, self.ROOT + 0x6D4, maxhp)
        put_u32(mem, self.ROOT + 0x6D8, hp)
        put_u32(mem, self.ROOT + 0xD5C, maxmp)
        put_u32(mem, self.ROOT + 0xD60, mp)
        put_f32(mem, self.ROOT + 0x3CC, x)
        put_f32(mem, self.ROOT + 0x3D4, y)
        return FakeRpc(mem)

    def test_connect_sets_snapshot_observation_and_closes_on_success(self):
        session = FakeSession()
        calls = []

        def establish(user, password, **kwargs):
            calls.append((user, password, kwargs))
            return session, 12, b"\x00\x00"

        seen_obs = []

        def obs_builder(filled, rpc, pid, root):
            seen_obs.append((pid, root, filled.get(0x1AC), filled.get(0x1B0)))
            return "OBSERVATION"

        rpc = self.make_rpc()
        driver = sd.ObservedSessionDriver.connect(
            "user", "pass", rpc=rpc, ko_pid_provider=lambda: 35788,
            establish=establish, find_root=lambda _r, _p: [self.ROOT],
            observation_builder=obs_builder)
        self.assertEqual(len(calls), 1)
        kwargs = calls[0][2]
        self.assertEqual(kwargs["first_frame"], "type6")
        self.assertTrue(kwargs["keep_alive"])
        self.assertEqual(kwargs["heartbeat_interval"], 30.0)
        self.assertEqual((driver.ko_pid, driver.root),
                         (35788, self.ROOT))
        snap = driver.snapshot
        self.assertEqual((snap.status, snap.hp, snap.maxhp,
                          snap.mp, snap.maxmp),
                         (12, 100, 200, 50, 100))
        self.assertAlmostEqual(snap.x, 100.5)
        self.assertAlmostEqual(snap.y, 200.25)
        self.assertTrue(snap.third_fallback)
        self.assertEqual((snap.entries, snap.payload_len), (0, 2))
        self.assertEqual(seen_obs, [(35788, self.ROOT, 0x6A4, 0x6B4)])
        self.assertEqual(session.heartbeat_observation, "OBSERVATION")
        driver.close()
        self.assertTrue(session.closed)
        self.assertTrue(driver.closed)

    def test_connect_failures_close_session(self):
        rpc = self.make_rpc()
        with self.assertRaises(sd.SessionDriverError):
            sd.ObservedSessionDriver.connect(
                "u", "p", rpc=rpc, ko_pid_provider=lambda: 1,
                establish=lambda *a, **k: (None, 104, b""),
                find_root=lambda _r, _p: [self.ROOT],
                observation_builder=lambda *a: "OBS")
        session = FakeSession()
        with self.assertRaises(sd.SessionDriverError):
            sd.ObservedSessionDriver.connect(
                "u", "p", rpc=rpc, ko_pid_provider=lambda: 1,
                establish=lambda *a, **k: (session, 12, b"\x00\x00"),
                find_root=lambda _r, _p: [],
                root_retry_delay=0,
                observation_builder=lambda *a: "OBS")
        self.assertTrue(session.closed)
        session = FakeSession()
        with self.assertRaises(sd.SessionDriverError):
            sd.ObservedSessionDriver.connect(
                "u", "p", rpc=rpc, ko_pid_provider=lambda: 1,
                establish=lambda *a, **k: (session, 12, b"\x00\x00"),
                find_root=lambda _r, _p: [self.ROOT, self.ROOT + 4],
                observation_builder=lambda *a: "OBS")
        self.assertTrue(session.closed)
        session = FakeSession()
        bad_rpc = self.make_rpc(hp=300, maxhp=200)
        with self.assertRaises(sd.SessionDriverError):
            sd.ObservedSessionDriver.connect(
                "u", "p", rpc=bad_rpc, ko_pid_provider=lambda: 1,
                establish=lambda *a, **k: (session, 12, b"\x00\x00"),
                find_root=lambda _r, _p: [self.ROOT],
                observation_builder=lambda *a: "OBS")
        self.assertTrue(session.closed)

    def test_run_heartbeats_stops_on_ret_and_sets_observation(self):
        ack = ds.SealedFrame(201, 1, struct.pack("<IQ", 1000, 1) + bytes(9))
        profile = ds.SealedFrame(120, 2, bytes(21))
        ret = ds.SealedFrame(105, 3, b"")
        session = FakeSession([ack, profile, ret, ack])
        driver = sd.ObservedSessionDriver(
            session, rpc=None, ko_pid=1, root=self.ROOT, filled={},
            entries={}, observation="OBS", snapshot=None)
        self.assertEqual(session.heartbeat_observation, "OBS")
        seen = []
        results = driver.run_heartbeats(
            3, sleep=lambda _s: None, response_timeout=12.0,
            on_result=lambda index, result: seen.append(
                (index, result.kind)))
        self.assertEqual([r.kind for r in results], ["ack", "profile"])
        self.assertEqual(seen, [(1, "ack"), (2, "profile")])
        self.assertEqual(session.calls, [(True, 12.0)] * 3)
        self.assertEqual(len(driver.heartbeat_results), 3)
        self.assertEqual(driver.heartbeat_results[-1].kind, "ret")

    def test_run_heartbeats_propagates_timeout_without_retry(self):
        session = FakeSession([TimeoutError("t")])
        driver = sd.ObservedSessionDriver(
            session, rpc=None, ko_pid=1, root=self.ROOT, filled={},
            entries={}, observation="OBS", snapshot=None)
        with self.assertRaises(TimeoutError):
            driver.run_heartbeats(3, sleep=lambda _s: None)
        self.assertEqual(session.calls, [(True, 40.0)])
        with self.assertRaises(ValueError):
            driver.run_heartbeats(0)

    def test_connect_retries_empty_root_scan_then_succeeds(self):
        session = FakeSession()
        calls = []

        def finder(_rpc, _pid):
            calls.append(1)
            return [] if len(calls) == 1 else [self.ROOT]

        driver = sd.ObservedSessionDriver.connect(
            "u", "p", rpc=self.make_rpc(), ko_pid_provider=lambda: 35788,
            establish=lambda *a, **k: (session, 12, b"\x00\x00"),
            find_root=finder, observation_builder=lambda *a: "OBS",
            root_retry_delay=0.01, sleep=lambda _s: None)
        self.assertEqual(len(calls), 2)
        self.assertEqual(driver.root, self.ROOT)

    def test_background_heartbeats_run_and_stop_on_ret(self):
        ack = ds.SealedFrame(201, 1, struct.pack("<IQ", 1000, 1) + bytes(9))
        ret = ds.SealedFrame(105, 2, b"")
        session = FakeSession([ack, ack, ret, ack], until=0.0)
        driver = sd.ObservedSessionDriver(
            session, rpc=None, ko_pid=1, root=self.ROOT, filled={},
            entries={}, observation="OBS", snapshot=None)
        driver.start_background_heartbeats(response_timeout=5.0)
        self.assertTrue(driver.stop_background_heartbeats(timeout=2.0))
        self.assertEqual([r.kind for r in driver.heartbeat_results],
                         ["ack", "ack", "ret"])
        self.assertEqual(driver.background_stop_reason, "ret")
        self.assertIsNone(driver.background_error)
        self.assertFalse(driver.is_background_heartbeat_running())

    def test_background_stop_interrupts_wait_and_close_is_clean(self):
        session = FakeSession([], until=10.0)
        driver = sd.ObservedSessionDriver(
            session, rpc=None, ko_pid=1, root=self.ROOT, filled={},
            entries={}, observation="OBS", snapshot=None)
        driver.start_background_heartbeats()
        time.sleep(0.02)
        self.assertTrue(driver.is_background_heartbeat_running())
        with self.assertRaises(sd.SessionDriverError):
            driver.run_heartbeats(1)
        with self.assertRaises(sd.SessionDriverError):
            driver.start_background_heartbeats()
        self.assertTrue(driver.stop_background_heartbeats(timeout=1.0))
        self.assertEqual(driver.heartbeat_results, [])
        driver.start_background_heartbeats()
        time.sleep(0.02)
        driver.close()
        self.assertTrue(driver.closed)
        self.assertTrue(session.closed)
        self.assertFalse(driver.is_background_heartbeat_running())

    def test_move_delegates_to_movement_runner(self):
        driver = sd.ObservedSessionDriver(
            FakeSession(), rpc="RPC", ko_pid=77, root=self.ROOT, filled={},
            entries={}, observation="OBS", snapshot=None)
        with mock.patch.object(sd.mr, "move_to", return_value="M") as m:
            self.assertEqual(driver.move_to(10, 20, timeout=5), "M")
        m.assert_called_once_with("RPC", 77, self.ROOT, 10.0, 20.0,
                                  timeout=5)
        with mock.patch.object(sd.mr, "move_route", return_value=["R"]) as mr:
            self.assertEqual(driver.move_route([(1, 2)]), ["R"])
        mr.assert_called_once_with("RPC", 77, self.ROOT, [(1, 2)])

    def test_cast_delegates_to_combat_runner(self):
        driver = sd.ObservedSessionDriver(
            FakeSession(), rpc="RPC", ko_pid=77, root=self.ROOT, filled={},
            entries={}, observation="OBS", snapshot=None)
        with mock.patch.object(sd.cr, "wait_and_cast", return_value="W") as m:
            self.assertEqual(driver.wait_and_cast(208570, max_range=40),
                             "W")
        m.assert_called_once_with("RPC", 77, self.ROOT, 208570, max_range=40)
        with mock.patch.object(sd.cr, "cast_loop", return_value="L") as m:
            self.assertEqual(driver.cast_loop(208570, max_casts=3), "L")
        m.assert_called_once_with("RPC", 77, self.ROOT, 208570, max_casts=3)


if __name__ == "__main__":
    unittest.main()
