import sys

REPO = r"C:\Users\hakan\OneDrive\Masaüstü\farmex-rebuild-inceleme\farmex_rebuild"
sys.path.insert(0, REPO)
import ko_bridge as kb
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

api = kb.kernel32_api_addresses(0x75910000)
agent, _ = kb.build_dump_agent(0x400000, 0x1000, r"C:\Temp\botrun\agent_test.bin", api)
blob = kb.build_bridge_blob(api, agent)

print("hex 0x00-0x140:")
for off in range(0, 0x140, 16):
    print(f"{off:#06x}: {blob[off:off+16].hex()}")

print()
print("--- 0xc0'ten itibaren duz cozumleme ---")
md = Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True; md.skipdata = True
start = 0xc8
for ins in md.disasm(blob[start:start+0x40], start):
    if ins.id == 0:
        continue
    print(f"{ins.address:#06x}: {ins.bytes.hex():20} {ins.mnemonic} {ins.op_str}")
