"""Profil yuku analizi: gelen kayitlar hangi anahtar tablosuyla eslesiyor?

Cikti: kayit sayisi, eslesen anahtar sayisi (mod1/mod2), ve koku
alaninin (root) dolu olup olmadigi. Degerler yazdirilmaz.
"""
import sys

REPO = r"C:\Users\hakan\OneDrive\Masaüstü\farmex-rebuild-inceleme\farmex_rebuild"
sys.path.insert(0, REPO)

import damon_profile
import damon_session
import farmex_bot
from damon_profile_keys import MODE1_PROFILE_KEYS, MODE2_PROFILE_KEYS

user_id, password = farmex_bot.read_bot_credentials()
session, status, payload = damon_session.establish_session(
    user_id, password, mode_byte=1, flag_byte=1)
print("durum:", status, "yuk:", len(payload))
entries = damon_profile.parse_profile_payload(payload)
print("kayit sayisi:", len(entries))

k1 = {k for _o, k in MODE1_PROFILE_KEYS}
k2 = {k for _o, k in MODE2_PROFILE_KEYS}
got = set(entries)
print("mod1 anahtarlarindan eslesen:", len(got & k1), "/", len(k1))
print("mod2 anahtarlarindan eslesen:", len(got & k2), "/", len(k2))
print("tabloda olmayan kayit:", len(got - k1 - k2))

for label, table in (("mod1", MODE1_PROFILE_KEYS), ("mod2", MODE2_PROFILE_KEYS)):
    root_off = dict(table).get(0x40)
    if root_off and root_off in got:
        print(f"{label}: kok anahtori bulundu, deger={entries[root_off]:#x}")
    ctx_off = dict(table).get(0x48)
    if ctx_off and ctx_off in got:
        print(f"{label}: baglam degeri={entries[ctx_off]:#x}")

# eslesen alan ofsetleri (degerler gosterilmez, sadece kac tane)
if got & k1:
    off_by_key = {k: o for o, k in MODE1_PROFILE_KEYS}
    matched = sorted(off_by_key[k] for k in got & k1)
    print("mod1 eslesen alan ofsetleri (ilk 40):",
          [hex(o) for o in matched[:40]])
