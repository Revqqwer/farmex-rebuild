"""Profil degerlerinin dogasini inceler (adres mi, ofset mi?).

Kok alan (+0x40) profilde yok; degerler KO icindeki gercek adres/ofset
olabilir. Degerler gosterilir (kimlik bilgisi degil, adres/ofset).
"""
import sys

REPO = r"C:\Users\hakan\OneDrive\Masaüstü\farmex-rebuild-inceleme\farmex_rebuild"
sys.path.insert(0, REPO)

import damon_profile
import damon_session
import farmex_bot
from damon_profile_keys import MODE1_PROFILE_KEYS

user_id, password = farmex_bot.read_bot_credentials()
session, status, payload = damon_session.establish_session(
    user_id, password, mode_byte=1, flag_byte=1)
print("durum:", status, "yuk:", len(payload))
entries = damon_profile.parse_profile_payload(payload)
filled = damon_profile.apply_profile(entries, 1)

vals = [(off, v) for off, v in sorted(filled.items()) if v]
print(f"dolu alan: {len(vals)}")
for off, v in vals[:30]:
    tag = ""
    if 0x00400000 <= v < 0x02000000:
        tag = "KO goruntusu adresi?"
    elif v < 0x10000:
        tag = "kucuk ofset"
    print(f"  alan +{off:#06x} = {v:#010x}  {tag}")
print("...")
big = [v for _o, v in vals if v > 0x10000000]
print("0x10000000 uzeri deger sayisi:", len(big))
