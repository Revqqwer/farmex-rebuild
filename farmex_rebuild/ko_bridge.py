"""Kopru: atasin sureci icinden KO'ya enjeksiyon (iki asamali).

Neden gerekli: XIGNCODE korumasi KO surecine harici bellek yazmasini
(OpenProcess sonrasi VirtualAllocEx) ENGELLIYOR - hatta askida bile.
Denenen yollar: gecici klasor, oyun klasoru (Launcher2.exe adiyla),
farkli ad - hepsi ERROR_ACCESS_DENIED. Koruma, cagiran surecin
kimligine/imzasina bakiyor.

Bu yuzden botun yaptigi yol kullanilir: **KO'nun atasinin (launcher/
XIGNCODE yukleyici) icinden** KO'ya yazilir. Kopru, atas surece
calisan kucuk bir worker shellcode enjekte eder; worker, icinde
bulundugu surecten KO'ya:
  1) OpenProcess
  2) VirtualAllocEx (goruntu + calisma sayfasi)
  3) WriteProcessMemory (duz bellek duzeni goruntu + 24B ctx + 432B stub)
  4) CreateRemoteThread (stub -> import/reloc coz -> DllMain)
yapar.

Gereken her sey tek bir shellcode blob'idir; API adresleri 32-bit
kernel32'den (atas surec ile ayni oturumda ayni taban) alinir.
"""
import ctypes
import os
import struct
from ctypes import wintypes

import manual_map as mm
import x86_asm

# 32-bit kernel32 disa aktarim adresleri (atas surec icinde gecerli)
KERNEL32_FUNCS = (
    "OpenProcess",
    "VirtualAllocEx",
    "WriteProcessMemory",
    "CreateRemoteThread",
    "LoadLibraryA",
    "GetProcAddress",
    "CreateToolhelp32Snapshot",
    "Process32First",
    "Process32Next",
    "CloseHandle",
    "Sleep",
)

# Manuel-map stub: 432 bayt (baslik+bolum yazimi, 24B ctx, import coz)
STUB_SIZE = 432
CTX_SIZE = 24


class BridgeError(RuntimeError):
    pass


def _export_dir(path):
    """PE'nin export dizinini cozer: (exports dict, export_rva, export_size)."""
    import pathlib
    data = pathlib.Path(path).read_bytes()
    nt = struct.unpack_from("<I", data, 0x3C)[0]
    opt = nt + 24
    export_rva = struct.unpack_from("<I", data, opt + 96)[0]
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

    if export_rva == 0:
        return {}, 0, 0
    eoff = rva2off(export_rva)
    n_names = struct.unpack_from("<I", data, eoff + 24)[0]
    addr_funcs = rva2off(struct.unpack_from("<I", data, eoff + 28)[0])
    addr_names = rva2off(struct.unpack_from("<I", data, eoff + 32)[0])
    addr_ord = rva2off(struct.unpack_from("<I", data, eoff + 36)[0])
    exports = {}
    for i in range(n_names):
        name_rva = struct.unpack_from("<I", data, addr_names + i * 4)[0]
        noff = rva2off(name_rva)
        name = data[noff:data.find(b"\x00", noff)].decode("ascii", "replace")
        ordinal = struct.unpack_from("<H", data, addr_ord + i * 2)[0]
        rva = struct.unpack_from("<I", data, addr_funcs + ordinal * 4)[0]
        exports[name] = rva
    return exports, export_rva, struct.unpack_from("<I", data, eoff + 20)[0]


def resolve_export(dll_path, func_name, _depth=0):
    """Export RVA'sini cozer; forwarder varsa hedef DLL+RVA doner.

    Donen: (hedef_dll_adi, rva)
    """
    exports, exp_rva, exp_size = _export_dir(dll_path)
    rva = exports.get(func_name)
    if rva is None:
        raise BridgeError(f"export bulunamadi: {dll_path}!{func_name}")
    if exp_rva <= rva < exp_rva + exp_size:
        # forwarder: "KERNELBASE.Func" metni
        import pathlib
        data = pathlib.Path(dll_path).read_bytes()
        nt = struct.unpack_from("<I", data, 0x3C)[0]
        nsec = struct.unpack_from("<H", data, nt + 6)[0]
        opt_size = struct.unpack_from("<H", data, nt + 20)[0]
        secoff = nt + 24 + opt_size

        def rva2off(r):
            for i in range(nsec):
                vsize, vaddr, rawsize, rawoff = struct.unpack_from(
                    "<IIII", data, secoff + i * 40 + 8)
                if vaddr <= r < vaddr + max(vsize, rawsize):
                    return rawoff + (r - vaddr)
            return None

        off = rva2off(rva)
        end = data.find(b"\x00", off)
        fwd = data[off:end].decode("ascii", "replace")
        if "." not in fwd:
            raise BridgeError(f"forwarder cozulemedi: {fwd}")
        dll_part, func_part = fwd.split(".", 1)
        target = dll_part if dll_part.lower().endswith(".dll") else dll_part + ".dll"
        import os
        target_path = os.path.join(os.path.dirname(dll_path), target)
        if not os.path.exists(target_path):
            raise BridgeError(f"forwarder hedefi yok: {target_path}")
        return resolve_export(target_path, func_part, _depth + 1)
    return dll_path, rva


