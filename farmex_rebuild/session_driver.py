# Tek oturum surucusu: lisans girisi -> tip-6 ilk profil -> otomatik root ->
# gozlem kurulumu -> 30 sn heartbeat dongusu -> hareket komutlari -> kapanis.
# Otomatik relogin/tekrar yoktur; hata durumunda cagiran karar verir.

import importlib.util
import math
import os
import struct
import threading
import time
from dataclasses import dataclass

import combat_runner as cr
import damon_profile as dp
import damon_session as ds
import movement_runner as mr
import observed_session as obs


class SessionDriverError(RuntimeError):
    pass


@dataclass(frozen=True)
class SessionSnapshot:
    status: int
    root: int
    x: float
    y: float
    hp: int
    maxhp: int
    mp: int
    maxmp: int
    entries: int
    payload_len: int
    third_fallback: bool


def _load_default_root_finder():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "tools", "live_rpc.py")
    spec = importlib.util.spec_from_file_location("farmex_live_rpc", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.find_root_auto


def _default_observation_builder(filled, rpc, pid, root):
    from rpc_memory import RpcMemoryReader
    reader = RpcMemoryReader(rpc, pid)
    observation, _fallback = obs.build_observed_observation(
        filled, read_dword=reader.read_dword,
        read_qword=reader.read_qword, read_float=reader.read_float,
        read_text=reader.read_text, root_object_override=root)
    return observation


def _required_u32(rpc, pid, address, label):
    value = rpc.u32(pid, address & 0xFFFFFFFF)
    if value is None:
        raise SessionDriverError("%s okunamadi" % label)
    return value


class ObservedSessionDriver:
    """Gozlemli oturumun tek noktadan yonetimi."""

    def __init__(self, session, rpc, ko_pid, root, filled, entries,
                 observation, snapshot, payload_len=0):
        self.session = session
        self.rpc = rpc
        self.ko_pid = ko_pid
        self.root = root
        self.filled = dict(filled)
        self.entries = dict(entries)
        self.observation = observation
        self.snapshot = snapshot
        self.payload_len = payload_len
        self.heartbeat_results = []
        self.background_error = None
        self.background_stop_reason = None
        self._stop_event = None
        self._heartbeat_thread = None
        self._result_lock = threading.Lock()
        self.closed = False
        if self.session is not None:
            self.session.heartbeat_observation = observation

    @classmethod
    def connect(cls, user_id, password, *, rpc, ko_pid_provider,
                establish=None, find_root=None, observation_builder=None,
                root_attempts=2, root_retry_delay=0.5, sleep=time.sleep,
                **establish_kwargs):
        """Tek giris ve otomatik root ile surucuyu kurar; hata olursa soketi kapatir.

        find_root bos liste dondururse (gecici tarama bosu) en fazla
        root_attempts kez denenir; coklu aday hata sayilir.
        """
        establish = establish or ds.establish_session
        find_root = find_root or _load_default_root_finder()
        observation_builder = observation_builder or _default_observation_builder
        if type(root_attempts) is not int or root_attempts < 1:
            raise ValueError("root_attempts en az 1 olmali")
        session = None
        try:
            session, status, payload = establish(
                user_id, password, mode_byte=1, flag_byte=1, keep_alive=True,
                heartbeat_interval=ds.HEARTBEAT_INTERVAL_SECONDS,
                first_frame="type6", first_elapsed_ms=0, **establish_kwargs)
            if session is None:
                raise SessionDriverError("lisans basarisiz status=%r" % status)
            entries = dict(dp.parse_profile_payload(payload))
            filled = dp.apply_profile(entries, 1)
            filled, fallback = obs.apply_live_third_fallback(filled)
            ko_pid = ko_pid_provider()
            if type(ko_pid) is not int or ko_pid <= 0:
                raise SessionDriverError("KO pid yok")
            roots = []
            for attempt in range(root_attempts):
                roots = list(find_root(rpc, ko_pid) or [])
                if roots or attempt + 1 >= root_attempts:
                    break
                sleep(root_retry_delay)
            if len(roots) != 1:
                raise SessionDriverError("root adayi sayisi %d" % len(roots))
            root = roots[0]
            x, y = mr.read_xy(rpc, ko_pid, root)
            if not (math.isfinite(x) and math.isfinite(y)):
                raise SessionDriverError("koordinat sonlu degil")
            maxhp = _required_u32(rpc, ko_pid, root + 0x6D4, "maxHP")
            hp = _required_u32(rpc, ko_pid, root + 0x6D8, "HP")
            maxmp = _required_u32(rpc, ko_pid, root + 0xD5C, "maxMP")
            mp = _required_u32(rpc, ko_pid, root + 0xD60, "MP")
            if not (maxhp > 0 and 0 < hp <= maxhp
                    and maxmp > 0 and 0 <= mp <= maxmp):
                raise SessionDriverError("HP/MP tutarsiz")
            observation = observation_builder(filled, rpc, ko_pid, root)
            snapshot = SessionSnapshot(
                status=status, root=root, x=x, y=y, hp=hp, maxhp=maxhp,
                mp=mp, maxmp=maxmp, entries=len(entries),
                payload_len=len(payload), third_fallback=bool(fallback))
            return cls(session, rpc, ko_pid, root, filled, entries,
                       observation, snapshot, len(payload))
        except Exception:
            if session is not None:
                try:
                    session.close()
                except Exception:
                    pass
            raise

    def heartbeat(self, *, wait=True, response_timeout=40.0,
                  sleep=time.sleep):
        frame = self.session.keepalive_cycle(
            wait=wait, sleep=sleep, response_timeout=response_timeout)
        result = ds.classify_heartbeat_response(frame)
        with self._result_lock:
            self.heartbeat_results.append(result)
        return result

    def run_heartbeats(self, count, *, on_result=None, sleep=time.sleep,
                       response_timeout=40.0):
        """En fazla count observed heartbeat gonderir; ret/acilamayan durdurur.

        Zaman asimi veya baglanti kapanisi istisna olarak yukselir; otomatik
        tekrar/relogin yapilmaz. Basarili HeartbeatResult listesi doner.
        Arka plan heartbeat'i calisirken cagrilamaz.
        """
        if self.is_background_heartbeat_running():
            raise SessionDriverError("arka plan heartbeat calisiyor")
        if type(count) is not int or count < 1:
            raise ValueError("count en az 1 tamsayi olmali")
        results = []
        for index in range(1, count + 1):
            result = self.heartbeat(wait=True, sleep=sleep,
                                    response_timeout=response_timeout)
            if result is None or result.kind == "ret":
                break
            results.append(result)
            if on_result is not None:
                on_result(index, result)
        return results

    def is_background_heartbeat_running(self):
        thread = self._heartbeat_thread
        return bool(thread is not None and thread.is_alive())

    def _heartbeat_worker(self, response_timeout):
        try:
            while not self._stop_event.is_set():
                while not self._stop_event.is_set():
                    remaining = self.session.seconds_until_heartbeat()
                    if remaining <= 0:
                        break
                    if self._stop_event.wait(remaining):
                        return
                if self._stop_event.is_set():
                    return
                remaining = self.session.seconds_until_heartbeat()
                if remaining > 0:
                    if self._stop_event.wait(min(remaining + 0.02, 1.0)):
                        return
                    continue
                result = self.heartbeat(wait=False,
                                        response_timeout=response_timeout)
                if result is None or result.kind == "ret":
                    self.background_stop_reason = (
                        "unreadable" if result is None else "ret")
                    self._stop_event.set()
                    return
        except Exception as error:
            self.background_error = error
            self.background_stop_reason = "error"
            self._stop_event.set()

    def start_background_heartbeats(self, *, response_timeout=40.0):
        """30 sn aralikli heartbeat'i ayri thread'de baslatir.

        Hareket/rota komutlari bu thread'den bagimsiz calisabilir. Ret,
        acilamayan yanit veya istisnada thread durur; otomatik tekrar yok.
        """
        if self.closed:
            raise SessionDriverError("oturum kapali")
        if self.is_background_heartbeat_running():
            raise SessionDriverError("arka plan heartbeat zaten calisiyor")
        self.background_error = None
        self.background_stop_reason = None
        self._stop_event = threading.Event()
        self._heartbeat_thread = threading.Thread(
            target=self._heartbeat_worker,
            args=(float(response_timeout),),
            name="farmex-heartbeat", daemon=True)
        self._heartbeat_thread.start()

    def stop_background_heartbeats(self, timeout=5.0):
        """Arka plan thread'ini durdurur; timeout icinde bittiyse True."""
        thread = self._heartbeat_thread
        if thread is None:
            return True
        if self._stop_event is not None:
            self._stop_event.set()
        thread.join(timeout)
        alive = thread.is_alive()
        if not alive:
            self._heartbeat_thread = None
        return not alive

    def move_to(self, x, y, **kwargs):
        return mr.move_to(self.rpc, self.ko_pid, self.root, float(x),
                          float(y), **kwargs)

    def move_route(self, points, **kwargs):
        return mr.move_route(self.rpc, self.ko_pid, self.root, points,
                             **kwargs)

    def wait_and_cast(self, action_id, **kwargs):
        """Menzile girince tek skill cagrisi yapar; karakteri yurutmez."""
        return cr.wait_and_cast(self.rpc, self.ko_pid, self.root, action_id,
                                **kwargs)

    def cast_loop(self, action_id, **kwargs):
        """Secili hedefe menzilde ve cast_gap dolunca tekrar skill atar."""
        return cr.cast_loop(self.rpc, self.ko_pid, self.root, action_id,
                            **kwargs)

    def close(self):
        if not self.closed:
            stopped = self.stop_background_heartbeats(timeout=2.0)
            if not stopped and self.session is not None:
                try:
                    self.session.close()
                except Exception:
                    pass
                thread = self._heartbeat_thread
                if thread is not None:
                    thread.join(timeout=1.0)
            if self.session is not None:
                try:
                    self.session.close()
                except Exception:
                    pass
        self.closed = True
