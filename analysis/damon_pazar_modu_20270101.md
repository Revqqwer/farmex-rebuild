# Damon — Pazar (Merchant) Modu

> Adresler VA'dır; `0x718BC` gibi 5 haneli katalog adresleri RVA'dır (VA = RVA + 0x400000).
> **Güven:** "Doğrulanan" bölümleri 2027-01-01'de komut düzeyinde okundu. Fonksiyon adları katalog
> etiketidir. Captcha zinciri incelenmedi; eksik.

> **Düzeltme:** İlk sürümde alım pazarının "başkalarının tezgâhından satın aldığı" yazıyordu. Yanlıştı:
> bot **kendi alım tezgâhını** kurar ve satıcıların gelmesini bekler.

## Ana döngü — `0x46FDB0` (doğrulanan)

Flood mesajı (`0x45DC58`) → pazar tarayıcı (`0x4C057C`) → mod seçimi (`0x42380C`). Mod seçimi:
başka bir kol etkinse rota yürütme; değilse 1 = satış pazarı (`0x421630`), 2 = alım pazarı (`0x4227FC`).

## Satış pazarı — `0x421630` (doğrulanan)

| Adım | İş |
|---|---|
| 0 | açık pazar varsa kapat (`68 02`, alım pazarıysa `68 27`) |
| 1 | kapanmayı bekle; 10 sn'de olmazsa hata + durma |
| 2 | bekleme süresi, ön kontrol (`0x420D40`), pazar açma `68 01` |
| 3 | eşya ekleme `68 03`, en fazla **12**; cevap 10 sn gelmezse hata |
| 4 | oyunun onay fonksiyonu (`0x41DC4C`) |
| 5 | kurulma cevabını bekle (10 sn), paneli güncelle |
| 6 | ayar açıksa süre dolunca pazarı boz ve yeniden kur |

- Ön kontrol toplam coin'i **2.099.999.999** sınırıyla karşılaştırır.
- Eşya kalmayınca: botu durdur, bağlantıyı kes veya "SMerchant" rotasıyla bankaya git.

## Alım pazarı — `0x4227FC` (doğrulanan)

Aynı kalıp: kapat → bekle (5 sn) → ön kontrol (boş göz, para) → `68 21`, ardından alım listesi
`68 22` (1 sn gecikmeli) → cevabı bekle → ayara göre yeniden kur.
Boş göz eşiğin altındaysa alarm; sonra durdurma, bağlantı kesme veya "BMerchant" rotasıyla banka.
Banka da doluysa durur.

## Pazar tarayıcı — `0x4C057C` (doğrulanan)

- Yakındaki pazarları listeler (`0x4BFBE0`), noktalar arasında yürür, en sık 50 ms'de bir pazar açar.
- Açma (`0x4C0170`): `68 11` veya `68 51` + satıcı kimliği (4 bayt).
- İçeriği tarayıcı değil, **gelen paket** kolu okur: `68 05` / `68 23` gelince `0x4BD1F0`.
- Bitince sonuçlar metin dosyasına yazılır (`0x4BA598`) ve tarama kapanır.

## Listeler (katalog)

Satış/alım listesine ekleme `0x1E8F0` / `0x1EEEC`, arayüzden okuma `0x1E17C` / `0x1E5FC`, kimlik arama
`0x1E808` / `0x1E87C`, satır güncelleme `0x1F4E8`, oyundaki alım pazarını listeye aktarma `0x1DCB4`.

Ayrıntı: [damon_paket_opcode_haritasi_20270101](damon_paket_opcode_haritasi_20270101.md).