def kernel32_api_addresses(kernel32_base, module_base_lookup=None):
    """32-bit kernel32'de API adreslerini dondurur (forwarder'lar cozulur).

    module_base_lookup: dll adi -> hedef surecteki taban (varsa).
    """
    import os
    syswow = r"C:\Windows\SysWOW64"
    out = {}
    for name in KERNEL32_FUNCS:
        target_dll, rva = resolve_export(os.path.join(syswow, "kernel32.dll"), name)
        if module_base_lookup is not None:
            base = module_base_lookup(os.path.basename(target_dll))
        elif os.path.basename(target_dll).lower() == "kernel32.dll":
            base = kernel32_base
        else:
            base = kernel32_base  # varsayilan: ayni taban (S32 altinda paylasilir)
        out[name] = base + rva
    return out


def flatten_image(pe_bytes):
    """PE dosyasindan duz bellek duzenli goruntu uretir.

    Bolumler kendi RVA'larina yerlestirilir; boyut SizeOfImage'dir.
    Boylece hedefe TEK WriteProcessMemory ile yazilabilir.
    Donen: (image_bytes, nt_rva, reloc_rva, import_rva)
    """
    machine, size_image, size_headers, sections, import_rva, reloc_rva, nt = \
        mm.parse_pe(pe_bytes)
    image = bytearray(size_image)
    image[0:size_headers] = pe_bytes[0:size_headers]
    for vaddr, vsize, rawoff, rawsize in sections:
        if rawsize == 0:
            continue
        chunk = pe_bytes[rawoff:rawoff + rawsize]
        end = min(vaddr + len(chunk), size_image)
        image[vaddr:end] = chunk[:end - vaddr]
    return bytes(image), nt, reloc_rva, import_rva


class WorkerLayout:
    """Atas surecteki tek allocation'in duzeni (worker kodundan goreli).

    [worker][0x1000 bosluk][calisma alani 0x400][432B stub][goruntu]
      worker   : +0x0000
      calisma  : +0x1000
      stub     : +0x2000
      goruntu  : +0x3000
    Worker kendi adresini call/pop ile bulur; tum adresler bu tabana
    goreli hesaplanir (konumdan bagimsiz).
    """

    WORKER_OFF = 0x0000
    SCRATCH_OFF = 0x1000
    SCRATCH_SIZE = 0x400
    STUB_OFF = 0x2000
    IMAGE_OFF = 0x3000

    SCRATCH_H = 0x00         # hProcess (KO)
    SCRATCH_REMOTE = 0x04    # uzak goruntu tabani
    SCRATCH_WPAGE = 0x08     # uzak calisma sayfasi
    SCRATCH_WRITTEN = 0x0C   # yazilan bayt sayaci
    SCRATCH_CTX = 0x10       # 24B baglam
    SCRATCH_WRITTEN2 = 0x40
    SCRATCH_KOPID = 0x50     # bulunan KO pid
    SCRATCH_ENTRY = 0x80     # PROCESSENTRY32 tamponu (0x22C bayt)
    SCRATCH_SNAP = 0x2C0     # snapshot taniticisi

# 32-bit PROCESSENTRY32 boyutu: 9 DWORD + 260 WCHAR = 556 = 0x22C
PROCESSENTRY32_SIZE = 0x22C


