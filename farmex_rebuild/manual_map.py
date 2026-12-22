# Manual-map injector (Salvatore 0x40a818 ile ayni sema) + remote call
# runner (Damon 0x4655b0 kurucusu ile ayni 26 bayt stub semasi).
#
# Manual-map: hedef surece goruntu tahsisi (RWX), baslik+bolum yazimi,
# 24 bayt baglam ([taban][NT basligi][reloc dizini][import dizini]
# [LoadLibraryA][GetProcAddress]) ve uzak calisma sayfasina yazilan
# 432 bayt stub (Salvatore 0x40a660 kaynagindan bayt bayt alindi;
# stub import cozumu ve relokasyonlari kendi yapar).
# Uzak cagri: 26 bayt sablon (pushal; mov ecx,[ctx]; push len;
# push buf; mov edi,fn; call edi; popal; ret), Damon 0x52b69c ile ayni.
#
# Hedef adresleri eslesmeli: 32-bit PE yalniz WOW64 surece eslenir;
# LoadLibraryA/GetProcAddress adresleri hedefin kernel32'sinden
# export tablosu okunarak cozulur (bitlikten bagimsiz calisir).

import ctypes
import struct
from ctypes import wintypes

STUB_HEX = "558bec83c4c4538b45088945fc8b55fc8b4a08894df88b45fc8b50048b4dfc8b012b42348945f4eb738b55f8837a040872618b4df88b410483e808d1e88945f08b55f883c2088955ec33c9894de88b45e83b45f07d3d8b55ec8b4de866833c4a0074258b45ec8b55e80fb70c5081e1ff0f00008b5df8030b8b45fc0308894de48b55e48b4df4010aff45e88b45e83b45f07cc38b55f88b4a04014df88b45f883380075858b55fc8b4a0c894de0e9ba0000008b45e08b108b4dfc03118955dc8b45e08b50108b4dfc03118955d88b45e08b500c8b4dfc0311528b45fcff50108945d4837dd400757833c0e9b90000008b55dcf6420380742e8b4ddc8b0125ffff000050ff75d48b55fcff52148945d0837dd000750733c0e98c0000008b55d88b4dd0890aeb328b45fc8b108b4ddc03118955cc8b45cc83c00250ff75d48b55fcff52148945c8837dc800750433c0eb588b55d88b4dc8890a8345dc048345d8048b45dc83380075878345e0148b55e0833a000f853affffff8b4dfc8b410483782800741f8b55fc8b4a048b41288b55fc03028945c46a006a018b4dfcff31ff55c4eb05b8010000005b8be55dc2040090"
MANUAL_MAP_STUB = bytes.fromhex(STUB_HEX)
REMOTE_CALL_TEMPLATE = bytes.fromhex(
    "608b0d0000000068000000006800000000bf00000000ffd761c3")

PROCESS_ALL_ACCESS = 0x1FFFFF
MEM_COMMIT = 0x1000
MEM_RESERVE = 0x2000
PAGE_EXECUTE_READWRITE = 0x40
PAGE_READWRITE = 0x04
TH32CS_SNAPMODULE = 0x8
TH32CS_SNAPMODULE32 = 0x10

# Salvatore oyu-ici baglam globalleri (Salvatore.bin VA - 0x400000).
# [0x417844] hedef pid: Damon esleyici (0x408aea cagri noktasi) bunu
# okur; Salvatore'un kendi ikilisinde yazicisi yoktur, Stephan
# esleme sonrasi yamalar. [0x417840] is-parcaci tutamaci (basarisizlikta
# ResumeThread); harici surec tutamaci KO icinde gecersiz oldugundan
# yamalanmaz (0 birakilir).
SALVATORE_PID_RVA = 0x17844

# Damon tip-1 kimlik globalleri (Damon.bin VA - 0x400000):
# [0x562d14] ID AnsiString isaretcisi, [0x562d18] PW AnsiString
# isaretcisi, [0x562d1c] ikinci bayt alani (canli dogrulanan: 1).
DAMON_ID_RVA = 0x162D14
DAMON_PW_RVA = 0x162D18
DAMON_FLAG2_RVA = 0x162D1C


class ManualMapError(OSError):
    pass


