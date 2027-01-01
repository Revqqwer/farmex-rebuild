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
import time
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


def dll_api_addresses(dll_name, names, bases):
    """SysWOW64 DLL'indeki API adreslerini dondurur (forwarder'lar cozulur).

    bases: {dll_adi: 32-bit surecteki taban}. Forwarder'lar farkli bir
    DLL'e isaret edebilir (orn. kernel32!GetModuleHandleA ->
    kernelbase!GetModuleHandleA); bu durumda hedef DLL'in tabani
    kullanilmalidir, aksi halde adres yanlis olur.
    """
    import os
    syswow = r"C:\Windows\SysWOW64"
    out = {}
    for name in names:
        target, rva = resolve_export(os.path.join(syswow, dll_name), name)
        tname = os.path.basename(target).lower()
        base = bases.get(tname)
        if base is None:
            base = bases.get(dll_name.lower())
        if base is None:
            raise BridgeError(f"modul tabani bilinmiyor: {tname}")
        out[name] = base + rva
    return out


def module_bases_32(module_names, ref_pid=None):
    """32-bit sistem DLL'lerinin tabanlarini toplar (referans WOW64 surec).

    Doner: {'kernel32.dll': base, 'kernelbase.dll': base, ...}
    """
    import subprocess as sp
    if ref_pid is None:
        ref = sp.Popen([r"C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe",
                        "-NoProfile", "-Command", "Start-Sleep -Seconds 15"],
                       stdout=sp.DEVNULL, stderr=sp.DEVNULL)
        time.sleep(1.5)
        ref_pid = ref.pid
        try:
            return _collect_bases(module_names, ref_pid)
        finally:
            ref.terminate()
            ref.wait(timeout=5)
    return _collect_bases(module_names, ref_pid)


def _collect_bases(module_names, pid):
    k = mm._kernel()
    out = {}
    for name in module_names:
        try:
            out[name.lower()] = mm.remote_module_base(k, pid, name)
        except Exception:
            pass
    return out


def user32_api_addresses(bases):
    """32-bit user32'de API adresleri (EnableWindow/SendMessageW)."""
    return dll_api_addresses("user32.dll", ("EnableWindow", "SendMessageW"),
                             bases)


def kernel32_api_addresses(bases):
    """32-bit kernel32'de API adresleri (enjeksiyon + dosya + surec islemleri)."""
    return dll_api_addresses(
        "kernel32.dll",
        ("OpenProcess", "VirtualAllocEx", "WriteProcessMemory",
         "CreateRemoteThread", "VirtualAlloc", "CreateFileA", "WriteFile",
         "CloseHandle", "GetModuleHandleA", "Sleep", "GetTickCount",
         "CreateToolhelp32Snapshot", "Process32First", "Process32Next",
         "Process32FirstW", "Process32NextW", "ReadProcessMemory",
         "SetFilePointer", "GetLastError", "ReadFile"),
        bases)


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


def build_hang_stub(api):
    """ExitProcess/TerminateProcess IAT kancasi icin sonsuz uyku dongusu.

    Launcher, KO'yu yarattiktan hemen sonra ExitProcess cagirip kapanir;
    bu da kopru is parcacigini oldurur. IAT girdisini bu stub'a
    yonlendirince cikis cagrisi hic donmez -> surec (ve kopru) yasar.
    """
    a = x86_asm.Asm()
    a.label("hang_loop")
    a.push_imm(-1)                          # INFINITE
    a.call_abs(api["Sleep"])
    a.jmp_rel("hang_loop")
    return a.link()


def _read_cstr_remote(k, h, addr, max_len=128):
    raw = mm._read(k, h, addr, max_len)
    return raw.split(b"\x00", 1)[0].decode("ascii", "replace")


def patch_remote_iat(k, pid, module_name, names, stub_addr,
                     dll_filter="kernel32.dll"):
    """Hedef surecte bir modulun IAT girdilerini stub_addr'e yonlendirir.

    Doner: [(dll, isim, slot_adresi, eski_deger), ...]
    Sayfa korumasi VirtualProtectEx ile gecici olarak acilir.
    """
    vp = ctypes.WinDLL("kernel32", use_last_error=True)
    vp.VirtualProtectEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p,
                                    ctypes.c_size_t, wintypes.DWORD,
                                    ctypes.POINTER(wintypes.DWORD)]
    vp.VirtualProtectEx.restype = wintypes.BOOL
    h = k.OpenProcess(mm.PROCESS_ALL_ACCESS, False, pid)
    if not h:
        raise BridgeError(f"OpenProcess({pid}) basarisiz")
    try:
        base = mm.remote_module_base(k, pid, module_name)
        hdr = mm._read(k, h, base, 0x400)
        e_lfanew = struct.unpack_from("<I", hdr, 0x3C)[0]
        opt = e_lfanew + 24
        imp_rva = struct.unpack_from("<I", hdr, opt + 104)[0]
        if not imp_rva:
            return []
        patched = []
        for i in range(256):
            desc = mm._read(k, h, base + imp_rva + i * 20, 20)
            oft, _ts, _fwd, name_rva, ft = struct.unpack("<IIIII", desc)
            if name_rva == 0 and ft == 0:
                break
            dll = _read_cstr_remote(k, h, base + name_rva)
            if dll.lower() != dll_filter.lower():
                continue
            thunk_rva = oft or ft
            for j in range(1024):
                val = struct.unpack(
                    "<I", mm._read(k, h, base + thunk_rva + j * 4, 4))[0]
                if val == 0:
                    break
                if val & 0x80000000:
                    continue                       # ordinal import
                fn = _read_cstr_remote(k, h, base + val + 2)
                if fn not in names:
                    continue
                slot = base + ft + j * 4
                old = struct.unpack("<I", mm._read(k, h, slot, 4))[0]
                o = wintypes.DWORD(0)
                if not vp.VirtualProtectEx(h, ctypes.c_void_p(slot), 4, 0x04,
                                           ctypes.byref(o)):
                    raise BridgeError(
                        f"VirtualProtectEx basarisiz: {ctypes.get_last_error()}")
                try:
                    mm._write(k, h, slot,
                              struct.pack("<I", stub_addr & 0xFFFFFFFF))
                finally:
                    vp.VirtualProtectEx(h, ctypes.c_void_p(slot), 4, o.value,
                                        ctypes.byref(o))
                patched.append((dll, fn, slot, old))
        return patched
    finally:
        k.CloseHandle(h)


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


# Blok duzeni sabitleri. ONEMLI: kopru KODU bu alanlara yaklasmamali
# (kod ~0x3F0 bayt olabiliyor; onceki 0x300'luk pid yuvasi kodla cakisip
# pid yaziminin kopru komutlarini bozmasina yol acti).
BRIDGE_PID_OFF = 0x1000       # KO pid yuvasi (launcher belleginde)
BRIDGE_ENTRY_OFF = 0x1100     # PROCESSENTRY32 tamponu (0x22C)
BRIDGE_RESULT_OFF = 0x1400    # koprunun yazdigi sonuc yuvasi (okunur)
BRIDGE_AGENT_OFF = 0x2000     # ajan kodu (launcher belleginde)
# Istege bagli asama izleme (trace) alanlari:
BRIDGE_TRACE_PATH_OFF = 0x3000
BRIDGE_TRACE_BUF_OFF = 0x3100
BRIDGE_TRACE_WRITTEN_OFF = 0x3108
BRIDGE_TRACE_H_OFF = 0x310C

# Asama numaralari (trace dosyasina 4 baytlik dword olarak yazilir)
TRACE_START = 1
TRACE_FOUND = 2
TRACE_OPEN_OK = 3
TRACE_ALLOC_OK = 4
TRACE_WPM_OK = 5
TRACE_THREAD_OK = 6