def build_worker(ko_pid, image_size, nt_rva, reloc_rva, import_rva, api,
                 find_by_name=True, probe_only=False, wait_pid=True):
    """Atas surec icinde calisacak worker shellcode'unu uretir.

    Konumdan bagimsiz: worker kendi adresini call/pop ile bulur ve
    calisma alani/stub/goruntu adreslerini bundan turetir.
    ko_pid: biliniyorsa kullanilir; find_by_name=True ise worker kendisi
    "knightonline.exe" surecini arar (atas KO'dan once dogmus olabilir).
    probe_only=True: yalnizca koruma testi - KO'ya isaret yazar.
    """
    a = x86_asm.Asm()

    def addr_of(off):
        """off: worker kodunun basindan itibaren ofset (ebx'ye gore)."""
        return off - 5

    # ebx = kod baslangici + 5  (call $+5 ; pop ebx); ebx API cagrilarinda
    # korunur (callee-saved) -> tum adresler ebx'ye gore goreli.
    a.call_next_pop("ebx")
    BASE_REG = "ebx"
    # istack tabanini sakla (hata ayiklama/cikis icin)
    a.mov_mem_reg_base(BASE_REG, addr_of(WorkerLayout.SCRATCH_OFF) + 0x3C, "esp")

    # Sabit ofsetleri kaydet (worker+off)
    SCRATCH = addr_of(WorkerLayout.SCRATCH_OFF)
    STUB = addr_of(WorkerLayout.STUB_OFF)
    IMAGE = addr_of(WorkerLayout.IMAGE_OFF)

    def sc(off):
        """calisma alani ofseti (mutlak adres olarak)"""
        return SCRATCH + off

    def mov_h(reg="eax"):
        a.mov_reg_mem_base(reg, BASE_REG, sc(WorkerLayout.SCRATCH_H))

    if find_by_name:
        # KO pid'ini bellekten oku (Python tarafindan yazilir).
        # Worker API taramasi yapmaz: surec listesi API'leri shellcode
        # icinde guvenilir degil; pid'i disaridan (izleyici) yaziyoruz.
        if wait_pid:
            a.mov_mem_imm_base(BASE_REG, sc(WorkerLayout.SCRATCH_KOPID), 0)
            a.label("wait_pid")
            a.mov_reg_mem_base("eax", BASE_REG, sc(WorkerLayout.SCRATCH_KOPID))
            a.test_reg_reg("eax")
            a.jcc_rel("nz", "found")
            a.push_imm(100)
            a.call_abs(api["Sleep"])
            a.jmp_rel("wait_pid")
        a.label("found")

    # 1) h = OpenProcess(KO_pid, ALL_ACCESS, 0)  (yeniden denemeli)
    a.mov_mem_imm_base(BASE_REG, sc(WorkerLayout.SCRATCH_H), 0)
    a.mov_reg_imm("ecx", 120)
    a.label("open_loop")
    a.push_imm(0)
    a.push_imm(0x1FFFFF)
    a.mov_reg_mem_base("eax", BASE_REG, sc(WorkerLayout.SCRATCH_KOPID))
    a.push_reg("eax")
    a.call_abs(api["OpenProcess"])
    a.test_reg_reg("eax")
    a.jcc_rel("nz", "open_ok")
    a.push_imm(250)
    a.call_abs(api["Sleep"])
    a.sub_reg_imm("ecx", 1)
    a.jcc_rel("nz", "open_loop")
    a.xor_reg_reg("eax", "eax")
    a.ret()
    a.label("open_ok")
    a.mov_mem_reg_base(BASE_REG, sc(WorkerLayout.SCRATCH_H), "eax")

    if probe_only:
        # koruma testi: KO'da kucuk bir blok ayir ve isaret yaz
        a.push_imm(0x40)
        a.push_imm(0x3000)
        a.push_imm(0x1000)
        a.push_imm(0)
        mov_h()
        a.push_reg("eax")
        a.call_abs(api["VirtualAllocEx"])
        a.mov_mem_reg_base(BASE_REG, sc(WorkerLayout.SCRATCH_REMOTE), "eax")
        # izleme: hedefin 0x1000 adresine adim sayaci yaz
        a.mov_mem_imm_base(BASE_REG, sc(WorkerLayout.SCRATCH_CTX), 0x4552504F)
        a.mov_mem_imm_base(BASE_REG, sc(WorkerLayout.SCRATCH_CTX + 4), 0x00000045)
        a.push_addr_base(BASE_REG, sc(WorkerLayout.SCRATCH_WRITTEN2))
        a.push_imm(5)
        a.push_addr_base(BASE_REG, sc(WorkerLayout.SCRATCH_CTX))
        a.mov_reg_mem_base("eax", BASE_REG, sc(WorkerLayout.SCRATCH_REMOTE))
        a.push_reg("eax")
        mov_h()
        a.push_reg("eax")
        a.call_abs(api["WriteProcessMemory"])
        a.xor_reg_reg("eax", "eax")
        a.ret()

    # 2) remote = VirtualAllocEx(h, 0, image_size, MEM_COMMIT|MEM_RESERVE, RWX)
    a.push_imm(0x40)
    a.push_imm(0x3000)
    a.push_imm(image_size)
    a.push_imm(0)
    mov_h()
    a.push_reg("eax")
    a.call_abs(api["VirtualAllocEx"])
    a.mov_mem_reg_base(BASE_REG, sc(WorkerLayout.SCRATCH_REMOTE), "eax")

    # 3) WriteProcessMemory(h, remote, IMAGE, image_size, &written)
    a.push_addr_base(BASE_REG, sc(WorkerLayout.SCRATCH_WRITTEN))
    a.push_imm(image_size)
    a.push_imm(IMAGE)
    a.mov_reg_mem_base("eax", BASE_REG, sc(WorkerLayout.SCRATCH_REMOTE))
    a.push_reg("eax")
    mov_h()
    a.push_reg("eax")
    a.call_abs(api["WriteProcessMemory"])

    # 4) wpage = VirtualAllocEx(h, 0, 0x1000, ..., RWX)
    a.push_imm(0x40)
    a.push_imm(0x3000)
    a.push_imm(0x1000)
    a.push_imm(0)
    mov_h()
    a.push_reg("eax")
    a.call_abs(api["VirtualAllocEx"])
    a.mov_mem_reg_base(BASE_REG, sc(WorkerLayout.SCRATCH_WPAGE), "eax")

    # 5) 24B ctx kur
    a.mov_reg_mem_base("eax", BASE_REG, sc(WorkerLayout.SCRATCH_REMOTE))
    a.mov_mem_reg_base(BASE_REG, sc(WorkerLayout.SCRATCH_CTX + 0), "eax")          # base
    a.mov_reg_reg("ecx", "eax")
    a.add_reg_imm("ecx", nt_rva)
    a.mov_mem_reg_base(BASE_REG, sc(WorkerLayout.SCRATCH_CTX + 4), "ecx")
    a.mov_reg_reg("ecx", "eax")
    a.add_reg_imm("ecx", reloc_rva)
    a.mov_mem_reg_base(BASE_REG, sc(WorkerLayout.SCRATCH_CTX + 8), "ecx")
    a.mov_reg_reg("ecx", "eax")
    a.add_reg_imm("ecx", import_rva)
    a.mov_mem_reg_base(BASE_REG, sc(WorkerLayout.SCRATCH_CTX + 12), "ecx")
    a.mov_mem_imm_base(BASE_REG, sc(WorkerLayout.SCRATCH_CTX + 16), api["LoadLibraryA"])
    a.mov_mem_imm_base(BASE_REG, sc(WorkerLayout.SCRATCH_CTX + 20), api["GetProcAddress"])

    # 6) ctx'yi uzak calisma sayfasina yaz
    a.push_addr_base(BASE_REG, sc(WorkerLayout.SCRATCH_WRITTEN2))
    a.push_imm(CTX_SIZE)
    a.push_addr_base(BASE_REG, sc(WorkerLayout.SCRATCH_CTX))
    a.mov_reg_mem_base("eax", BASE_REG, sc(WorkerLayout.SCRATCH_WPAGE))
    a.push_reg("eax")
    mov_h()
    a.push_reg("eax")
    a.call_abs(api["WriteProcessMemory"])

    # 7) 432B stub'i uzak calisma sayfasinin +0x18 adresine yaz
    a.push_addr_base(BASE_REG, sc(WorkerLayout.SCRATCH_WRITTEN2))
    a.push_imm(STUB_SIZE)
    a.push_imm(STUB)
    a.mov_reg_mem_base("eax", BASE_REG, sc(WorkerLayout.SCRATCH_WPAGE))
    a.add_reg_imm("eax", 0x18)
    a.push_reg("eax")
    mov_h()
    a.push_reg("eax")
    a.call_abs(api["WriteProcessMemory"])

    # 8) CreateRemoteThread(h, NULL, 0, wpage+0x18, wpage, 0, NULL)
    a.push_imm(0)
    a.push_imm(0)
    a.mov_reg_mem_base("eax", BASE_REG, sc(WorkerLayout.SCRATCH_WPAGE))
    a.push_reg("eax")
    a.mov_reg_mem_base("eax", BASE_REG, sc(WorkerLayout.SCRATCH_WPAGE))
    a.add_reg_imm("eax", 0x18)
    a.push_reg("eax")
    a.push_imm(0)
    a.push_imm(0)
    mov_h()
    a.push_reg("eax")
    a.call_abs(api["CreateRemoteThread"])

    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


