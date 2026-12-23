import sys

REPO = r"C:\Users\hakan\OneDrive\Masaüstü\farmex-rebuild-inceleme\farmex_rebuild"
sys.path.insert(0, REPO)
import ko_bridge as kb
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

api = kb.kernel32_api_addresses(0x75910000)
agent, _ = kb.build_dump_agent(0x400000, 0x1000, r"C:\Temp\botrun\agent_test.bin", api)
blob = kb.build_bridge_blob(api, agent)
print("blob", len(blob), "byte")
print("API:", {k: hex(v) for k, v in sorted(api.items())})
print()
md = Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True; md.skipdata = True
for ins in md.disasm(blob[:0x400], 0):
    if ins.id == 0:
        continue
    print(f"{ins.address:#06x}: {ins.mnemonic:8} {ins.op_str}")
