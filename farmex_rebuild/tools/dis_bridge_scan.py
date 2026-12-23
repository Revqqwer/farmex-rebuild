import sys

REPO = r"C:\Users\hakan\OneDrive\Masaüstü\farmex-rebuild-inceleme\farmex_rebuild"
sys.path.insert(0, REPO)
import ko_bridge as kb
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

bases = kb.module_bases_32(["kernel32.dll", "kernelbase.dll",
                            "user32.dll", "win32u.dll"])
api = kb.kernel32_api_addresses(bases)
agent, _ = kb.build_profile_scan_agent([0x401000], r"C:\Temp\botrun\x.bin", api)
code = kb.build_bridge_shellcode(api, len(agent))
print("kopru kodu", len(code), "bayt")
md = Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True; md.skipdata = True
for ins in md.disasm(code, 0):
    if ins.id == 0:
        continue
    print(f"{ins.address:#06x}: {ins.bytes.hex():18} {ins.mnemonic} {ins.op_str}")
