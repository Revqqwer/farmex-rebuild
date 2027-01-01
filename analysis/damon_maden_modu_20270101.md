# Damon — Maden (Mining) Modu

> Adresler VA'dır; `0x718BC` gibi 5 haneli katalog adresleri RVA'dır (VA = RVA + 0x400000).
> **Güven:** "Doğrulanan" bölümleri 2027-01-01'de komut düzeyinde okundu. Fonksiyon adları katalog
> etiketidir. Captcha zinciri incelenmedi; eksik.

## Ana döngü — `0x47C36C` (doğrulanan)

1. Ölüyse, ayardaki süre + 3 sn sonra yeniden doğma paketi (`12 01`, en sık 1 sn'de bir).
2. Ayar açıksa hız skilli (`0x47BEF4`).
3. Başka bir kol etkinse rota yürütme (`0x4F1DC4`).
4. Maden kontrolleri (`0x47B18C`).
5. Kırma kolu etkinse `0x47A8E0`.
6. Kazmıyorsa iki seçenekten biri:
   - Ayar açık ve çantada **"MP Rice Cake"** varsa: en sık 2 sn'de bir `0x4C81A0`.
   - Değilse 5 sn'de bir: yuva 6'da sağlam alet varsa, çanta dolu değilse ve `0x468418` sonucu
     `0x44` ise **`86 01`**.

## Paketler (doğrulanan)

- **`86 01`** kazmaya başlama: yalnızca kazmıyorken. **`86 03`** durdurma: yalnızca kazarken; kırma
  kolu başlarken (`0x47854C`) ve mod başlat/durdur kodundan çağrılır.
- **Skill 500010** (`0x4C81A0`): `31 03` (30 bayt), ardından 100–500 ms rastgele gecikmeyle `31 06`
  (38 bayt). **Düzeltme:** bu bir kazma skilli değildir; yalnızca "MP Rice Cake" koşuluyla kullanılır
  ve kazı bitince değil hemen ardından iptal edilir.

## Kontroller — `0x47B18C` (doğrulanan)

- VIP depo veya banka penceresi açıksa ayrı davranır.
- Yuva 6'daki alet bozulduysa yedek arar (`0x4780B4`) ve takar (Mattock / Golden Mattock).
- Magic Hammer açıksa en sık 4 sn'de bir oyunun cast fonksiyonuyla skill **490202** (onaltılık `77ADA`) atar.
  Bitince ayara göre "Magic Hammer Bitti ! Bot Durduruldu !" ve durma.
- Çanta dolunca ayara göre VIP depo, cevher kırma ya da bilgi kutusu + alarm + durma.
- Bölgeye göre (EMC, Luferson, Moradon) /Town veya rota; kazı noktasından 50 birimden az
  uzaksa geri yürür, daha uzaksa dönüş rotası seçer (`0x478744`;
  [seçim tablosu](damon_fonksiyon_ayrintilari_20270101.md)).

## Cevher kırma kolu — `0x47A8E0` (doğrulanan)

Durum makinesi (0–7): bekleme → bölgeye göre noktaya gidip "[Miner]" NPC'sini bulma (80 birim) →
**8 birimden yakınsa** kırma (`0x47A208`) → ürünleri ayıklama → varsa VIP depo → dönüş rotası.

## Ayarlar (katalog)

Arayüz okuma `0x76E6C`, INI `0x4F84C`: `chMiningChangeMattock`, `chMiningUseMagicHammer`,
`chMiningMHBotStop`, `chMiningAutoBank`, `chMiningAutoSell`, `chMiningVipStorage`, `chOreFullAlarm`,
`chGoCrash`, `chGoCrashWait`, `chMattockExtract`, `chOreCrashWS`, `txtOreCrashSpeed`,
`rdMiningStartKord`, `rdUseSprint`, `chMiningGoRPR`, `chPitmanFollow`.