def build_payload_for_ancestor(ancestor_pid, ko_pid, image_bytes,
                               kernel32_base, stub_bytes=None,
                               probe_only=False):
    """Atas surece yazilacak paketi hazirlar.

    Blok duzeni (WorkerLayout):
      +0x0000 worker kodu
      +0x1000 calisma alani
      +0x2000 432B stub
      +0x3000 duz bellek duzenli goruntu
    Donen: dict(base, worker_addr, scratch_abs, stub_addr, image_addr, blob)
    """
    api = kernel32_api_addresses(kernel32_base)
    if stub_bytes is None:
        stub_bytes = mm.MANUAL_MAP_STUB
    if probe_only:
        image, nt_rva, reloc_rva, import_rva = b"", 0, 0, 0
    else:
        image, nt_rva, reloc_rva, import_rva = flatten_image(image_bytes)

    worker = build_worker(
        ko_pid=ko_pid, image_size=len(image), nt_rva=nt_rva,
        reloc_rva=reloc_rva, import_rva=import_rva, api=api,
        probe_only=probe_only)

    total = (WorkerLayout.IMAGE_OFF + len(image) + 0xFFF) & ~0xFFF
    k = mm._kernel()
    h = k.OpenProcess(mm.PROCESS_ALL_ACCESS, False, ancestor_pid)
    if not h:
        raise BridgeError(f"OpenProcess(atas={ancestor_pid}) basarisiz: "
                          f"{mm.ctypes.get_last_error()}")
    try:
        base = k.VirtualAllocEx(h, None, total, mm.MEM_COMMIT | mm.MEM_RESERVE,
                                mm.PAGE_EXECUTE_READWRITE)
        if not base:
            raise BridgeError("atas surecte VirtualAllocEx basarisiz")
        blob = bytearray(total)
        blob[0:len(worker)] = worker
        stub_off = WorkerLayout.STUB_OFF
        blob[stub_off:stub_off + len(stub_bytes)] = stub_bytes
        img_off = WorkerLayout.IMAGE_OFF
        blob[img_off:img_off + len(image)] = image
        mm._write(k, h, base, bytes(blob))
        return {"base": base,
                "worker_addr": base + WorkerLayout.WORKER_OFF,
                "scratch_abs": base + WorkerLayout.SCRATCH_OFF,
                "stub_addr": base + stub_off,
                "image_addr": base + img_off,
                "blob": bytes(blob),
                "image_size": len(image)}
    finally:
        k.CloseHandle(h)


