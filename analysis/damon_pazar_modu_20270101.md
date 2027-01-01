# Damon — Pazar (Market / Merchant) Modu Derin Analizi

> Adres notu: büyük harfli `0x1E8F0` biçimindeki katalog adresleri **RVA**'dır (VA = RVA + 0x400000).

Statik analiz (Damon_new.bin). Kare-başı ana döngünün mod dağıtıcısından çağrılan pazar modu
(`0x46fdb0`). Omurga: [[damon_cekirdek_motor_20270101]]. Adresler VA.

## Ana döngü — `0x46fdb0`

Kısa bir sarmalayıcı; asıl iş üç alt-rutinde:

1. `45dc58` flood döngüsü (süreli mesaj).
2. **`4c057c` pazar tarayıcı** (tezgah/fiyat toplama).
3. **`42380c` pazar modu seçimi** → satış / alım.

(Fonksiyon `0x46ff28` civarında biter; sonrasındaki captcha çağrıları frame-loop'a aittir,
pazar moduna değil — kapsam dışı.)

## Mod seçimi — `0x42380c`

- `4f1dc4` rota yürütme.
- **`421630` satış pazarı** (kendi tezgahını kur).
- **`4227fc` alım pazarı** (başkalarının tezgahından otomatik satın al).

## Pazar tarayıcı — `0x4c057c`

Fiyat/eşya istihbaratı toplayan bileşen:

- `4bfbe0` yakındaki tezgahları (pazarları) bulma; `4612c4` uzaklık; `465430` koordinata yürüme.
- **`4c0170` tezgah açma paketi (68 11/51)** — keşfedilen tezgah vektörü üzerinde döngüyle
  (`[this+0x58]` listesi, eleman boyu 0xc) her tezgahı açar. Opcode word'ü `[0x54b756]`.
- Tezgah içeriğini oyun belleğinden okur: eşya kimliği (4 bayt), fiyat (float→`__ftol`), adet,
  **eşya/satıcı adı** (`45eb94` metin okuma).
- **`4ba598` tarama sonuçlarını metin dosyasına kaydetme** — fiyat geçmişi/istihbaratı.
- `4bf27c` taramayı başlat/durdur.

## Satış pazarı — `0x421630`

- `463308` para okuma; tezgah durumunu oyun belleğinden okuma.
- **`420d40` satış ön kontrolü ve coin sınırı** (belirlenen coin tavanını aşmama).
- Satış işlem paketini `4c7620` gecikmeli kuyruğa bırakır (68 satış alt-komutu).
- Durum paneli güncelleme; tamamlanınca/hatada `465a94` bilgi kutusu + `404278` alarm + `40ae2c`
  botu durdurma.

## Alım pazarı — `0x4227fc`

- Tezgah durumunu okuma; **`420e74` alım ön kontrolü**.
- **`420e40` boş çanta gözü sayısı** — çanta dolunca alım paketi `4c7620` ile gönderilmez;
  `404278` alarm + `40ae2c` bot durur.
- Alım listesindeki eşya hedef fiyatta bulununca satın alma paketi (68 alım alt-komutu).

## Alım/satış listeleri ve ayarlar (SellMerchant bölümü)

Listeler arayüzdeki SellMerchant formlarından yönetilir; her satır **kimlik + fiyat + adet**:

| Fonksiyon | İşlev |
|---|---|
| `0x1E8F0` | satış listesine eşya ekleme (id, fiyat, adet denetimi) |
| `0x1EEEC` | alım listesine eşya ekleme (id, fiyat, adet denetimi) |
| `0x1F4E8` | satış listesindeki satırı güncelleme |
| `0x1E17C` / `0x1E5FC` | satış / alım listesini arayüzden okuma |
| `0x1E808` / `0x1E87C` | satış / alım listesinde eşya kimliği arama (yoksa -1) |
| `0x1DCB4` | oyundaki alış pazarının eşyalarını bot listesine aktarma |
| `0x1DC4C` | pazar kurma onayı (oyun fonksiyonu) |

Hata mesajı örnekleri: "Item Ekleme Başarısız! Fiyat Kontrol Ediniz!", "Item ID Hatası".

## Opcode özeti

Pazar/merchant işlemleri **opcode 0x68** ile yürür (alt-komutlar: tezgah açma 11/51, alım ve
satış işlem paketleri). Ayrıntı için [[damon_paket_opcode_haritasi_20270101]] ("68 market").

## Özet

Pazar modu üç işlev sunar: (1) **tarayıcı** — çevredeki tezgahları açıp eşya/fiyat/satıcı
bilgisini okuyup dosyaya kaydeder; (2) **alım** — alım listesindeki eşyayı hedef fiyatta bulunca
otomatik satın alır, çanta dolunca durur; (3) **satış** — satış listesini (id/fiyat/adet) kendi
tezgahına koyup coin sınırına kadar satar. Tüm işlem paketleri opcode 0x68 ile gecikmeli kuyruktan
gönderilir; zamanlama GetTickCount kapılarıyla.