def _kernel():
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.OpenProcess.restype = wintypes.HANDLE
    k.VirtualAllocEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t,
                                 wintypes.DWORD, wintypes.DWORD]
    k.VirtualAllocEx.restype = ctypes.c_void_p
    k.WriteProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                     ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    k.WriteProcessMemory.restype = wintypes.BOOL
    k.ReadProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                    ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    k.ReadProcessMemory.restype = wintypes.BOOL
    k.CreateRemoteThread.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t,
                                     ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD,
                                     ctypes.POINTER(wintypes.DWORD)]
    k.CreateRemoteThread.restype = wintypes.HANDLE
    k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.VirtualFreeEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    k.FlushInstructionCache.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t]
    k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k.Module32FirstW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    k.Module32FirstW.restype = wintypes.BOOL
    k.Module32NextW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    k.Module32NextW.restype = wintypes.BOOL
    k.IsWow64Process.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)]
    k.IsWow64Process.restype = wintypes.BOOL
    return k


class _ModuleEntry(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD), ("th32ModuleID", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD), ("GlblcntUsage", wintypes.DWORD),
        ("ProccntUsage", wintypes.DWORD),
        ("modBaseAddr", ctypes.POINTER(ctypes.c_ubyte)),
        ("modBaseSize", wintypes.DWORD),
        ("hModule", wintypes.HMODULE), ("szModule", wintypes.WCHAR * 256),
        ("szExePath", wintypes.WCHAR * 260),
    ]


def _write(k, h, addr, blob):
    buf = (ctypes.c_ubyte * len(blob)).from_buffer_copy(blob)
    done = ctypes.c_size_t(0)
    if not k.WriteProcessMemory(h, ctypes.c_void_p(addr), buf, len(blob), ctypes.byref(done)):
        raise ManualMapError(ctypes.get_last_error(), "WriteProcessMemory basarisiz")
    if done.value != len(blob):
        raise ManualMapError("WriteProcessMemory eksik yazdi")


def _read(k, h, addr, size):
    buf = (ctypes.c_ubyte * size)()
    done = ctypes.c_size_t(0)
    if not k.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(done)):
        raise ManualMapError(ctypes.get_last_error(), "ReadProcessMemory basarisiz")
    return bytes(buf[:done.value])


def _is_wow64(k, h):
    flag = wintypes.BOOL(0)
    if not k.IsWow64Process(h, ctypes.byref(flag)):
        raise ManualMapError(ctypes.get_last_error(), "IsWow64Process basarisiz")
    return bool(flag.value)


def remote_module_base(k, pid, module_name):
    snap = k.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid)
    if not snap or snap == ctypes.c_void_p(-1).value:
        raise ManualMapError(ctypes.get_last_error(), "snapshot basarisiz")
    try:
        entry = _ModuleEntry()
        entry.dwSize = ctypes.sizeof(entry)
        ok = k.Module32FirstW(snap, ctypes.byref(entry))
        while ok:
            if entry.szModule.casefold() == module_name.casefold():
                return ctypes.cast(entry.modBaseAddr, ctypes.c_void_p).value
            ok = k.Module32NextW(snap, ctypes.byref(entry))
    finally:
        k.CloseHandle(snap)
    raise ManualMapError(f"modul bulunamadi: {module_name}")


def remote_module_base_peb(k, h, module_name):
    """WOW64 hedefte PEB.Ldr modul listesini gezerek taban cozer.

    Askidaki (CREATE_SUSPENDED) surecte Toolhelp snapshot'i basarisiz
    oldugu icin PEB yolu kullanilir.
    """
    ntdll = ctypes.WinDLL("ntdll", use_last_error=True)
    ntdll.NtQueryInformationProcess.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.ULONG,
        ctypes.POINTER(wintypes.ULONG)]
    ntdll.NtQueryInformationProcess.restype = ctypes.c_long
    wow64_peb = ctypes.c_void_p()
    status = ntdll.NtQueryInformationProcess(
        h, 26, ctypes.byref(wow64_peb), ctypes.sizeof(wow64_peb), None)
    if status != 0 or not wow64_peb.value:
        raise ManualMapError(f"NtQueryInformationProcess(Wow64) status=0x{status & 0xFFFFFFFF:x}")
    ldr_ptr = struct.unpack("<I", _read(k, h, wow64_peb.value + 0x0C, 4))[0]
    entry_ptr = struct.unpack("<I", _read(k, h, ldr_ptr + 0x0C, 4))[0]  # InLoadOrder Flink
    head = ldr_ptr + 0x0C
    for _ in range(512):
        if entry_ptr == head:
            break
        base_raw = _read(k, h, entry_ptr + 0x18, 4)
        base_addr = struct.unpack("<I", base_raw)[0]
        name_len = struct.unpack_from("<H", _read(k, h, entry_ptr + 0x2C, 8), 0)[0]
        name_buf = struct.unpack_from("<I", _read(k, h, entry_ptr + 0x2C, 8), 4)[0]
        if name_len:
            name_raw = _read(k, h, name_buf, name_len)
            name = name_raw.decode("utf-16le", "replace")
            if name.casefold() == module_name.casefold():
                return base_addr
        entry_ptr = struct.unpack("<I", _read(k, h, entry_ptr, 4))[0]
    raise ManualMapError(f"PEB modul listesinde bulunamadi: {module_name}")