def publish_ko_pid(ancestor_pid, scratch_abs, ko_pid):
    """KO pid'ini atas surecin calisma alanina yazar.

    Worker, pid'i bellekten okur (API taramasi yapmaz).
    """
    k = mm._kernel()
    h = k.OpenProcess(mm.PROCESS_ALL_ACCESS, False, ancestor_pid)
    if not h:
        raise BridgeError(f"OpenProcess(atas={ancestor_pid}) basarisiz")
    try:
        mm._write(k, h, scratch_abs + WorkerLayout.SCRATCH_KOPID,
               struct.pack("<I", ko_pid & 0xFFFFFFFF))
        return True
    finally:
        k.CloseHandle(h)


def read_worker_state(ancestor_pid, scratch_abs):
    """Atas surecteki calisma alanini okur (sonuc tefisi)."""
    k = mm._kernel()
    h = k.OpenProcess(mm.PROCESS_ALL_ACCESS, False, ancestor_pid)
    if not h:
        return None
    try:
        raw = mm._read(k, h, scratch_abs, 0x60)
        if len(raw) < 0x20:
            return None
        vals = struct.unpack_from("<IIII", raw, 0)
        return {"h": vals[0], "remote": vals[1], "wpage": vals[2],
                "written": vals[3],
                "kopid": struct.unpack_from("<I", raw, WorkerLayout.SCRATCH_KOPID)[0]}
    finally:
        k.CloseHandle(h)


def resolve_export_rva(dll_name, func_name):
    """SysWOW64 DLL'indeki export RVA'sini cozer (forwarder dahil)."""
    import os
    dll_path = os.path.join(r"C:\Windows\SysWOW64", dll_name)
    target_dll, rva = resolve_export(dll_path, func_name)
    return target_dll, rva


def dll_api_addresses(dll_name, names, base):
    """SysWOW64 DLL'indeki API adreslerini dondurur (forwarder'lar cozulur).

    base: 32-bit surecte o DLL'in taban adresi.
    """
    import os
    syswow = r"C:\Windows\SysWOW64"
    out = {}
    for name in names:
        _target, rva = resolve_export(os.path.join(syswow, dll_name), name)
        out[name] = base + rva
    return out


def user32_api_addresses(user32_base):
    """32-bit user32'de API adresleri (EnableWindow/SendMessageW)."""
    return dll_api_addresses("user32.dll", ("EnableWindow", "SendMessageW"),
                             user32_base)


