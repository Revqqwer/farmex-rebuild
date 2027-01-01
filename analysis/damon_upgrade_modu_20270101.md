# Damon — Upgrade / Çanta Doldurma Modu

> Adresler VA'dır; `0x718BC` gibi 5 haneli katalog adresleri RVA'dır (VA = RVA + 0x400000).
> **Güven:** "Doğrulanan" bölümleri 2027-01-01'de komut düzeyinde okundu. Fonksiyon adları katalog
> etiketidir. Captcha zinciri incelenmedi; eksik.

> **Düzeltme:** İlk sürümde alımın hep "Sundries"ten yapıldığı, paket alanları ve iş bitince alarm +
> bot durdurma yanlıştı.

## Ana döngü — `0x4FEE20` (doğrulanan)

Nesnedeki `+0x10` alanı işi seçer.

**1 — eşya basma** (ayardaki aralıkla):
1. Scroll gözü yoksa: seçili scroll adı çantada aranır (`0x4FDB94`, 28 göz: yuva 14–41). Bulunamazsa
   "Upgrade Scroll Bulunamadi !" ve iş kapanır.
2. Kuyruktaki ilk eşya gözü alınıp listeden silinir, paket gönderilir.
3. Liste bitince "Upgrade Islemi Tamamlandi." kutusu çıkar.

**2 — çanta doldurma** (200 ms'de bir):
- NPC 9 birimden uzaksa "Armor NPC Yakininda Olmalisiniz !".
- Çanta dolunca "Cantaniz Belirtilen Itemle Dolduruldu !".
- Her turda **1 adet** alım paketi, NPC türü olarak sabit **"Armor"**.
- 42'den fazla denemede "Cantaniz Doldurulamadi ! Yeterli Coin Olmayabilir !".

Bu döngüde alarm veya botu durdurma çağrısı yoktur.

## Başlatma — `0x4FE630` (doğrulanan)

Arayüz listesindeki işaretli satırların sayı hücresi (`StrToInt`) kuyruğa eklenir. Kuyruk yalnızca
**eşya gözü** tutar; scroll gözü ayrı, tek bir alandadır.

## Upgrade paketi — `0x4FDCA0` (doğrulanan, 57 bayt)

| Ofset | Boy | Alan |
|---|---|---|
| 0 | 3 | `5B 02 01` |
| 3 | 4 | Anvil NPC kimliği (nesnenin `+8` alanı) |
| 7 | 4 | eşya kimliği |
| 11 | 1 | eşya gözü |
| 12 | 4 | scroll kimliği |
| 16 | 1 | scroll gözü |
| 17 | 40 | boş malzeme gözleri (şablon: kimlik 0, göz `FF`) |

**Anvil kimliği:** `0x4FE158`, `+8` alanını "Anvil NPC ID" kutusundan (`txtUpgradeAnvilID`) okuyor. "ID AL" düğmesi
(`0x4B1F44`) kutuya seçili hedefin kimliğini yazıyor. Kutunun başlangıç değeri 0, yanında "Opsiyonel" yazıyor; boş veya
bozuk metin de 0 sayılıyor. Şablondaki `0x278C` her gönderimde bu değerle eziliyor, yani kutu doldurulmazsa pakete 0 gidiyor.

## Sonuç

Bot upgrade sonucunu **okumuyor**:

- Gelen paket işleyicilerinde (`0x4DDEA4`, `0x4DEF10`) `5B` dalı yok; cevap oyuna değiştirilmeden geçiyor.
- Giden paketleri inceleyen `0x4E9394` içinde `5B 0D` için bir dal var, ama gövdesi boş.
- Ana döngü paketten önce yalnız scroll gözündeki eşyanın adına bakıyor. Ad seçili scroll ile uyuşmuyorsa scroll'u çantada
  yeniden arıyor. Eşyanın basıldığına, yandığına veya derecesine bakmıyor.

Buna göre her işaretli göz için bir paket gidiyor, sonuç ne olursa olsun sıradakine geçiliyor. "Upgrade Islemi Tamamlandi."
kutusu bütün paketlerin gönderildiğini gösteriyor, başarıyı değil. Yeni dereceler "Listeyi Yenile" ile görülüyor.

## Alım paketi — `0x4FDD64` (doğrulanan, 20 bayt)

`21 01` + NPC grup kimliği + NPC kimliği + eşya kimliği + ilk boş göz + adet + iki baytlık konum alanı.
Ardından `6A 02` gönderilir (`0x4C902C`).

Grup kimlikleri: Sundries 255000, Armor 202001, Weapon 201001, Potion 253000, DC Sundries 267000,
Amore 278000. Bu modda yalnızca Armor kullanılır.