def build_bridge_shellcode(api, agent_size, trace=False):
    """Kopru: launcher'in icinde bekler, KO pid'i yazilinca ajani enjekte eder.

    Launcher, KO'yu CREATE_SUSPENDED ile kendisi yaratir; yani launcher
    KO'nun YARATICISIDIR ve XIGNCODE korumasinin launcher'in KO'ya
    yazmasina izin vermesi beklenir.

    trace=True: asama numaralari BRIDGE_TRACE_PATH_OFF'taki dosyaya
    yazilir (kopru nerede durdu gorunur; build_bridge_blob yolu koyar).

    Blok duzeni (launcher belleginde):
      +0x1000  KO pid yuvasi (4 bayt, Python yazar)
      +0x1100  PROCESSENTRY32 tamponu
      +0x1400  sonuc yuvasi
      +0x2000  ajan kodu
      +0x3000  (trace) yol dizesi / +0x3100 tampon / +0x3108 written / +0x310C tutamak
    """
    a = x86_asm.Asm()
    a.call_next_pop("ebx")          # ebx = kod baslangici + 5
    pid_off = BRIDGE_PID_OFF - 5
    agent_off = BRIDGE_AGENT_OFF - 5
    entry_off = BRIDGE_ENTRY_OFF - 5

    if trace:
        # izleme dosyasini ac (hata olursa tutamak 0 kalir, WriteFile zararsiz)
        a.push_imm(0)
        a.push_imm(0x80)
        a.push_imm(4)
        a.push_imm(0)
        a.push_imm(3)
        a.push_imm(0x40000000)
        a.lea_reg_base("eax", "ebx", BRIDGE_TRACE_PATH_OFF - 5)
        a.push_reg("eax")
        a.call_abs(api["CreateFileA"])
        a.mov_mem_reg_base("ebx", BRIDGE_TRACE_H_OFF - 5, "eax")

    def trace_stage(stage, value_reg=None):
        """Izlemeye 8 bayt yazar: [asama][deger]. value_reg verilmezse 0."""
        if not trace:
            return
        a.mov_mem_imm_base("ebx", BRIDGE_TRACE_BUF_OFF - 5, stage)
        if value_reg:
            a.mov_mem_reg_base("ebx", BRIDGE_TRACE_BUF_OFF + 4 - 5, value_reg)
        else:
            a.mov_mem_imm_base("ebx", BRIDGE_TRACE_BUF_OFF + 4 - 5, 0)
        a.lea_reg_base("ecx", "ebx", BRIDGE_TRACE_BUF_OFF - 5)
        a.push_imm(0)
        a.lea_reg_base("eax", "ebx", BRIDGE_TRACE_WRITTEN_OFF - 5)
        a.push_reg("eax")
        a.push_imm(8)
        a.push_reg("ecx")
        a.mov_reg_mem_base("eax", "ebx", BRIDGE_TRACE_H_OFF - 5)
        a.push_reg("eax")
        a.call_abs(api["WriteFile"])

    def trace_err(tag):
        """Basarisiz bir API cagrisinin hatasini izlemeye yazar.

        Kayit: [0x100 | tag][GetLastError()]
        """
        if not trace:
            return
        a.call_abs(api["GetLastError"])
        a.mov_reg_reg("edx", "eax")
        trace_stage(0x100 | tag, "edx")

    trace_stage(TRACE_START)

    a.label("wait_pid")
    # 1) Python'in yazdigi pid varsa onu kullan
    a.mov_reg_mem_base("eax", "ebx", pid_off)
    a.mov_mem_reg_base("ebx", BRIDGE_RESULT_OFF - 5, "eax")
    a.test_reg_reg("eax")
    a.jcc_rel("nz", "got_pid")
    # 2) yoksa kendi bul: surec listesinde "knightonline.exe" ara
    a.label("find_loop")
    a.push_imm(0)                        # th32ProcessID
    a.push_imm(2)                        # TH32CS_SNAPPROCESS
    a.call_abs(api["CreateToolhelp32Snapshot"])
    a.mov_reg_reg("esi", "eax")
    a.mov_mem_reg_base("ebx", BRIDGE_RESULT_OFF - 5 + 20, "eax")  # snapshot
    a.lea_reg_base("edi", "ebx", entry_off)
    a.mov_mem_imm_base("ebx", entry_off, PROCESSENTRY32_SIZE)   # entry.dwSize
    a.lea_reg_base("eax", "ebx", entry_off)
    a.push_reg("eax")
    a.push_reg("esi")
    # W surumu sart: ANSI Process32First szExeFile'i CHAR[260] doldurur;
    # asagidaki UTF-16LE DWORD karsilastirmasi yalnizca W ile eslesir.
    a.call_abs(api["Process32FirstW"])
    a.mov_mem_reg_base("ebx", BRIDGE_RESULT_OFF - 5 + 24, "eax")  # First sonucu
    a.label("scan_loop")
    for off, expect in ((0x24, 0x006E006B), (0x28, 0x00670069),
                        (0x2C, 0x00740068), (0x30, 0x006E006F)):
        a.mov_reg_mem_base("eax", "ebx", entry_off + off)
        a.or_reg_imm("eax", 0x00200020)          # kucuk harf
        a.cmp_reg_imm("eax", expect)
        a.jcc_rel("nz", "scan_next")
    a.mov_reg_mem_base("eax", "ebx", entry_off + 8)   # th32ProcessID
    a.mov_reg_reg("edi", "eax")                       # edi = pid
    a.jmp_rel("have_pid")
    a.label("scan_next")
    a.lea_reg_base("eax", "ebx", entry_off)
    a.push_reg("eax")
    a.push_reg("esi")
    a.call_abs(api["Process32NextW"])
    a.test_reg_reg("eax")
    a.jcc_rel("nz", "scan_loop")
    a.push_reg("esi")
    a.call_abs(api["CloseHandle"])
    a.push_imm(30)
    a.call_abs(api["Sleep"])
    # wait_pid'e don: pid yuvasini YENIDEN kontrol et (Python gec yazmis
    # olabilir), sonra taramayi surdur. find_loop'a donmek yuvayi bir daha
    # okumazdi -> gec yazilan pid kaybolurdu.
    a.jmp_rel("wait_pid")

    a.label("got_pid")
    # Yuva yolu: Python'in yazdigi pid'i oku. (Tarama yolu edi ile
    # dogrudan have_pid'e atlar; yuvayi yeniden okuyup bulunan pid'i
    # EZMEMELI - onceki hata buydu.)
    a.mov_reg_mem_base("eax", "ebx", pid_off)     # pid'i oku
    a.mov_reg_reg("edi", "eax")                   # edi = pid
    a.label("have_pid")
    trace_stage(TRACE_FOUND, "edi")
    # OpenProcess(dwDesiredAccess, bInheritHandle, dwProcessId)
    # stdcall: parametreler ters sirada push edilir (son push = ilk parametre)
    a.mov_mem_reg_base("ebx", BRIDGE_RESULT_OFF - 5, "edi")  # bulunan pid (teshis)
    a.push_reg("edi")          # dwProcessId
    a.push_imm(0)              # bInheritHandle
    a.push_imm(0x1FFFFF)       # dwDesiredAccess
    a.call_abs(api["OpenProcess"])
    a.mov_mem_reg_base("ebx", BRIDGE_RESULT_OFF - 5 + 12, "eax")  # hProcess
    a.test_reg_reg("eax")
    a.jcc_rel("nz", "have_handle")
    trace_err(1)                  # OpenProcess hatasi
    a.push_imm(20)
    a.call_abs(api["Sleep"])
    a.jmp_rel("wait_pid")
    a.label("have_handle")
    a.mov_reg_reg("esi", "eax")        # hProcess (esi)
    trace_stage(TRACE_OPEN_OK, "esi")
    # remote = VirtualAllocEx(h, 0, agent_size, MEM_COMMIT|MEM_RESERVE, RWX)
    a.push_imm(0x40)
    a.push_imm(0x3000)
    a.push_imm(agent_size)
    a.push_imm(0)
    a.push_reg("esi")
    a.call_abs(api["VirtualAllocEx"])
    a.mov_mem_reg_base("ebx", BRIDGE_RESULT_OFF - 5 + 16, "eax")  # remote
    a.test_reg_reg("eax")
    a.jcc_rel("nz", "have_remote")
    # KO henuz askida/baslamamis olabilir (koruma gecici reddeder):
    # launcher kapanmadan once kisa bekle ve bastan dene.
    trace_err(2)                  # VirtualAllocEx hatasi
    a.push_imm(30)
    a.call_abs(api["Sleep"])
    a.jmp_rel("wait_pid")
    a.label("have_remote")
    a.mov_reg_reg("edi", "eax")        # remote
    trace_stage(TRACE_ALLOC_OK, "edi")

    # WriteProcessMemory(h, remote, agent, agent_size, 0)
    a.push_imm(0)
    a.push_imm(agent_size)
    a.lea_reg_base("eax", "ebx", agent_off)
    a.push_reg("eax")
    a.push_reg("edi")
    a.push_reg("esi")
    a.call_abs(api["WriteProcessMemory"])
    a.mov_mem_reg_base("ebx", BRIDGE_RESULT_OFF - 5 + 4, "eax")  # yazilan bayt
    a.test_reg_reg("eax")
    a.jcc_rel("nz", "wpm_ok")
    a.push_imm(30)
    a.call_abs(api["Sleep"])
    a.jmp_rel("wait_pid")
    a.label("wpm_ok")
    trace_stage(TRACE_WPM_OK)

    # CreateRemoteThread(hProcess, lpSecurityAttributes, dwStackSize,
    #                    lpStartAddress, lpParameter, dwCreationFlags, lpThreadId)
    a.push_imm(0)                # lpThreadId
    a.push_imm(0)                # dwCreationFlags
    a.push_imm(0)                # lpParameter
    a.push_reg("edi")            # lpStartAddress (remote)
    a.push_imm(0)                # dwStackSize
    a.push_imm(0)                # lpSecurityAttributes
    a.push_reg("esi")            # hProcess
    a.call_abs(api["CreateRemoteThread"])
    a.mov_mem_reg_base("ebx", BRIDGE_RESULT_OFF - 5 + 8, "eax")  # thread handle
    a.test_reg_reg("eax")
    a.jcc_rel("nz", "crt_ok")
    a.push_imm(30)
    a.call_abs(api["Sleep"])
    a.jmp_rel("wait_pid")
    a.label("crt_ok")
    trace_stage(TRACE_THREAD_OK)
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


def build_bridge_blob(api, agent_code, trace_path=None):
    """Kopru + ajan blogu (launcher bellegine yazilacak tek blok).

    trace_path verilirse asama izleme acilir ve yol bloba yazilir.
    """
    code = build_bridge_shellcode(api, len(agent_code),
                                  trace=bool(trace_path))
    size = max(BRIDGE_AGENT_OFF + len(agent_code),
               BRIDGE_TRACE_H_OFF + 4 if trace_path else 0)
    blob = bytearray(size)
    blob[0:len(code)] = code
    blob[BRIDGE_AGENT_OFF:BRIDGE_AGENT_OFF + len(agent_code)] = agent_code
    if trace_path:
        path_bytes = trace_path.encode("ascii") + b"\x00"
        blob[BRIDGE_TRACE_PATH_OFF:BRIDGE_TRACE_PATH_OFF + len(path_bytes)] = \
            path_bytes
    return bytes(blob)


def build_profile_scan_agent(addrs, path_str, api):
    """KO icinde calisan ajan: profil adreslerini okuyup dosyaya yazar.

    Her adres icin 12 baytlik kayit yazilir: [kok adres][deger][ikinci seviye].
    Okumalar ReadProcessMemory(-1, ...) ile yapilir: gecersiz adres istisna
    firlatmaz (KO cokmez); okunamayan alan 0 kalir. Deger 0x400000..
    0x2000000 araligindaysa [deger] okunur (ikinci seviye).

    ONEMLI (2026-12-23 duzeltmesi): ecx tampon isaretcisi API cagrilarindan
    once/sonra yeniden hesaplanir (ecx volatile); deger okunurken ecx ASLA
    degerle ezilmez. Onceki surum degeri ecx'e koyup [ecx+8]'e yaziyor ve
    WriteFile'a yanlis tampon veriyordu (KO bellegini bozabiliyordu).

    Blok duzeni: [kod][buf 16B][written 4B][written2 4B][tablo][yol]
    Doner: (code_bytes, path_offset)
    """
    path_bytes = path_str.encode("ascii") + b"\x00"
    count = len(addrs)

    def build(path_off, written_off, written2_off, table_off, buf_off):
        a = x86_asm.Asm()
        a.call_next_pop("ebx")          # ebx = ajan baslangici + 5
        # CreateFileA(path, GENERIC_WRITE, SHARE_RW, NULL, OPEN_ALWAYS, NORMAL)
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
        a.mov_reg_reg("edi", "eax")             # edi = dosya taniticisi
        # Dis dongu: oyun yeni basladi; globaller zamanla dolar. Her turda
        # dosya basindan itibaren tum kayitlar yeniden yazilir.
        a.label("pass_loop")
        a.lea_reg_base("esi", "ebx", table_off - 5)   # esi = tablo
        a.mov_reg_imm("ebp", 0)                 # ebp = sayac
        a.label("scan_loop")
        a.cmp_reg_imm("ebp", count)
        a.jcc_rel("ae", "scan_done")
        a.mov_reg_mem_base("edx", "esi", 0)     # edx = kok adres
        a.add_reg_imm("esi", 4)
        a.lea_reg_base("ecx", "ebx", buf_off - 5)
        a.mov_mem_reg_base("ecx", 0, "edx")     # buf[0] = kok adres
        a.mov_mem_imm_base("ecx", 4, 0)         # buf[4] = 0 (okunamazsa 0 kalir)
        a.mov_mem_imm_base("ecx", 8, 0)         # buf[8] = 0
        # ReadProcessMemory(-1, kok_adres, &buf[4], 4, &written2)
        a.push_addr_base("ebx", written2_off - 5)
        a.push_imm(4)
        a.lea_reg_base("eax", "ebx", buf_off - 5)
        a.add_reg_imm("eax", 4)
        a.push_reg("eax")
        a.push_reg("edx")
        a.push_imm(-1)                          # GetCurrentProcess() pseudo
        a.call_abs(api["ReadProcessMemory"])
        a.test_reg_reg("eax")
        a.jcc_rel("z", "no_inner")
        a.lea_reg_base("ecx", "ebx", buf_off - 5)
        a.mov_reg_mem_base("eax", "ecx", 4)     # eax = deger
        a.cmp_reg_imm("eax", 0x400000)
        a.jcc_rel("b", "no_inner")
        a.cmp_reg_imm("eax", 0x2000000)
        a.jcc_rel("ae", "no_inner")
        # ReadProcessMemory(-1, deger, &buf[8], 4, &written2)
        # DIKKAT: push_addr_base tmp=eax kullanir; degeri ONCE edx'e al.
        a.mov_reg_reg("edx", "eax")             # edx = deger
        a.push_addr_base("ebx", written2_off - 5)
        a.push_imm(4)
        a.lea_reg_base("eax", "ebx", buf_off - 5)
        a.add_reg_imm("eax", 8)
        a.push_reg("eax")
        a.push_reg("edx")                       # lpBaseAddress = deger
        a.push_imm(-1)
        a.call_abs(api["ReadProcessMemory"])
        a.label("no_inner")
        # WriteFile(h, buf, 12, &written, NULL)
        a.lea_reg_base("ecx", "ebx", buf_off - 5)
        a.push_imm(0)
        a.lea_reg_base("eax", "ebx", written_off - 5)
        a.push_reg("eax")
        a.push_imm(12)
        a.push_reg("ecx")
        a.push_reg("edi")
        a.call_abs(api["WriteFile"])
        a.add_reg_imm("ebp", 1)
        a.jmp_rel("scan_loop")
        a.label("scan_done")
        a.push_imm(300)
        a.call_abs(api["Sleep"])
        a.push_imm(0)                           # FILE_BEGIN
        a.push_imm(0)                           # lpDistanceToMoveHigh
        a.push_imm(0)                           # lDistanceToMove
        a.push_reg("edi")                       # hFile
        a.call_abs(api["SetFilePointer"])
        a.jmp_rel("pass_loop")
        return a.link()

    # ofsetleri hesapla (kod uzunlugu iki gecisli: once tahmin, sonra kesin)
    probe = build(0x1000, 0x1000, 0x1000, 0x1000, 0x1000)
    code_len = len(probe)
    buf_off = code_len
    written_off = buf_off + 16
    written2_off = written_off + 4
    table_off = written2_off + 4
    path_off = table_off + count * 4
    code = build(path_off, written_off, written2_off, table_off, buf_off)
    blob = bytearray(path_off)
    blob[0:len(code)] = code
    blob[table_off:table_off + count * 4] = b"".join(
        struct.pack("<I", a & 0xFFFFFFFF) for a in addrs)
    blob[path_off:path_off + len(path_bytes)] = path_bytes
    return bytes(blob), path_off


