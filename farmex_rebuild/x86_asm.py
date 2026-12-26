"""Mini x86-32 assembler (yalnizca ihtiyacimiz olan komutlar).

Amac: hedef surecin icinde calisacak shellcode (worker) uretmek.
Desteklenen komutlar:
  push imm32 / push reg / pop reg
  mov reg, imm32 / mov reg, reg / mov [disp32], reg / mov [disp32], imm32
  mov reg, [disp32] / mov reg, [esp+disp8]
  add reg, imm32 / sub reg, imm32
  lea reg, [reg+disp32]
  xor reg, reg
  call [disp32]      ; call dword ptr [addr]
  call rel32
  ret / nop
"""
import struct

REGS = {"eax": 0, "ecx": 1, "edx": 2, "ebx": 3, "esp": 4, "ebp": 5, "esi": 6, "edi": 7}
NAMES = {v: k for k, v in REGS.items()}


class Asm:
    def __init__(self):
        self.buf = bytearray()
        self.labels = {}
        self.fixups = []

    # --- veri/etiket ---
    def label(self, name):
        self.labels[name] = len(self.buf)
        return self

    def db(self, *vals):
        for v in vals:
            self.buf.append(v & 0xFF)
        return self

    def dw(self, val):
        self.buf += struct.pack("<I", val & 0xFFFFFFFF)
        return self

    def dd(self, val):
        self.buf += struct.pack("<I", val & 0xFFFFFFFF)
        return self

    def align(self, n):
        while len(self.buf) % n:
            self.buf.append(0)
        return self

    def here(self):
        return len(self.buf)

    # --- komutlar ---
    def push_imm(self, val):
        self.buf += b"\x68" + struct.pack("<I", val & 0xFFFFFFFF)
        return self

    def push_reg(self, reg):
        self.buf.append(0x50 + REGS[reg])
        return self

    def pop_reg(self, reg):
        self.buf.append(0x58 + REGS[reg])
        return self

    def mov_reg_imm(self, reg, val):
        self.buf.append(0xB8 + REGS[reg])
        self.buf += struct.pack("<I", val & 0xFFFFFFFF)
        return self

    def mov_reg_reg(self, dst, src):
        self.buf.append(0x89)
        self.buf.append(0xC0 | (REGS[src] << 3) | REGS[dst])
        return self

    def mov_mem_reg(self, disp, reg):
        # mov [disp32], reg
        self.buf.append(0x89)
        self.buf.append(0x05 | (REGS[reg] << 3))
        self.buf += struct.pack("<I", disp & 0xFFFFFFFF)
        return self

    def mov_mem_imm(self, disp, val):
        # mov [disp32], imm32
        self.buf.append(0xC7)
        self.buf.append(0x05)
        self.buf += struct.pack("<I", disp & 0xFFFFFFFF)
        self.buf += struct.pack("<I", val & 0xFFFFFFFF)
        return self

    def mov_reg_mem(self, reg, disp):
        # mov reg, [disp32]
        self.buf.append(0x8B)
        self.buf.append(0x05 | (REGS[reg] << 3))
        self.buf += struct.pack("<I", disp & 0xFFFFFFFF)
        return self

    def mov_reg_mem_esp(self, reg, disp8):
        # mov reg, [esp+disp8]
        self.buf.append(0x8B)
        self.buf.append(0x44 | (REGS[reg] << 3))
        self.buf.append(disp8 & 0xFF)
        return self

    def add_reg_imm(self, reg, val):
        if -128 <= val <= 127:
            self.buf.append(0x83)
            self.buf.append(0xC0 | REGS[reg])
            self.buf.append(val & 0xFF)
        else:
            self.buf.append(0x81)
            self.buf.append(0xC0 | REGS[reg])
            self.buf += struct.pack("<I", val & 0xFFFFFFFF)
        return self

    def sub_reg_imm(self, reg, val):
        if -128 <= val <= 127:
            self.buf.append(0x83)
            self.buf.append(0xE8 | REGS[reg])
            self.buf.append(val & 0xFF)
        else:
            self.buf.append(0x81)
            self.buf.append(0xE8 | REGS[reg])
            self.buf += struct.pack("<I", val & 0xFFFFFFFF)
        return self

    def lea_reg_mem(self, reg, base, disp):
        # lea reg, [base+disp32]
        self.buf.append(0x8D)
        self.buf.append(0x05 | (REGS[reg] << 3) | (REGS[base] << 0) if False else
                         (0x00 | (REGS[reg] << 3) | REGS[base]))
        self.buf += struct.pack("<I", disp & 0xFFFFFFFF)
        return self

    def add_reg_reg(self, dst, src):
        # add dst, src: ModRM.reg = dst, ModRM.r/m = src
        self.buf.append(0x03)
        self.buf.append(0xC0 | (REGS[dst] << 3) | REGS[src])
        return self

    def cmp_reg_reg(self, dst, src):
        # cmp dst, src: ModRM.reg = dst, ModRM.r/m = src
        self.buf.append(0x3B)
        self.buf.append(0xC0 | (REGS[dst] << 3) | REGS[src])
        return self

    def xor_reg_reg(self, dst, src):
        self.buf.append(0x31)
        self.buf.append(0xC0 | (REGS[src] << 3) | REGS[dst])
        return self

    def call_mem(self, addr):
        """call dword ptr [addr]  -> [addr] icindeki ADRESI cagirir (IAT stili)."""
        self.buf.append(0xFF)
        self.buf.append(0x15)
        self.buf += struct.pack("<I", addr & 0xFFFFFFFF)
        return self

    def call_mem_base(self, base, disp):
        """call dword ptr [base+disp32] -> PIC: eax/ecx/edx'i ezmeden cagirir."""
        self.buf.append(0xFF)
        self.buf.append(0x93)
        self.buf += struct.pack("<I", disp & 0xFFFFFFFF)
        return self

    def call_abs(self, addr, tmp="eax"):
        """mov tmp, addr ; call tmp  -> ADRESI DOGRUDAN cagirir.

        Not: 'call dword ptr [addr]' IAT stili oldugu icin [addr] icindeki
        degeri cagirir; biz fonksiyonun kendi adresini cagirmak istiyoruz.
        """
        self.mov_reg_imm(tmp, addr)
        self.call_reg(tmp)
        return self

    def call_rel(self, target_label):
        # iki gecislilik: konum bilinmiyor, ileride yamalanir
        pos = len(self.buf)
        self.buf += b"\xE8\x00\x00\x00\x00"
        self.fixups.append((pos, target_label, 1, 5))
        return self

    def call_reg(self, reg):
        # call reg
        self.buf.append(0xFF)
        self.buf.append(0xD0 | REGS[reg])
        return self

    def rep_movsb(self):
        # rep movsb: [esi] -> [edi], ecx bayt
        self.buf += b"\xf3\xa4"
        return self

    def ret(self):
        self.buf.append(0xC3)
        return self

    def nop(self):
        self.buf.append(0x90)
        return self

    def jmp_rel(self, target_label):
        pos = len(self.buf)
        self.buf += b"\xE9\x00\x00\x00\x00"
        self.fixups.append((pos, target_label, 1, 5))
        return self

    def jcc_rel(self, cond, target_label):
        # 32-bit ofsetli kosul atlamasi: 0F 8x rel32
        # (0x85 tek baytlik rel8 JNZ'dir - 32-bit ofset Icin 0F 85 gerekir)
        codes = {"o": 0x80, "no": 0x81, "b": 0x82, "ae": 0x83, "e": 0x84,
                 "ne": 0x85, "be": 0x86, "a": 0x87, "s": 0x88, "ns": 0x89,
                 "p": 0x8A, "np": 0x8B, "l": 0x8C, "ge": 0x8D, "le": 0x8E,
                 "g": 0x8F, "z": 0x84, "nz": 0x85}
        pos = len(self.buf)
        self.buf.append(0x0F)
        self.buf.append(codes[cond])
        self.buf += b"\x00\x00\x00\x00"
        # rel32 alani: pos+2 (0F 8x + rel32)
        self.fixups.append((pos, target_label, 2, 6))
        return self

    def cmp_mem_imm(self, disp, val):
        # cmp dword ptr [disp32], imm32
        self.buf.append(0x81)
        self.buf.append(0x3D)
        self.buf += struct.pack("<I", disp & 0xFFFFFFFF)
        self.buf += struct.pack("<I", val & 0xFFFFFFFF)
        return self

    def test_reg_reg(self, reg):
        # test reg, reg
        self.buf.append(0x85)
        self.buf.append(0xC0 | (REGS[reg] << 3) | REGS[reg])
        return self

    def or_reg_imm(self, reg, val):
        # or reg, imm32
        self.buf.append(0x81)
        self.buf.append(0xC8 | REGS[reg])
        self.buf += struct.pack("<I", val & 0xFFFFFFFF)
        return self

    def call_next_pop(self, reg):
        """call $+5 ; pop reg  -> reg = (kod baslangici + 5)"""
        self.buf += b"\xE8\x00\x00\x00\x00"
        self.buf.append(0x58 + REGS[reg])
        return self

    def mov_reg_mem_base(self, reg, base, disp):
        """mov reg, [base+disp32]"""
        self.buf.append(0x8B)
        self.buf.append(0x80 | (REGS[reg] << 3) | REGS[base])
        self.buf += struct.pack("<I", disp & 0xFFFFFFFF)
        return self

    def mov_mem_reg_base(self, base, disp, reg):
        """mov [base+disp32], reg"""
        self.buf.append(0x89)
        self.buf.append(0x80 | (REGS[reg] << 3) | REGS[base])
        self.buf += struct.pack("<I", disp & 0xFFFFFFFF)
        return self

    def mov_mem_imm_base(self, base, disp, val):
        """mov dword ptr [base+disp32], imm32"""
        self.buf.append(0xC7)
        self.buf.append(0x80 | REGS[base])
        self.buf += struct.pack("<I", disp & 0xFFFFFFFF)
        self.buf += struct.pack("<I", val & 0xFFFFFFFF)
        return self

    def cmp_mem_imm_base(self, base, disp, val):
        """cmp dword ptr [base+disp32], imm32"""
        self.buf.append(0x81)
        self.buf.append(0xB8 | REGS[base])
        self.buf += struct.pack("<I", disp & 0xFFFFFFFF)
        self.buf += struct.pack("<I", val & 0xFFFFFFFF)
        return self

    def push_reg_base(self, base, disp):
        """push dword ptr [base+disp32]"""
        self.buf.append(0xFF)
        self.buf.append(0xB0 | REGS[base])
        self.buf += struct.pack("<I", disp & 0xFFFFFFFF)
        return self

    def cmp_reg_imm(self, reg, val):
        """cmp reg, imm32"""
        self.buf.append(0x81)
        self.buf.append(0xF8 | REGS[reg])
        self.buf += struct.pack("<I", val & 0xFFFFFFFF)
        return self

    def lea_reg_base(self, reg, base, disp):
        """lea reg, [base+disp32]  -> reg = adres"""
        self.buf.append(0x8D)
        self.buf.append(0x80 | (REGS[reg] << 3) | REGS[base])
        self.buf += struct.pack("<I", disp & 0xFFFFFFFF)
        return self

    def push_addr_base(self, base, disp, tmp="eax"):
        """push base+disp32 (ADRESI it - degeri degil)"""
        self.lea_reg_base(tmp, base, disp)
        self.push_reg(tmp)
        return self

    def link(self):
        # fixups: (pos, label, rel_off, next_len)
        # next_len = atlamadan sonraki komutun ofseti (opcode uzunlugu + rel alani)
        for pos, lbl, off, next_len in self.fixups:
            target = self.labels[lbl]
            rel = target - (pos + next_len)
            self.buf[pos + off:pos + off + 4] = struct.pack("<i", rel)
        return bytes(self.buf)