def _reference_wow64_module_base(k, module_name):
    """Calisan bir WOW64 surecin modul tabanini odunc alir.

    Sistem DLL tabanlari ayni acilista tum sureclerde ortaktir;
    askidaki surecin kendi listesi henuz kurulmadigindan yedek yol.
    """
    snap = k.CreateToolhelp32Snapshot(2, 0)  # SNAPPROCESS
    if not snap or snap == ctypes.c_void_p(-1).value:
        raise ManualMapError(ctypes.get_last_error(), "process snapshot basarisiz")
    pids = []

    class _ProcessEntry(ctypes.Structure):
        _fields_ = [('dwSize', wintypes.DWORD), ('cntUsage', wintypes.DWORD),
                    ('th32ProcessID', wintypes.DWORD), ('th32DefaultHeapID', ctypes.c_size_t),
                    ('th32ModuleID', wintypes.DWORD), ('cntThreads', wintypes.DWORD),
                    ('th32ParentProcessID', wintypes.DWORD), ('pcPriClassBase', wintypes.LONG),
                    ('dwFlags', wintypes.DWORD), ('szExeFile', wintypes.WCHAR * 260)]

    k.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    k.Process32FirstW.restype = wintypes.BOOL
    k.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    k.Process32NextW.restype = wintypes.BOOL
    entry = _ProcessEntry()
    entry.dwSize = ctypes.sizeof(entry)
    ok = k.Process32FirstW(snap, ctypes.byref(entry))
    while ok:
        if entry.cntThreads > 0:
            pids.append(entry.th32ProcessID)
        ok = k.Process32NextW(snap, ctypes.byref(entry))
    k.CloseHandle(snap)
    for pid in pids[:64]:
        hh = k.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
        if not hh:
            continue
        try:
            if not _is_wow64(k, hh):
                continue
        except ManualMapError:
            continue
        finally:
            pass
        try:
            base = remote_module_base(k, pid, module_name)
            k.CloseHandle(hh)
            return base
        except ManualMapError:
            k.CloseHandle(hh)
            continue
    raise ManualMapError(f"referans WOW64 surec bulunamadi: {module_name}")


def _local_export_rva(module_path, func_name):
    """Diskteki PE'den export RVA cozer (hedef henuz askidayken bellek okunamaz)."""
    import pathlib
    data = pathlib.Path(module_path).read_bytes()
    nt = struct.unpack_from("<I", data, 0x3C)[0]
    opt = nt + 24
    export_rva = struct.unpack_from("<I", data, opt + 96)[0]
    exp = export_rva
    # sections: rva -> fileoff
    nsec = struct.unpack_from("<H", data, nt + 6)[0]
    opt_size = struct.unpack_from("<H", data, nt + 20)[0]
    secoff = opt + opt_size

    def rva2off(rva):
        for i in range(nsec):
            vsize, vaddr, rawsize, rawoff = struct.unpack_from(
                "<IIII", data, secoff + i * 40 + 8)
            if vaddr <= rva < vaddr + max(vsize, rawsize):
                return rawoff + (rva - vaddr)
        return None

    eoff = rva2off(export_rva)
    n_funcs = struct.unpack_from("<I", data, eoff + 20)[0]
    n_names = struct.unpack_from("<I", data, eoff + 24)[0]
    addr_funcs = rva2off(struct.unpack_from("<I", data, eoff + 28)[0])
    addr_names = rva2off(struct.unpack_from("<I", data, eoff + 32)[0])
    addr_ord = rva2off(struct.unpack_from("<I", data, eoff + 36)[0])
    target = func_name.encode()
    for i in range(n_names):
        name_rva = struct.unpack_from("<I", data, addr_names + i * 4)[0]
        noff = rva2off(name_rva)
        end = data.find(b"\x00", noff)
        if data[noff:end] == target:
            ordinal = struct.unpack_from("<H", data, addr_ord + i * 2)[0]
            return struct.unpack_from("<I", data, addr_funcs + ordinal * 4)[0]
    raise ManualMapError(f"yerel export bulunamadi: {func_name}")


