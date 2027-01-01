# Damon — Eşya Kırma (Item Breaking) Modu Derin Analizi

> Adres notu: büyük harfli `0x1E8F0` biçimindeki katalog adresleri **RVA**'dır (VA = RVA + 0x400000).

Statik analiz (Damon_new.bin). Kare-başı ana döngünün mod dağıtıcısından çağrılan beşinci ve son
mod: eşya kırma (`0x471e7c`). Omurga: [[damon_cekirdek_motor_20270101]]. Adresler VA.

Bu mod, seçilen eşyaları **Moira** NPC'sinde **Abyss Gem** harcayarak kırar (eşyayı malzemeye/parçaya
ayırma). Captcha ile ilgisizdir.

## Ana döngü — `0x471e7c`

1. **`471b64` kırma koşulları** — çanta dolu veya Abyss Gem bitti ise dur.
2. **`471990` Moira NPC'sini 10 birim içinde bulup seçme**.
3. **`471ccc` ayarlı aralıkla kırma paketi gönderme**.
4. `40ae2c` bot başlat/durdur; `465a94` bilgi kutusu.
5. Arayüzdeki **onay-kutulu ListView** (çok satır; `TListItem.GetChecked`) — hangi eşyaların
   kırılacağı (`chAutoCrashItems` listesi).

## Koşullar — `0x471b64`

- `46483c` çanta dolu mu → doluysa **"Inventory Doldu , Bot Durduruldu !"** → `40ae2c` dur.
- `4646cc` çantada **"Abyss Gem"** var mı → yoksa **"Abyss Gem Bitti , Bot Durduruldu !"** → dur.

Yani kırma işlemi Abyss Gem tüketir ve çıkan parçalar çantayı doldurur; ikisinden biri biterse durur.

## Kırma paketi — `0x471ccc` → `0x4ca8c0` (64 07)

`471ccc`: GetTickCount kapısıyla (`txtCrashItemSpeed` aralığı) `4ca8c0`'ı çağırır, Moira'yı yeniden
seçer, gerekli eşya var mı bakar.

`4ca8c0` (64 07 kırma paketleri):
- Seçili hedef kimliği kontrolü (`4633ac`).
- Paket opcode'u `[0x54f569]` (dword) + `[0x54f56d]` (word) + şablon `0x54f56f`'ten kopyalanır.
- Önce **`4c8e8c` NPC ile konuşma paketi (20 01)** — Moira diyaloğunu açar.
- Sonra `4c7620` gecikmeli kuyruğa iki paket:
  - gecikme `0xc8`=200 ms, uzunluk 6;
  - gecikme `0xfa`=250 ms, uzunluk `0x13`=19 — asıl **64 07** kırma isteği (eşya verisiyle).

## Ayarlar (ItemKir bölümü)

| Fonksiyon / ayar | İşlev |
|---|---|
| `0x718BC` `chAutoCrashItems` | otomatik kırma + kırılacak eşya listesi (ListView) |
| `0x71990` `rdAbbys` / "Moira" | kırma NPC'sini (Moira) 10 birimde bul-seç |
| `0x71B64` `rdAbbys` | koşullar (çanta dolu / Abyss Gem bitti) |
| `0x71CCC` `rdAbbys`, `txtCrashItemSpeed` | ayarlı aralıkla kırma paketi |
| `0x71D2C` `rdAbbys` | tek seferlik kırma; "Cantanizda Abbys Gem Yok !", "NPC Yakininda Olmalisiniz !" |

Not: "kırma" (crash) kelimesi madende de geçer ama farklıdır — maden `chOreCrashWS`/Mattock ile
**cevher** kırar ([[damon_maden_modu_20270101]]); bu mod Moira'da **eşya** kırar (Abyss Gem ile).

## Özet

Eşya kırma modu: Moira NPC'sine 10 birim yakında dur → arayüzde işaretli eşyalar için, `txtCrashItemSpeed`
aralığıyla, NPC konuşma (20 01) + **64 07** kırma paketi gönder → Abyss Gem tükenene veya çanta
dolana kadar sürdür, sonra bilgi kutusu + botu durdur.

---

## Damon mod analizi tamamlandı

Beş çalışma modunun beşi de derinlemesine belgelendi:

| Mod | Fonksiyon | Belge |
|---|---|---|
| Normal saldırı | `0x46fa0c` | [[damon_cekirdek_motor_20270101]], [[damon_legal_paket_mekanigi_20270101]] |
| Maden | `0x47c36c` | [[damon_maden_modu_20270101]] |
| Upgrade / çanta doldurma | `0x4fee20` | [[damon_upgrade_modu_20270101]] |
| Pazar | `0x46fdb0` | [[damon_pazar_modu_20270101]] |
| Eşya kırma | `0x471e7c` | bu belge |