def build_dump_agent(offset, size, path_str, api):
    """KO icinde calisan ajan: modul belleginden bir araligi dosyaya yazar.

    offset/size: modul tabanina gore (GetModuleHandleA(NULL) ile bulunur).
    Dosya yolu ajan blogunun sonunda saklanir; ajan kendi adresine
    (ebx) gore olan konumdan yolu bulur (konumdan bagimsiz).
    Doner: (code_bytes, path_offset)
    """
    path_bytes = path_str.encode("ascii") + b"\x00"

    def build(path_off, written_off, base_off):
        a = x86_asm.Asm()
        a.call_next_pop("ebx")          # ebx = ajan baslangic + 5
        # base = GetModuleHandleA(NULL)
        a.push_imm(0)
        a.call_abs(api["GetModuleHandleA"])
        a.mov_reg_reg("esi", "eax")     # esi = modul tabani
        a.mov_mem_reg_base("ebx", base_off - 5, "eax")   # tabani kaydet
        # kaynak = base + offset
        a.add_reg_imm("esi", offset)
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
        # 1) baslik yaz (16 bayt: magic + base + written)
        a.push_imm(0)                    # lpOverlapped
        a.lea_reg_base("eax", "ebx", written_off - 5)
        a.push_reg("eax")                # &written (GECERLI olmali!)
        a.push_imm(16)
        a.lea_reg_base("eax", "ebx", written_off - 5)
        a.push_reg("eax")
        a.push_reg("edi")
        a.call_abs(api["WriteFile"])
        # 2) bellek araligini yaz
        a.push_imm(0)
        a.lea_reg_base("eax", "ebx", written_off - 5)
        a.push_reg("eax")
        a.push_imm(size)
        a.push_reg("esi")
        a.push_reg("edi")
        a.call_abs(api["WriteFile"])
        # Sleep(2000) -> tekrar yaz
        a.push_imm(2000)
        a.call_abs(api["Sleep"])
        a.jmp_rel("write_loop")
        a.label("never")
        a.xor_reg_reg("eax", "eax")
        a.ret()
        return a.link()

    code = build(0, 0, 0)
    written_off = len(code)            # yazilan bayt sayaci (4 bayt)
    base_off = written_off + 4        # modul tabani (4 bayt)
    path_off = written_off + 16       # sihirli imzadan (8 bayt) sonra
    magic = b"FARMEXA1"
    code = build(path_off, written_off, base_off)
    return (code + b"\x00\x00\x00\x00" + b"\x00\x00\x00\x00" + magic +
            path_bytes), path_off


def build_call_probe_agent(calls, path_str, api):
    """KO icinde calisan ajan: verilen fonksiyonlari kendi icinden cagrir.

    Her cagrinin sonucu 12 baytlik kayit: [eax][edx][0]. Kayit sirasi
    `calls` listesiyle aynidir.

    calls: [{"fn": addr, "mode": "stdcall"|"register", "args": [...]}]
      - stdcall : tum argumanlar yigina sagdan sola push edilir.
      - register: ilk 3 arguman eax/ecx/edx, kalanlar yigina sagdan sola
                  (Delphi/Borland fastcall).
    esp her cagrinin oncesinde kaydedilip sonrasinda geri yuklenir;
    cagrilan fonksiyon yigini temizlemezse (cdecl) ajan bozulmaz.

    Blok duzeni: [kod][buf 16B][written 4B][fn_slot 4B][esp_slot 4B][yol]
    """
    path_bytes = path_str.encode("ascii") + b"\x00"

    def build(path_off, written_off, buf_off, fn_slot_off, esp_slot_off):
        a = x86_asm.Asm()
        a.call_next_pop("ebx")          # ebx = ajan baslangici + 5
        # CreateFileA(path, GENERIC_WRITE, SHARE_RW, NULL, OPEN_ALWAYS, NORMAL)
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
        a.mov_reg_reg("edi", "eax")     # edi = dosya taniticisi
        for c in calls:
            mode = c.get("mode", "stdcall")
            args = c.get("args", [])
            a.mov_mem_reg_base("ebx", esp_slot_off - 5, "esp")
            a.mov_mem_imm_base("ebx", fn_slot_off - 5, c["fn"] & 0xFFFFFFFF)
            if mode == "register":
                for reg, val in zip(("eax", "ecx", "edx"), args[:3]):
                    a.mov_reg_imm(reg, val & 0xFFFFFFFF)
                stack_args = args[3:]
            else:
                stack_args = args
            for val in reversed(stack_args):
                a.push_imm(val & 0xFFFFFFFF)
            a.call_mem_base("ebx", fn_slot_off - 5)
            a.mov_reg_mem_base("esp", "ebx", esp_slot_off - 5)
            a.lea_reg_base("ecx", "ebx", buf_off - 5)
            a.mov_mem_reg_base("ecx", 0, "eax")
            a.mov_mem_reg_base("ecx", 4, "edx")
            a.mov_mem_imm_base("ecx", 8, 0)
            a.push_imm(0)
            a.lea_reg_base("eax", "ebx", written_off - 5)
            a.push_reg("eax")
            a.push_imm(12)
            a.push_reg("ecx")
            a.push_reg("edi")
            a.call_abs(api["WriteFile"])
        a.xor_reg_reg("eax", "eax")
        a.ret()
        return a.link()

    probe = build(0x1000, 0x1000, 0x1000, 0x1000, 0x1000)
    code_len = len(probe)
    buf_off = code_len
    written_off = buf_off + 16
    fn_slot_off = written_off + 4
    esp_slot_off = fn_slot_off + 4
    path_off = esp_slot_off + 4
    code = build(path_off, written_off, buf_off, fn_slot_off, esp_slot_off)
    blob = bytearray(path_off)
    blob[0:len(code)] = code
    blob[path_off:path_off + len(path_bytes)] = path_bytes
    return bytes(blob), path_off


REMOTE_CALL_ESP_OFF = 0x800
REMOTE_CALL_EAX_OFF = 0x808
REMOTE_CALL_EDX_OFF = 0x80C

# Canli dogrulanan hareket alani ofsetleri (profil anahtarlari eksikse
# kullanilabilecek fallback'ler; bkz. analysis/arsiv/FarmexBot_birebir_giris_20261224.md).
MOVE_MOVING_OFF = 0x1184
MOVE_DEST_X_OFF = 0x1190
MOVE_DEST_Y_OFF = 0x1198
MOVE_STATE_OFF = 0x140
MOVE_CTX_PTR = 0x327E3AB0
MOVE_ACTION_FN = 0x827F80


def build_move_to_agent(root_address, x_bits, y_bits, ctx, fn, *,
                        moving_off=MOVE_MOVING_OFF,
                        dest_x_off=MOVE_DEST_X_OFF,
                        dest_y_off=MOVE_DEST_Y_OFF,
                        state_off=MOVE_STATE_OFF):
    """KO icinde atomik hareket yardimcisi: yaz, state oku, gerekirse cagir.

    Damon 0x4646B4 sirasini tek uzak threadde uygular:
      [root+moving_off]=1
      [root+dest_x_off]=x_bits
      [root+dest_y_off]=y_bits
      state=[root+state_off]; state != 2 ise fn(ctx, 1, 1)
    Boylece RPC turlari arasinda oyunun moving bayragini sifirlamasi
    engellenir. Sonuc EAX/EDX sayfa tabanindan REMOTE_CALL_EAX_OFF /
    REMOTE_CALL_EDX_OFF adreslerine yazilir; ESP cagri oncesi saklanip
    sonra geri yuklenir. Tek cagri yapar; otomatik tekrar yoktur.
    """
    for name, value in (("root", root_address), ("x_bits", x_bits),
                        ("y_bits", y_bits), ("ctx", ctx), ("fn", fn)):
        if type(value) is not int or not 0 <= value <= 0xFFFFFFFF:
            raise ValueError("%s 32-bit olmali" % name)
    if not 0 < fn:
        raise ValueError("fn sifir olamaz")
    for value in (moving_off, dest_x_off, dest_y_off, state_off):
        if type(value) is not int or not 0 <= value <= 0xFFFFFFFF:
            raise ValueError("hareket ofseti 32-bit olmali")
    a = x86_asm.Asm()
    a.call_next_pop("ebx")
    a.mov_mem_reg_base("ebx", REMOTE_CALL_ESP_OFF - 5, "esp")
    a.db(0xC6, 0x05)
    a.db(*struct.pack("<I", (root_address + moving_off) & 0xFFFFFFFF))
    a.db(1)
    a.mov_mem_imm((root_address + dest_x_off) & 0xFFFFFFFF, x_bits)
    a.mov_mem_imm((root_address + dest_y_off) & 0xFFFFFFFF, y_bits)
    a.mov_reg_imm("eax", (root_address + state_off) & 0xFFFFFFFF)
    a.db(0x80, 0x38, 2)
    a.jcc_rel("e", "skip_call")
    a.push_imm(1)
    a.push_imm(1)
    a.mov_reg_imm("ecx", ctx)
    a.mov_reg_imm("eax", fn)
    a.call_reg("eax")
    a.mov_mem_reg_base("ebx", REMOTE_CALL_EAX_OFF - 5, "eax")
    a.mov_mem_reg_base("ebx", REMOTE_CALL_EDX_OFF - 5, "edx")
    a.mov_reg_mem_base("esp", "ebx", REMOTE_CALL_ESP_OFF - 5)
    a.label("skip_call")
    a.xor_reg_reg("eax", "eax")
    a.ret()
    code = a.link()
    if len(code) > REMOTE_CALL_ESP_OFF:
        raise ValueError("hareket kodu veri alanini asiyor")
    blob = bytearray(0x1000)
    blob[:len(code)] = code
    return bytes(blob), {"esp_off": REMOTE_CALL_ESP_OFF,
                         "eax_off": REMOTE_CALL_EAX_OFF,
                         "edx_off": REMOTE_CALL_EDX_OFF}


def build_remote_call_agent(fn, ecx=0, args=()):
    """KO icinde verilen islevi ECX ve yigin argumanlariyla cagirir.

    RPC EXEC ile kullanilir: sayfa tabani `result['eax']` olarak doner.
    Cagri oncesi ESP saklanir, cagri sonrasi geri yuklenir (stdcall/cdecl
    fark etmez); EAX/EDX sonuclari sayfa tabanindan REMOTE_CALL_EAX_OFF /
    REMOTE_CALL_EDX_OFF adreslerine yazilir. Cagri tek seferliktir; islev
    kendi tarafinda ek thread/yan etki olusturabilir, bu yuzden yalniz
    dogrulanmis hedeflerle kullanilmalidir.
    """
    if type(fn) is not int or not 0 < fn <= 0xFFFFFFFF:
        raise ValueError("islev adresi 32-bit olmali")
    if type(ecx) is not int or not 0 <= ecx <= 0xFFFFFFFF:
        raise ValueError("ECX 32-bit olmali")
    vals = []
    for arg in args:
        if type(arg) is not int or not -0x80000000 <= arg <= 0xFFFFFFFF:
            raise ValueError("arguman 32-bit olmali")
        vals.append(arg & 0xFFFFFFFF)
    a = x86_asm.Asm()
    a.call_next_pop("ebx")  # ebx = blob tabani + 5
    a.mov_mem_reg_base("ebx", REMOTE_CALL_ESP_OFF - 5, "esp")
    for value in reversed(vals):
        a.push_imm(value)
    a.mov_reg_imm("ecx", ecx)
    a.mov_reg_imm("eax", fn)
    a.call_reg("eax")
    a.mov_mem_reg_base("ebx", REMOTE_CALL_EAX_OFF - 5, "eax")
    a.mov_mem_reg_base("ebx", REMOTE_CALL_EDX_OFF - 5, "edx")
    a.mov_reg_mem_base("esp", "ebx", REMOTE_CALL_ESP_OFF - 5)
    a.xor_reg_reg("eax", "eax")
    a.ret()
    code = a.link()
    if len(code) > REMOTE_CALL_ESP_OFF:
        raise ValueError("uzak cagri kodu veri alanini asiyor")
    blob = bytearray(0x1000)
    blob[:len(code)] = code
    return bytes(blob), {"esp_off": REMOTE_CALL_ESP_OFF,
                         "eax_off": REMOTE_CALL_EAX_OFF,
                         "edx_off": REMOTE_CALL_EDX_OFF}