def remote_export_address(k, h, pid, module_name, func_name, base_hint=None):
    """Hedef modulun export tablosundan fonksiyon adresini cozer."""
    if base_hint is not None:
        local_path = rf"C:\Windows\SysWOW64\{module_name}"
        return base_hint + _local_export_rva(local_path, func_name)
    try:
        base = remote_module_base_peb(k, h, module_name)
    except ManualMapError:
        try:
            base = remote_module_base(k, pid, module_name)
        except ManualMapError:
            base = _reference_wow64_module_base(k, module_name)
    dos = _read(k, h, base, 0x1000)
    nt_off = struct.unpack_from("<I", dos, 0x3C)[0]
    nt = _read(k, h, base + nt_off, 0x200)
    export_rva = struct.unpack_from("<I", nt, 24 + 96)[0]
    exp = _read(k, h, base + export_rva, 40)
    n_funcs = struct.unpack_from("<I", exp, 20)[0]
    n_names = struct.unpack_from("<I", exp, 24)[0]
    addr_funcs = struct.unpack_from("<I", exp, 28)[0]
    addr_names = struct.unpack_from("<I", exp, 32)[0]
    addr_ord = struct.unpack_from("<I", exp, 36)[0]
    names_raw = _read(k, h, base + addr_names, n_names * 4)
    ords_raw = _read(k, h, base + addr_ord, n_names * 2)
    funcs_raw = _read(k, h, base + addr_funcs, n_funcs * 4)
    target = func_name.encode()
    for i in range(n_names):
        name_rva = struct.unpack_from("<I", names_raw, i * 4)[0]
        raw = _read(k, h, base + name_rva, len(func_name) + 1)
        if raw.rstrip(b"\x00") == target:
            ordinal = struct.unpack_from("<H", ords_raw, i * 2)[0]
            func_rva = struct.unpack_from("<I", funcs_raw, ordinal * 4)[0]
            return base + func_rva
    raise ManualMapError(f"export bulunamadi: {module_name}!{func_name}")


def parse_pe(data):
    """(machine, size_of_image, size_of_headers, sections, import_rva, reloc_rva, nt_rva)."""
    if data[:2] != b"MZ":
        raise ManualMapError("MZ yok")
    nt = struct.unpack_from("<I", data, 0x3C)[0]
    if data[nt:nt + 4] != b"PE\x00\x00":
        raise ManualMapError("PE imzasi yok")
    machine = struct.unpack_from("<H", data, nt + 4)[0]
    opt = nt + 24
    size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
    size_of_headers = struct.unpack_from("<I", data, opt + 60)[0]
    nsec = struct.unpack_from("<H", data, nt + 6)[0]
    opt_size = struct.unpack_from("<H", data, nt + 20)[0]
    import_rva = struct.unpack_from("<I", data, opt + 104)[0]
    reloc_rva = struct.unpack_from("<I", data, opt + 96 + 40)[0]
    sections = []
    secoff = opt + opt_size
    for i in range(nsec):
        vsize, vaddr, rawsize, rawoff = struct.unpack_from("<IIII", data, secoff + i * 40 + 8)
        sections.append((vaddr, vsize, rawoff, rawsize))
    return machine, size_of_image, size_of_headers, sections, import_rva, reloc_rva, nt


def build_ctx(remote_base, import_rva, reloc_rva, nt_rva, load_library_addr, get_proc_addr):
    """24 bayt baglam; Salvatore 0x40a8e3 duzeniyle ayni."""
    return struct.pack(
        "<IIIIII",
        remote_base & 0xFFFFFFFF,
        (remote_base + nt_rva) & 0xFFFFFFFF,
        (remote_base + reloc_rva) & 0xFFFFFFFF,
        (remote_base + import_rva) & 0xFFFFFFFF,
        load_library_addr & 0xFFFFFFFF,
        get_proc_addr & 0xFFFFFFFF,
    )


