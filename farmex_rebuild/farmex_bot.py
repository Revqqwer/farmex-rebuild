# Farmex yeniden yapim botu (uclari ucuza baglanmis akis).
#
# Akis:
#  1. Resmi Launcher.exe'yi BASLATIR (bizim cocugumuz).
#  2. Launcher'in icine kucuk bir shellcode enjekte eder:
#       EnableWindow(start_btn, TRUE) + SendMessageW(start_btn, BM_CLICK)
#     -> launcher oyunu dogru biletle baslatir, KO onun cocugu olur.
#  3. Biz KO'nun BUYUKBABASI oluruz; XIGNCODE korumasi ata zincirindeki
#     sureclere yazma izni verir (22 Aralık olcumu) -> KO'ya tam erisim.
#  4. Lisans oturumu kendi surecimizde acilir (damon_session):
#       tip-1 giris -> tip-2 heartbeat -> tip-120 profil haritasi.
#  5. Profil haritasindaki kok/offset degerleriyle KO bellegi okunur.
#
# Kullanim:  python3 farmex_bot.py [--settings PATH] [--once]
import argparse
import ctypes
import os
import struct
import sys
import time
from ctypes import wintypes

import damon_session
import damon_profile
import farmex_auth_client
import ko_bridge
import manual_map as mm

LAUNCHER = r"C:\NTTGame\KnightOnlineEn\Launcher.exe"
KO_EXE = r"C:\NTTGame\KnightOnlineEn\KnightOnLine.exe"
# Botun kendi launcher'i (2,4 MB) yedeklenirse buraya yol verilebilir:
#   python3 farmex_bot.py --launcher C:\Temp\bot_launcher\Launcher.exe
GAME_DIR = r"C:\NTTGame\KnightOnlineEn"
DEFAULT_SETTINGS = os.path.expandvars(r"%USERPROFILE%\Downloads\FarmexBot\Settings.ini")
PROFILE_DUMP = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\ko_profile_scan.bin")
PROFILE_SAMPLE = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\ko_profile_sample.bin")
PROFILE_VITALS = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\ko_profile_vitals.bin")
BRIDGE_TRACE = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\bridge_trace.bin")
PROFILE_CACHE = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\farmex_profile_cache.json")

u = ctypes.WinDLL("user32", use_last_error=True)
CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_void_p)
u.IsWindowEnabled.argtypes = [wintypes.HWND]
u.IsWindowEnabled.restype = wintypes.BOOL


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def elevate():
    if ctypes.windll.shell32.IsUserAnAdmin():
        return False
    params = " ".join(f'"{a}"' for a in [os.path.abspath(__file__)] + sys.argv[1:])
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable,
                                             params, None, 1)
    return rc > 32