def kernel32_api_addresses(kernel32_base):
    """32-bit kernel32'de API adresleri (enjeksiyon + dosya + surec islemleri)."""
    return dll_api_addresses(
        "kernel32.dll",
        ("OpenProcess", "VirtualAllocEx", "WriteProcessMemory",
         "CreateRemoteThread", "VirtualAlloc", "CreateFileA", "WriteFile",
         "CloseHandle", "GetModuleHandleA", "Sleep", "GetTickCount",
         "CreateToolhelp32Snapshot", "Process32First", "Process32Next"),
        kernel32_base)


def build_click_shellcode(button_hwnd, api):
    """Butonu etkinlestirip BM_CLICK gonderen kucuk shellcode.

    Hedef surec (launcher) icinde calisir: EnableWindow(btn, TRUE) +
    SendMessageW(btn, BM_CLICK, 0, 0). Buton devre disi kaldiginda
    launcher'in 'start' tiklamasi islenmez; bu yuzden once etkinlestirilir.
    """
    a = x86_asm.Asm()
    # EnableWindow(hwnd, TRUE)
    a.push_imm(1)
    a.push_imm(button_hwnd)
    a.call_abs(api["EnableWindow"])
    # SendMessageW(hwnd, BM_CLICK, 0, 0)
    a.push_imm(0)
    a.push_imm(0)
    a.push_imm(0x00F5)
    a.push_imm(button_hwnd)
    a.call_abs(api["SendMessageW"])
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


def run_code_in_process(pid, code):
    """Verilen kodu hedef surecte ayri bir is parcaciginda calistirir."""
    k = mm._kernel()
    h = k.OpenProcess(mm.PROCESS_ALL_ACCESS, False, pid)
    if not h:
        raise BridgeError(f"OpenProcess({pid}) basarisiz: {ctypes.get_last_error()}")
    try:
        addr = k.VirtualAllocEx(h, None, 0x1000, mm.MEM_COMMIT | mm.MEM_RESERVE,
                                mm.PAGE_EXECUTE_READWRITE)
        if not addr:
            raise BridgeError("VirtualAllocEx basarisiz")
        try:
            mm._write(k, h, addr, code)
            tid = wintypes.DWORD(0)
            ht = k.CreateRemoteThread(h, None, 0, ctypes.c_void_p(addr),
                                      None, 0, ctypes.byref(tid))
            if not ht:
                raise BridgeError("CreateRemoteThread basarisiz")
            k.WaitForSingleObject(ht, 10000)
            k.CloseHandle(ht)
            return True
        finally:
            k.VirtualFreeEx(h, ctypes.c_void_p(addr), 0, 0x8000)
    finally:
        k.CloseHandle(h)


def build_bridge_shellcode(ko_pid, agent_addr, agent_size, api):
    """Kopru: KO'yu acar, ajani KO'ya yazar ve calistirir.

    Bu kod LAUNCHER'in icinde calisir; launcher KO'yu yaratan surec
    oldugu icin XIGNCODE korumasi yazma izni verir. Disaridan (bot
    surecinden) dogrudan yazma denemeleri reddedilir.
    """
    a = x86_asm.Asm()
    # OpenProcess(KO_pid, ALL_ACCESS, 0)
    a.push_imm(0)
    a.push_imm(0x1FFFFF)
    a.push_imm(ko_pid)
    a.call_abs(api["OpenProcess"])
    a.test_reg_reg("eax")
    a.jcc_rel("nz", "have_handle")
    a.xor_reg_reg("eax", "eax")
    a.ret()
    a.label("have_handle")
    a.mov_reg_reg("ebx", "eax")       # hProcess (ebx: API'lar korur)

    # remote = VirtualAllocEx(h, 0, agent_size, MEM_COMMIT|MEM_RESERVE, RWX)
    a.push_imm(0x40)
    a.push_imm(0x3000)
    a.push_imm(agent_size)
    a.push_imm(0)
    a.push_reg("ebx")
    a.call_abs(api["VirtualAllocEx"])
    a.test_reg_reg("eax")
    a.jcc_rel("nz", "have_remote")
    a.xor_reg_reg("eax", "eax")
    a.ret()
    a.label("have_remote")
    a.mov_reg_reg("esi", "eax")       # remote

    # WriteProcessMemory(h, remote, agent_addr, agent_size, &written)
    a.push_imm(0)                    # &written (yazma sayaci gerekmiyor)
    a.push_imm(agent_size)
    a.push_imm(agent_addr)
    a.push_reg("esi")
    a.push_reg("ebx")
    a.call_abs(api["WriteProcessMemory"])

    # CreateRemoteThread(h, NULL, 0, remote, 0, 0, NULL)
    a.push_imm(0)
    a.push_imm(0)
    a.push_reg("esi")
    a.push_imm(0)
    a.push_imm(0)
    a.push_reg("ebx")
    a.call_abs(api["CreateRemoteThread"])

    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