def build_root_signature_agent(api, min_vital=100, max_vital=1000000,
                               start_address=0x10000,
                               end_address=0x7FFF0000, min_coord=10.0,
                               max_coord=10000.0, allow_zero_current=False,
                               result_capacity=512):
    """Kullanici degeri olmadan HP/MP/kok imzasindan root bulur.

    Aday A = root+0x6D4 icin:
      min_vital <= [A] (maxHP) <= max_vital, [A+4] (HP) <= maxHP; HP>0
        (allow_zero_current=True ise HP=0 da kabul)
      min_vital <= [A+0x688] (maxMP) <= max_vital, [A+0x68C] <= maxMP;
        MP>0 (allow_zero_current=True ise MP=0 da kabul)
      1 <= [A-0x20] (inline ad uzunlugu) <= 16, ilk ad baytı A-Z/a-z
      |X| ve |Y| float bitleri (isaret biti atilmis) min_coord..max_coord;
        X=A-0x308 (root+0x3CC), Y=A-0x300 (root+0x3D4), aradaki A-0x304
        dword'u atlanir. Negatif koordinatlar da eslesir.
    Kosullari saglayan her A icin sonuc kaydi: [0][root=A-0x6D4].
    Boylece kullanicidan HP/MP yazmasini istemeden karakter koku bulunur.
    Varsayilan koordinat araligi 10..10000 birimdir; cok kucuk sahte
    float eslesmelerini eler. Daha gevsek ikincil tarama icin
    allow_zero_current=True, min_coord=0.0, max_coord=100000.0 ve daha
    buyuk result_capacity kullanilabilir.
    """
    min_vital = int(min_vital)
    max_vital = int(max_vital)
    if not 1 <= min_vital <= max_vital <= 0xFFFFFFFF:
        raise ValueError("gecersiz vital araligi")
    if not 0 <= start_address < end_address <= 0x7FFF0000:
        raise ValueError("gecersiz tarama araligi")
    if type(allow_zero_current) is not bool:
        raise ValueError("allow_zero_current bool olmali")
    if type(result_capacity) is not int or not 1 <= result_capacity <= 1024:
        raise ValueError("gecersiz sonuc kapasitesi")
    def _float_bits(value):
        if not isinstance(value, (int, float)) or value != value:
            raise ValueError("gecersiz koordinat siniri")
        if value < 0:
            raise ValueError("koordinat siniri negatif olamaz")
        bits = struct.unpack("<I", struct.pack("<f", float(value)))[0]
        if bits >= 0x80000000:
            raise ValueError("koordinat siniri pozitif olmali")
        return bits
    min_coord_bits = _float_bits(min_coord)
    max_coord_bits = _float_bits(max_coord)
    if min_coord_bits > max_coord_bits:
        raise ValueError("koordinat araligi ters")
    result_cap_off = result_capacity * 8

    def build(diag_off, tmp1_off, tmp2_off, tmp3_off, result_off,
              main_buf_off, sec_buf_off, name_buf_off):
        def rel(off):
            return off - 5
        a = x86_asm.Asm()
        a.call_next_pop("ebx")
        a.xor_reg_reg("eax", "eax")
        for off in (0, 4, 8, 12):
            a.mov_mem_reg_base("ebx", rel(diag_off + off), "eax")
        a.mov_mem_imm_base("ebx", rel(diag_off + 0), 1)
        a.mov_mem_imm_base("ebx", rel(diag_off + 12), result_off)
        a.mov_reg_imm("esi", start_address)
        a.label("region_loop")
        a.cmp_reg_imm("esi", end_address)
        a.jcc_rel("ae", "done")
        a.mov_mem_imm_base("ebx", rel(diag_off + 0), 2)
        a.mov_reg_mem_base("eax", "ebx", rel(diag_off + 4))
        a.add_reg_imm("eax", 1)
        a.mov_mem_reg_base("ebx", rel(diag_off + 4), "eax")
        a.push_addr_base("ebx", rel(tmp1_off))
        a.push_imm(0x1000)
        a.lea_reg_base("ecx", "ebx", rel(main_buf_off))
        a.push_reg("ecx")
        a.push_reg("esi")
        a.push_imm(-1)
        a.call_abs(api["ReadProcessMemory"])
        a.test_reg_reg("eax")
        a.jcc_rel("nz", "read_success")
        a.mov_reg_mem_base("eax", "ebx", rel(diag_off + 8))
        a.add_reg_imm("eax", 1)
        a.mov_mem_reg_base("ebx", rel(diag_off + 8), "eax")
        a.jmp_rel("next_region")
        a.label("read_success")
        a.mov_mem_imm_base("ebx", rel(diag_off + 0), 3)
        a.mov_reg_mem_base("edx", "ebx", rel(tmp1_off))
        a.cmp_reg_imm("edx", 8)
        a.jcc_rel("b", "next_region")
        a.mov_reg_imm("ebp", 0)
        a.label("scan_loop")
        a.mov_reg_mem_base("edx", "ebx", rel(tmp1_off))
        a.sub_reg_imm("edx", 8)
        a.cmp_reg_reg("ebp", "edx")
        a.jcc_rel("ae", "next_region")
        a.lea_reg_base("ecx", "ebx", rel(main_buf_off))
        a.add_reg_reg("ecx", "ebp")
        a.mov_reg_mem_base("eax", "ecx", 0)       # maxHP
        a.cmp_reg_imm("eax", min_vital)
        a.jcc_rel("b", "next_dword")
        a.cmp_reg_imm("eax", max_vital)
        a.jcc_rel("a", "next_dword")
        a.mov_reg_mem_base("edx", "ecx", 4)       # current HP
        if not allow_zero_current:
            a.test_reg_reg("edx")
            a.jcc_rel("z", "next_dword")
        a.cmp_reg_reg("edx", "eax")
        a.jcc_rel("a", "next_dword")
        # Ikinci okuma: A+0x688 -> maxMP/current MP
        a.mov_reg_reg("edi", "esi")
        a.add_reg_reg("edi", "ebp")
        a.add_reg_imm("edi", 0x688)
        a.push_addr_base("ebx", rel(tmp2_off))
        a.push_imm(16)
        a.lea_reg_base("ecx", "ebx", rel(sec_buf_off))
        a.push_reg("ecx")
        a.push_reg("edi")
        a.push_imm(-1)
        a.call_abs(api["ReadProcessMemory"])
        a.test_reg_reg("eax")
        a.jcc_rel("z", "next_dword")
        a.mov_reg_mem_base("eax", "ebx", rel(tmp2_off))
        a.cmp_reg_imm("eax", 8)
        a.jcc_rel("b", "next_dword")
        a.lea_reg_base("ecx", "ebx", rel(sec_buf_off))
        a.mov_reg_mem_base("eax", "ecx", 0)       # maxMP
        a.cmp_reg_imm("eax", min_vital)
        a.jcc_rel("b", "next_dword")
        a.cmp_reg_imm("eax", max_vital)
        a.jcc_rel("a", "next_dword")
        a.mov_reg_mem_base("edx", "ecx", 4)       # current MP
        if not allow_zero_current:
            a.test_reg_reg("edx")
            a.jcc_rel("z", "next_dword")
        a.cmp_reg_reg("edx", "eax")
        a.jcc_rel("a", "next_dword")
        # Ucuncu okuma: A-0x30 -> inline ad (16 B) + uzunluk (4 B)
        a.mov_reg_reg("edi", "esi")
        a.add_reg_reg("edi", "ebp")
        a.sub_reg_imm("edi", 0x30)
        a.push_addr_base("ebx", rel(tmp3_off))
        a.push_imm(24)
        a.lea_reg_base("ecx", "ebx", rel(name_buf_off))
        a.push_reg("ecx")
        a.push_reg("edi")
        a.push_imm(-1)
        a.call_abs(api["ReadProcessMemory"])
        a.test_reg_reg("eax")
        a.jcc_rel("z", "next_dword")
        a.mov_reg_mem_base("eax", "ebx", rel(tmp3_off))
        a.cmp_reg_imm("eax", 20)
        a.jcc_rel("b", "next_dword")
        a.lea_reg_base("ecx", "ebx", rel(name_buf_off))
        a.mov_reg_mem_base("eax", "ecx", 16)      # inline ad uzunlugu
        a.test_reg_reg("eax")
        a.jcc_rel("z", "next_dword")
        a.cmp_reg_imm("eax", 16)
        a.jcc_rel("a", "next_dword")
        # Ilk karakter ad baytgi A-Z veya a-z olmali (movzx eax, byte [ecx])
        a.lea_reg_base("ecx", "ebx", rel(name_buf_off))
        a.db(0x0F, 0xB6, 0x01)
        a.cmp_reg_imm("eax", 0x41)
        a.jcc_rel("b", "next_dword")
        a.cmp_reg_imm("eax", 0x7A)
        a.jcc_rel("a", "next_dword")
        # Dorduncu okuma: koordinat float bitleri A-0x308 (root+0x3CC) ve
        # A-0x300 (root+0x3D4); 0.1..10000.0 araliginda pozitif olmali.
        a.mov_reg_reg("edi", "esi")
        a.add_reg_reg("edi", "ebp")
        a.sub_reg_imm("edi", 0x308)
        a.push_addr_base("ebx", rel(tmp3_off))
        a.push_imm(12)
        a.lea_reg_base("ecx", "ebx", rel(name_buf_off))
        a.push_reg("ecx")
        a.push_reg("edi")
        a.push_imm(-1)
        a.call_abs(api["ReadProcessMemory"])
        a.test_reg_reg("eax")
        a.jcc_rel("z", "next_dword")
        a.mov_reg_mem_base("eax", "ebx", rel(tmp3_off))
        a.cmp_reg_imm("eax", 12)
        a.jcc_rel("b", "next_dword")
        a.lea_reg_base("ecx", "ebx", rel(name_buf_off))
        a.mov_reg_mem_base("eax", "ecx", 0)
        a.db(0x25, *struct.pack("<I", 0x7FFFFFFF))  # and eax,7fffffff
        a.cmp_reg_imm("eax", min_coord_bits)
        a.jcc_rel("b", "next_dword")
        a.cmp_reg_imm("eax", max_coord_bits)
        a.jcc_rel("a", "next_dword")
        a.mov_reg_mem_base("edx", "ecx", 8)
        a.db(0x81, 0xE2, *struct.pack("<I", 0x7FFFFFFF))  # and edx,7fffffff
        a.cmp_reg_imm("edx", min_coord_bits)
        a.jcc_rel("b", "next_dword")
        a.cmp_reg_imm("edx", max_coord_bits)
        a.jcc_rel("a", "next_dword")
        # Hit: root = A - 0x6D4
        a.mov_reg_mem_base("edx", "ebx", rel(diag_off + 12))
        a.cmp_reg_imm("edx", result_off + result_cap_off)
        a.jcc_rel("ae", "done")
        a.mov_reg_reg("ecx", "ebx")
        a.add_reg_reg("ecx", "edx")
        a.sub_reg_imm("ecx", 5)
        a.mov_mem_imm_base("ecx", 0, 0)
        a.mov_reg_reg("edx", "esi")
        a.add_reg_reg("edx", "ebp")
        a.sub_reg_imm("edx", 0x6D4)
        a.mov_mem_reg_base("ecx", 4, "edx")
        a.mov_reg_mem_base("eax", "ebx", rel(diag_off + 12))
        a.add_reg_imm("eax", 8)
        a.mov_mem_reg_base("ebx", rel(diag_off + 12), "eax")
        a.label("next_dword")
        a.add_reg_imm("ebp", 4)
        a.jmp_rel("scan_loop")
        a.label("next_region")
        a.add_reg_imm("esi", 0x1000)
        a.jmp_rel("region_loop")
        a.label("done")
        a.mov_mem_imm_base("ebx", rel(diag_off + 0), 0xAA)
        a.xor_reg_reg("eax", "eax")
        a.ret()
        return a.link()

    probe = build(0x1000, 0x1010, 0x1014, 0x1018, 0x1020, 0x1500,
                  0x2500, 0x2530)
    diag_off = len(probe)
    tmp1_off = diag_off + 16
    tmp2_off = tmp1_off + 4
    tmp3_off = tmp2_off + 4
    result_off = tmp3_off + 4
    main_buf_off = result_off + result_cap_off
    sec_buf_off = main_buf_off + 0x1000
    name_buf_off = sec_buf_off + 0x20
    code = build(diag_off, tmp1_off, tmp2_off, tmp3_off, result_off,
                 main_buf_off, sec_buf_off, name_buf_off)
    blob = bytearray(name_buf_off + 0x20)
    blob[0:len(code)] = code
    return bytes(blob), {"diag_off": diag_off, "result_off": result_off,
                         "result_capacity": result_capacity}