def read_bot_credentials(path=DEFAULT_SETTINGS):
    """Settings.ini icinden [BOT] ID/PW okur (ekrana yazdirmaz)."""
    import configparser
    raw = open(path, "rb").read()
    text = None
    for enc in ("utf-8", "cp1254", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    cp = configparser.ConfigParser()
    cp.optionxform = str
    cp.read_string(text)
    for section in ("BOT", "bot", "Settings", "SETTINGS"):
        if cp.has_section(section):
            for id_key in ("ID", "Id", "id"):
                for pw_key in ("PW", "Pw", "pw", "PASS", "PASSWORD"):
                    if cp.has_option(section, id_key) and \
                            cp.has_option(section, pw_key):
                        return cp.get(section, id_key), cp.get(section, pw_key)
    raise RuntimeError(f"Settings.ini icinde [BOT] ID/PW bulunamadi: {path}")


def find_launcher_dialog():
    """'start' butonu iceren launcher penceresini bulur."""
    found = []

    def cb(hwnd, _l):
        pid = wintypes.DWORD(0)
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        cls = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(hwnd, cls, 256)
        title = ctypes.create_unicode_buffer(512)
        u.GetWindowTextW(hwnd, title, 512)
        btn = None

        def ccb(ch, _l2):
            t = ctypes.create_unicode_buffer(128)
            u.GetWindowTextW(ch, t, 128)
            c = ctypes.create_unicode_buffer(64)
            u.GetClassNameW(ch, c, 64)
            if c.value == "Button" and t.value.strip().lower() == "start":
                nonlocal btn
                btn = ch
            return True

        u.EnumChildWindows(hwnd, CB(ccb), None)
        if btn is not None:
            found.append((pid.value, hwnd, title.value, btn))
        return True

    u.EnumWindows(CB(cb), None)
    return found


def user32_base_32():
    """32-bit user32 tabanini referans WOW64 surecten alir."""
    import subprocess as sp
    ref = sp.Popen([r"C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe",
                    "-NoProfile", "-Command", "Start-Sleep -Seconds 20"],
                   stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    time.sleep(1.5)
    try:
        return mm.remote_module_base(mm._kernel(), ref.pid, "user32.dll")
    except Exception:
        return None
    finally:
        ref.terminate()


def launch_game(timeout=240.0, launcher_path=LAUNCHER, ko_addrs=None,
                agent_builder=None, trace_path=None):
    """Launcher'i baslatir, 'start' butonunu tiklatir, KO'yu bekler.

    ONEMLI: 'start' butonu, launcher'in surum kontrolu bitene kadar
    DEVRE DISI kalir. Erken tiklama launcher'i guncelleme akisina
    sokup kapatir. Bu yuzden once butonun etkinlesmesi beklenir
    (IsWindowEnabled), sonra BM_CLICK gonderilir.
    Doner: (launcher_proc, ko_pid)
    """
    import subprocess as sp
    log(f"resmi launcher baslatiliyor: {launcher_path}")
    proc = sp.Popen([launcher_path], cwd=GAME_DIR)
    time.sleep(1.0)

    bases = ko_bridge.module_bases_32(
        ["kernel32.dll", "kernelbase.dll", "user32.dll", "win32u.dll"])
    if not bases:
        raise RuntimeError("32-bit modul tabanlari bulunamadi")
    log(f"32-bit modul tabanlari: {bases}")
    api = ko_bridge.user32_api_addresses(bases)

    # 1) pencerayi ve butonu bul
    target = None
    deadline = time.time() + 60
    while time.time() < deadline and target is None:
        for pid, hwnd, title, btn in find_launcher_dialog():
            log(f"launcher penceresi bulundu (pid={pid}) baslik={title!r}")
            target = (pid, btn)
            break
        if target is None:
            time.sleep(0.3)
    if target is None:
        raise RuntimeError("launcher 'start' butonu bulunamadi")
    pid, btn = target

    # 2) kopruyu launcher'a HEMEN enjekte et (launcher KO'yu yaratip
    #    kapanir; kopru onceden hazir olmali)
    dump_path = PROFILE_DUMP
    bridge_base = None
    try:
        bridge_base = inject_agent_via_launcher(pid, dump_path,
                                               list(ko_addrs or []),
                                               agent_builder=agent_builder,
                                               trace_path=trace_path)
    except Exception as e:
        log(f"kopru enjeksiyonu hatasi: {type(e).__name__}: {e}")

    # 3) buton etkinlesene kadar bekle (surum kontrolu)
    log("'start' butonunun etkinlesmesi bekleniyor (surum kontrolu)...")
    deadline = time.time() + timeout
    ready = False
    last_status = None
    while time.time() < deadline:
        rows = find_launcher_dialog()
        for _pid, _hwnd, _title, b in rows:
            if b:
                enabled = bool(u.IsWindowEnabled(b))
                status = launcher_status_text()
                if status != last_status:
                    log(f"  durum: {status!r} buton_etkin={enabled}")
                    last_status = status
                if enabled:
                    ready = True
                    break
        if ready:
            break
        time.sleep(0.5)
    if not ready:
        log("uyari: buton etkinlesmedi; yine de tiklamayi deneyecegiz")

    # 4) tikla ve KO'yu bekle (known bir kez hesaplanir)
    known_ko = {pid for pid, _n, _t, _p in ko_list()}
    code = ko_bridge.build_click_shellcode(btn, api)
    log(f"'start' butonu icin shellcode calistiriliyor ({len(code)} bayt)")
    ko_pid = None
    last_click = 0.0
    errors = 0
    deadline = time.time() + 120
    while time.time() < deadline:
        if ko_pid is None and (time.time() - last_click) > 3.0:
            try:
                ko_bridge.run_code_in_process(pid, code)
                if errors:
                    log("shellcode tekrar calistirildi (erisim duzeldi)")
                    errors = 0
                else:
                    log("shellcode calistirildi (EnableWindow+BM_CLICK)")
            except Exception as e:
                errors += 1
                if errors == 1:
                    log(f"shellcode hatasi: {type(e).__name__}: {e} "
                        f"(launcher kapandi mi?)")
            last_click = time.time()
        ko_pid = wait_for_ko(1.0, known=known_ko)
        if ko_pid:
            break
    # 5) KO pid'ini launcher'a yaz (istege bagli: kopru kendi de bulabilir;
    #    launcher, KO'yu yaratir yaratmaz kapanir)
    if ko_pid and bridge_base:
        try:
            publish_ko_pid(pid, bridge_base, ko_pid)
        except Exception as e:
            log(f"pid yazimi atlandi (kopru kendisi arayacak): {e}")
    return proc, ko_pid, pid


def inject_agent_via_launcher(launcher_pid, dump_path, ko_addrs,
                              agent_builder=None, trace_path=None):
    """Launcher'in icine kopru+ajan yazar.

    Kopru, KO pid'ini bir yuvadan okur; Python yeni KO'yu gordugunde
    pid'i launcher'in bellegine yazar (launcher korumasizdir).
    Launcher, KO'yu CREATE_SUSPENDED ile yarattigi icin (yani KO'nun
    YARATICISI) koruma launcher'in KO'ya yazmasina izin verir.

    agent_builder: api -> ajan baytlari (None ise profil tarama ajani).
    """
    k = mm._kernel()
    bases = ko_bridge.module_bases_32(
        ["kernel32.dll", "kernelbase.dll", "user32.dll", "win32u.dll"])
    log(f"32-bit modul tabanlari: {bases}")
    k32_api = ko_bridge.kernel32_api_addresses(bases)
    if agent_builder is not None:
        agent = agent_builder(k32_api)
    else:
        agent, _path_off = ko_bridge.build_profile_scan_agent(
            ko_addrs, dump_path, k32_api)
    blob = ko_bridge.build_bridge_blob(k32_api, agent, trace_path=trace_path)
    h = k.OpenProcess(0x1FFFFF, False, launcher_pid)
    if not h:
        raise RuntimeError("launcher acilamadi")
    try:
        base = k.VirtualAllocEx(h, None, len(blob) + 0x1000, 0x3000, 0x40)
        if not base:
            raise RuntimeError("launcher'da bellek ayrilamadi")
        mm._write(k, h, base, blob)
        # keep-alive: launcher KO'yu yarattiktan hemen sonra ExitProcess
        # cagirip kapaniyor; IAT'i hang stub'ina yonlendirip sureci (ve
        # icindeki kopruyu) yasatiyoruz -> enjeksiyon yarisi ortadan kalkar.
        stub = ko_bridge.build_hang_stub(k32_api)
        stub_addr = base + len(blob)
        mm._write(k, h, stub_addr, stub)
        try:
            patched = ko_bridge.patch_remote_iat(
                k, launcher_pid, "Launcher.exe",
                ("ExitProcess", "TerminateProcess"), stub_addr)
            log(f"launcher canli tutma: {len(patched)} IAT girdisi kancali "
                f"(stub=0x{stub_addr:x}): "
                f"{[(p[1], hex(p[2])) for p in patched]}")
        except Exception as e:
            log(f"IAT kancasi hatasi: {type(e).__name__}: {e}")
        log(f"launcher'a kopru+ajan yazildi (base=0x{base:x}, "
            f"toplam={len(blob)} B)")
        ko_bridge.run_code_at(launcher_pid, base, wait=False)
        log("kopru calistirildi (pid bekliyor)")
        # RPC koprusunu de enjekte et (canli test icin; launcher korumasizken)
        try:
            import os as _os
            _tmp = _os.path.join(_os.environ.get("TEMP", r"C:\Temp"), "opencode")
            _cmd = _os.path.join(_tmp, "rpc_cmd.bin")
            _res = _os.path.join(_tmp, "rpc_res.bin")
            rpc_blob, _rinfo = ko_bridge.build_rpc_bridge(k32_api, _cmd, _res)
            rpc_base = k.VirtualAllocEx(h, None, len(rpc_blob) + 0x1000,
                                        0x3000, 0x40)
            if rpc_base:
                mm._write(k, h, rpc_base, rpc_blob)
                ko_bridge.run_code_at(launcher_pid, rpc_base, wait=False)
                log(f"RPC koprusu enjekte edildi (base=0x{rpc_base:x})")
            else:
                log("RPC koprusu icin bellek ayrilamadi")
        except Exception as _e:
            log(f"RPC kopru enjeksiyonu hatasi: {type(_e).__name__}: {_e}")
        return base
    finally:
        k.CloseHandle(h)


def publish_ko_pid(launcher_pid, base, ko_pid, timeout=30.0):
    """KO pid'ini launcher'in bellegindeki yuvaya yazar."""
    k = mm._kernel()
    slot = base + ko_bridge.BRIDGE_PID_OFF
    deadline = time.time() + timeout
    while time.time() < deadline:
        h = k.OpenProcess(0x1FFFFF, False, launcher_pid)
        if not h:
            log("launcher kapandi (pid yazilamadi)")
            return False
        try:
            mm._write(k, h, slot, struct.pack("<I", ko_pid & 0xFFFFFFFF))
        finally:
            k.CloseHandle(h)
        log(f"KO pid={ko_pid} launcher'a yazildi ({hex(slot)})")
        return True
    return False


def launcher_status_text():
    """Launcher penceresindeki statik durum metnini okur."""
    texts = []
    for _pid, hwnd, _title, _btn in find_launcher_dialog():
        def ccb(ch, _l):
            t = ctypes.create_unicode_buffer(512)
            u.GetWindowTextW(ch, t, 512)
            c = ctypes.create_unicode_buffer(64)
            u.GetClassNameW(ch, c, 64)
            if c.value == "Static" and t.value.strip():
                texts.append(t.value.strip())
            return True

        u.EnumChildWindows(hwnd, CB(ccb), None)
        break
    return texts[0] if texts else ""


def wait_for_ko(timeout=120.0, poll=0.05, known=None):
    """Yeni KnightOnLine.exe olusmasini bekler ve ANINDA erisimi dener.

    known: daha once gorulmus pid'ler (bir kez hesaplanir).
    XIGNCODE korumasi hedefin atasinin yasadigi surece izin verir;
    launcher oyunu baslatip kapandigi icin bu pencere cok kisadir.
    """
    if known is None:
        known = {pid for pid, _n, _t, _p in ko_list()}
    deadline = time.time() + timeout
    while time.time() < deadline:
        for pid, name, _threads, _ppid in ko_list():
            if name.lower() == "knightonline.exe" and pid not in known:
                t0 = time.time()
                info = proc_info_by_pid(pid)
                log(f"KO olustu pid={pid} (atas={info[0] if info else '?'})")
                ok, detail = try_marker(pid)
                log(f"  aninda erisim denemesi ({int((time.time()-t0)*1000)} ms): "
                    f"{'OK' if ok else 'FAIL'} {detail}")
                return pid
        time.sleep(poll)
    return None


def try_marker(pid):
    """KO'ya kucuk bir isaret yazip geri okur (erisim testi)."""
    k = mm._kernel()
    h = k.OpenProcess(0x1FFFFF, False, pid)
    if not h:
        return False, f"OpenProcess err={ctypes.get_last_error()}"
    try:
        addr = k.VirtualAllocEx(h, None, 0x1000, 0x3000, 0x40)
        if not addr:
            return False, f"VirtualAllocEx err={ctypes.get_last_error()}"
        try:
            mm._write(k, h, addr, b"FARMEX-ACCESS-OK\x00")
            back = mm._read(k, h, addr, 17)
            return back.startswith(b"FARMEX-ACCESS-OK"), \
                f"alloc=0x{addr:x} rb={back[:17]!r}"
        finally:
            k.VirtualFreeEx(h, ctypes.c_void_p(addr), 0, 0x8000)
    finally:
        k.CloseHandle(h)


class _PE(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260)]


def ko_list():
    k = mm._kernel()
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snap = k.CreateToolhelp32Snapshot(2, 0)
    out = []
    if not snap or snap == ctypes.c_void_p(-1).value:
        return out
    try:
        e = _PE()
        e.dwSize = ctypes.sizeof(e)
        ok = k.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out.append((e.th32ProcessID, e.szExeFile, e.cntThreads,
                        e.th32ParentProcessID))
            ok = k.Process32NextW(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    return out


def read_ko_u32(handle, addr):
    k = mm._kernel()
    buf = (ctypes.c_ubyte * 4)()
    n = ctypes.c_size_t(0)
    if not k.ReadProcessMemory(handle, ctypes.c_void_p(addr), buf, 4,
                               ctypes.byref(n)) or n.value != 4:
        return None
    return struct.unpack("<I", bytes(buf))[0]


CODE_PREFIXES = (b"\x55\x8b\xec", b"\x8b\xff\x55", b"\x83\xec", b"\x56\x57",
                 b"\x53\x56", b"\x51\x52", b"\x8b\x45", b"\x89\x4c", b"\x6a")


def classify_ko_address(handle, addr):
    """KO'daki bir adresi kod/veri olarak ayirt eder.

    Doner: ('kod'|'veri'|'bilinmiyor', deger)
    """
    k = mm._kernel()
    buf = (ctypes.c_ubyte * 8)()
    n = ctypes.c_size_t(0)
    if not k.ReadProcessMemory(handle, ctypes.c_void_p(addr), buf, 8,
                               ctypes.byref(n)) or n.value < 4:
        return "bilinmiyor", None
    raw = bytes(buf[:n.value])
    val = read_ko_u32(handle, addr)
    if raw[:2] in CODE_PREFIXES or raw[0] in (0x55, 0x53, 0x56, 0x57, 0x83,
                                             0x8B, 0x89, 0x6A, 0xE9, 0xEB):
        return "kod", val
    return "veri", val


def scan_profile_fields(handle, filled):
    """Profil adreslerini okur; HP/MP adayi olabilecek degerleri listeler.

    Veri adreslerinde bir seviye daha dolasilir (isaretci -> deger).
    Doner: [{field, addr, kind, value, inner}]
    """
    out = []
    for off, addr in sorted(filled.items()):
        if not addr or not (0x00400000 <= addr < 0x02000000):
            continue
        kind, val = classify_ko_address(handle, addr)
        entry = {"field": off, "addr": addr, "kind": kind, "value": val}
        if kind == "veri" and val and 0x00400000 <= val < 0x02000000:
            entry["inner"] = read_ko_u32(handle, val)
        out.append(entry)
    return out


def hp_mp_candidates(rows):
    """HP/MP gibi kucuk degerleri dondurur: (alan, adres, deger, tur)."""
    cands = []
    for r in rows:
        for val, kind in ((r.get("value"), "dogrudan"),
                          (r.get("inner"), "dolali")):
            if val and 1 <= val <= 100000:
                cands.append((r["field"], r["addr"], val, kind))
    return cands


def print_candidates(rows):
    """Canli HP/MP adayi tablosunu yazdirir."""
    cands = hp_mp_candidates(rows)
    if not cands:
        log("  (HP/MP adayi bulunamadi)")
        return
    for field, addr, val, kind in cands:
        log(f"   alan +{field:#06x} @{addr:#x} {kind} = {val}")


def read_ko_bytes(handle, addr, size):
    """KO belleğinden bayt dizisi okur (kismi okuma kabul edilir)."""
    if size <= 0:
        return None
    k = mm._kernel()
    buf = (ctypes.c_ubyte * size)()
    n = ctypes.c_size_t(0)
    if not k.ReadProcessMemory(handle, ctypes.c_void_p(addr), buf, size,
                               ctypes.byref(n)):
        return None
    if not n.value:
        return None
    return bytes(buf[:n.value])


def scan_memory_for_values(handle, values, limit_mb=1024, chunk=0x10000):
    """KO belleğinde verilen degerleri arar (32-bit ve 16-bit).

    Doner: {deger: [(adres, ...), ...]}
    """
    k = mm._kernel()
    k.VirtualQueryEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p,
                                 ctypes.c_void_p, ctypes.c_size_t]
    k.VirtualQueryEx.restype = ctypes.c_size_t

    class MBI(ctypes.Structure):
        _fields_ = [("BaseAddress", ctypes.c_void_p),
                    ("AllocationBase", ctypes.c_void_p),
                    ("AllocationProtect", wintypes.DWORD),
                    ("PartitionId", wintypes.WORD),
                    ("RegionSize", ctypes.c_size_t), ("State", wintypes.DWORD),
                    ("Protect", wintypes.DWORD), ("Type", wintypes.DWORD)]

    pats = {}
    for v in values:
        pats[(v, 4)] = struct.pack("<I", v)
        pats[(v, 2)] = struct.pack("<H", v & 0xFFFF)
    hits = {v: [] for v in values}
    mbi = MBI()
    addr = 0
    scanned = 0
    regions = 0
    diag = []
    while scanned < limit_mb * 1024 * 1024 and addr < 0x7FFF0000:
        if not k.VirtualQueryEx(handle, ctypes.c_void_p(addr), ctypes.byref(mbi),
                                ctypes.sizeof(mbi)):
            break
        base = mbi.BaseAddress or 0
        size = mbi.RegionSize
        committed = mbi.State == 0x1000
        if committed and size:
            regions += 1
            off = 0
            while off < size and scanned < limit_mb * 1024 * 1024:
                n = min(chunk, size - off)
                data = read_ko_bytes(handle, base + off, n)
                if data:
                    scanned += len(data)
                    if len(diag) < 8:
                        diag.append((hex(base + off), hex(n), len(data)))
                    for (v, width), pat in pats.items():
                        start = 0
                        while len(hits[v]) < 128:
                            i = data.find(pat, start)
                            if i < 0:
                                break
                            hits[v].append((base + off + i, width))
                            start = i + 1
                off += n
        nxt = base + size
        if nxt <= addr:
            break
        addr = nxt
    log(f"  tarama: {regions} bolge, {scanned // (1024*1024)} MB, "
        f"ilk basarili okumalar: {diag}")
    # dogrudan dene: KO imaj bolgesi (0x400000)
    img = read_ko_bytes(handle, 0x400000, 0x1000)
    log(f"  imaj okuma (0x400000, 4 KB): "
        f"{'OK ' + str(len(img)) + ' bayt' if img else 'BASARISIZ'}")
    return hits


def proc_info_by_pid(pid):
    """(ad, ppid) doner (yoksa None)."""
    for p, name, _t, ppid in ko_list():
        if p == pid:
            return name, ppid
    return None


def diagnose_reads(handle):
    """KO bellek erisim tefhisi: hangi okuma bicimi calisiyor?"""
    k = mm._kernel()
    log("--- tefhis ---")
    for size in (4, 0x1000):
        buf = (ctypes.c_ubyte * size)()
        n = ctypes.c_size_t(0)
        ok = k.ReadProcessMemory(handle, ctypes.c_void_p(0x400000), buf, size,
                                 ctypes.byref(n))
        err = ctypes.get_last_error()
        log(f"  RPM(0x400000, {size}): ok={bool(ok)} n={n.value} err={err}")
    # 32-bit MBI ile VirtualQueryEx (hedef WOW64)
    class MBI32(ctypes.Structure):
        _fields_ = [("BaseAddress", ctypes.c_void_p),
                    ("AllocationBase", ctypes.c_void_p),
                    ("AllocationProtect", wintypes.DWORD),
                    ("PartitionId", wintypes.WORD),
                    ("RegionSize", ctypes.c_size_t), ("State", wintypes.DWORD),
                    ("Protect", wintypes.DWORD), ("Type", wintypes.DWORD)]

    k.VirtualQueryEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p,
                                 ctypes.c_void_p, ctypes.c_size_t]
    k.VirtualQueryEx.restype = ctypes.c_size_t
    mbi = MBI32()
    addr = 0
    shown = 0
    while shown < 8 and addr < 0x7FFF0000:
        if not k.VirtualQueryEx(handle, ctypes.c_void_p(addr), ctypes.byref(mbi),
                                ctypes.sizeof(mbi)):
            log(f"  VirtualQueryEx({addr:#x}) BASARISIZ err={ctypes.get_last_error()}")
            break
        log(f"  bolge base={mbi.BaseAddress:#x} size={mbi.RegionSize:#x} "
            f"state={mbi.State:#x} protect={mbi.Protect:#x} type={mbi.Type:#x}")
        shown += 1
        nxt = (mbi.BaseAddress or 0) + mbi.RegionSize
        if nxt <= addr:
            break
        addr = nxt


