# Damon — Eşya Kırma Modu

> Adresler VA'dır; `0x718BC` gibi 5 haneli katalog adresleri RVA'dır (VA = RVA + 0x400000).
> **Güven:** "Doğrulanan" bölümleri 2027-01-01'de komut düzeyinde okundu. Fonksiyon adları katalog
> etiketidir. Captcha zinciri incelenmedi; eksik.

> **Düzeltme:** İlk sürümde ana döngüde ve ayarlarda bir "kırılacak eşya listesi" olduğu, `64 07`
> paketinin 19 bayt olup eşya verisi taşıdığı yazıyordu. İkisi de yanlıştı.

## Ana döngü — `0x471E7C` (doğrulanan)

1. Koşullar (`0x471B64`): çanta doluysa "Inventory Doldu , Bot Durduruldu !"; Abyss Gem seçiliyken
   çantada yoksa "Abyss Gem Bitti , Bot Durduruldu !".
2. **Moira** aranır (`0x471990`): 0–10 birim arasındaysa hedef seçilir.
3. NPC bulunduysa ayarlı aralıkla paket (`0x471CCC`; `txtCrashItemSpeed` **saniye**, 1000 ile çarpılır).
4. Bulunamadıysa bot durur: "NPC Yakininda Olmalisiniz , Bot Durduruldu !".

## Paketler — `0x4CA8C0` (doğrulanan)

Hedef seçili değilse hiçbir şey göndermez. Sırasıyla:

| Gecikme | Boy | İçerik |
|---|---|---|
| — | — | `20 01` NPC ile konuşma (`0x4C8E8C`) |
| 200 ms | 6 | `64 07 25 10 00 00` |
| 250 ms | 19 | `55 00 0F "16047_Moira.lua" FF` (iletişim kutusu seçimi) |

Paketlerin hiçbirinde eşya kimliği veya gözü yoktur: **bot hangi eşyanın kırılacağını seçmez.** Seçimi
sunucunun/NPC betiğinin yaptığı çıkarımdır.

## Ayarlar

| Ayar | İş |
|---|---|
| `chAutoCrashItems` (`0x718BC`) | otomatik kırmayı açan onay kutusu; botu başlatır/durdurur |
| `txtCrashItemSpeed` | saniye cinsinden aralık |
| `rdAbbys` | Abyss Gem seçeneği |
| `0x71D2C` | tek seferlik kırma; "Cantanizda Abbys Gem Yok !", "NPC Yakininda Olmalisiniz !" |

Madendeki cevher kırma ayrı bir iştir: [damon_maden_modu_20270101](damon_maden_modu_20270101.md).