def manual_map(pid, image_bytes, timeout_ms=10000, kernel32_base=None):
    """PE goruntusunu hedef surece manuel esler. Donen: uzak taban adresi."""
    machine, size_image, size_headers, sections, import_rva, reloc_rva, nt_rva = parse_pe(image_bytes)
    k = _kernel()
    h = k.OpenProcess(PROCESS_ALL_ACCESS, False, pid)
    if not h:
        raise ManualMapError(ctypes.get_last_error(), "OpenProcess basarisiz")
    try:
        wow64 = _is_wow64(k, h)
        if machine == 0x14C and not wow64:
            raise ManualMapError("32-bit goruntu 64-bit hedefe eslenemez")
        if machine != 0x14C and wow64:
            raise ManualMapError("64-bit goruntu WOW64 hedefe eslenemez")
        base_remote = k.VirtualAllocEx(
            h, None, size_image, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE)
        if not base_remote:
            raise ManualMapError(ctypes.get_last_error(), "VirtualAllocEx (goruntu) basarisiz")
        _write(k, h, base_remote, image_bytes[:size_headers])
        for vaddr, vsize, rawoff, rawsize in sections:
            if rawsize == 0:
                continue
            _write(k, h, base_remote + vaddr, image_bytes[rawoff:rawoff + rawsize])
        worker = k.VirtualAllocEx(
            h, None, 0x1000, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE)
        if not worker:
            raise ManualMapError(ctypes.get_last_error(), "VirtualAllocEx (worker) basarisiz")
        load_lib = remote_export_address(k, h, pid, "kernel32.dll", "LoadLibraryA",
                                         base_hint=kernel32_base)
        get_proc = remote_export_address(k, h, pid, "kernel32.dll", "GetProcAddress",
                                         base_hint=kernel32_base)
        ctx = build_ctx(base_remote, import_rva, reloc_rva, nt_rva, load_lib, get_proc)
        _write(k, h, worker, ctx)
        _write(k, h, worker + 0x18, MANUAL_MAP_STUB)
        k.FlushInstructionCache(h, ctypes.c_void_p(worker + 0x18), len(MANUAL_MAP_STUB))
        thread_id = wintypes.DWORD(0)
        ht = k.CreateRemoteThread(
            h, None, 0, ctypes.c_void_p(worker + 0x18), ctypes.c_void_p(worker), 0,
            ctypes.byref(thread_id))
        if not ht:
            raise ManualMapError(ctypes.get_last_error(), "CreateRemoteThread basarisiz")
        k.WaitForSingleObject(ht, timeout_ms)
        k.CloseHandle(ht)
        k.VirtualFreeEx(h, ctypes.c_void_p(worker), 0, 0x8000)
        return base_remote
    finally:
        k.CloseHandle(h)


def _open(k, pid):
    h = k.OpenProcess(PROCESS_ALL_ACCESS, False, pid)
    if not h:
        raise ManualMapError(ctypes.get_last_error(), "OpenProcess basarisiz")
    return h


def remote_write(pid, addr, blob):
    """Hedef surecin adresine blob yazar (askidaki/yeni surecte gecerli)."""
    k = _kernel()
    h = _open(k, pid)
    try:
        _write(k, h, addr, blob)
    finally:
        k.CloseHandle(h)


def remote_alloc(pid, size, protect=PAGE_READWRITE):
    """Hedef surecte bellek ayirir; donen adres sahiplenilir (free gerekli)."""
    k = _kernel()
    h = _open(k, pid)
    try:
        addr = k.VirtualAllocEx(h, None, size, MEM_COMMIT | MEM_RESERVE, protect)
        if not addr:
            raise ManualMapError(ctypes.get_last_error(), "VirtualAllocEx basarisiz")
        return addr
    finally:
        k.CloseHandle(h)


def remote_free(pid, addr):
    k = _kernel()
    h = _open(k, pid)
    try:
        k.VirtualFreeEx(h, ctypes.c_void_p(addr), 0, 0x8000)
    finally:
        k.CloseHandle(h)


def patch_remote_globals(pid, base_remote, patches):
    """Eslenen goruntunun RVA'larina ham yamalar yazar.

    patches: {rva: bytes}. Salvatore pid yamasi ve Damon
    kimlik yamasi bu yolla uygulanir; surec askidayken ya da
    resume sonrasi pencere korumasiz donemde calismalidir.
    """
    if not patches:
        return
    k = _kernel()
    h = _open(k, pid)
    try:
        for rva, blob in patches.items():
            _write(k, h, base_remote + rva, blob)
    finally:
        k.CloseHandle(h)