def build_self_manual_map_agent(image_bytes, path_str, api, verify_rva=None):
    """KO icinde calisan ajan: bir PE goruntusunu kendi surecine esler.

    Salvatore 0x40a660 / MANUAL_MAP_STUB (432 B) kullanilir: import ve
    relokasyon cozumu + DllMain(DLL_PROCESS_ATTACH) cagrisi hedefin kendi
    icinde yapilir (disaridan WPM/CreateRemoteThread gerekmez).

    Sonuc kaydi 12 bayt: [eslenen_tabani][stub/DllMain donus degeri]
    [verify_rva'daki deger (yoksa 0)].
    verify_rva: DllMain'in gercekten calistigini kanitlamak icin, eslenen
    imajda okunacak RVA (orn. DllMain'in yazdigi alan).

    Blok duzeni: [kod][buf 16B][written 4B][fh 8B][ctx 24B][stub 432B]
                 [duz PE goruntusu][yol]
    Doner: (blob, {"image_size", "nt_rva", "reloc_rva", "import_rva"}).
    """
    image, nt_rva, reloc_rva, import_rva = flatten_image(image_bytes)
    image_size = len(image)
    path_bytes = path_str.encode("ascii") + b"\x00"

    def build(path_off, written_off, buf_off, fh_off, ctx_off, stub_off,
              image_off):
        a = x86_asm.Asm()
        a.call_next_pop("ebx")          # ebx = ajan baslangici + 5
        # CreateFileA(path, GENERIC_WRITE, SHARE_RW, NULL, OPEN_ALWAYS, NORMAL)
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
        a.mov_mem_reg_base("ebx", fh_off - 5, "eax")     # dosya taniticisi
        # base = VirtualAlloc(0, image_size, MEM_COMMIT|MEM_RESERVE, RWX)
        a.push_imm(0x40)
        a.push_imm(0x3000)
        a.push_imm(image_size)
        a.push_imm(0)
        a.call_abs(api["VirtualAlloc"])
        a.test_reg_reg("eax")
        a.jcc_rel("nz", "have_base")
        a.xor_reg_reg("eax", "eax")
        a.ret()
        a.label("have_base")
        a.mov_mem_reg_base("ebx", ctx_off - 5, "eax")    # ctx[0] = base
        a.mov_mem_reg_base("ebx", buf_off - 5, "eax")    # buf[0] = base
        a.mov_mem_reg_base("ebx", fh_off + 4 - 5, "eax") # gecici base
        # duz goruntuyu base'e kopyala (rep movsb)
        a.lea_reg_base("esi", "ebx", image_off - 5)
        a.mov_reg_mem_base("edi", "ebx", fh_off + 4 - 5)
        a.mov_reg_imm("ecx", image_size)
        a.rep_movsb()
        # ctx[4..12] = base + nt/reloc/import RVA
        a.mov_reg_mem_base("eax", "ebx", fh_off + 4 - 5)
        for i, rva in ((4, nt_rva), (8, reloc_rva), (12, import_rva)):
            a.mov_reg_reg("ecx", "eax")
            a.add_reg_imm("ecx", rva)
            a.mov_mem_reg_base("ebx", ctx_off + i - 5, "ecx")
        a.mov_mem_imm_base("ebx", ctx_off + 16 - 5, api["LoadLibraryA"])
        a.mov_mem_imm_base("ebx", ctx_off + 20 - 5, api["GetProcAddress"])
        # stub(ctx): stdcall ret 4; eax = DllMain donusu
        a.lea_reg_base("eax", "ebx", ctx_off - 5)
        a.push_reg("eax")
        a.lea_reg_base("eax", "ebx", stub_off - 5)
        a.call_reg("eax")
        a.mov_mem_reg_base("ebx", buf_off + 4 - 5, "eax")
        # verify_rva verildiyse eslenen imajdan oku (DllMain calisti mi?)
        a.mov_mem_imm_base("ebx", buf_off + 8 - 5, 0)
        if verify_rva:
            a.mov_reg_mem_base("ecx", "ebx", ctx_off - 5)   # ctx[0] = base
            a.add_reg_imm("ecx", verify_rva)
            a.mov_reg_mem_base("eax", "ecx", 0)
            a.mov_mem_reg_base("ebx", buf_off + 8 - 5, "eax")
        # WriteFile(h, buf, 12, &written, 0)
        a.mov_reg_mem_base("edi", "ebx", fh_off - 5)
        a.lea_reg_base("ecx", "ebx", buf_off - 5)
        a.push_imm(0)
        a.lea_reg_base("eax", "ebx", written_off - 5)
        a.push_reg("eax")
        a.push_imm(12)
        a.push_reg("ecx")
        a.push_reg("edi")
        a.call_abs(api["WriteFile"])
        a.xor_reg_reg("eax", "eax")
        a.ret()
        return a.link()

    probe = build(0x1000, 0x1000, 0x1000, 0x1000, 0x1000, 0x1000, 0x1000)
    buf_off = len(probe)
    written_off = buf_off + 16
    fh_off = written_off + 4
    ctx_off = fh_off + 8
    stub_off = ctx_off + 24
    image_off = stub_off + 432
    path_off = image_off + image_size
    code = build(path_off, written_off, buf_off, fh_off, ctx_off, stub_off,
                 image_off)
    blob = bytearray(path_off)
    blob[0:len(code)] = code
    blob[ctx_off:ctx_off + 24] = mm.build_ctx(
        0, import_rva, reloc_rva, nt_rva,
        api["LoadLibraryA"], api["GetProcAddress"])
    blob[stub_off:stub_off + 432] = mm.MANUAL_MAP_STUB
    blob[image_off:image_off + image_size] = image
    blob[path_off:path_off + len(path_bytes)] = path_bytes
    return bytes(blob), {"image_size": image_size, "nt_rva": nt_rva,
                         "reloc_rva": reloc_rva, "import_rva": import_rva}


def build_memory_sampler_agent(addrs, path_str, api, size=32):
    """KO icinde calisan ajan: her adresten `size` bayt ornekleyip yazar.

    ReadProcessMemory(-1, ...) kullanilir: gecersiz adres KO'yu cokertmez,
    baytlar 0 kalir. 300 ms'de bir dosya basindan itibaren yeniden yazilir.

    Kayit bicimi: [adres(4)][size bayt]. Blok duzeni:
      [kod][buf 4+size][written 4][written2 4][tablo][yol]
    Doner: (blob, path_off).
    """
    path_bytes = path_str.encode("ascii") + b"\x00"
    count = len(addrs)
    rec = 4 + size
    zero_dwords = (size + 3) // 4

    def build(path_off, written_off, written2_off, table_off, buf_off):
        a = x86_asm.Asm()
        a.call_next_pop("ebx")          # ebx = ajan baslangici + 5
        # CreateFileA(path, GENERIC_WRITE, SHARE_RW, NULL, OPEN_ALWAYS, NORMAL)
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
        a.mov_reg_reg("edi", "eax")             # edi = dosya taniticisi
        a.label("pass_loop")
        a.lea_reg_base("esi", "ebx", table_off - 5)   # esi = tablo
        a.mov_reg_imm("ebp", 0)                 # ebp = sayac
        a.label("scan_loop")
        a.cmp_reg_imm("ebp", count)
        a.jcc_rel("ae", "scan_done")
        a.mov_reg_mem_base("edx", "esi", 0)     # edx = adres
        a.add_reg_imm("esi", 4)
        a.lea_reg_base("ecx", "ebx", buf_off - 5)
        a.mov_mem_reg_base("ecx", 0, "edx")     # buf[0] = adres
        # buf[4..] sifirla (okunamazsa 0 kalir)
        a.xor_reg_reg("eax", "eax")
        a.lea_reg_base("ecx", "ebx", buf_off - 5)
        a.add_reg_imm("ecx", 4)
        a.push_reg("ebp")                      # tarama sayacini koru
        a.mov_reg_imm("ebp", zero_dwords)
        a.label("zero_loop")
        a.mov_mem_reg_base("ecx", 0, "eax")
        a.add_reg_imm("ecx", 4)
        a.sub_reg_imm("ebp", 1)
        a.jcc_rel("nz", "zero_loop")
        a.pop_reg("ebp")
        # ReadProcessMemory(-1, adres, &buf[4], size, &written2)
        a.push_addr_base("ebx", written2_off - 5)
        a.push_imm(size)
        a.lea_reg_base("eax", "ebx", buf_off - 5)
        a.add_reg_imm("eax", 4)
        a.push_reg("eax")
        a.push_reg("edx")
        a.push_imm(-1)
        a.call_abs(api["ReadProcessMemory"])
        # WriteFile(h, buf, rec, &written, NULL)
        a.lea_reg_base("ecx", "ebx", buf_off - 5)
        a.push_imm(0)
        a.lea_reg_base("eax", "ebx", written_off - 5)
        a.push_reg("eax")
        a.push_imm(rec)
        a.push_reg("ecx")
        a.push_reg("edi")
        a.call_abs(api["WriteFile"])
        a.add_reg_imm("ebp", 1)
        a.jmp_rel("scan_loop")
        a.label("scan_done")
        a.push_imm(300)
        a.call_abs(api["Sleep"])
        a.push_imm(0)                           # FILE_BEGIN
        a.push_imm(0)
        a.push_imm(0)
        a.push_reg("edi")
        a.call_abs(api["SetFilePointer"])
        a.jmp_rel("pass_loop")
        return a.link()

    probe = build(0x1000, 0x1000, 0x1000, 0x1000, 0x1000)
    code_len = len(probe)
    buf_off = code_len
    written_off = buf_off + rec
    written2_off = written_off + 4
    table_off = written2_off + 4
    path_off = table_off + count * 4
    code = build(path_off, written_off, written2_off, table_off, buf_off)
    blob = bytearray(path_off)
    blob[0:len(code)] = code
    blob[table_off:table_off + count * 4] = b"".join(
        struct.pack("<I", x & 0xFFFFFFFF) for x in addrs)
    blob[path_off:path_off + len(path_bytes)] = path_bytes
    return bytes(blob), path_off