BRIDGE_ENTRY_OFF = 0x400      # PROCESSENTRY32 tamponu (launcher belleginde)
BRIDGE_AGENT_OFF = 0x800      # ajan kodu (launcher belleginde)


def build_bridge_shellcode(api, agent_size):
    """Kopru: launcher'in icinde KO'yu bulur ve ajani KO'ya yazar.

    Launcher, KO'yu yarattiktan sonra birkac saniye icinde kapanir;
    bu yuzden kopru launcher *baslar baslamaz* enjekte edilir ve
    surec listesini tarayarak KO'yu kendisi bulur.

    Blok duzeni (launcher belleginde):
      +0x0000  kopru kodu
      +0x0400  PROCESSENTRY32 tamponu (0x200 bayt)
      +0x0800  ajan kodu
    """
    a = x86_asm.Asm()
    a.call_next_pop("ebx")          # ebx = kod baslangici + 5
    entry_off = BRIDGE_ENTRY_OFF - 5
    agent_off = BRIDGE_AGENT_OFF - 5

    a.label("find_loop")
    # CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS=2, 0)
    a.push_imm(0)
    a.push_imm(2)
    a.call_abs(api["CreateToolhelp32Snapshot"])
    a.mov_reg_reg("esi", "eax")       # snapshot taniticisi
    # entry.dwSize = 0x128
    a.lea_reg_base("edi", "ebx", entry_off)
    a.mov_mem_imm_base("ebx", entry_off, 0x128)
    # Process32First(snap, &entry)
    a.lea_reg_base("eax", "ebx", entry_off)
    a.push_reg("eax")
    a.push_reg("esi")
    a.call_abs(api["Process32First"])

    a.label("scan_loop")
    # isim eslesmesi: entry.szExeFile (offset 0x24) "knight" ile karsilastir
    for off, expect in ((0x24, 0x006E006B), (0x28, 0x00670069),
                        (0x2C, 0x00740068), (0x30, 0x006E006F)):
        a.lea_reg_base("eax", "ebx", entry_off + off)
        a.mov_reg_mem_base("eax", "ebx", entry_off + off)
        a.or_reg_imm("eax", 0x00200020)      # kucuk harf
        a.cmp_reg_imm("eax", expect)
        a.jcc_rel("nz", "scan_next")
    # eslesti: pid = entry.th32ProcessID (offset 8)
    a.mov_reg_mem_base("eax", "ebx", entry_off + 8)
    a.mov_reg_reg("edi", "eax")               # pid
    a.jmp_rel("got_pid")

    a.label("scan_next")
    a.lea_reg_base("eax", "ebx", entry_off)
    a.push_reg("eax")
    a.push_reg("esi")
    a.call_abs(api["Process32Next"])
    a.test_reg_reg("eax")
    a.jcc_rel("nz", "scan_loop")

    # bulunamadi: snapshot'i kapat, kisa uyu, tekrar dene
    a.push_reg("esi")
    a.call_abs(api["CloseHandle"])
    a.push_imm(50)
    a.call_abs(api["Sleep"])
    a.jmp_rel("find_loop")

    a.label("got_pid")
    # h = OpenProcess(pid, ALL_ACCESS, 0)
    a.push_imm(0)
    a.push_imm(0x1FFFFF)
    a.push_reg("edi")
    a.call_abs(api["OpenProcess"])
    a.test_reg_reg("eax")
    a.jcc_rel("nz", "have_handle")
    a.push_imm(50)
    a.call_abs(api["Sleep"])
    a.jmp_rel("find_loop")
    a.label("have_handle")
    a.mov_reg_reg("esi", "eax")        # hProcess (esi: snapshot artik gerekmiyor)
                                        # (ebx PIC tabani olarak korunur!)

    # remote = VirtualAllocEx(h, 0, agent_size, MEM_COMMIT|MEM_RESERVE, RWX)
    a.push_imm(0x40)
    a.push_imm(0x3000)
    a.push_imm(agent_size)
    a.push_imm(0)
    a.push_reg("esi")
    a.call_abs(api["VirtualAllocEx"])
    a.test_reg_reg("eax")
    a.jcc_rel("nz", "have_remote")
    a.xor_reg_reg("eax", "eax")
    a.ret()
    a.label("have_remote")
    a.mov_reg_reg("edi", "eax")        # remote (edi: pid artik gerekmiyor)

    # WriteProcessMemory(h, remote, agent, agent_size, 0)
    a.push_imm(0)
    a.push_imm(agent_size)
    a.lea_reg_base("eax", "ebx", agent_off)
    a.push_reg("eax")
    a.push_reg("edi")
    a.push_reg("esi")
    a.call_abs(api["WriteProcessMemory"])

    # CreateRemoteThread(h, 0, 0, remote, 0, 0, 0)
    a.push_imm(0)
    a.push_imm(0)
    a.push_reg("edi")
    a.push_imm(0)
    a.push_imm(0)
    a.push_reg("esi")
    a.call_abs(api["CreateRemoteThread"])
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


