"""x86_asm ve kopru blogu icin dogrulama testleri (capstone tabanli).

Kritik hata 2026-12-22'de bulundu: kosul atlamalari 0F 8x rel32
kodlanmali (0x85 tek baytlik rel8 JNZ'dir) ve rel32 alani
opcode+1 degil opcode+2'de durmali. Bu testler her iki durumu da
kilitleyen regresyon testleridir.
"""
import unittest

import x86_asm
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

MD = Cs(CS_ARCH_X86, CS_MODE_32)
MD.detail = True
MD.skipdata = True


def disasm(code):
    out = []
    for ins in MD.disasm(code, 0):
        if ins.id == 0:
            continue
        out.append(ins)
    return out


def branch_targets(code):
    """Kod icindeki tum dallanma hedeflerini (ofset listesi) doner."""
    targets = []
    for ins in disasm(code):
        if ins.mnemonic.startswith("j") and ins.op_str.startswith("0x"):
            targets.append(int(ins.op_str, 16))
    return targets


class X86AsmTests(unittest.TestCase):
    def test_jcc_uses_two_byte_opcode(self):
        a = x86_asm.Asm()
        a.nop()
        a.label("L")
        a.jcc_rel("nz", "L")
        code = a.link()
        self.assertEqual(code[1], 0x0F, "jcc 0F prefix kullanmali")
        self.assertEqual(code[2], 0x85, "jnz opcode 0x85 (0F 85 formu)")

    def test_jcc_rel32_field_position(self):
        # 0F 85 + rel32: ofset alani opcode+2'de, sonraki komut pos+6'da
        a = x86_asm.Asm()
        a.nop()               # 0
        a.label("L")          # 1
        a.jcc_rel("nz", "L")  # 1: 0F 85 rel32
        code = a.link()
        rel = int.from_bytes(code[3:7], "little", signed=True)
        target = 1 + 6 + rel
        self.assertEqual(target, 1, "jnz hedefi etikete donmeli")

    def test_backward_jump_target_is_instruction_boundary(self):
        a = x86_asm.Asm()
        a.call_next_pop("ebx")
        a.mov_reg_imm("ecx", 3)
        a.label("lp")
        a.sub_reg_imm("ecx", 1)
        a.jcc_rel("nz", "lp")
        a.xor_reg_reg("eax", "eax")
        a.ret()
        code = a.link()
        # jnz opcode konumunu bayttan bul (0F 85)
        pos = code.find(b"\x0f\x85")
        self.assertGreater(pos, 0)
        rel = int.from_bytes(code[pos + 2:pos + 6], "little", signed=True)
        target = pos + 6 + rel
        self.assertEqual(target, code.find(b"\x83\xe9"), "jnz etikete donmeli")

    def test_forward_jump_target_is_boundary(self):
        a = x86_asm.Asm()
        a.jcc_rel("nz", "skip")
        a.nop()
        a.nop()
        a.label("skip")
        a.ret()
        code = a.link()
        pos = code.find(b"\x0f\x85")
        rel = int.from_bytes(code[pos + 2:pos + 6], "little", signed=True)
        target = pos + 6 + rel
        self.assertEqual(target, len(code) - 1, "ileri atlamada hedef 'skip'")

    def test_push_imm_large_value(self):
        # 0x80000000 imzali paketleme hatasina takilmamali
        a = x86_asm.Asm()
        a.push_imm(0x80000000)
        code = a.link()
        self.assertEqual(code, b"\x68\x00\x00\x00\x80")
        insns = disasm(code)
        self.assertEqual(insns[0].mnemonic, "push")
        self.assertEqual(insns[0].op_str, "0x80000000")

    def test_call_mem_base_encoding(self):
        a = x86_asm.Asm()
        a.call_mem_base("ebx", 0x40)
        code = a.link()
        self.assertEqual(code[:2], b"\xff\x93", "call [ebx+disp32]")
        self.assertEqual(int.from_bytes(code[2:6], "little"), 0x40)
        insns = disasm(code)
        self.assertEqual(insns[0].mnemonic, "call")
        self.assertIn("ebx", insns[0].op_str)

    def test_call_abs_encoding(self):
        a = x86_asm.Asm()
        a.call_abs(0x12345678)
        code = a.link()
        self.assertEqual(code[:5], b"\xb8\x78\x56\x34\x12")
        self.assertEqual(code[5], 0xFF)
        self.assertEqual(code[6], 0xD0)   # call eax

    def test_lea_base_and_mov_base_encodings(self):
        a = x86_asm.Asm()
        a.lea_reg_base("eax", "ebx", 0x400)
        a.mov_reg_mem_base("eax", "ebx", 0x40)
        a.mov_mem_reg_base("ebx", 0x40, "eax")
        a.mov_mem_imm_base("ebx", 0x40, 0x128)
        code = a.link()
        insns = disasm(code)
        self.assertEqual(len(insns), 4)
        self.assertEqual(insns[0].mnemonic, "lea")
        self.assertEqual(insns[1].mnemonic, "mov")
        self.assertEqual(insns[2].mnemonic, "mov")
        self.assertEqual(insns[3].mnemonic, "mov")

    def test_pic_base_calculation(self):
        # call $+5 ; pop ebx  ->  ebx = kod baslangici + 5
        a = x86_asm.Asm()
        a.call_next_pop("ebx")
        a.mov_reg_mem_base("eax", "ebx", 0)
        code = a.link()
        insns = disasm(code)
        self.assertEqual(insns[0].mnemonic, "call")
        self.assertEqual(insns[1].mnemonic, "pop")
        self.assertEqual(insns[1].op_str, "ebx")

    def test_conditional_branch_decodes_as_jump(self):
        # capstone 'jne'/'jnz' gormeli (0F 85 formu), 'test' degil
        a = x86_asm.Asm()
        a.nop()
        a.label("L")
        a.jcc_rel("nz", "L")
        code = a.link()
        mnemonics = [i.mnemonic for i in disasm(code)]
        self.assertTrue(any(m in ("jnz", "jne") for m in mnemonics),
                        f"jnz/jne bekleniyordu: {mnemonics}")
        self.assertNotIn("test", mnemonics)
    def test_add_and_cmp_register_encodings(self):
        a = x86_asm.Asm()
        a.add_reg_reg("eax", "ecx")
        a.cmp_reg_reg("eax", "ecx")
        code = a.link()
        self.assertEqual(code, b"\x03\xc1\x3b\xc1")
        insns = disasm(code)
        self.assertEqual(insns[0].mnemonic, "add")
        self.assertEqual(insns[0].op_str, "eax, ecx")
        self.assertEqual(insns[1].mnemonic, "cmp")
        self.assertEqual(insns[1].op_str, "eax, ecx")


if __name__ == "__main__":
    unittest.main()
