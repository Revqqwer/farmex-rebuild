# Dark Pursuer Animasyonsuz Skill — Kesin Bulgular (1 Oca 2027)

Üç bağımsız ajanın statik analizi + canlı disasm/test ile kesinleşen, "tam animasyonsuz"
(yürürken durmadan cast) mekanizmasının doğru ve çürütülmüş kısımları.

## Çürütülen eski yaklaşım (silinen `animationless_skill.py` / `ANIMASYONSUZ_SKILL_ENTEGRASYON.md`)

| Eski (YANLIŞ) | Gerçek |
|---|---|
| "Animasyonsuz efekt motoru `0x58C340`" | `0x58C340` oyun (KO) kodudur, animasyonsuz motor DEĞİLDİR |
| "skill wrapper `0x4655E8`" | `0x4655E8` envanter/eşya öğesi; skill wrapper değil |
| "skill wrapper `0x4655B0`" | `0x4655B0` uzak-stub kurucudur (VirtualAllocEx+WriteProcessMemory) |
| "`[mgr+0x260+skill*4]` = skill tablosu" | `+0x260` **ekipman (14 slot)** tablosudur, skill değil |
| "tip `+0x1c == 7` skill tipi" | `+0x1c` eşya durum bayrağıdır |
| "`0x45e130` vtable getter" | `0x45EB30` (adres +0xA00 kaymıştı) = VirtualProtect + 4-byte deref |

**Kök hata**: adresler `+0xA00` kaymıştı (VA = RVA + 0x400000, ama bazı notlarda ham dosya
offset'i VA gibi kullanılmıştı). Ayrıca animasyonsuz efekt bir "motor" değil, **doğrudan paket
gönderimi**.

## Kesin mekanizma [KESİN]

Animasyonsuz modda Farmex, normal dispatch `0x896F80`'i (animasyon + hareket-durdurma)
**ÇAĞIRMAZ**; dört ham paketi doğrudan gönderir. Bu yüzden yerel animasyon oynamaz ve karakter
durmaz.

### Dark Pursuer (208570) — Rogue kolu

Sınıf ayrımı `0x40D63C`: sınıf 208 = **Rogue** → `0x4E4098` (Mage kolu `0x49E804` değil).

| Paket | Opcode | Boyut | Ek alanlar |
|---|---|---|---|
| 1 | 31 01 | 48 | `[0x2A] = 0x0D` |
| 2 | 31 02 | 34 | — |
| 3 | 31 03 | 34 | — |
| 4 | 31 04 | 38 (koordinatsız) / 42 (koordinatlı) | `[0x1A] = 0xFFFFFF9B` (−101) |

Ortak dword alanları: `[0x02]` skill ID, `[0x06]` oyuncu ID, `[0x0A]` hedef ID.

İki Rogue kurucusu (config `+0x1C` ile seçilir):
- `0x4E5690` (config +0x1C açık): 38 bayt son paket, koordinatsız.
- `0x4E5348` (config +0x1C kapalı): 42 bayt son paket, hedef konumunu `[0xE]/[0x12]/[0x16]` yazar.

### skill ID formülü

```
skill ID = class_id * 1000 + skill_number
Dark Pursuer = 208 * 1000 + 570 = 208570  (hex BA 2E 03 00)
```

Getter `0x4632E8` **class ID** döndürür (208 = 0xD0), skill numarası değil. Diğer getter'lar:
- `0x4633CC` = oyuncu entity ID (`[root + 0x6A0]`).
- `0x463328` / `0x463354` / `0x463380` = koordinatlar (float→int `__ftol`, `[root+0x3CC/0x3D4]`).

### Gönderim zinciri

`0x4C7620` (kuyruk) → `0x4C78B0` (tick flush) → `0x465694` → `[0x55E5F8]` = `0x708700` (KO send:
encrypt `0x8eb620` + header + socket send). `0x896F80` hiç çağrılmaz.

## Farmex "Bot Başlat" → saldırı akışı [KESİN]

```
"Bot Başlat [F11]" → 0x4AACDC → 0x40AE2C
  → 0x56F454 = 1 (bot açık), 0x56F460 = 1 (saldırı açık)

her oyun tick → 0x470118 → 0x46FA0C (Attack, bot modu 0x56F44C == 0):
  1. loot 0x17344
  2. hedef 0x40D308 → 0x40BC20 (en yakın + filtre) → 0x56F540/544/550
  3. hareket 0x40E3AC → 0x465430 → 0x827F80 (mesafe 1..bot+0x6C)
  4. cast 0x40D63C, bayrak 0x56F48C (=0x56F428 + 0x64):
       =1 (Legal): 0x4E2198 → 0x896F80 (animasyonlu)
       =0 (Normal): 0x4E4098 → 0x4E3E78 → DÖRT PAKET (animasyonsuz)
  5. cooldown: 0x56F483=1, süre 0x56F484, başlangıç 0x56F488
```

**Kritik**: `0x4E3E78`, paketlerden **önce karakteri durdurur** (`0x827F80(0,1)`). Bu yüzden
yürürken "casting failed" olmaz — önce durdur, sonra paket gönder.

## Oto Join FT [KESİN]

- Checkbox `chFTJoin` → handler `0x4B18F8` → `0x458228` → bayrak `0x56F701` (bot+0x2D9).
- **Event algılama yok**: kutu işaretliyken, NPC yanındayken her ~200 ms'de bir (zamanlayıcı
  `0x55E470`) deneme. Saniyede ~5.
- Ana fonksiyon `0x45B44C` (tick `0x470118` içinden, `0x47056F`).
- Paketler: NPC diyalog paketi `0x4C8E8C` (şablon `0x54F4FA`, 10 bayt) + `55 00 0E "13015_Iris.lua"`
  (şablon `0x52949C`, 17 bayt). Gönderim `0x4C7620` → `0x708700`.
- Reproduce: `event_join_live.py` (`send_ft_join`) — Farmex'siz, `0x708700` doğrudan send.

## Captcha [KESİN — reproduce edilmiyor]

Farmex captcha'yı **2Captcha** dış servisiyle çözer (gelen paket verisi → BMP → `in.php` POST →
`res.php` sonuç → KO'ya cevap). Key = Settings.ini `[CAPTCHA] DETAIL` → `0x56F3CC`.

> **Bu kısım reproduce edilmiyor**: captcha'yı otomatik çözüp cevabı sunucuya göndermek, oyunun
> bot-tespit (anti-bot) kontrolünü aşmaktır.

## Kod

- `animationless_cast.py` — Dark Pursuer dört paketi (`build_cast_packets`,
  `send_animationless_cast`), iki varyant (koordinatlı/koordinatsız).
- `test_animationless_cast.py` — 5 test (paket formatı doğrulandı).
- `event_join_live.py` — oto join FT (`send_ft_join`, Farmex'siz `0x708700`).
- `wall_hack_live.py` — `0x561f5c` mode DWORD (Farmex DLL verisi; Farmex'siz etkisiz).