def build_bridge_blob(api, agent_code):
    """Kopru + ajan blogu (launcher bellegine yazilacak tek blok)."""
    code = build_bridge_shellcode(api, len(agent_code))
    blob = bytearray(BRIDGE_AGENT_OFF + len(agent_code))
    blob[0:len(code)] = code
    blob[BRIDGE_AGENT_OFF:BRIDGE_AGENT_OFF + len(agent_code)] = agent_code
    return bytes(blob)


def build_dump_agent(src_addr, size, path_str, api):
    """KO icinde calisan ajan: belirtilen bellek araligini dosyaya yazar.

    Dosya yolu ajan blogunun sonunda saklanir; ajan kendi adresine
    (ebx) gore olan konumdan yolu bulur (konumdan bagimsiz).
    Doner: (code_bytes, path_offset)
    """
    path_bytes = path_str.encode("ascii") + b"\x00"

    def build(path_off):
        a = x86_asm.Asm()
        a.call_next_pop("ebx")          # ebx = ajan baslangic + 5
        # CreateFileA(path, GENERIC_WRITE, SHARE_RW, NULL, OPEN_ALWAYS,
        #             FILE_ATTRIBUTE_NORMAL, NULL)
        a.push_imm(0)
        a.push_imm(0x80)
        a.push_imm(4)
        a.push_imm(0)
        a.push_imm(3)
        a.push_imm(0x40000000)
        a.lea_reg_base("eax", "ebx", path_off - 5)
        a.push_reg("eax")
        a.call_abs(api["CreateFileA"])
        a.test_reg_reg("eax")
        a.jcc_rel("nz", "have_file")
        a.xor_reg_reg("eax", "eax")
        a.ret()
        a.label("have_file")
        a.mov_reg_reg("edi", "eax")
        a.label("write_loop")
        # WriteFile(h, src, size, &written, NULL)
        a.push_imm(0)
        a.push_imm(0)
        a.push_imm(size)
        a.push_imm(src_addr)
        a.push_reg("edi")
        a.call_abs(api["WriteFile"])
        # Sleep(2000) -> tekrar yaz (karakter girisi sonrasi durumu da yakala)
        a.push_imm(2000)
        a.call_abs(api["Sleep"])
        a.jmp_rel("write_loop")
        a.label("never")
        a.xor_reg_reg("eax", "eax")
        a.ret()
        return a.link()

    code = build(0)
    path_off = len(code)          # yol, kodun hemen ardinda
    code = build(path_off)
    return code + path_bytes, path_off


def run_code_at(pid, addr, timeout_ms=10000):
    """Hedef surecte ZATEN yazili olan bir adresteki kodu calistirir."""
    k = mm._kernel()
    h = k.OpenProcess(mm.PROCESS_ALL_ACCESS, False, pid)
    if not h:
        raise BridgeError(f"OpenProcess({pid}) basarisiz: {ctypes.get_last_error()}")
    try:
        tid = wintypes.DWORD(0)
        ht = k.CreateRemoteThread(h, None, 0, ctypes.c_void_p(addr), None, 0,
                                 ctypes.byref(tid))
        if not ht:
            raise BridgeError(f"CreateRemoteThread basarisiz: "
                              f"{ctypes.get_last_error()}")
        k.WaitForSingleObject(ht, timeout_ms)
        k.CloseHandle(ht)
        return True
    finally:
        k.CloseHandle(h)


def start_worker_in_ancestor(ancestor_pid, worker_addr):
    """Atas surecte worker shellcode'unu bir is parcaciginda calistirir."""
    k = mm._kernel()
    h = k.OpenProcess(mm.PROCESS_ALL_ACCESS, False, ancestor_pid)
    if not h:
        raise BridgeError(f"OpenProcess(atas={ancestor_pid}) basarisiz")
    try:
        tid = wintypes.DWORD(0)
        ht = k.CreateRemoteThread(h, None, 0, ctypes.c_void_p(worker_addr),
                                  None, 0, ctypes.byref(tid))
        if not ht:
            raise BridgeError(f"CreateRemoteThread basarisiz: "
                              f"{ctypes.get_last_error()}")
        k.WaitForSingleObject(ht, 20000)
        k.CloseHandle(ht)
        return True
    finally:
        k.CloseHandle(h)