def build_value_scan_agent(values, api, start_address=0x10000,
                           end_address=0x7FFF0000):
    """KO icinde sayfalari tarayip bulgulari kendi uzak veri alanina yazar.

    Dosya API'si kullanmaz. Her bulgu 8 bayttir: [deger][adres].
    Doner: (blob, {"diag_off": ..., "result_off": ..., "result_capacity": 128}).
    Tani alani 16 bayt: [+0 asama][+4 RPM cagrisi][+8 RPM hatasi]
    [+12 sonuc yazma ofseti]. Asamalar: 1 basladi, 2 okuma, 3 basarili okuma,
    0xAA bitti.
    """
    values = tuple(sorted({int(v) & 0xFFFFFFFF for v in values}))
    if not values or len(values) > 16:
        raise ValueError("1..16 arama degeri gerekli")
    if not 0 <= start_address < end_address <= 0x7FFF0000:
        raise ValueError("gecersiz tarama araligi")

    def build(diag_off, tmp_off, result_off, buf_off):
        a = x86_asm.Asm()
        a.call_next_pop("ebx")
        a.xor_reg_reg("eax", "eax")
        a.mov_mem_reg_base("ebx", diag_off + 0 - 5, "eax")
        a.mov_mem_reg_base("ebx", diag_off + 4 - 5, "eax")
        a.mov_mem_reg_base("ebx", diag_off + 8 - 5, "eax")
        a.mov_mem_imm_base("ebx", diag_off + 0 - 5, 1)
        a.mov_mem_imm_base("ebx", diag_off + 12 - 5, result_off)
        a.mov_reg_imm("esi", start_address)

        a.label("region_loop")
        a.cmp_reg_imm("esi", end_address)
        a.jcc_rel("ae", "done")
        a.mov_mem_imm_base("ebx", diag_off + 0 - 5, 2)
        a.mov_reg_mem_base("eax", "ebx", diag_off + 4 - 5)
        a.add_reg_imm("eax", 1)
        a.mov_mem_reg_base("ebx", diag_off + 4 - 5, "eax")
        a.push_addr_base("ebx", tmp_off - 5)
        a.push_imm(0x1000)
        a.lea_reg_base("ecx", "ebx", buf_off - 5)
        a.push_reg("ecx")
        a.push_reg("esi")
        a.push_imm(-1)
        a.call_abs(api["ReadProcessMemory"])
        a.test_reg_reg("eax")
        a.jcc_rel("nz", "read_success")
        a.mov_reg_mem_base("eax", "ebx", diag_off + 8 - 5)
        a.add_reg_imm("eax", 1)
        a.mov_mem_reg_base("ebx", diag_off + 8 - 5, "eax")
        a.jmp_rel("next_region")
        a.label("read_success")
        a.mov_mem_imm_base("ebx", diag_off + 0 - 5, 3)
        a.mov_reg_mem_base("edx", "ebx", tmp_off - 5)
        a.cmp_reg_imm("edx", 4)
        a.jcc_rel("b", "next_region")

        a.mov_reg_imm("ebp", 0)
        a.label("scan_loop")
        a.mov_reg_mem_base("edx", "ebx", tmp_off - 5)
        a.cmp_reg_reg("ebp", "edx")
        a.jcc_rel("ae", "next_region")
        a.lea_reg_base("ecx", "ebx", buf_off - 5)
        a.add_reg_reg("ecx", "ebp")
        a.mov_reg_mem_base("eax", "ecx", 0)
        for value in values:
            a.cmp_reg_imm("eax", value)
            a.jcc_rel("e", f"hit_{value:x}")
        a.jmp_rel("next_dword")
        for value in values:
            a.label(f"hit_{value:x}")
            a.mov_reg_mem_base("edx", "ebx", diag_off + 12 - 5)
            a.cmp_reg_imm("edx", result_off + 0x400)
            a.jcc_rel("ae", "done")
            a.mov_reg_reg("ecx", "ebx")
            a.add_reg_reg("ecx", "edx")
            a.sub_reg_imm("ecx", 5)
            a.mov_mem_imm_base("ecx", 0, value)
            a.mov_reg_reg("edx", "esi")
            a.add_reg_reg("edx", "ebp")
            a.mov_mem_reg_base("ecx", 4, "edx")
            a.mov_reg_mem_base("eax", "ebx", diag_off + 12 - 5)
            a.add_reg_imm("eax", 8)
            a.mov_mem_reg_base("ebx", diag_off + 12 - 5, "eax")
            a.jmp_rel("next_dword")
        a.label("next_dword")
        a.add_reg_imm("ebp", 4)
        a.jmp_rel("scan_loop")
        a.label("next_region")
        a.add_reg_imm("esi", 0x1000)
        a.jmp_rel("region_loop")
        a.label("done")
        a.mov_mem_imm_base("ebx", diag_off + 0 - 5, 0xAA)
        a.xor_reg_reg("eax", "eax")
        a.ret()
        return a.link()

    probe = build(0x1000, 0x1010, 0x1020, 0x1500)
    diag_off = len(probe)
    tmp_off = diag_off + 16
    result_off = tmp_off + 4
    buf_off = result_off + 0x400
    code = build(diag_off, tmp_off, result_off, buf_off)
    blob = bytearray(buf_off + 0x1000)
    blob[0:len(code)] = code
    return bytes(blob), {"diag_off": diag_off, "result_off": result_off,
                         "result_capacity": 128}


def build_pair_scan_agent(pairs, api, start_address=0x10000,
                          end_address=0x7FFF0000):
    """Ardisik iki DWORD'ten olusan ciftleri KO belleginde arar.

    pairs: [(ilk, ikinci), ...], en fazla 16. Her bulgu 8 bayt:
    [cift_indeksi][adres]. Bulgular ajanin kendi uzak veri alanina yazilir;
    dosya API'si kullanilmaz. Tani/veri duzeni build_value_scan_agent ile
    aynidir. Doner: (blob, {"diag_off", "result_off", "result_capacity"}).
    """
    pairs = tuple((int(first) & 0xFFFFFFFF, int(second) & 0xFFFFFFFF)
                  for first, second in pairs)
    if not pairs or len(pairs) > 16:
        raise ValueError("1..16 ardisik DWORD cifti gerekli")
    if not 0 <= start_address < end_address <= 0x7FFF0000:
        raise ValueError("gecersiz tarama araligi")

    def build(diag_off, tmp_off, result_off, buf_off):
        a = x86_asm.Asm()
        a.call_next_pop("ebx")
        a.xor_reg_reg("eax", "eax")
        a.mov_mem_reg_base("ebx", diag_off + 0 - 5, "eax")
        a.mov_mem_reg_base("ebx", diag_off + 4 - 5, "eax")
        a.mov_mem_reg_base("ebx", diag_off + 8 - 5, "eax")
        a.mov_mem_imm_base("ebx", diag_off + 0 - 5, 1)
        a.mov_mem_imm_base("ebx", diag_off + 12 - 5, result_off)
        a.mov_reg_imm("esi", start_address)
        a.label("region_loop")
        a.cmp_reg_imm("esi", end_address)
        a.jcc_rel("ae", "done")
        a.mov_mem_imm_base("ebx", diag_off + 0 - 5, 2)
        a.mov_reg_mem_base("eax", "ebx", diag_off + 4 - 5)
        a.add_reg_imm("eax", 1)
        a.mov_mem_reg_base("ebx", diag_off + 4 - 5, "eax")
        a.push_addr_base("ebx", tmp_off - 5)
        a.push_imm(0x1000)
        a.lea_reg_base("ecx", "ebx", buf_off - 5)
        a.push_reg("ecx")
        a.push_reg("esi")
        a.push_imm(-1)
        a.call_abs(api["ReadProcessMemory"])
        a.test_reg_reg("eax")
        a.jcc_rel("nz", "read_success")
        a.mov_reg_mem_base("eax", "ebx", diag_off + 8 - 5)
        a.add_reg_imm("eax", 1)
        a.mov_mem_reg_base("ebx", diag_off + 8 - 5, "eax")
        a.jmp_rel("next_region")
        a.label("read_success")
        a.mov_mem_imm_base("ebx", diag_off + 0 - 5, 3)
        a.mov_reg_mem_base("edx", "ebx", tmp_off - 5)
        a.cmp_reg_imm("edx", 8)
        a.jcc_rel("b", "next_region")
        a.mov_reg_imm("ebp", 0)
        a.label("scan_loop")
        a.mov_reg_mem_base("edx", "ebx", tmp_off - 5)
        a.sub_reg_imm("edx", 4)
        a.cmp_reg_reg("ebp", "edx")
        a.jcc_rel("ae", "next_region")
        a.lea_reg_base("ecx", "ebx", buf_off - 5)
        a.add_reg_reg("ecx", "ebp")
        a.mov_reg_mem_base("eax", "ecx", 0)
        for index, (first, second) in enumerate(pairs):
            a.cmp_reg_imm("eax", first)
            a.jcc_rel("ne", f"check_next_{index}")
            a.mov_reg_mem_base("edx", "ecx", 4)
            a.cmp_reg_imm("edx", second)
            a.jcc_rel("e", f"hit_{index}")
            a.label(f"check_next_{index}")
        a.jmp_rel("next_dword")
        for index in range(len(pairs)):
            a.label(f"hit_{index}")
            a.mov_reg_mem_base("edx", "ebx", diag_off + 12 - 5)
            a.cmp_reg_imm("edx", result_off + 0x400)
            a.jcc_rel("ae", "done")
            a.mov_reg_reg("ecx", "ebx")
            a.add_reg_reg("ecx", "edx")
            a.sub_reg_imm("ecx", 5)
            a.mov_mem_imm_base("ecx", 0, index)
            a.mov_reg_reg("edx", "esi")
            a.add_reg_reg("edx", "ebp")
            a.mov_mem_reg_base("ecx", 4, "edx")
            a.mov_reg_mem_base("eax", "ebx", diag_off + 12 - 5)
            a.add_reg_imm("eax", 8)
            a.mov_mem_reg_base("ebx", diag_off + 12 - 5, "eax")
            a.jmp_rel("next_dword")
        a.label("next_dword")
        a.add_reg_imm("ebp", 4)
        a.jmp_rel("scan_loop")
        a.label("next_region")
        a.add_reg_imm("esi", 0x1000)
        a.jmp_rel("region_loop")
        a.label("done")
        a.mov_mem_imm_base("ebx", diag_off + 0 - 5, 0xAA)
        a.xor_reg_reg("eax", "eax")
        a.ret()
        return a.link()

    probe = build(0x1000, 0x1010, 0x1020, 0x1500)
    diag_off = len(probe)
    tmp_off = diag_off + 16
    result_off = tmp_off + 4
    buf_off = result_off + 0x400
    code = build(diag_off, tmp_off, result_off, buf_off)
    blob = bytearray(buf_off + 0x1000)
    blob[0:len(code)] = code
    return bytes(blob), {"diag_off": diag_off, "result_off": result_off,
                         "result_capacity": 128}