def salvatore_context_patches(ko_pid):
    """Salvatore'un Damon esleyicisi icin pid globallerini yamalar."""
    return {SALVATORE_PID_RVA: struct.pack("<I", ko_pid & 0xFFFFFFFF)}


def build_ansi_string_blob(raw):
    """Borland AnsiString blogu kurar: [refcount][uzunluk][baytlar][NUL].

    Dize verisi blogun 8. baytindan baslar (isaretci oraya konur).
    Refcount buyuk pozitif degerdedir; Damon's dec-ref yolu onu
    sifira indiremez, blok serbest birakilmaz.
    """
    if isinstance(raw, str):
        raw = raw.encode("ascii")
    return struct.pack("<iI", 0x7FFFFFFF, len(raw)) + raw + b"\x00"


def plan_damon_credential_patches(id_data_ptr, pw_data_ptr, flag2=1):
    """Damon kimlik globallerine yazilacak yamalarin sozlugunu kurar."""
    return {
        DAMON_ID_RVA: struct.pack("<I", id_data_ptr & 0xFFFFFFFF),
        DAMON_PW_RVA: struct.pack("<I", pw_data_ptr & 0xFFFFFFFF),
        DAMON_FLAG2_RVA: bytes([flag2 & 0xFF]),
    }


def damon_credential_patch(pid, base_remote, user_id, password, flag2=1):
    """Damon tip-1 kimlik globallerini uzak AnsiString'lerle doldurur.

    Iki dize blogu hedef surecte ayrilip yazilir; isaretciler ve
    ikinci bayt Damon globallerine yamalanir. Bloklar surec
    yasami boyunca tutulur (uygulama sonunda free edilmez).
    Donen: (idVeriIsaretcisi, pwVeriIsaretcisi)
    """
    id_blob = build_ansi_string_blob(user_id)
    pw_blob = build_ansi_string_blob(password)
    id_block = remote_alloc(pid, max(len(id_blob), 0x40))
    pw_block = remote_alloc(pid, max(len(pw_blob), 0x40))
    remote_write(pid, id_block, id_blob)
    remote_write(pid, pw_block, pw_blob)
    patch_remote_globals(
        pid, base_remote,
        plan_damon_credential_patches(id_block + 8, pw_block + 8, flag2))
    return id_block + 8, pw_block + 8


def remote_call(pid, fn_addr, payload, ctx_value=0):
    """Damon sablonuyla hedef surecte fn(buf, len, ctx) cagrisi yapar."""
    k = _kernel()
    h = k.OpenProcess(PROCESS_ALL_ACCESS, False, pid)
    if not h:
        raise ManualMapError(ctypes.get_last_error(), "OpenProcess basarisiz")
    try:
        size = max(len(payload), 0x1000)
        remote_buf = k.VirtualAllocEx(
            h, None, size, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE)
        if not remote_buf:
            raise ManualMapError(ctypes.get_last_error(), "VirtualAllocEx (tampon) basarisiz")
        if payload:
            _write(k, h, remote_buf, payload)
        stub = bytearray(REMOTE_CALL_TEMPLATE)
        # Stub, ctx alanini bellekten okur (mov ecx,[imm]); 0 gecilirse
        # guvenli okunabilir tampon adresi kullanilir.
        struct.pack_into("<I", stub, 3, (ctx_value or remote_buf) & 0xFFFFFFFF)
        struct.pack_into("<I", stub, 8, len(payload))
        struct.pack_into("<I", stub, 13, remote_buf & 0xFFFFFFFF)
        struct.pack_into("<I", stub, 18, fn_addr & 0xFFFFFFFF)
        _write(k, h, remote_buf + size - 0x1A, bytes(stub))
        thread_id = wintypes.DWORD(0)
        ht = k.CreateRemoteThread(
            h, None, 0, ctypes.c_void_p(remote_buf + size - 0x1A),
            ctypes.c_void_p(remote_buf), 0, ctypes.byref(thread_id))
        if not ht:
            raise ManualMapError(ctypes.get_last_error(), "CreateRemoteThread basarisiz")
        k.WaitForSingleObject(ht, 10000)
        k.CloseHandle(ht)
        k.VirtualFreeEx(h, ctypes.c_void_p(remote_buf), 0, 0x8000)
        return True
    finally:
        k.CloseHandle(h)
