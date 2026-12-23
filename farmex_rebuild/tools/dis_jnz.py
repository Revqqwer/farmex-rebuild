import sys

REPO = r"C:\Users\hakan\OneDrive\Masaüstü\farmex-rebuild-inceleme\farmex_rebuild"
sys.path.insert(0, REPO)
import x86_asm
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

a = x86_asm.Asm()
a.call_next_pop("ebx")
a.mov_reg_imm("ecx", 3)
a.label("lp")
a.sub_reg_imm("ecx", 1)
a.jcc_rel("nz", "lp")
a.xor_reg_reg("eax", "eax")
a.ret()

print("fixups:", a.fixups)
print("labels:", {k: hex(v) for k, v in a.labels.items()})
code = a.link()
print("hex:", code.hex())
print("len", len(code))
md = Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True; md.skipdata = True
for ins in md.disasm(code, 0):
    if ins.id == 0:
        continue
    print(f"{ins.address:#06x}: {ins.bytes.hex():18} {ins.mnemonic} {ins.op_str}")