def launch_ko_direct(timeout=60.0):
    """KO'yu DOGRUDAN baslatir (komut satiri bos).

    Kritik bulgu (22 Ara): KO, komut satirinda kendi yolu gormeyince
    "Please execute Knight Online via the Launcher!-(NullParam)" diyalogunu
    gosteriyor. Resmi launcher da KO'yu bos komut satiriyla baslatiyor.
    Ayrica biz KO'nun ATASI oldugumuz icin XIGNCODE korumasi bize tam
    bellek erisimi veriyor (atas/atas zinciri izni olcumus).

    Doner: KO pid (None ise baslatilamadi).
    """
    k = mm._kernel()
    k.CreateProcessW.argtypes = [wintypes.LPCWSTR, wintypes.LPVOID,
                                 ctypes.c_void_p, ctypes.c_void_p, wintypes.BOOL,
                                 wintypes.DWORD, ctypes.c_void_p, wintypes.LPCWSTR,
                                 ctypes.c_void_p, ctypes.c_void_p]
    k.CreateProcessW.restype = wintypes.BOOL

    class STARTUPINFO(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("lpReserved", wintypes.LPVOID),
                    ("lpDesktop", wintypes.LPVOID), ("lpTitle", wintypes.LPVOID),
                    ("dwX", wintypes.DWORD), ("dwY", wintypes.DWORD),
                    ("dwXSize", wintypes.DWORD), ("dwYSize", wintypes.DWORD),
                    ("dwXCountChars", wintypes.DWORD),
                    ("dwYCountChars", wintypes.DWORD),
                    ("dwFillAttribute", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                    ("wShowWindow", wintypes.WORD), ("cbReserved2", wintypes.WORD),
                    ("lpReserved2", ctypes.c_void_p),
                    ("hStdInput", wintypes.HANDLE),
                    ("hStdOutput", wintypes.HANDLE),
                    ("hStdError", wintypes.HANDLE)]

    class PROCESS_INFORMATION(ctypes.Structure):
        _fields_ = [("hProcess", wintypes.HANDLE), ("hThread", wintypes.HANDLE),
                    ("dwProcessId", wintypes.DWORD), ("dwThreadId", wintypes.DWORD)]

    si = STARTUPINFO()
    si.cb = ctypes.sizeof(si)
    pi = PROCESS_INFORMATION()
    ok = k.CreateProcessW(KO_EXE, None, None, None, False, 0, None, GAME_DIR,
                           ctypes.byref(si), ctypes.byref(pi))
    if not ok:
        log(f"CreateProcess basarisiz err={ctypes.get_last_error()}")
        return None
    log(f"KO dogrudan baslatildi pid={pi.dwProcessId} (atas = biz)")
    return pi.dwProcessId


LAUNCHER_HELPER = r"C:\NTTGame\KnightOnlineEn\farmex_launcher.exe"
PID_FILE = os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode\ko_pid.txt")


def launch_ko_via_helper(timeout=60.0):
    """KO'yu yardimci programla baslatir (bilet + koruma izni).

    KO, NullParam kontrolunu BASLATAN SURECIN ADINA bakar; bu yuzden
    yardimci 'farmex_launcher.exe' adiyla (oyun klasorunde) calisir.
    Yardimci yasamaya devam eder -> koruma izni (ata zinciri) gecerli kalir.
    """
    import subprocess as sp
    try:
        os.remove(PID_FILE)
    except OSError:
        pass
    log(f"yardimci baslatiliyor: {LAUNCHER_HELPER}")
    proc = sp.Popen([LAUNCHER_HELPER, KO_EXE, PID_FILE], cwd=GAME_DIR)
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with open(PID_FILE, "r") as f:
                pid = int(f.read().strip())
            log(f"KO dogrudan baslatildi pid={pid} (atas: {LAUNCHER_HELPER})")
            return pid
        except (OSError, ValueError):
            time.sleep(0.3)
    log("yardimci KO'yu baslatamadi")
    return None


def parse_profile_scan_dump(raw, addrs):
    """Ajanin 12 baytlik (adres, deger, ikinci seviye) kayitlarini cozer.

    addrs: {alan_ofseti: kok adres}. Doner: [{field, addr, value, inner}].
    """
    rev = {}
    for off, a in (addrs or {}).items():
        rev.setdefault(a & 0xFFFFFFFF, off)
    rows = []
    for i in range(0, len(raw) - 11, 12):
        addr, val, inner = struct.unpack_from("<III", raw, i)
        rows.append({"field": rev.get(addr), "addr": addr, "value": val,
                     "inner": inner if inner else None})
    return rows


def parse_sampler_dump(raw, size=32):
    """Ornekleyici ajanin [adres][size bayt] kayitlarini cozer."""
    rec = 4 + size
    rows = []
    for i in range(0, len(raw) - rec + 1, rec):
        addr = struct.unpack_from("<I", raw, i)[0]
        rows.append((addr, raw[i + 4:i + rec]))
    return rows


# Ilk bayti tipik fonksiyon girisleri olan degerler
CODE_HEADS = (0x55, 0x53, 0x56, 0x57, 0x83, 0x8B, 0x89, 0x6A, 0xE9, 0xEB,
              0x51, 0x52, 0x8D)


def analyze_sample(rows):
    """Orneklenen KO bellegini siniflandirir, kod parcalarini ayristirir."""
    md = None
    try:
        from capstone import Cs, CS_ARCH_X86, CS_MODE_32
        md = Cs(CS_ARCH_X86, CS_MODE_32)
    except Exception:
        pass
    for addr, data in rows:
        if not any(data):
            log(f"@{addr:#x}: okunamadi")
            continue
        head = data[0]
        prolog = data[:2] in (b"\x55\x8b", b"\x53\x8b", b"\x8b\xff") or \
            head in CODE_HEADS
        tur = "KOD?" if prolog else "veri"
        log(f"@{addr:#x} [{tur}] {data[:8].hex()}")
        if prolog and md:
            n = 0
            for ins in md.disasm(data, addr):
                log(f"    {ins.address:#x}: {ins.mnemonic} {ins.op_str}")
                n += 1
                if n >= 6:
                    break


def parse_vitals_dump(raw, addrs):
    """Vitals ajaninin kayitlarini cozer: her A icin 1 + 4 kayit.

    Doner: [{field, addr, root, maxhp, hp, maxmp, mp}]
    """
    nrec = 1 + len(ko_bridge.VITALS_OFFSETS)
    rec = nrec * 12
    rev = {a & 0xFFFFFFFF: o for o, a in (addrs or {}).items()}
    out = []
    for i in range(0, len(raw) - rec + 1, rec):
        addr = struct.unpack_from("<I", raw, i)[0]
        root = struct.unpack_from("<I", raw, i + 8)[0]
        row = {"field": rev.get(addr), "addr": addr, "root": root}
        for j, (_off, name) in enumerate(ko_bridge.VITALS_OFFSETS, start=1):
            row[name] = struct.unpack_from("<I", raw, i + j * 12 + 8)[0]
        out.append(row)
    return out


def _plausible(cur, mx):
    return 0 < cur <= mx <= 10000000


def report_vitals(rows):
    """HP/MP adaylarini (mantikli cur<=max ciftleri) yazdirir."""
    found = 0
    for r in rows:
        hp_ok = _plausible(r.get("hp", 0), r.get("maxhp", 0))
        mp_ok = _plausible(r.get("mp", 0), r.get("maxmp", 0))
        if hp_ok or mp_ok:
            found += 1
            log(f"   ADAY alan +{r['field'] if r['field'] is not None else -1:#06x} "
                f"@ {r['addr']:#x} kok={r['root']:#x} "
                f"HP={r['hp']}/{r['maxhp']} MP={r['mp']}/{r['maxmp']}"
                f"{' [HP]' if hp_ok else ''}{' [MP]' if mp_ok else ''}")
    if not found:
        log("   (mantikli HP/MP cifti bulunamadi)")
    # kok degeri gecerli isaretci olan satirlar (bilgi)
    ptrs = [r for r in rows if 0x10000 <= r["root"] < 0x7FFF0000]
    log(f"   ozet: {len(ptrs)}/{len(rows)} adres gecerli isaretciye sahip")


def fetch_profile(user_id, password, logger=None):
    """Tek lisans girisi yapar ve kalici oturumla profil yukunu dondurur.

    Otomatik yeniden deneme yapilmaz: sunucu ayni hesap icin tek oturuma
    izin verir ve art arda girisler oturum durumunu degistirmeyebilir.
    Basarida soket session'a devredilir; cagiran heartbeat/close yonetimini
    ustlenir. Doner: (session, addrs, entries).
    """
    logf = logger or log
    session, status, payload = damon_session.establish_session(
        user_id, password, mode_byte=1, flag_byte=1, keep_alive=True)
    if session is None:
        logf(f"lisans girisi basarisiz (durum={status}); yeniden denenmedi")
        return None, {}, []
    logf(f"lisans oturumu kuruldu (durum={status}), profil yuku "
        f"{len(payload)} bayt")
    entries = damon_profile.parse_profile_payload(payload)
    filled = damon_profile.apply_profile(entries, 1)
    addrs = {o: v for o, v in filled.items()
             if v and 0x00400000 <= v < 0x02000000}
    used_cache = False
    if not addrs:
        try:
            cached_entries = damon_profile.load_profile_cache(PROFILE_CACHE, KO_EXE)
            cached_filled = damon_profile.apply_profile(cached_entries, 1)
            cached_addrs = {o: v for o, v in cached_filled.items()
                            if v and 0x00400000 <= v < 0x02000000}
            if cached_addrs:
                logf("canli profil bos; ayni oyun kimlikli onbellek kullaniliyor")
                entries, addrs, used_cache = cached_entries, cached_addrs, True
        except (OSError, ValueError) as error:
            logf(f"profil onbellegi kullanilamiyor: {error}")
    logf(f"profil kayitlari={len(entries)}, KO adresi olan alan={len(addrs)}")
    if addrs and not used_cache:
        try:
            damon_profile.save_profile_cache(entries, PROFILE_CACHE, KO_EXE)
            logf(f"profil onbellege alindi: {PROFILE_CACHE}")
        except OSError as error:
            logf(f"profil onbellegi yazilamadi: {error}")
    return session, addrs, entries


TRACE_STAGES = {1: "kopru basladi", 2: "KO bulundu", 3: "OpenProcess OK",
                4: "VirtualAllocEx OK", 5: "WriteProcessMemory OK",
                6: "CreateRemoteThread OK"}


def report_bridge_trace(path):
    """Koprunun yazdigi asama kayitlarini (8 bayt) okunur hale getirir."""
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except OSError:
        log("kopru izleme dosyasi yok")
        return
    items = []
    for i in range(0, len(raw) - 7, 8):
        stage, val = struct.unpack_from("<II", raw, i)
        if stage & 0x100:
            items.append(f"HATA({stage & 0xFF}) err={val}")
        else:
            name = TRACE_STAGES.get(stage, hex(stage))
            items.append(name + (f"[{val:#x}]" if val else ""))
    # ardisik ayni kayitlari tekillestir
    compact = []
    for it in items:
        if not compact or compact[-1] != it:
            compact.append(it)
    log("kopru izleme: " + " -> ".join(compact))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--settings", default=DEFAULT_SETTINGS)
    ap.add_argument("--launcher", default=LAUNCHER,
                    help="kullanilacak launcher (botun kendi launcher'i "
                         "yedeklenmisse yolunu ver)")
    ap.add_argument("--once", action="store_true",
                    help="tek okuma yap ve cik")
    ap.add_argument("--scan", type=int, nargs="*", default=None,
                    help="verilen degerleri KO belleginde ara (HP MP gibi)")
    ap.add_argument("--dump", default=None,
                    help="profil alanlarini JSON dosyasina yaz")
    ap.add_argument("--diag", action="store_true",
                    help="bellek erisim tefhisi (karakter girisi gerekmez)")
    ap.add_argument("--sample", action="store_true",
                    help="profil adreslerinden kod ornekle (disassembly)")
    ap.add_argument("--vitals", action="store_true",
                    help="profil adreslerinden HP/MP isaretci zincirini yokla")
    ap.add_argument("--trace", action="store_true",
                    help="kopru asama izlemesini dosyaya yaz")
    args = ap.parse_args()

    if elevate():
        raise SystemExit(0)

    user_id, password = read_bot_credentials(args.settings)
    log("kimlik bilgileri okundu (gosterilmiyor)")

    # 1) Tek lisans girisi + tip-120 profil; soket oturumda acik kalir.
    log("lisans oturumu aciliyor (tip-1, tek deneme)...")
    session, addrs, entries = fetch_profile(user_id, password)
    if session is None:
        log("lisans oturumu BASARISIZ")
        return 1
    import atexit
    atexit.register(session.close)
    if not addrs:
        log("profil KO adresi icermiyor; yeniden denenmeden cikiliyor")
        return 3

    # 2) Resmi Launcher + kopru: KO'yu resmi Launcher dogrudan kendisi
    #    yaratiyor (KO'nun dogrudan ebeveyni = Launcher) ve KO basladiktan
    #    sonra kapaniyor. Koruma YALNIZCA dogrudan ebeveyne yazma izni
    #    veriyor (23 Aralik olcumu: torun -> err=5). Bu yuzden okumayi
    #    launcher'a enjekte ettigimiz koprunun KO'ya yazdigi ajan yapar.
    dump_path = PROFILE_SAMPLE if args.sample else (
        PROFILE_VITALS if args.vitals else PROFILE_DUMP)
    try:
        os.remove(dump_path)
    except OSError:
        pass
    builder = None
    trace_path = None
    if args.trace:
        trace_path = BRIDGE_TRACE
        try:
            os.remove(trace_path)
        except OSError:
            pass
    if args.sample:
        builder = lambda api: ko_bridge.build_memory_sampler_agent(
            list(addrs.values()), PROFILE_SAMPLE, api, size=32)[0]
    elif args.vitals:
        builder = lambda api: ko_bridge.build_vitals_probe_agent(
            list(addrs.values()), PROFILE_VITALS, api)[0]
    proc, ko_pid, launcher_pid = launch_game(
        timeout=240.0, launcher_path=args.launcher,
        ko_addrs=list(addrs.values()), agent_builder=builder,
        trace_path=trace_path)
    if not ko_pid:
        log("KO olusmadi")
        return 2
    log(f"KO pid={ko_pid} (launcher={launcher_pid}); ajanin dump dosyasi "
        f"bekleniyor...")
    if args.trace:
        report_bridge_trace(trace_path)

    if args.sample:
        want = len(addrs) * (4 + 32)
        deadline = time.time() + 30
        raw = b""
        while time.time() < deadline:
            try:
                with open(PROFILE_SAMPLE, "rb") as f:
                    raw = f.read()
            except OSError:
                raw = b""
            if len(raw) >= want:
                break
            time.sleep(0.3)
        rows = parse_sampler_dump(raw)
        log(f"ornek: {len(raw)} bayt, {len(rows)}/{len(addrs)} kayit")
        analyze_sample(rows)
        if args.dump:
            import json
            with open(args.dump, "w", encoding="utf-8") as f:
                json.dump([[a, d.hex()] for a, d in rows], f, indent=1)
        if args.once:
            return 0 if rows else 3
        log("bot yasiyor (Ctrl+C ile cik); KO calismaya devam ediyor")
        try:
            while True:
                time.sleep(5)
        except KeyboardInterrupt:
            return 0

    if args.vitals:
        nrec = 1 + len(ko_bridge.VITALS_OFFSETS)
        want = len(addrs) * nrec * 12
        deadline = time.time() + 30
        raw = b""
        rows = []
        while time.time() < deadline:
            try:
                with open(PROFILE_VITALS, "rb") as f:
                    raw = f.read()
            except OSError:
                raw = b""
            if len(raw) >= want:
                rows = parse_vitals_dump(raw, addrs)
                if any(_plausible(r.get("hp", 0), r.get("maxhp", 0)) or
                       _plausible(r.get("mp", 0), r.get("maxmp", 0))
                       for r in rows):
                    break
            time.sleep(0.3)
        log(f"vitals: {len(raw)} bayt, {len(rows)}/{len(addrs)} kayit")
        report_vitals(rows)
        if args.dump:
            import json
            with open(args.dump, "w", encoding="utf-8") as f:
                json.dump(rows, f, indent=1)
        if args.once:
            return 0 if rows else 3
        log("bot yasiyor (Ctrl+C ile cik); KO calismaya devam ediyor")
        try:
            while True:
                time.sleep(5)
        except KeyboardInterrupt:
            return 0

    # 3) Ajanin yazdigi 12 baytlik kayitlari bekle ve coz. Ajan periyodik
    #    yeniden yazar; oyun globalleri doldurdukca degerler gelir.
    want = len(addrs) * 12
    deadline = time.time() + 30
    raw = b""
    rows = []
    while time.time() < deadline:
        try:
            with open(dump_path, "rb") as f:
                raw = f.read()
        except OSError:
            raw = b""
        if len(raw) >= want:
            rows = parse_profile_scan_dump(raw, addrs)
            if any(r["value"] for r in rows):
                break
        time.sleep(0.3)
    degerli = [r for r in rows if r["value"]]
    log(f"ajan kaydi: {len(raw)} bayt, {len(rows)}/{len(addrs)} kayit, "
        f"degerli={len(degerli)}")
    for r in rows:
        if r["value"]:
            log(f"   alan +{r['field']:#06x} @ {r['addr']:#x} "
                f"-> {r['value']:#x} (dolali {r['inner']})")
    if args.dump:
        import json
        with open(args.dump, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=1)

    # 4) Bot yasamaya devam eder (ajan KO icinde; bot kapanirsa zincir duser)
    if args.once:
        return 0 if rows else 3
    log("bot yasiyor (Ctrl+C ile cik); KO calismaya devam ediyor")
    try:
        while True:
            time.sleep(5)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