def build_maxima_root_agent(max_hp, max_mp, api, mp_delta=0x688,
                            hp_offset=0x6D4, start_address=0x10000,
                            end_address=0x7FFF0000):
    """maxHP DWORD'ünü bulup +mp_delta adresinde maxMP'yi doğrular.

    HP sağlık/MP sağlık değerleri doluyken (current == max) eşit-çift
    taraması çalışır; current değerler max'tan farklıysa çalışmaz. Bu ajan
    yalnız maxHP ve maxHP+mp_delta=maxMP koşulunu arar; her aday için
    ikinci bir ReadProcessMemory yapar (sayfa sınırı aşımı güvenli).
    Sonuç kayıtları 8 bayttır: [0][root = maxHP_adresi - hp_offset].
    """
    max_hp = int(max_hp) & 0xFFFFFFFF
    max_mp = int(max_mp) & 0xFFFFFFFF
    if not 0 <= mp_delta <= 0xFFFF or not 0 <= hp_offset <= 0xFFFF:
        raise ValueError("gecersiz ofset")
    if not 0 <= start_address < end_address <= 0x7FFF0000:
        raise ValueError("gecersiz tarama araligi")

    def build(diag_off, tmp_off, result_off, buf_off):
        tmp2_off = tmp_off + 4
        mpval_off = tmp_off + 8
        a = x86_asm.Asm()
        a.call_next_pop("ebx")
        a.xor_reg_reg("eax", "eax")
        for off in (0, 4, 8, 12):
            a.mov_mem_reg_base("ebx", diag_off + off - 5, "eax")
        a.mov_mem_imm_base("ebx", diag_off + 0 - 5, 1)
        a.mov_mem_imm_base("ebx", diag_off + 12 - 5, result_off)
        a.mov_reg_imm("esi", start_address)
        a.label("region_loop")
        a.cmp_reg_imm("esi", end_address)
        a.jcc_rel("ae", "done")
        a.mov_mem_imm_base("ebx", diag_off + 0 - 5, 2)
        a.mov_reg_mem_base("eax", "ebx", diag_off + 4 - 5)
        a.add_reg_imm("eax", 1)
        a.mov_mem_reg_base("ebx", diag_off + 4 - 5, "eax")
        a.push_addr_base("ebx", tmp_off - 5)
        a.push_imm(0x1000)
        a.lea_reg_base("ecx", "ebx", buf_off - 5)
        a.push_reg("ecx")
        a.push_reg("esi")
        a.push_imm(-1)
        a.call_abs(api["ReadProcessMemory"])
        a.test_reg_reg("eax")
        a.jcc_rel("nz", "read_success")
        a.mov_reg_mem_base("eax", "ebx", diag_off + 8 - 5)
        a.add_reg_imm("eax", 1)
        a.mov_mem_reg_base("ebx", diag_off + 8 - 5, "eax")
        a.jmp_rel("next_region")
        a.label("read_success")
        a.mov_mem_imm_base("ebx", diag_off + 0 - 5, 3)
        a.mov_reg_mem_base("edx", "ebx", tmp_off - 5)
        a.cmp_reg_imm("edx", 4)
        a.jcc_rel("b", "next_region")
        a.mov_reg_imm("ebp", 0)
        a.label("scan_loop")
        a.mov_reg_mem_base("edx", "ebx", tmp_off - 5)
        a.sub_reg_imm("edx", 4)
        a.cmp_reg_reg("ebp", "edx")
        a.jcc_rel("ae", "next_region")
        a.lea_reg_base("ecx", "ebx", buf_off - 5)
        a.add_reg_reg("ecx", "ebp")
        a.mov_reg_mem_base("eax", "ecx", 0)
        a.cmp_reg_imm("eax", max_hp)
        a.jcc_rel("ne", "next_dword")
        # Aday: [esi+ebp+mp_delta] ikinci RPM ile okunur.
        a.mov_reg_reg("edx", "esi")
        a.add_reg_reg("edx", "ebp")
        a.add_reg_imm("edx", mp_delta)
        a.push_addr_base("ebx", tmp2_off - 5)
        a.push_imm(4)
        a.lea_reg_base("ecx", "ebx", mpval_off - 5)
        a.push_reg("ecx")
        a.push_reg("edx")
        a.push_imm(-1)
        a.call_abs(api["ReadProcessMemory"])
        a.test_reg_reg("eax")
        a.jcc_rel("z", "next_dword")
        a.mov_reg_mem_base("eax", "ebx", tmp2_off - 5)
        a.cmp_reg_imm("eax", 4)
        a.jcc_rel("b", "next_dword")
        a.mov_reg_mem_base("eax", "ebx", mpval_off - 5)
        a.cmp_reg_imm("eax", max_mp)
        a.jcc_rel("ne", "next_dword")
        a.mov_reg_mem_base("edx", "ebx", diag_off + 12 - 5)
        a.cmp_reg_imm("edx", result_off + 0x400)
        a.jcc_rel("ae", "done")
        a.mov_reg_reg("ecx", "ebx")
        a.add_reg_reg("ecx", "edx")
        a.sub_reg_imm("ecx", 5)
        a.mov_mem_imm_base("ecx", 0, 0)
        a.mov_reg_reg("edx", "esi")
        a.add_reg_reg("edx", "ebp")
        a.sub_reg_imm("edx", hp_offset)
        a.mov_mem_reg_base("ecx", 4, "edx")
        a.mov_reg_mem_base("eax", "ebx", diag_off + 12 - 5)
        a.add_reg_imm("eax", 8)
        a.mov_mem_reg_base("ebx", diag_off + 12 - 5, "eax")
        a.label("next_dword")
        a.add_reg_imm("ebp", 4)
        a.jmp_rel("scan_loop")
        a.label("next_region")
        a.add_reg_imm("esi", 0x1000)
        a.jmp_rel("region_loop")
        a.label("done")
        a.mov_mem_imm_base("ebx", diag_off + 0 - 5, 0xAA)
        a.xor_reg_reg("eax", "eax")
        a.ret()
        return a.link()

    probe = build(0x1000, 0x1010, 0x1020, 0x1500)
    diag_off = len(probe)
    tmp_off = diag_off + 16
    result_off = tmp_off + 16
    buf_off = result_off + 0x400
    code = build(diag_off, tmp_off, result_off, buf_off)
    blob = bytearray(buf_off + 0x1000)
    blob[0:len(code)] = code
    return bytes(blob), {"diag_off": diag_off, "result_off": result_off,
                         "result_capacity": 128}


# HP/MP aday tablosu (SOURCE_VERSIONS.md): kok slot -> karakter nesnesi,
# sonra bu ofsetler. US/Steam kok slotlari surume gore degisir.
VITALS_OFFSETS = ((0x6D4, "maxhp"), (0x6D8, "hp"),
                  (0xD5C, "maxmp"), (0xD60, "mp"))


def build_vitals_probe_agent(addrs, path_str, api):
    """KO icinde calisan ajan: her profil adresini HP/MP zinciri icin yoklar.

    Her A icin 1 + 4 kayit (12 bayt: [A][isaret][deger]):
      [A][0][v]              v = [A]  (kok slot degeri)
      [A][0x6d4][x] ...      x = [v + ofset]  (v makul isaretciyse)
    Okumalar ReadProcessMemory(-1,...) ile yapilir: gecersiz isaretci
    KO'yu cokertmez, deger 0 kalir. 300 ms'de bir yeniden yazilir.

    Blok duzeni: [kod][buf 16B][written 4B][written2 4B][cur 4B][v 4B]
                 [tablo][yol]
    """
    path_bytes = path_str.encode("ascii") + b"\x00"
    count = len(addrs)
    nrec = 1 + len(VITALS_OFFSETS)

    def build(path_off, written_off, written2_off, cur_off, v_off, table_off,
              buf_off):
        a = x86_asm.Asm()

        def write_rec():
            # WriteFile(h, buf, 12, &written, NULL)
            a.lea_reg_base("ecx", "ebx", buf_off - 5)
            a.push_imm(0)
            a.lea_reg_base("eax", "ebx", written_off - 5)
            a.push_reg("eax")
            a.push_imm(12)
            a.push_reg("ecx")
            a.push_reg("edi")
            a.call_abs(api["WriteFile"])

        a.call_next_pop("ebx")
        # CreateFileA(path, GENERIC_WRITE, SHARE_RW, NULL, OPEN_ALWAYS, NORMAL)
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
        a.label("pass_loop")
        a.lea_reg_base("esi", "ebx", table_off - 5)
        a.mov_reg_imm("ebp", 0)
        a.label("scan_loop")
        a.cmp_reg_imm("ebp", count)
        a.jcc_rel("ae", "scan_done")
        a.mov_reg_mem_base("edx", "esi", 0)
        a.add_reg_imm("esi", 4)
        a.mov_mem_reg_base("ebx", cur_off - 5, "edx")
        # kok kayit: [A][0][v]
        a.lea_reg_base("ecx", "ebx", buf_off - 5)
        a.mov_mem_reg_base("ecx", 0, "edx")
        a.mov_mem_imm_base("ecx", 4, 0)
        a.mov_mem_imm_base("ecx", 8, 0)
        a.push_addr_base("ebx", written2_off - 5)
        a.push_imm(4)
        a.lea_reg_base("eax", "ebx", buf_off - 5)
        a.add_reg_imm("eax", 8)
        a.push_reg("eax")
        a.push_reg("edx")
        a.push_imm(-1)
        a.call_abs(api["ReadProcessMemory"])
        write_rec()
        # v = buf[8]
        a.lea_reg_base("ecx", "ebx", buf_off - 5)
        a.mov_reg_mem_base("eax", "ecx", 8)
        a.mov_mem_reg_base("ebx", v_off - 5, "eax")
        for off, _name in VITALS_OFFSETS:
            a.lea_reg_base("ecx", "ebx", buf_off - 5)
            a.mov_mem_imm_base("ecx", 4, off)
            a.mov_mem_imm_base("ecx", 8, 0)
            a.mov_reg_mem_base("edx", "ebx", v_off - 5)
            a.cmp_reg_imm("edx", 0x10000)
            a.jcc_rel("b", f"skip_{off:x}")
            a.cmp_reg_imm("edx", 0x7FFF0000)
            a.jcc_rel("ae", f"skip_{off:x}")
            a.push_addr_base("ebx", written2_off - 5)
            a.push_imm(4)
            a.lea_reg_base("eax", "ebx", buf_off - 5)
            a.add_reg_imm("eax", 8)
            a.push_reg("eax")
            a.mov_reg_reg("eax", "edx")
            a.add_reg_imm("eax", off)
            a.push_reg("eax")
            a.push_imm(-1)
            a.call_abs(api["ReadProcessMemory"])
            a.label(f"skip_{off:x}")
            write_rec()
        a.add_reg_imm("ebp", 1)
        a.jmp_rel("scan_loop")
        a.label("scan_done")
        a.push_imm(300)
        a.call_abs(api["Sleep"])
        a.push_imm(0)
        a.push_imm(0)
        a.push_imm(0)
        a.push_reg("edi")
        a.call_abs(api["SetFilePointer"])
        a.jmp_rel("pass_loop")
        return a.link()

    probe = build(0x1000, 0x1000, 0x1000, 0x1000, 0x1000, 0x1000, 0x1000)
    buf_off = len(probe)
    written_off = buf_off + 16
    written2_off = written_off + 4
    cur_off = written2_off + 4
    v_off = cur_off + 4
    table_off = v_off + 4
    path_off = table_off + count * 4
    code = build(path_off, written_off, written2_off, cur_off, v_off,
                 table_off, buf_off)
    blob = bytearray(path_off)
    blob[0:len(code)] = code
    blob[table_off:table_off + count * 4] = b"".join(
        struct.pack("<I", x & 0xFFFFFFFF) for x in addrs)
    blob[path_off:path_off + len(path_bytes)] = path_bytes
    return bytes(blob), nrec


# --- Dosya tabanli RPC koprusu -------------------------------------
# Launcher icinde kalici calisir: Python komut dosyasini yazar, kopru
# 50 ms'de bir okur, KO uzerinde uygular ve sonucu dosyaya yazar.
# Boylece oyun BIR kez acilirken sinirsiz deneme yapilabilir.
RPC_CMD_OFF = 0x4000        # komut tamponu (0x1000)
RPC_RES_OFF = 0x5000        # sonuc tamponu (0x500)
RPC_SEQ_OFF = 0x5600        # son islenen seq
RPC_WRITTEN_OFF = 0x5604    # WriteFile bayt sayaci
RPC_CMD_PATH_OFF = 0x5700
RPC_RES_PATH_OFF = 0x5900
RPC_PAYLOAD_OFF = 0x100     # komut icinde gonderilecek kod/veri
RPC_MAGIC = 0x31504352      # 'RPC1'


