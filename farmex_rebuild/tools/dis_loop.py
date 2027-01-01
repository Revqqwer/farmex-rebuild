import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.expandvars(r"%USERPROFILE%\AppData\Local\Temp\opencode"))
import ko_bridge as kb
import x86_asm
from micro_test2 import code_next_loop, code_four_cmp  # noqa: F401

api = kb.kernel32_api_addresses(0x75910000)
ENTRY = kb.BRIDGE_ENTRY_OFF - 5


def code_next_loop():
    a = x86_asm.Asm()
    a.call_next_pop("ebx")
    a.push_imm(0)
    a.push_imm(2)
    a.call_abs(api["CreateToolhelp32Snapshot"])
    a.mov_reg_reg("esi", "eax")
    a.lea_reg_base("eax", "ebx", ENTRY)
    a.mov_mem_imm_base("ebx", ENENTRY if False else ENTRY, 0x128)
    a.push_reg("eax")
    a.push_reg("esi")
    a.call_abs(api["Process32First"])
    a.label("lp")
    a.lea_reg_base("eax", "ebx", ENTRY)
    a.push_reg("eax")
    a.push_reg("esi")
    a.call_abs(api["Process32Next"])
    a.test_reg_reg("eax")
    a.jcc_rel("nz", "lp")
    a.push_reg("esi")
    a.call_abs(api["CloseHandle"])
    a.push_imm(50)
    a.call_abs(api["Sleep"])
    a.xor_reg_reg("eax", "eax")
    a.ret()
    return a.link()


code = code_next_loop()
print("len", len(code))
for off in range(0, len(code), 16):
    print(f"{off:#06x}: {code[off:off+16].hex()}")

print("\n--- capstone (0x30'dan) ---")
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
md = Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True; md.skipdata = True
for ins in md.disasm(code[0x30:], 0x30):
    if ins.id == 0:
        continue
    print(f"{ins.address:#06x}: {ins.bytes.hex():16} {ins.mnemonic} {ins.op_str}")