def build_rpc_bridge(api, cmd_path, res_path):
    """Komut dosyasindan is alan kalici kopru shellcode'u (launcher icinde).

    Komut (0x1000 B): [+0]magic [+4]seq [+8]op [+0xC]pid [+0x10]addr
                     [+0x14]size [+0x18]fn [+0x1C]mode [+0x20]nargs
                     [+0x24]args[8] [+0x48]erisim_maskesi [+0x100]kod/veri
    Sonuc (0x500 B): [+0]magic [+4]seq [+8]status [+0xC]eax [+0x10]edx
                     [+0x14]err [+0x18]size [+0x100]veri
    op: 0 = bellek oku, 1 = bellek yaz, 3 = EXEC (kod'u KO'da calistir)

    Doner: (blob, bilgi_sozlugu).
    """
    cmd_bytes = cmd_path.encode("ascii") + b"\x00"
    res_bytes = res_path.encode("ascii") + b"\x00"

    def build(cmd_path_off, res_path_off):
        a = x86_asm.Asm()
        a.call_next_pop("ebx")
        a.mov_mem_imm_base("ebx", RPC_SEQ_OFF - 5, 0)
        a.label("loop")
        # h = CreateFileA(komut, GENERIC_READ, SHARE_RW, 0, OPEN_EXISTING, 0x80, 0)
        # stdcall: son push ilk parametre. Sira: 0, 0x80, 3(OPEN_EXISTING),
        # 0(guvenlik), 7(paylas), 0x80000000(erişim), yol
        a.push_imm(0)
        a.push_imm(0x80)
        a.push_imm(3)
        a.push_imm(0)
        a.push_imm(7)
        a.push_imm(0x80000000)
        a.lea_reg_base("eax", "ebx", cmd_path_off - 5)
        a.push_reg("eax")
        a.call_abs(api["CreateFileA"])
        a.cmp_reg_imm("eax", 0xFFFFFFFF)
        a.jcc_rel("e", "sleep_retry")
        a.test_reg_reg("eax")
        a.jcc_rel("z", "sleep_retry")
        a.mov_reg_reg("esi", "eax")
        # ReadFile(h, cmd, 0x1000, &n, 0)
        a.push_imm(0)
        a.lea_reg_base("eax", "ebx", RPC_WRITTEN_OFF - 5)
        a.push_reg("eax")
        a.push_imm(0x1000)
        a.lea_reg_base("eax", "ebx", RPC_CMD_OFF - 5)
        a.push_reg("eax")
        a.push_reg("esi")
        a.call_abs(api["ReadFile"])
        a.push_reg("esi")
        a.call_abs(api["CloseHandle"])
        # seq != 0 ve onceki seq'den farkli olmali
        a.mov_reg_mem_base("eax", "ebx", RPC_CMD_OFF + 4 - 5)
        a.test_reg_reg("eax")
        a.jcc_rel("z", "sleep_retry")
        a.mov_reg_mem_base("ecx", "ebx", RPC_SEQ_OFF - 5)
        a.xor_reg_reg("eax", "ecx")
        a.jcc_rel("z", "sleep_retry")
        a.mov_reg_mem_base("ecx", "ebx", RPC_CMD_OFF + 4 - 5)
        a.mov_mem_reg_base("ebx", RPC_SEQ_OFF - 5, "ecx")
        # sonuc basligini hazirla
        a.mov_mem_imm_base("ebx", RPC_RES_OFF - 5, RPC_MAGIC)
        a.mov_mem_reg_base("ebx", RPC_RES_OFF + 4 - 5, "ecx")
        for off in (8, 0xC, 0x10, 0x14, 0x18):
            a.mov_mem_imm_base("ebx", RPC_RES_OFF + off - 5, 0)
        # op dagitimi
        a.mov_reg_mem_base("eax", "ebx", RPC_CMD_OFF + 8 - 5)
        a.test_reg_reg("eax")
        a.jcc_rel("z", "op_read")
        a.cmp_reg_imm("eax", 1)
        a.jcc_rel("e", "op_write")
        a.cmp_reg_imm("eax", 3)
        a.jcc_rel("e", "op_exec")
        a.mov_mem_imm_base("ebx", RPC_RES_OFF + 8 - 5, 0xFF)
        a.jmp_rel("do_write_res")

        a.label("op_read")
        a.call_rel("open_ko")
        a.test_reg_reg("eax")
        a.jcc_rel("z", "open_fail")
        a.mov_reg_reg("esi", "eax")
        # RPM(h, addr, &res[0x100], size, &res[0x18])
        a.push_addr_base("ebx", RPC_WRITTEN_OFF - 5)
        a.push_reg_base("ebx", RPC_CMD_OFF + 0x14 - 5)
        a.lea_reg_base("edx", "ebx", RPC_RES_OFF + 0x100 - 5)
        a.push_reg("edx")
        a.push_reg_base("ebx", RPC_CMD_OFF + 0x10 - 5)
        a.push_reg("esi")
        a.call_abs(api["ReadProcessMemory"])
        a.test_reg_reg("eax")
        a.jcc_rel("nz", "read_ok")
        a.mov_mem_imm_base("ebx", RPC_RES_OFF + 8 - 5, 2)
        a.call_abs(api["GetLastError"])
        a.mov_mem_reg_base("ebx", RPC_RES_OFF + 0x14 - 5, "eax")
        a.label("read_ok")
        # veri uzunlugu = okunan bayt sayisi
        a.mov_reg_mem_base("eax", "ebx", RPC_WRITTEN_OFF - 5)
        a.mov_mem_reg_base("ebx", RPC_RES_OFF + 0x18 - 5, "eax")
        a.push_reg("esi")
        a.call_abs(api["CloseHandle"])
        a.jmp_rel("do_write_res")

        a.label("op_write")
        a.call_rel("open_ko")
        a.test_reg_reg("eax")
        a.jcc_rel("z", "open_fail")
        a.mov_reg_reg("esi", "eax")
        # WPM(h, addr, &cmd[0x100], size, &res[0x18])
        a.push_addr_base("ebx", RPC_WRITTEN_OFF - 5)
        a.push_reg_base("ebx", RPC_CMD_OFF + 0x14 - 5)
        a.lea_reg_base("edx", "ebx", RPC_CMD_OFF + RPC_PAYLOAD_OFF - 5)
        a.push_reg("edx")
        a.push_reg_base("ebx", RPC_CMD_OFF + 0x10 - 5)
        a.push_reg("esi")
        a.call_abs(api["WriteProcessMemory"])
        a.test_reg_reg("eax")
        a.jcc_rel("nz", "write_ok")
        a.mov_mem_imm_base("ebx", RPC_RES_OFF + 8 - 5, 3)
        a.call_abs(api["GetLastError"])
        a.mov_mem_reg_base("ebx", RPC_RES_OFF + 0x14 - 5, "eax")
        a.label("write_ok")
        a.push_reg("esi")
        a.call_abs(api["CloseHandle"])
        a.jmp_rel("do_write_res")

        # --- EXEC: komuttaki kodu KO'da calistir ---
        a.label("op_exec")
        a.call_rel("open_ko")
        a.test_reg_reg("eax")
        a.jcc_rel("z", "open_fail")
        a.mov_reg_reg("esi", "eax")                 # h
        # page = VirtualAllocEx(h, 0, size, 0x3000, 0x40)
        a.push_imm(0x40)
        a.push_imm(0x3000)
        a.push_reg_base("ebx", RPC_CMD_OFF + 0x14 - 5)
        a.push_imm(0)
        a.push_reg("esi")
        a.call_abs(api["VirtualAllocEx"])
        a.test_reg_reg("eax")
        a.jcc_rel("nz", "exec_alloc_ok")
        a.mov_mem_imm_base("ebx", RPC_RES_OFF + 8 - 5, 4)
        a.call_abs(api["GetLastError"])
        a.mov_mem_reg_base("ebx", RPC_RES_OFF + 0x14 - 5, "eax")
        a.push_reg("esi")
        a.call_abs(api["CloseHandle"])
        a.jmp_rel("do_write_res")
        a.label("exec_alloc_ok")
        a.mov_mem_reg_base("ebx", RPC_RES_OFF + 0xC - 5, "eax")   # eax = page
        a.mov_reg_reg("edi", "eax")                 # page
        # WPM(h, page, &cmd[0x100], size, &res[0x18])
        a.push_addr_base("ebx", RPC_WRITTEN_OFF - 5)
        a.push_reg_base("ebx", RPC_CMD_OFF + 0x14 - 5)
        a.lea_reg_base("eax", "ebx", RPC_CMD_OFF + RPC_PAYLOAD_OFF - 5)
        a.push_reg("eax")
        a.push_reg("edi")
        a.push_reg("esi")
        a.call_abs(api["WriteProcessMemory"])
        a.test_reg_reg("eax")
        a.jcc_rel("nz", "exec_wpm_ok")
        a.mov_mem_imm_base("ebx", RPC_RES_OFF + 8 - 5, 5)
        a.call_abs(api["GetLastError"])
        a.mov_mem_reg_base("ebx", RPC_RES_OFF + 0x14 - 5, "eax")
        a.push_reg("esi")
        a.call_abs(api["CloseHandle"])
        a.jmp_rel("do_write_res")
        a.label("exec_wpm_ok")
        # CreateRemoteThread(h, 0, 0, page, 0, 0, &res[0x18])
        a.push_addr_base("ebx", RPC_WRITTEN_OFF - 5)
        a.push_imm(0)
        a.push_imm(0)
        a.push_reg("edi")
        a.push_imm(0)
        a.push_imm(0)
        a.push_reg("esi")
        a.call_abs(api["CreateRemoteThread"])
        a.mov_mem_reg_base("ebx", RPC_RES_OFF + 0x10 - 5, "eax")  # thread
        a.test_reg_reg("eax")
        a.jcc_rel("nz", "exec_ok")
        a.mov_mem_imm_base("ebx", RPC_RES_OFF + 8 - 5, 6)
        a.call_abs(api["GetLastError"])
        a.mov_mem_reg_base("ebx", RPC_RES_OFF + 0x14 - 5, "eax")
        a.label("exec_ok")
        a.push_reg("esi")
        a.call_abs(api["CloseHandle"])
        a.jmp_rel("do_write_res")

        a.label("open_fail")
        a.mov_mem_imm_base("ebx", RPC_RES_OFF + 8 - 5, 1)
        a.call_abs(api["GetLastError"])
        a.mov_mem_reg_base("ebx", RPC_RES_OFF + 0x14 - 5, "eax")

        a.label("do_write_res")
        # h = CreateFileA(sonuc, GENERIC_WRITE, SHARE_RW, 0, CREATE_ALWAYS, 0x80, 0)
        a.push_imm(0)
        a.push_imm(0x80)
        a.push_imm(2)
        a.push_imm(0)
        a.push_imm(3)
        a.push_imm(0x40000000)
        a.lea_reg_base("eax", "ebx", res_path_off - 5)
        a.push_reg("eax")
        a.call_abs(api["CreateFileA"])
        a.cmp_reg_imm("eax", 0xFFFFFFFF)
        a.jcc_rel("e", "post")
        a.test_reg_reg("eax")
        a.jcc_rel("z", "post")
        a.mov_reg_reg("esi", "eax")
        # WriteFile(h, res, 0x100 + n, &written, 0)
        a.push_imm(0)
        a.lea_reg_base("eax", "ebx", RPC_WRITTEN_OFF - 5)
        a.push_reg("eax")
        a.mov_reg_mem_base("ecx", "ebx", RPC_RES_OFF + 0x18 - 5)
        a.add_reg_imm("ecx", 0x100)
        a.push_reg("ecx")
        a.lea_reg_base("ecx", "ebx", RPC_RES_OFF - 5)
        a.push_reg("ecx")
        a.push_reg("esi")
        a.call_abs(api["WriteFile"])
        a.push_reg("esi")
        a.call_abs(api["CloseHandle"])
        a.label("post")
        a.push_imm(30)
        a.call_abs(api["Sleep"])
        a.jmp_rel("loop")
        a.label("sleep_retry")
        a.push_imm(50)
        a.call_abs(api["Sleep"])
        a.jmp_rel("loop")

        # --- alt yordam: h = OpenProcess(mask, 0, cmd.pid) ---
        # mask cmd[0x48]'den okunur; 0 ise varsayilan 0x1FFFFF.
        a.label("open_ko")
        a.push_reg_base("ebx", RPC_CMD_OFF + 0xC - 5)
        a.push_imm(0)
        a.mov_reg_mem_base("eax", "ebx", RPC_CMD_OFF + 0x48 - 5)
        a.test_reg_reg("eax")
        a.jcc_rel("nz", "mask_ok")
        a.mov_reg_imm("eax", 0x1FFFFF)
        a.label("mask_ok")
        a.push_reg("eax")
        a.call_abs(api["OpenProcess"])
        a.ret()
        return a.link()

    probe = build(0x1000, 0x1000)
    code_len = len(probe)
    cmd_path_off = max(RPC_CMD_PATH_OFF, (code_len + 0xF) & ~0xF)
    res_path_off = cmd_path_off + ((len(cmd_bytes) + 0xF) & ~0xF)
    code = build(cmd_path_off, res_path_off)
    assert len(code) == code_len
    size = res_path_off + len(res_bytes)
    blob = bytearray(size)
    blob[0:len(code)] = code
    blob[cmd_path_off:cmd_path_off + len(cmd_bytes)] = cmd_bytes
    blob[res_path_off:res_path_off + len(res_bytes)] = res_bytes
    return bytes(blob), {"cmd_off": cmd_path_off, "res_off": res_path_off,
                         "size": size}


def run_code_at(pid, addr, timeout_ms=10000, wait=True):
    """Hedef surecte ZATEN yazili olan bir adresteki kodu calistirir.

    wait=False: is parcaciginin bitmesini beklemeden doner (sonsuz
    dongulu kopru/ajan kodlari icin).
    """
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
        if not wait:
            k.CloseHandle(ht)
            return True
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
