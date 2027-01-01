# Damon modülü: fonksiyon çözümlemeleri (1 Ocak 2027)

`Damon_new.bin` (SHA-256 `e6f783da36da86295bc219c44ac507a28894bef3d6f949b859d1dd30a63982ee`) üzerinde Capstone ile statik okuma. Dosya çalıştırılmadı, paketler canlı trafikle karşılaştırılmadı.

- Adresler aksi yazmadıkça RVA; VA = RVA + `0x400000`.
- REA sonuçları ve çapraz kontrol: [REA statik analizi](FarmexBot_REA_statik_20270101.md).

**Sonradan düzeltilenler**
- `0x9F438` genel skill yolu değil, Mage `xxx004` yolu. Bölüm 3'teki iki paketlik tablo buna ait; Dark Pursuer için Bölüm 5 geçerli.
- `0x25064` saldırı döngüsü değil, kurulum thread'i. Oyun içi döngü `0x70118` (Bölüm 6).
- `0x666A4` saldırı hedefi seçmiyor; onu quest ve NPC kodları çağırıyor (Bölüm 6).

**Eksik:** Captcha çözme ve cevap gönderme akışı incelenmedi.

## 1. Başlatma ve hook kurulumu

**Ana bot giriş noktası `0x25064`.** Bu, kullanıcı DllMain'inin (`0xa1b90`) `CreateThread` ile başlattığı thread fonksiyonu. Analiz tamamen statik.

### Varsayımlarda düzeltmeler
- **Delphi değil, C++Builder:** DLL bcc32 ile derlenmiş (`CC32260MT.DLL` ve `rtl260`/`vcl260` BPL'leri).
- **RTL çağrıları:** Girişteki yardımcı fonksiyonlar RTL'e ait. `0x10b444` boş bir `ret`, `0x10ef42` ise yalnızca bir import atlaması.
- **Bot koduna geçiş:** `0x10efcc` (`__startupd`) üzerinden oluyor. Aldığı modül tablosu (`0x110048`) init listesini ve gerçek DllMain adresini içeriyor. `__startupd` başka bir DLL'de olduğu için "önce init listesi, sonra DllMain" sırası standart davranıştan çıkarım.

### Başlatma akışı
```
0x2590  entry → RTL → __startupd
 ├─ 0x9fbd1   global constructor: Settings.ini, sürüm tespiti, bot nesneleri
 └─ 0xa1b90   kullanıcı DllMain
     ├─ 0x73918   loader exe kontrolü (true dönerse "Please restart the game!" ve çıkış)
     └─ CreateThread → 0x25064   ★ ANA BOT GİRİŞİ
```

`0x25064` sırasıyla şunları yapıyor:

| Adres | İş |
|---|---|
| `0x75228` | Ayara bağlı `GetAdaptersInfo` hook'u; thread'in ilk çağrısı |
| `0xd2e64` | `ntdll!NtPowerInformation` hook'u (`0xd2e54` sonra geri alıyor) |
| `0x676d0` | Süreçteki thread'leri devam ettirir |
| `0x25020` | "Knight OnLine Client" penceresini bekler |
| `0x103cf8` | Loader soketini işler, offset'ler gelene kadar döner |
| `0xe9318`, `0x24fd0`, `0x24ff0` | Oyundaki fonksiyon işaretçilerini değiştirir |
| `0xd956c` | Proxy ayarları |
| `0x6c524` | İlk vtable hook'u |
| `0x133c4` | Otomatik giriş ayarları |
| `0xdefac`, `0xdeeb0` | Paket hook'ları (`0xdef10`, `0xddea4`) |

### Vtable, arayüz ve obje ağacı
**Vtable kurulumu:** `0x6c524` eski slotu saklayıp yenisini yazıyor. Hook'lar zincirleme kuruluyor:
1. `0x25064`, giriş ekranına `0x12ee8`'i takıyor.
2. `0x12ee8`, karakter seçim ekranına `0x12cbc`'yi takıyor.
3. `0x12cbc`, oyun içine `0x70118`'i takıyor. **Botun oyun içi ana döngüsü bu.**

**Arayüz ve ayarlar:** İlk oyun tick'inde `0x6f8c4` → `0xa1a00` 11 formu oluşturuyor. Karakter hazır olunca `0x5a70` → `0x38650` cfg dosyalarını yüklüyor ve "hazır" bayrağını (`0x16f449`) 1 yapıyor.

**Obje ağacı:** Başlangıçta kurulmuyor. Bot oyunun kendi ağacını gerektiğinde geziyor: `0x666a4`, `[0x15e5f4]` → `+0x60` üzerinden ilerliyor. `0xbc20` ve `0xc66fc` de aynı kökü kullanıyor.

**Skill bar:** Ayrı bir skill bar yükleyicisi **bulamadım**. En yakın olanlar:
- `0x467bc`: cfg'den buff/heal skill ayarları
- `0x63a9c`–`0x63c08`: oyundaki skill puanları (muhtemelen skill ağacı penceresi)
- `0x59934`: otomatik skill puanı dağıtımı

### Statik analizin sınırı
Oyun adresleri dosyada yok; `0x15e5e4` sonrasındaki tablo sıfır. Değerler loader'dan `0x78` komutuyla geliyor. `0xcd9e4` bloğu çözüyor, sürüme göre `0x104744` veya `0xea91c` tabloya yazıyor. Bu yüzden hook'ların oyundaki gerçek hedefleri yalnızca bu dosyadan çıkarılamaz.

`Richard_new.bin` bu dosyayla bayt bayt aynı.

## 2. Eşya tablosu ve getter soruları

### `+0x260` tablosunu kim dolduruyor?

**Yazan fonksiyon oyundaki `0x886D80`, yazan komut `0x886E3D`.** Ancak bu bir skill tablosu değil, **giyili eşya (ekipman) tablosu**.

`mgr = [[0x1135ADC]+0x218]`, envanter nesnesi:

| Ofset | İçerik | Kanıt |
|---|---|---|
| `+0x260` | 14 ekipman slotu | `0x8870C9`: `cmp ecx, 0xE` |
| `+0x298` | 28 çanta slotu | `0xB78587`: `cmp edi, 0x1C` |

`0x260 + 14*4 = 0x298` olduğu için iki tablo bitişik.

**Yazma koşulu:** `0x886D80` taşınan eşyanın bilgisini `ecx` nesnesinden alıyor:
- `+0x20`: eşya işaretçisi
- `+0x24`: hedef (1 = ekipman, 2 = çanta)
- `+0x28`: slot numarası

`arg1 == 1` ise eşyayı hedef 1'de `+0x260`'a, hedef 2'de `+0x298`'e yazıyor. `arg1 == 0` ise yalnızca hata mesajı gösteriyor.

**Damon'la bağlantısı:** Damon'daki `0x468B38` aynı üç alanı doldurup bu fonksiyonu `[0x55E660]` üzerinden çağırıyor. Slot 0–13'ü ekipman, 14 ve sonrasını çanta sayıyor.

**Yazılan değer:** 0x70 baytlık eşya yapısı; constructor'ı `0x5051F0`. `+0x1c` bir word durum bayrağı. Skill tipi ise ayrı bir yapıda, skill kaydının `+0x74` alanında.

**Eksik kalan:** Oyuna girişte `+0x260`'ı ilk kez dolduran kod dump'larda yok. `0xB782B0` yalnızca çantayı dolduruyor.

### getter ve vtable

**Adresler Damon'da başka şeylere denk geliyor:**
- **`0x45E130` ve `0x45E11A`:** İkisi de fonksiyon başlangıcı değil. `0x45DF3C`'de başlayan, 12 baytlık elemanlı bir vektör ekleme fonksiyonunun ortasındalar.
- **`0x4655B0`:** Skill okuyucu değil, uzaktan çağrı kurucusu. `VirtualAllocEx` ve `WriteProcessMemory` ile 26 baytlık bir kod parçası yerleştiriyor.
- **`call [reg+0x1b4]`:** Damon'da hiç yok; oyun parçalarında da bulamadım.

Sorulan kod büyük olasılıkla **oyunun aynı adreslerindeki** kod. Damon da oyun da `0x400000` tabanını kullandığı için karışmış olabilir.

**Getter koduna göre:**
- `+0x1b4`, vtable'ın 109. girdisi (0'dan sayarak).
- Dump'lardaki tek vtable olan `0x1039A0C` bu çağrıya ait olamaz; ilk tablosu 31 girdide bitiyor.
- Vtable'ın adresini ve içeriğini bu dosyalardan belirleyemiyorum.

## 3. Hook zinciri, eşya yapısı, özellik haritası

### Hook zinciri

Hepsi **vtable girdisi değiştirme**; `0x6C524` orijinali saklayıp yeni adresi yazıyor. Oyun fonksiyonlarının gövdesi yamalanmıyor.

| Hook | Değiştirilen girdi | Kuran |
|---|---|---|
| `0x12EE8` (giriş) | `[[0x1135AE4]+0x2C]` nesnesi, vtable `+[0x55E96C]` | `0x25132` |
| `0x12CBC` (karakter seçimi) | `[0x55E6D0]` + aynı ofset | `0x13114` |
| `0x70118` (oyun içi) | `[[0x1135ADC]+[0x55E83C]]` nesnesi, aynı ofset | `0x12DAF` |
| `0xDEF10` (paket) | `[0x1135AE4]` nesnesi, vtable `+8` | `0xDEFAC` |
| `0xDDEA4` (paket) | `[0x1135ADC]` nesnesi, vtable `+8` | `0xDEEB0` |

- Paket hook'ları 0 dönerse paket oyuna iletilmiyor.
- İlk üç girdinin asıl hedef fonksiyonları dosyada yok; ofsetler çalışırken doluyor.

**Cast animasyonu:** `0xDDEA4`, `0x31/03` skill paketini yalnızca izliyor ve hep oyuna iletiyor. Asıl ayrım cast kodunda (`0x9A104`), `0x16F48C` bayrağında:
- **1 (legal):** `0x6632C` → oyunun `0x896F80`'i; animasyon var.
- **0:** `0x9F438` iki paketi doğrudan kuyruğa koyuyor:

| Paket | Boyut | Gecikme | Alanlar |
|---|---|---|---|
| `31 01` | 48 bayt | yok | `+2` skill, `+6` karakter ID, `+0xA` hedef, `+0x2A` = 0x0F |
| `31 03` | 34 bayt | 1500 ms | aynı ilk üç alan, `+0xE`'den itibaren üç koordinat |

Bayrak formdaki **`rdUseLegalSkill`** seçeneğinden geliyor (`0xA6F9` → `0xAB70`). Yerel animasyonun bu yüzden oynamadığı çıkarım; canlı denenmedi.

### Wrapper tablosu

Üç varsayım tutmadı:
- **Bot init'te wrapper oluşturulmuyor.** Damon'da `+0x260` tablosuna yazan kod yok. Oyunda yazan yer `0x886E3D` ve bu **ekipman tablosu**.
- **`0x45EB30` mgr getter'ı değil.** Verilen adresten 4 bayt okuyan genel bir yardımcı.
- **`+0x18` tip alanı değil.** `+4`'teki metnin kapasitesi; constructor `0x5051F0` buraya `0xF` yazıyor.

| Ofset | Alan |
|---|---|
| `+0` | UI ikonu |
| `+4..+0x1B` | `std::string` |
| `+0x1C` | word durum bayrağı |
| `+0x28..+0x3F` | ikinci `std::string` |
| `+0x60` / `+0x64` | temel / ek eşya kaydı |
| `+0x68` | muhtemelen adet |
| `+0x6C` | dayanıklılık (`[+0x60]+0x5E` ile `[+0x64]+0x4E` toplamı) |

Girişte tabloyu ilk dolduran kod dump'larda yok.

### Özellik haritası

Ortak gönderim zinciri: `0xC7620` (kuyruk) → `0xC78B0` (her tick) → `0x65694` → oyunun `0x708700`'ü.

| Özellik | Giriş | Oyun fonksiyonu | Paketler |
|---|---|---|---|
| Loot | `0x17344`; gelen `0x23`/`0x24` → `0x1464C`/`0x14A28` | yok | `24`, `26` |
| Mining | `0x7C36C` → `0x7B18C` | `0x896F80`, `0x8269A0`, `0x8737C0` | `86 01`, `31 03`, `31 06` |
| Merchant | `0x2380C` → satış `0x21630`, alış `0x227FC` | `0x8737C0`, `0xC1A440` | `68 01`, `68 02`, `68 03`, `68 21` |
| Quest | `0xDBC04`, `0xDB504`, `0xDBA94`, `0xDB92C` | `0x919FE0`, `0x9573B0`, `0x9577C0`, `0x55ECB0` | `64 05`, `64 06`, `64 07` |
| Pet | `0xFD0C` | `0x896F80`, `0x8269A0` | `76 01 05` |
| Genie | `0x5AB98` → `0xCA498` | yok | `97 01 01` veya `2F` ile başlayan 7 bayt |

- `0x8269A0` saldırı, `0x919FE0` hedef seçme fonksiyonu.
- Mining'de `0x896F80` dolaylı çağrılıyor (Magic Hammer adımı).
- `0xFD0C`'nin pet rutini olduğu, paket ve çağrı düzeninden çıkarım.

## 4. Getter'lar ve özellik paketleri

### Getter'lar

Ortak kalıp: `*( *(DWORD*)[0x55E5E4] + [profil alanı] )`. Ofsetler diskte boş, çalışırken doluyor.

| Getter (VA) | Ofset kaynağı | Dönen değer |
|---|---|---|
| `0x4632E8` | `[0x55E748]` | dword, sınıf kodu (208 = 0xD0) |
| `0x4633CC` | `[0x55E7A8]` | dword, oyuncunun kendi ID'si |
| `0x463328` | `[0x55E770]` | float → int, X |
| `0x463354` | `[0x55E778]` | float → int, yatay 2. eksen (mesafe hesabında X ile kullanılan) |
| `0x463380` | `[0x55E774]` | float → int, kalan eksen (muhtemelen yükseklik) |

**4 sabiti:** `sınıf*1000 + 4` formülündeki 4, koda gömülü skill numarasıdır (`xxx004`). Sınıf 208 için sonuç 208004 olur. Dark Pursuer ise `208*1000 + 570 (0x23A) = 208570`. 208570 DLL'de hazır sabit olarak geçmiyor, çalışırken hesaplanıyor.

#### Dark Pursuer'ın gerçek yolu
Sınıf dağıtıcısı `0xD63C`'de `0x9F438` ve `0x9E804` **Mage** koluna bağlı. Rogue kolu şöyle:

- **Giriş:** paket modunda `0xE4098`, legal modda `0xE2198`.
- **570'in seçilme koşulu:** config `+0x97` açık, skill puanı en az 70, maliyet değeri en az 350 (0x15E). Bu, canlı kayıttaki 350 SP ile uyuşuyor.
- **Silah:** iki paket yolu da `0x64D40 == 1` istiyor.
- **Kurucu seçimi:** config `+0x1C` açıksa `0xE5E88 → 0xE5690`, kapalıysa `0xE3E78 → 0xE5348`.

İki kurucu da gecikmesiz dört paket gönderiyor:

| Paket | `0xE5690` şablon / boy | `0xE5348` şablon / boy | Sabitler |
|---|---|---|---|
| `31 01` | `0x553CF8` / 48 | `0x553B9A` / 48 | `[2A]=0D` |
| `31 02` | `0x553C5E` / 34 | `0x553BCA` / 34 | yok |
| `31 03` | `0x553C80` / 34 | `0x553BEC` / 34 | yok |
| `31 04` | `0x553CA2` / 38 | `0x553C0E` / 42 | `[1A]=FFFFFF9B` (−101) |

- **Ortak alanlar:** `[2]` skill ID (`0x4632E8*1000 + 570`), `[6]` oyuncu ID (`0x4633CC`), `[A]` hedef ID.
- **Koordinat:** yalnızca `0xE5348`'in `31 04` paketinde hedefin konumu var: `[E]`=`770`, `[12]`=`774`, `[16]`=`778` alanı.

#### `0x9F438` paketleri (skill `xxx004`)
- **`31 01`:** `0x53DEB6`, 48 bayt, `[2A]=0F`, gecikme 0.
- **`31 03`:** `0x53DEE6`, 34 bayt, gecikme 1500 ms. `[E]`=`0x463328`, `[12]`=`0x463354`, `[16]`=`0x463380`. Koordinatlar hedefin değil **oyuncunun**, son iki eksenin sırası da `0xE5348`'in tersi.

### Özellik paketleri

Hepsi `0xC7620` kuyruğundan geçiyor.

#### Loot
| Opcode | Kurucu / şablon | Boy | Alanlar |
|---|---|---|---|
| `24` | `0x1506C`, şablonsuz | 5 | `[1]` kutu ID (loot kaydı `+0`) |
| `26` | `0x150B8`, `0x51396C` | 11 | `[1]` kutu ID, `[5]` item ID (kayıt `+0xC`'den itibaren), `[9]` sıra, `[A]=0` |

#### Mining
| Opcode | Şablon | Boy / gecikme | Alanlar |
|---|---|---|---|
| `86 01` başlat, `86 03` durdur | `0x54F3AF` | 2 / 0 | `[1]` koda göre 1 veya 3 |
| `64 07` | `0x54F3B1` | 8 / 300 ms | `[2]=54 4E` sabit |
| `55` | `0x54F3B9` | 19 / 600 ms | `[1]` seçim (0, "Mysterious gold mine" için 1), `[2]=10` uzunluk, `[3]` "31511_Pitman.lua" |
| `31 03` | `0x54F3CC` | 30 / 0 | `[2]`=501002, `[6]` ve `[A]` oyuncu ID |
| `31 06` | `0x54F3EA` | 38 / 100–500 ms | aynı alanlar, `[E]=1`, `[12]=1` |

Son ikisi kazma skill'i değil. `0x7C36C` bunları "MP Rice Cake" kontrolünden sonra en az 2 saniye arayla gönderiyor.

#### Merchant
| Opcode | Şablon | Boy / gecikme | Alanlar |
|---|---|---|---|
| `68 02` | `0x515C5A`, `0x515C5E` | 2 / 0 | `[0x55E8B4]` bayrağı 1 ise `68 27` olur |
| `68 01` | `0x515C5C` | 2 / 0 | yok |
| `68 03` | `0x515C3E`, `0x515C4C` | 14 / 0 | `[2]` item ID (`0x64220`), `[6]` word adet (config, üst sınır `0x642B4`), `[8]` fiyat, `[C]` envanter slotu (slot−14), `[D]` pazar sırası |
| `68 21` | `0x515C3C` | 2 / 0 | yok |
| `68 22` | şablonsuz (`0x20FA0`) | 3+10n / 1000 ms | `[2]` adet (en çok 12), sonra item başına dword ID, word adet, dword fiyat |

Alımda para sınırı `0x63308`'den, boş slot sayısı `0x20E40`'tan geliyor.

#### Quest
| Opcode | Kurucu / şablon | Boy / gecikme |
|---|---|---|
| `64 07` | `0xDB504` / `0x552498` | 6 / 500 ms |
| `64 06` | `0xDB92C` / `0x55249E` | 6 / 100 ms |
| `64 05` | `0xDBA94` / `0x5524A4` | 6 / 500 ms |
| `64 07` | `0xDBC04` / `0x5524AA` | 6 / 1000 ms |
| `55` | şablonsuz, `0xDA8EB` + `0xDA994` | değişken |

- **`64 xx`:** `[2]` word quest ID'si, `[4]=0`. ID, `64 07` paketlerinde `0xDBFF0` aramasından geliyor.
- **`55`:** `[1]=0`, `[2]` uzunluk, `[3…]` lua adı.
- **`0xDB504`** `55` paketini iki kez yolluyor: 1000 ms'de düz, 1500 ms'de sonuna `FF` ekli.
- **`0xDB92C`** yalnızca `0xDB504` içinden çağrılıyor: NPC 80 birim içinde bulunamazsa, uzaktaysa veya görevin durumu uygun değilse görev
  `64 06` ile isteniyor. ID, `0xDBFF0` sonucunun bir eksiği.
- **`0xDBC04`** sonuna `02` ekleyip 2000 ms ile yolluyor.

#### Pet ve Genie
| Opcode | Kurucu / şablon | Boy | Alanlar |
|---|---|---|---|
| `76 01 05 xx` | `0xC7EF4` / `0x54F3AB` | 4 | `[3]`: mod 1→3, 2→4, 3→8 (config `+0x1BC`) |
| `97 01 04` / `97 01 05` | `0xCA3D4` / `0x54F53E` | 3 | genie başlat / durdur |
| `97 01 01` | `0xCA498` / `0x54F541` | 7 | `[3]` "Spirit of Genie" item ID (`0x64220`; isim kontrolü `0x643EC`) |

### Kesin olmayan noktalar
- `64 05/06/07` ile `68 01/02` alt kodlarının oyundaki anlamı; baytları kesin.
- `0xE5E88`'in `0xE5690`'a verdiği hedef ID'nin kaynağı; paketteki yeri (`[A]`) kesin.
- Pazar açılışının son adımı: itemlerden sonra `0x1DC4C` paket kurmuyor, oyunun kendi arayüz fonksiyonunu (vtable `[0x55E968]`) çağırıyor. O paketin baytları bu DLL'de görünmüyor.

## 5. Dark Pursuer paket yolu

### Hangi yol kime ait?

Ayrım `0xD63C`'de yapılıyor. `0x634E4` sınıf kodunu isme çeviriyor, dağıtıcı da bu isme göre dallanıyor:

| | Mage kolu | Rogue kolu |
|---|---|---|
| Sınıf kodları | 103, 109, 110, 203, 209, 210 | 102, 107, 108, 202, 207, **208** |
| Zincir | `D63C → 9C640 → 9C80C → 9F58C → 9E804` | `D63C → E4098 → E5E88 → E5690` veya `E4098 → E3E78 → E5348` |
| Üretilen ID | ör. 210570 | **208570** |
| Paket sayısı | 2 | **4** |

`0x9E804`'ün tek çağıranı `0x9F58C`, onun da tek çağıranı `0x9C80C`. Bu zincire yalnızca Mage dalından giriliyor, yani 208 sınıfı oraya ulaşamıyor.

### Rogue kolunun koşulları

1. Oturum nesnesinde `+0x64 == 0` (paket modu). Legal modda `0xE2198` çalışıyor ve bu dört paket kurulmuyor.
2. `0x64D40 == 1` (silah türü kontrolü).
3. Skill seçimi: config `+0x97` açık, skill puanı (`0x63B58`) en az 70, `0x61F5C` değeri en az 350.
4. Daha öncelikli bir skill seçilmemiş olmalı. Örneğin `0xE5E88`'de 575 (0x23F), 570'ten önce deneniyor.

Kurucuyu config `+0x1C` belirliyor:

| | `+0x1C` açık: `0xE5690` | `+0x1C` kapalı: `0xE5348` |
|---|---|---|
| 570'in atandığı yer | `0xE664C` (`0xE5E88` içinde) | `0xE3D15` (`0xE3938` içinde) |
| Hedef | 3000–99999 ID taramasında menzile ve filtrelere uyan **ilk** mob | Seçili hedef, `[0x56F540]` |
| Ek şart | `+0x1F` açık | Mesafe sınırı en çok 50 |

`0xE5690` hedef ID'sinin kaynağı: tarama listesinin ilk elemanı.

### Dark Pursuer paketleri

Gönderim sırası bu, hepsinde gecikme 0. Belirtilmeyen baytlar sıfır.

| # | Opcode | `0xE5690` şablon / boy | `0xE5348` şablon / boy | Ek alanlar |
|---|---|---|---|---|
| 1 | `31 01` | `0x553CF8` / 48 | `0x553B9A` / 48 | `[2A]=0D` |
| 2 | `31 02` | `0x553C5E` / 34 | `0x553BCA` / 34 | yok |
| 3 | `31 03` | `0x553C80` / 34 | `0x553BEC` / 34 | yok |
| 4 | `31 04` | `0x553CA2` / **38** | `0x553C0E` / **42** | `[1A]` = `9B FF FF FF` (−101) |

**Dört pakette de ortak alanlar (dword):**
- `[2]` skill ID: `0x4632E8 * 1000 + 570` = 208570 = `BA 2E 03 00`
- `[6]` oyuncu ID: `0x4633CC`
- `[A]` hedef ID

**Koordinat farkı, yalnızca 4. pakette:**
- `0xE5348` hedefin konumunu int olarak yazıyor: `[E]` = `[0x55E770]` (X), `[12]` = `[0x55E774]`, `[16]` = `[0x55E778]`.
- `0xE5690` bu alanları sıfır bırakıyor.

İki kurucuda da gecikme veya sabitleri değişen skill'ler var (552, 575, 585). 570 bunların arasında değil, standart dört paketlik daldan geçiyor.

### Karşılaştırma: `0x49E804` (Mage 570)

| Opcode | Şablon / boy | Alanlar | Gecikme |
|---|---|---|---|
| `31 01` | `0x53DCFC` / 48 | `[2]`, `[6]`, `[A]` aynı düzen, `[2A]=0B` | 0 |
| `31 03` | `0x53DD2C` / 34 | aynı düzen, ayrıca `[E]`, `[12]`, `[16]` hedef konumu | 1100 ms |

Farklar: `31 02` ve `31 04` yok, cast baytı `0D` yerine `0B`, koordinatlar `31 03`'te.

### "Animasyonsuz" kısmı
Paket yolu oyunun cast fonksiyonunu (`0x896F80`) çağırmıyor, paketleri doğrudan `0xC7620` kuyruğuna koyuyor. Bu yüzden yerel cast animasyonunu DLL başlatmıyor. Sunucunun cevabı gelince istemcinin animasyon oynatıp oynatmadığı bu DLL'den anlaşılmaz.

## 6. Bot Başlat: hedef, hareket, menzil, cast

**"Bot Başlat" tek bir saldırı fonksiyonunu çağırmıyor, iki bayrağı 1 yapıyor. Gerisini oyunun içinden her tick çağrılan `0x470118` sürüyor.** Hepsi statik okuma. Cast adımlarını Rogue (208) için izledim; diğer sınıfların kendi kolları var.

Aşağıda fonksiyonlar RVA. `bot` = `0x56F428` (VA), `bot+X` onun alanı.

### 1. Başlatma

- **Düğme:** `bBotAktif` ("Bot Başlat [ F11 ]"), olayı `bBotAktifClick` = `0xAACDC`. F11 için `FormKeyDown` = `0xB3D2C`, aynı işi yapıyor.
- **Ayrım:** Düğme yazısı "Bot Başlat [ F11 ]" ise `0xAE2C(bot, 1)`, değilse `0xAE2C(bot, 0)`.

| Bayrak | Anlamı | Yazan |
|---|---|---|
| `0x56F454` (`bot+2C`) | Bot açık | `0xAC30` |
| `0x56F460` (`bot+38`) | **Saldırı açık** | `0xAE2C` |

- **Merkez:** Başlatırken merkez koordinatı `bot+DC/E0`'a yazılıyor.
- **Durdurma:** `bot+38` ve hedef sıfırlanıyor, genie kapatılıyor, karakter durduruluyor (`0x65490`).

### 2. Döngüyü süren hook

- `0x425064` saldırı döngüsü değil. DLL yüklenince açılan kurulum thread'i; ilk hook'u (`0x12EE8`) kurup bitiyor.
- `0x12CBC`, `0x470118`'i bir oyun nesnesinin vtable'ına yerleştiriyor. Her tick sonunda orijinal fonksiyon `[0x55E990]` çağrılıyor.

**Her tick'te sırayla:**
1. Paket kuyruğu boşaltılıyor (`0xC78B0`).
2. Süresi dolan "skill meşgul" bayrağı `0x56F483` siliniyor. Süre `0x56F484`, başlangıç `0x56F488`.
3. `bot+24 == 0` (Atack Bot) ise `0x6FA0C` çalışıyor: loot `0x17344` → **hedef `0xD308`** → **hareket `0xE3AC`** → **cast `0xD63C`**.

`0x6FA0C`'nin hedef, hareket ve cast kısmı için `0x56F454 = 1`, `0x56F463 = 0`, `0x56F462 = 1` ve `0x56F464 = 0` gerekiyor.

### 3. Hedef seçimi: `0xD308`

Yöntem `bot+30`'da:

| Değer | Seçenek | Davranış |
|---|---|---|
| 1 | Manuel | Oyunda seçili hedefi alıyor |
| 2 / 3 | İsme-ID'ye göre / Otomatik | **`0xBC20` ile en yakını buluyor** |
| 4 | Başkana göre | Parti liderinin hedefi |
| 5 | Oto Z | `0x658B0`, sonra oyundaki seçim |

- **Tarama (`0xBC20`):** canavar ağacı `[[0x55E5F4]]+0x60`, oyuncu ağacı `+0x68`. Ölüler, geçersizler (`0x659B0`) ve menzil dışındakiler eleniyor.
- **`0x666A4`** bu yolda kullanılmıyor; onu quest ve NPC kodları çağırıyor.
- **Hedefi bırakma (`0xBA68`):** hedef yok olduysa, öldüyse veya menzil dışındaysa yenisi aranıyor. Bırakılan ID kara listeye eklenebiliyor, süresi 5 sn.
- **Karşı atak:** `bot+B4` açıksa paket hook'u `0xDDEA4`, bize saldıranı doğrudan hedef yapıyor.

**Sonucun yazıldığı yer:** `0x56F540` aktör pointer'ı, **`0x56F544` hedef ID**, `0x56F550` hedef var bayrağı.

Oyunda hedefi `0x656B8` seçiyor (`0x820F80` + `0x919FE0`). Manuel ve Oto Z modlarında bu atlanıyor.

### 4. Hareket: `0xE3AC`

- **Koşul:** "Hedefe Koş" (`bot+D8`) açık olmalı. Kapalıysa bot hedefe yürümüyor.
- **Aralık:** mesafe 1'den büyük ve `bot+6C`'den küçük veya eşitse yürüyor.
- **Zincir:** `0xE2EC` (150 ms bekleme) → `0x65430` → `0x66C74(1)` → **`0x827F80(1,1)`**. Hedef koordinat önce oyuncu nesnesine yazılıyor.
- **Durdurma:** `0x65490` → `0x827F80(0,1)`.
- **Hedef yoksa:** `bot+D9` açıksa merkeze dönüyor.

Hareket, cast menziline girince durmuyor. Yaklaşma 1 birime kadar sürüyor, cast aynı tick'lerde ayrıca deneniyor.

### 5. Menzil ve cast yöntemi

Mesafe fonksiyonu `0x612C4` (oyuncuya 2B uzaklık). `bot+6C` **hedef arama** menzili, `bot+74` **saldırı** menzili.

Seçim `0xD63C`'de, `0x56F48C` (`bot+64`) bayrağıyla yapılıyor:

| | Legal (`= 1`) | Normal (`= 0`) |
|---|---|---|
| Rogue kolu | `0xE2198` → `0xE14B8` → `0xE0DEC` | `0xE4098` → `0xE3E78` veya `0xE5E88` |
| Gönderim | `0x6632C` → **`0x896F80`** | Doğrudan paket; Dark Pursuer'da dört paket |
| Menzil | `bot+74`, en çok 45 | `0xE3E78`: `bot+74`, en çok 50; `0xE5E88`: `0x56F494` (`bot+6C`) |
| Varsayılan aralık | 250 ms | 1250 ms |

İsimler yanıltıcı: arayüzdeki "Skilleri Normal Kullan" **paket** yolu, "Legal" ise oyunun kendi cast fonksiyonu. Menzil dışında cast atlanıyor ve sonraki tick'te yeniden deneniyor.

### 6. Durum makinesi

Bütün akışı yöneten tek bir IDLE/MOVE/CAST değişkeni yok; hedef ve hareket bayraklarla yürüyor. Gerçek sayaç yalnızca legal Rogue yolunda, `0x57D468`:

| Durum | İş | Geçiş |
|---|---|---|
| 0 | Skill seç ve cast et (zaman `0x57D46C`) | Başarılıysa 1 |
| 1 | W/S combo açıksa 460 veya 650 ms bekle | 3 |
| 3 | Combo yoksa atla, varsa hareket komutu | 6 veya 4 |
| 4, 5 | 5'er ms bekle, hareketi kes | 6 |
| 6 | Combo varsa cast'ten beri 100 / 1000 / 1280 ms dolsun | 7 |
| 7 | `bot+70` (`0x56F498`) kadar bekle | **0** |

Kodda durum 2 yok. Paket yolunda bu sayaç kullanılmıyor; son atış zamanı `bot+70` ile karşılaştırılıyor. `0xE3E78`, paketlerden önce karakteri durduruyor.

### Uçtan uca zincir

```
bBotAktifClick 0xAACDC / F11 0xB3D2C
  → 0xAE2C → 0x56F454 = 1, 0x56F460 = 1
oyun tick'i → 0x470118 → 0x6FA0C
  → 0xD308 → 0xBC20            hedef: 0x56F540 / 544 / 550
  → 0xE3AC → 0x65430 → 0x827F80(1,1)
  → 0xD63C → [0x56F48C]
       1: 0xE2198 → 0xE14B8 → 0xE0DEC → 0x896F80 → 0x57D468 döngüsü
       0: 0xE4098 → 0xE3E78 → 0xE5348 → 0xC7620 → 0x708700
  → [0x56F498] bekle → başa dön
```

### Kesin olmayanlar
- `0x56F462/463/464` bayraklarının anlamı 9. bölümde gelen paketlerden çözüldü.
- `0x470118`'in yerleştiği oyun fonksiyonunun adı ve saniyedeki çağrı sayısı DLL'den anlaşılmıyor.
- `0x827F80` ve `0x896F80` adresleri önceki canlı profil kayıtlarından; DLL onları `[0x55E6B8]` ve `[0x55E64C]` üzerinden çağırıyor.

## 7. Oto Join FT

**Bot event'i algılamıyor.** "Forgotten Temple" kutusu açıkken, yaklaşık 200 ms'de bir seçili NPC'ye join paketi deniyor. Adresler aksi yazmadıkça RVA.

### 1. Kontrol ve bayrak

| | |
|---|---|
| Kontrol | `chFTJoin`, "Forgotten Temple" (form alanı `+0x544`) |
| Olay | `chFTJoinClick` = `0xB18F8` → `0x58228(0x56F698)` |
| **Bayrak** | **`0x56F701`** (VA) = `0x56F698+0x69` = `0x56F428+0x2D9` |

- `0x58228` bütün ayar grubunu formdan yeniden okuyor; FT'yi `0x587BE`'de alıp `0x587CF`'de yazıyor.
- Komşu bayraklar: Chaos `+68`, UTC `+6A`, Knight Royale `+6B`, Juraid `+6C`, BDW `+6D`.

### 2. Event algılama: yok

- Bayrağa erişen üç yer buldum: yazan `0x58228`, okuyan `0x5B44C` içinde iki satır. Gelen paket hook'u `0xDDEA4` bu bayrağa dokunmuyor.
- `0x5B44C`'de saat, duyuru, opcode veya "event açık" kontrolü yok.
- Arayüzdeki not da bunu destekliyor: "FT, JR, UTC Girmek icin Npc yanında olunuz !"
- `0xDEF10` yalnızca `C0 01` paketini ayırıyor, FT ile ilgisi yok (Ghidra ile doğrulandı).

### 3. Zamanlama: `0x5B44C`

Her tick'te `0x470118` içinden (`0x7056F`) çağrılıyor. "Bot Başlat" gerekmiyor; oyunda olmak ve kutunun işaretli olması yeterli. Relog hazırlığı veya başka bir ön denetim tick'i erken bitirirse o tick'te deneme yapılmıyor.

1. FT, UTC ve JR kapalıysa çıkıyor.
2. Son denemeden (`0x55E470`) beri **200 ms'den fazla** geçmediyse çıkıyor.
3. Seçili hedef ID'si (`0x633AC`) 3000 veya altındaysa `0x6579C`'yi çağırıyor ve paket göndermiyor. Bu fonksiyon NPC seçmek için yazılmış ama başındaki `jmp` gövdesini atlıyor, yani bir şey yapmıyor ([ayrıntı](damon_fonksiyon_ayrintilari_20270101.md)).
4. ID 3000'den büyükse iki paketi kuyruğa koyuyor:
   - `0xC8E8C`: NPC ID'sini taşıyan 10 baytlık paket
   - `55 00 0E "13015_Iris.lua"`: 17 bayt, şablon VA `0x52949C`
5. Zamanlayıcıyı yeniliyor.

Deneme sayısı sınırı ve artan bekleme yok; hız en fazla saniyede 5 deneme civarında. Birden çok kutu açıksa öncelik **FT → UTC → JR**.

### 4. Tam akış

```
chFTJoinClick 0xB18F8 → 0x58228 → 0x56F701 = 1
tick 0x470118 → 0x5B44C
  → NPC seçili değilse 0x6579C (etkisiz), >200 ms sonra tekrar
  → 0xC8E8C (NPC paketi) + 17 baytlık join → 0xC7620 (kuyruk)
  → sonraki tick'ler: 0xC78B0 → 0x65694 → [0x55E5F8] = 0x708700
  → >200 ms sonra baştan
```

**Başarı/başarısızlık:** Bu fonksiyon sunucu cevabını beklemiyor ve sonuç durumu tutmuyor. Giriş başarılı olunca bayrağı silen bir kod da bulamadım, yani kutu kapatılana kadar denemeye devam ediyor görünüyor.

**Çıkarım:** NPC paketi diyaloğu açıyor, `55` paketi de menü seçimini yapıyor gibi görünüyor. Event kapalıyken isteği sunucu reddediyor olmalı; statik analizle doğrulanamaz.

## 8. Diğer sınıfların cast yolları

**Beş sınıfın hepsinde legal yol var. Paket yolu Rogue, Warrior, Priest ve Mage'de skill gönderiyor; Kurian'ın paket kolunda ise skill yok, yalnızca temel atak var.** Hepsi statik okuma. Adresler RVA. Skill ID = `sınıf kodu × 1000 + sonek`; aşağıda sonekler yazılı.

### Zincirler

| Sınıf | Legal | Paket |
|---|---|---|
| Warrior | `0x1094C0` → `0x10A350` → `0x109640` | `0x109268` → `0x108594` → `0x10AA20` / `0x10AD3C` |
| Priest | `0xD7800` → `0xD8520` → `0xD815C` | `0xD765C` → `0xD710C` → `0xD8960` |
| Mage | `0x9C498` → `0x9BE88` → `0x9B0D4` | `0x9C640` → `0x9C80C` → `0x9F58C` → tipe göre 7 kurucu |
| Kurian | `0x72620` → `0x72E54` → `0x73274` | `0x7254C` → yalnızca `0xDB4C` (temel atak) |

Legal yolların hepsi oyunun kendi skill fonksiyonuna (`0x6632C` / `0x66384`) gidiyor. Priest'in destek kolları (`0xD5330`, `0xD6690`, `0xD56EC`, `0xD4890`) iki modda ortak; içeride moda bakıp legalde wrapper'ı, pakette kendi paket kurucusunu çağırıyorlar. Debuff kolu `0xD5EAC` de aynı: pakette `0xD8A24`.

### Skill seçimi

Seçim sabit bir öncelik listesi: kutu işaretli mi, skill ağacı puanı yeterli mi, MP yeterli mi, bekleme süresi doldu mu. İlk uyan skill atılıyor. Legal modda bekleme süresi oyunun kaydından (`0x6520C`), paket modunda botun kendi sayaçlarından okunuyor.

| Sınıf | Öncelik sırası (saldırı) |
|---|---|
| Warrior | 775, 760, 735, 725, 820, 815, 575, 802, 752, 554, 745, 540, 733, 530, 520, 510, 500, 9, 5, 3; sonra 782, 580, 570, 758, 560, 757, 557, 555, 545, 737, 535, 727, 525, 717, 515, 715, 707, 505 |
| Priest | 551, 650, 750, 542, 641, 739, 520, 620, 721, 511, 611, 712, 815, 802, 6 |
| Mage (paket) | 671/571/771, 660/560/760, 645/545/745, 633/533/733; sonra 674, 575, 670/570/770, 657/557/757, 554/754, 651/551/751 ve aşağısı |
| Kurian (legal) | 572, 566, 563, 560, 557, 554, 551, 548, 535, 530, 525, 520, 518, 515, 512, 506, 503, 500, 9, 5, 3, 540 |

Warrior'ın ikinci grubunda iki modda da bekleme süresi kontrolü yok; bunlar her turda atılabilen skiller gibi görünüyor.

### Paketler

| Kurucu | Kullanım | Sıra |
|---|---|---|
| `0x10AA20` | Warrior, çoğu skill | tek `31 03` (0x1E bayt), gecikme 0 |
| `0x10AD3C` | Warrior 775, 760, 735, 725 | tek `31 03` (0x26), hedef ID `FFFFFFFF`, koordinatlı |
| `0xD8960` | Priest saldırı ve buff | tek `31 03` (0x2E), gecikme 0 |
| `0xD8A24` | Priest debuff | `31 01` (0x30), 1500 ms sonra `31 03` (0x26) |
| `0x9E804` | Mage 503, 518, 551, 570, 575 … | `31 01`, skill süresi sonra `31 03` |
| `0x9E414` | Mage 515, 527, 535, 674, 751 … | `31 01`, `31 02`, `31 03`, `31 04` |
| `0x9EC38` | Mage 533, 633, 733 | `31 01`, `31 02`, `31 03`, `31 04`; alan hedefli |
| `0x9EF74` | Mage 545, 560, 571, 771 … | `31 01`, `31 03`; alan hedefli |
| `0x9E30C` | Mage 542, 572, 10 … | tek `31 03` (0x2A), gecikme 0 |
| `0x10AE90` | Warrior xxx645 | `31 01`, 500 ms sonra `31 03` |

Mage'de döküm süresi skille geliyor: çoğunda 1500 ms; 671/571/771'de 1300; 575 ve 670/570/770'te 1100; 503, 543/643/743 ve 556/656/756'da 1000; 518'de 1200. Aynı değer meşgul süresine (`0x56F484`) de yazılıyor.

### Menzil

| Sınıf | Saldırı fonksiyonundaki sınır |
|---|---|
| Warrior, Priest, Kurian | 8; ayar 8'den küçükse ayar |
| Mage | 45; ayar 8'den küçükse ayar |

Mage'de 8 ile 44 arasındaki menzil ayarı bu kontrolde etkisiz: kod yalnızca `ayar < 8` ise ayarı kullanıyor. Legal Warrior, Priest ve Kurian'da dış fonksiyon (`0x10A350`, `0xD8520`, `0x72E54`) ayrıca 10 sınırı koyuyor; skill için içerideki 8 geçerli oluyor.

### Legal durum sayacı

Warrior (`0x57D578`) ve Priest (`0x57D0F8`) aynı 7 adımlı kalıbı kullanıyor: cast → 50 ms → ilk ek hareket → 200 ms → hareket paketi çifti (20 ms aralıklı) → başlangıçtan 900 ms sonra başa dönüş. Kurian'daki eşikler de aynı (50, 200, 20, 20, 900). Mage'in sayacı `0x55E57C`; cast sonrası bekleme 50 yerine 200 ms, eşikler de farklı.

### Koddaki hatalar

1. **Kurian paket modu skill atmıyor.** `0x7254C` içinde ne skill seçimi ne de saldırı/buff fonksiyonu çağrısı var.
2. **Warrior legal modda master skilleri yanlış ağaca bakıyor.** 802, 815 ve 820 için `0x109640` üçüncü ağacın puanını (`0x63BB0`) okuyor; paket modu doğru olanı (`0x63BDC`) okuyor.
3. **Priest 712 iki modda da yanlış puana bakıyor.** 721, 739 ve 750 üçüncü ağacı okurken 712 ikinci ağacı okuyor. Yalnızca üçüncü ağaca puan veren bir karakterde 712 hiç seçilmez.

### Kesin olmayanlar

- Skill adları: ilk sürümde "binary'de yalnızca sonekler var" yazmıştım, bu yanlıştı. Adlar arayüz listelerinde gömülü; bkz. [damon_skill_tablosu.md](damon_skill_tablosu.md).
- "MP" alanı (`[0x55E728]`) kullanımından çıkarıldı.
- Sunucunun paketleri kabul edip etmediği statik analizle görülemez.

## 9. Ayarlar, destek kolları ve tick işleri

Kaynak: gömülü formlar (DFM), RTTI, Capstone ve Ghidra. Adresler RVA, `0x56…`/`0x57…` alanları VA. Ek dosyalar:

- [damon_ayar_haritasi.md](damon_ayar_haritasi.md): 591 ayar alanı, hangi kutunun yazdığı ve hangi fonksiyonun okuduğu.
- [damon_skill_tablosu.md](damon_skill_tablosu.md): 201 skill adı, soneki ve botun koşulu. Adında gereksinim yazan 34 skillin 34'inde koşul etiketle aynı.
- [damon_fonksiyon_dizini.csv](damon_fonksiyon_dizini.csv): 3.373 fonksiyonun tamamı ve her birinin kanıt düzeyi.

### Kapsam

| Kanıt düzeyi | Fonksiyon |
|---|---|
| Doğrudan (olay adı, ayar, dize veya paket) | 1.071 |
| Dolaylı (etiketli bir fonksiyonun komşusu) | 938 |
| Ayar, metin veya paket bağlantısı yok (türleri aşağıda) | 1.315 |
| Gövdesi incelenmedi (47 captcha zinciri, ayar kaydetme ve yükleme) | 49 |

Bağlantısı olmayan 1.315 fonksiyonun otomatik tür ayrımı (dizinde `tur` sütunu):

| Tür | Fonksiyon |
|---|---|
| küçük yardımcı | 452 |
| kapsayıcı/bellek | 283 |
| elle okunan (bkz. 10. bölüm) | 347 |
| VCL/RTL sarmalayıcı | 144 |
| oyun belleği okuyucu | 39 |
| Win32/ağ | 23 |
| bot durumu (global) | 19 |
| istisna/temizlik | 4 |
| elle tanınan | 4 |

Elle okunanlar dışında tür ayrımı desen eşleştirmesine dayanır; işlevin çözüldüğü anlamına gelmez. Dosyanın tamamı %100 çözülmüş değil. Dizindeki komut sayısı, fonksiyondan sonra gelen veri de komut gibi okunduğunda olduğundan büyük çıkabilir.

### Durum bayrakları (gelen paket işleyicisi `0xDDEA4`)

| Bayrak | Anlam | Değiştiren paket |
|---|---|---|
| `0x56F463` | karakter ölü | `11` + kendi ID → 1; `12` → 0 |
| `0x56F464` | bölge geçişi sürüyor | `27 03` (farklı bölge) → 1; `27 02` → 0 |
| `0x56F462` | karakter durumu uygun | `29` + kendi ID, tip 3: değer 4 → 0, diğerleri → 1 |

Aynı işleyici bazı paketleri oyuna hiç ulaştırmıyor: kullanıcıları gizle (`15 01`), clan daveti (`3C 11 01`, ret gönderir), savaş daveti (`75 01`, ret gönderir). `chFreeGenie` ise gelen `97 01 04/05` paketinin süre alanını değiştiriyor.

### Ana tick `0x70118`

`0x56F44C` çalışma modunu seçiyor: 0 normal bot (`0x6FA0C`), 2 maden (`0x7C36C`), 3 upgrade (`0xFEE20`), 4 pazar (`0x6FDB0`), 5 item kırma (`0x71E7C`). Oyun bağlantısı yoksa `0x5A4AC` relog/alarm koluna geçiyor.

### Destek kolları

| İş | Fonksiyon | Davranış |
|---|---|---|
| Priest heal | `0xD5330` | önce kendisi, sonra party; paket modunda `0xD8DE4`, kendine 2 sn aralık |
| Party heal hedefi | `0xD4738` | yüzdesi sınırın altında, yaşayan, 29 birimden yakın üyeler içinde HP'si en düşük olan; üye başına 2,5 sn |
| Buff / AC | `0xD56EC` | party buff, üyenin max HP'si son bufftan sonra kaydedilen değerden farklıysa; AC üye başına 603 sn'de bir |
| Cure | `0xD6690` | yalnızca kendine; disease için 1. ağaç ≥ 35, curse için ≥ 25 |
| Mage TP | `0x9A190` | HP'si düşük veya seçilen üye 20 birimden uzaksa ya da görünmüyorsa `xxx004` |
| Warrior provoke | `0x10A770` | `xxx645`, ardından 75 → 60 → 35 → 25 sırasıyla Hate skilleri |
| Pot / hammer | `0xE898` | sıra: hammer, MP, HP; seçili pot yoksa çantadaki diğer potlar ([tablo](damon_fonksiyon_ayrintilari_20270101.md)) |
| Pet | `0xFD0C` | çağırma, mod (`76 01 05`), açlık sınırında besleme |

Priest heal, buff ve cure kolları da moda bakıyor: paket modunda `0xD8DE4`, `0xD8FE0`, `0xD90EC`/`0xD9108` kullanılıyor. **8. bölümdeki "paket modunda da legal wrapper'ı çağırıyor" cümlesi bu kollar için yanlıştı ve düzeltildi.**

### Chat komutları (`0x569FC`)

Gelen `10` paketinin metni ayardaki kelimeyle karşılaştırılıyor: DC, kalk, bot başlat/durdur, genie başlat/durdur, town, merkeze dön. PM ve party mesajları ayrıca sınıfa göre buff/AC/cure/TP/swift isteği oluyor. Duyuru (`10 07`) içinde `illegal software` geçerse ban notice sayılıyor; eylem DC, town, rota, genie veya oyunu kapatma.

### Tedarik (`0xF3EA0`)

Sıra: dolu çanta/ağırlık temizliği, silah değiştirme, Monster Stone → EXP (`5F 0B`), RPR, ağırlık, çanta doluluğu (önce VIP depo), eksik item. Hepsi `0xF27BC` ile "Supply" rotasını yüklüyor; `chSupplyTownAlarm` açıksa rota yerine bot durup town ve alarm oluyor. Rotayı `0xF1DC4` → `0xF926C` yürütüyor: town (HP ≥ %50 ise `48`, 2 sn), koordinat (≤ 2 birim), bekleme, gate, NPC (`20 01`, < 8 birim) ve satıcı işlemleri (`0xF7CBC`).

### Gönderilen diğer paketler

| Paket | Tetikleyen |
|---|---|
| `08 01` | temel atak |
| `00` | DC |
| `12 01` | öldükten sonra kalk |
| `48 00` | town |
| `20 01` | NPC'ye tıkla |
| `2F 02 01` / `2F 02 00` | party kabul / ret |
| `3B 01` / `3B 02` | tedarikte tamir kolu (`0xF4A50`) |
| `3C 11`, `75 04` | clan / savaş daveti reddi |
| `5B 02` | upgrade |
| `21 01` | NPC'den alım (upgrade ekranı) |
| `5F 0B` | Monster Stone → EXP |
| `76 01 05` | pet modu |
| `97 01` | genie |
| `99 02` | achieve ödülü |

### Arayüzde olup çalışmayan kutular

36 alan yazılıyor ama okuyan kod bulamadım. Öne çıkanlar:

- **Priest:** party cure curse/disease, resistance, malice HP kontrolü, boşta otur, beş temel skill.
- **Mage:** çift skill, Blaze, Vampiric Fire, Chill, Counter Spell, Light Shock.
- **Warrior:** Binding, Wall of Iron, Inevitable Murderous.
- **Genel:** kendi ırkını gizle, obje gizle, merchant önizleme gizle, bot durunca genie kapat.
- **Diğer:** bankadan al, Monster Stone Magic Bag, slotta all chat, Anti-CR speed hack kapat, rasgele slot merkezi.

Trade Block ve Anti Casting Failed çalışıyor: `0x58228` ayarı okur okumaz ilkini oyun belleğine yazıyor (`0x679B8`), ikincisiyle
oyunun skill tablosundaki `+0xA8` alanını 100 yapıyor veya geri alıyor (`0xFD054`). Mage'in Blaze, Vampiric Fire, Chill ve Counter Spell
kutuları yalnızca "en az bir skill seçili" bayrağını (`Mage +0x1`) kurarken okunuyor; o bayrağı okuyan kod bulunamadı.

Ban notice'taki "yalnızca listeden biri banlanırsa" kutusu da etkisiz: kutu `0x576654`'e yazıyor, kontrol `0x57663E`'ye bakıyor ve o alana yazan kod bulamadım.

### Statik analizle kesinleşmeyenler

- Sunucunun bu paketlere cevabı ve kabul kuralları.
- Oyun offset'lerinin değerleri; bağlantı sonrası loader'dan geliyor.
- Okuyanı bulunamayan 36 alan ikinci kez sınandı: kod bölümünde mutlak adresleri geçmiyor ve aynı nesneyi kullanan, toplayıcı dışındaki fonksiyonlarda o offset'i okuyan komut yok. Nesnenin bütün olarak kopyalanıp okunması ihtimali dışlanmadı.

## 10. Belirsiz kalan 345 fonksiyon

9. bölümde işlevi belirsiz kalan 345 fonksiyon 109 farklı gövdeye iniyor. Gövdelerin decompile çıktısı okundu (uzun olanların bir kısmında yalnızca baş tarafı), aynı gövdeli üyelerin çağırdığı yardımcılar karşılaştırıldı. Sonuçlar [damon_fonksiyon_dizini.csv](damon_fonksiyon_dizini.csv) dosyasının `islev` sütununda. C++ şablon adları (vector, map) davranıştan çıkarımdır; binary'de sembol yok.

| Tür | Fonksiyon |
|---|---|
| C++ şablon kodu | 273 |
| derleyici/çalışma zamanı | 26 |
| metin/akış yardımcısı | 22 |
| VCL | 7 |
| ağ/lisans | 7 |
| hook/pil | 5 |
| bot mantığı | 4 |
| incelenmedi (captcha) | 1 |

### Öne çıkanlar

- **Pil hook'u:** `0xD2E64`, XOR `0x5A` ile gizlenmiş `ntdll` / `NtPowerInformation` adlarını çözüyor. Bilgisayarda pil yoksa `0xD296E` ile hook kuruyor. Hook işlevi `0xD2D9B`, pil durumu sorgusuna (sınıf 5) prizde, 48000 kapasiteli ve 45000 dolu bir pil varmış gibi yanıt veriyor. Amacı kodda yazmıyor; pil bilgisine bakan bir kontrolü yanıltmak olabilir. Yardımcıları: `0xD2285`, `0xD2171`, `0xD2201` (x86 komut uzunluğu).
- **Karşılama mesajı:** `0x1035BC` kodlanmış metinleri çözüp "Merhaba", "Hosgeldiniz !" ve "Kalan Süre" mesajını gösteriyor.
- **Bağlantı:** `0xEA894` soketi kapatıyor, `0x102321` bekleme süresini (1, 2, sonra 5 dakika) seçiyor, `0x103CAC` 30 dakikalık bir süre kontrolü yapıyor.
- **Loot:** `0x14938` kutudaki item'ın hangi gözde (1-8) olduğunu buluyor.
- **Skill listesi:** `0xFCBAC` sınıf kodu × 1000 + 0-1000 aralığını tarayıp var olan skilleri topluyor.

`0x60138` INI dosyasından metin okuyor (`GetPrivateProfileStringA`, 100 baytlık tampon); ayar yükleme (`0x38650`) çağırıyor.

## 11. Upgrade, depo, maden ve pazar kolları

Adresler RVA. Paketler gönderilen ham baytlar; `..` değişken alan.

### Upgrade (mod 3, `0xFEE20`)

Nesnenin `+0x10` alanı alt modu seçiyor.

- **1, upgrade:** işaretli çanta gözlerini listeye alıyor (`0xFE630`). Ayardaki aralıkla her turda bir item için `5B 02 01` gönderiyor (`0xFDCA0`, 57 bayt: NPC ID'si olduğu tahmin edilen 4 baytlık alan, item ID ve gözü, scroll ID ve gözü) ve item'ı listeden çıkarıyor.
- Upgrade sonucuna bu kolda bakılmıyor; her item bir tur boyunca bir kez deneniyor. Scroll kalmazsa "Upgrade Scroll Bulunamadi !", liste biterse "Upgrade Islemi Tamamlandi." deyip duruyor.
- **2, çantayı doldurma:** NPC 10 birimden yakınsa 200 ms'de bir `21 01` (20 bayt, `0xFDD64`) ile satın alıyor. Çanta dolunca veya 43 denemede duruyor.

### Depo

Bot banka ve VIP depo için item taşıma paketi kurmuyor. Oyunun kendi pencere fonksiyonlarını çağırıyor, miktarı yazıp onaylıyor (`0x660EC`, `0x66078`). İki ayrı depo var:

| Depo | Fonksiyon | Göz |
|---|---|---|
| Normal banka | `0x7168C` | 192 (8 sayfa × 24) |
| VIP depo | `0x10701C` | 48 |

Normal banka: önce 28 çanta gözündekiler yatırılıyor (`0x7117C`), sonra eksik supply veya pazar item'ları çekiliyor (`0x70D1C`).

VIP depo durumları (`0x5765C0`):

| Durum | İş | Başlatan |
|---|---|---|
| 1 | banka veya satış işaretli loot'u çantadan VIP'ye koy | çanta dolunca, `0xF3EA0` |
| 2 | VIP'den çantaya geri al: satıcıda satış, bankada banka işaretliler | `0xF7CBC` |
| 3 | eksik supply item'ını VIP'den al | supply eksik olunca, `0xF3EA0` |
| 4 | Mysterious Ore / gold mine'ı VIP'ye koy | maden, çanta dolunca |
| 5 | Mysterious Ore / gold mine'ı kırmak için geri al | `0x7A8E0` |
| 6 | kırma ürünlerinden banka veya satış işaretlileri VIP'ye koy | 4 ve 5 bitince |

Yani VIP depo ek çanta gibi kullanılıyor. Satıcı veya bankada VIP boşalana kadar geri alma ve işlem tekrarlanıyor.

Loot tablosunda her satırın sütunları: `+5` sat, `+6` bankaya koy, `+7` sil. Silme `3F 02` paketiyle (`0x65C70`).

### Maden (mod 2, `0x7C36C`)

1. Öldüyse ayardaki süre + 3 sn sonra `12 01`.
2. `0x7B18C` her turda sırayla bakıyor: kırık kazmayı değiştir, Magic Hammer (4 sn arayla; yoksa istenirse bot dursun), dolu çanta, RPR rotası, kazı noktasına dönüş (1,5 birimden uzaksa; 50 birimden yakınsa yürüyor, değilse rota).
3. Dolu çantada: VIP depo açıksa durum 4, yoksa alarm ve durma ya da kırma kolu.
4. Kazma sağlam, çanta boş ve yerindeyse 5 sn'de bir `86 01`; durdurmak için `86 03`.

"MP Rice Cake" satırındaki sil kutusu işaretliyse ve item varsa 2 sn'de bir kullanılıyor (`31 03` + `31 06`).

**Kırma kolu `0x7A8E0`:** isteğe bağlı bekleme → Moradon, EMC veya Luferson'da sabit koordinata gidip `[Miner]` adlı NPC'yi bulma → 8 birimden yakınsa kırma → ürünleri ayıklama → VIP'de cevher varsa tekrar → rotaya dönüş. Kırma iki paketten oluşuyor (`0xC7FF4`): `64 07 54 4E ..` ve `55 00 10 "31511_Pitman.lua"`. Mysterious gold mine için ikincisi `55 01` oluyor.

Dönüş rotasını `0x78744` seçiyor: satış ve banka, yalnızca satış, yalnızca banka ya da doğrudan maden.

### Pazar (mod 4, `0x6FDB0`)

**Satış `0x21630`:**

| Adım | İş |
|---|---|
| 0-1 | açık pazar varsa kapat (`68 02`, alım pazarıysa `68 27`), en fazla 10 sn bekle |
| 2 | son kapanıştan sonra 61 sn + ek bekleme; coin + satış toplamı 2.099.999.999'u aşıyorsa dur |
| 3 | `68 01` ile aç, sonra her item için `68 03` (item ID, adet, fiyat, çanta gözü, pazar gözü); en çok 12 item |
| 4-5 | oyunun kendi onay fonksiyonuyla pazarı kur, `68 07` yanıtını bekle |
| 6 | istenirse N dakika sonra yeniden kur |

Her eklemede sunucu yanıtı bekleniyor, 10 sn gelmezse bot duruyor. Satılacak item kalmayınca dur, DC veya "SMerchant" banka rotası; bankadan dönüp yine item yoksa duruyor. Arayüzdeki net tutar için %3 kesinti hesaplanıyor.

**Alım `0x227FC`:** benzer akış, `68 21` ile açıp 1 sn sonra `68 22` ile listeyi (item ID, adet, fiyat) gönderiyor; coin'in yettiği en çok 12 satır. Boş yer sınırın altına inince dur, DC veya "BMerchant" banka rotası.

**Pazar tarayıcı `0xC057C`:** rota noktalarında durup 9,5 birim içindeki pazarları 50 ms arayla açıyor (`68 11` satış, `68 51` alım), içeriği okuyup (`0xBD1F0`) `68 27` ile kapatıyor. Tarama açıkken gelen `68` yanıtları oyuna iletilmiyor, yani ekranda pazar penceresi açılmıyor.

### Açık kalanlar

- Sunucunun bu paketlere uyguladığı kurallar (upgrade başarısı, pazar bekleme süresi).

## 12. Kalan fonksiyonlar, loot, NPC, rota ve ağ kolları

Adresler RVA. Bu bölümde işlev sütunu boş kalan 2.917 fonksiyon etiketlendi.

### Kapsam

`damon_fonksiyon_dizini.csv` dosyasına `islev_kaynak` sütunu eklendi. 3.373 fonksiyonun dağılımı:

| Kaynak | Sayı | Anlamı |
|---|---:|---|
| önceki bölümler | 394 | daha önce etiketlendi |
| gövde okundu | 933 | etiket o fonksiyonun kendi decompile çıktısından yazıldı; uzun gövdelerin bir kısmında yalnızca başı, dizeleri ve çağrıları okundu |
| aynı gövde | 25 | okunan bir fonksiyonla aynı gövde |
| çağrı bağı | 138 | tek çağrılık sarmalayıcı; etiket çağırdığı fonksiyondan geliyor |
| olay bağı | 107 | arayüz olayı; etiket olay adı ve çağırdığı fonksiyondan geliyor |
| kalıp | 1.500 | C++/VCL şablonu, paket alanı okuma-yazma veya import köprüsü kalıbı |
| kütüphane sınıfı | 229 | yalnızca hangi kütüphaneye ait olduğu belli |
| incelenmedi | 47 | captcha zinciri; `0x2ACA4` / `0x38650` (ayar kaydetme / yükleme) captcha bölümü dışında çağrılarından etiketlendi |

İncelenmeyen 49 fonksiyon hariç hepsinin bir etiketi var. Bu, her satırın tek tek çözüldüğü anlamına gelmez.

### Loot (`0x17344`)

Açılan her kutu için `0x54` baytlık bir kayıt tutuluyor: 8 item, alındı ve istendi bayrakları, zaman damgaları.

1. `23` paketiyle kutu listeye giriyor (`0x1464C`), `24` ile içeriği (`0x14A28`), `26` ile alma sonucu (`0x14E7C`) yazılıyor.
2. Açma ve alma istekleri kutu başına en az 1 sn arayla yineleniyor. Kutu 17 sn sonra listeden siliniyor.
3. Kutuya uzaklık en fazla 15 birim. Loot kipindeki pet etkinse 80 birimden az olması yetiyor.
4. Seçim `0x158CC`'de: her şey, yalnız coin ya da ölçütler (upgrade seviyesi, tür, NPC fiyatı) ile loot listesi ([koşullar](damon_fonksiyon_ayrintilari_20270101.md)).

**Hata:** `0x15148` liste bayrağını yalnızca item adı listedekiyle eşleşince yazıyor ve başta sıfırlamıyor. Bayraklar global (`0x55E3FD`–`0x55E404`). Listede olmayan bir item, aynı göz için önceki kutudan kalan değeri kullanıyor; istenmeyen item alınabilir veya istenen atlanabilir. Loot listesi tüm item'larla dolduruluyorsa etkisi görülmez.

### NPC ziyareti (`0xF7CBC`)

Durum `+0x600` alanında:

| Durum | İş |
|---|---|
| 1-2 | NPC'yi bul, adına göre ne yapılacağını seç |
| 3 | onarım: giyili item'lar, sonra çanta (`3B 01`, `3B 02`); yuva 4 denetimi hatalı, [ayrıntı](damon_fonksiyon_ayrintilari_20270101.md) |
| 4 | satış (`0xF5710`, paket `0xC9068`) |
| 5 | VIP depodan geri al; item kaldıysa 4'e dön |
| 6 | alışveriş (`0xF65A0`, paket `0xC94B4`; ağırlık, coin ve adet denetimli) |
| 7 | Inn / banka |
| 8 | VIP depo; item kaldıysa 7'ye dön |
| 9 | anvil veya kapı NPC'sinin iletişim kutusu (`0xF6E78`, `55 00 ..`) |
| 10-11 | bitti, rotaya dön |

NPC grup ID'leri: Sundries 255000, Armor 202001, Weapon 201001, Potion 253000, Amore 278000.

### Supply ne zaman başlıyor (`0xF3EA0`)

- Çantada en çok 3 boş göz kaldıysa ya da ağırlık %85 ve üstüyse, 60 sn'de bir işaretli eşyaları silme ([ayrıntı](damon_fonksiyon_ayrintilari_20270101.md)).
- Silah kırıldıysa çantadaki sağlam yedeğe geçiş.
- Kırık zırh, ayardaki ağırlık sınırı, dolu çanta veya eksik supply item'ında VIP depo ya da supply rotası.
- İstenirse bunun yerine bot duruyor, `/Town` atıyor ve alarm çalıyor.

### Rota yorumlayıcısı (`0xF926C`)

| Adım | Davranış |
|---|---|
| Town | `48 00`, 2 sn bekleme |
| Koordinat | 2,0 birim yaklaşınca tamam |
| Bekle | ayardaki saniye |
| Otur / Kalk | oyunun oturma komutu |
| Gate Skill | Mage/Priest sınıf+700, 1,5 sn |
| Gate / Gate Open | `4B` / `33` |
| Delos Gate Open | NPC'ye 8 birim yaklaş, `20 01` |
| Delos Gate | iletişim kutusu paketi; 10 birimden çok yer değişince tamam |
| Change Camp | `27 04` |
| `NPC` | `0xF7CBC` çağrılıyor; tanınmayan ad atlanıyor |

`0xF1DC4` rotayı yürütürken ilk 10 sn'den sonra saniyede bir düşman ve AntiCR denetimi yapıyor. Rota bitince slota 1,5–70 birim uzaktaysa yürüyerek dönüyor.

### Diğer kollar

| Kol | Fonksiyon | Davranış |
|---|---|---|
| Monster Stone | `0xC6CA8`, `0xC66FC` | taşı `5F 06` ile kullanıyor, 50 birim içinde hedef seçiyor; taş bitince duruyor |
| Item kırma (mod 5) | `0x71E7C` | `Moira` NPC'sine 10 birimden yakınken ayardaki aralıkla; çanta dolunca veya Abyss Gem bitince duruyor |
| Otomatik stat/skill | `0x59934` | 500 ms'de bir puan dağıtıyor |
| Koruma denetimleri | `0x59AD4` | NP, coin, seviye, saat, parti, priest, loot'suz süre, Devil item alarmı |
| DC sonrası | `0x5A4AC` | alarm, oyunu veya bilgisayarı kapatma ya da yeniden giriş |
| Sohbet | `0x569FC` | günlük, sohbetten uzaktan komut, sınıfa göre buff istekleri; "illegal software" duyurusunda ayara göre alarm, DC, Town, rota, Genie veya oyunu kapatma |
| Satış | `0xF5710` | 14'erli gruplar; upgrade seviyesi banka sınırında olan item satılmıyor |
| Supply eksik mi | `0xFA430` | item çantada yoksa ya da adedi 3'ten (Arrow'da 11'den) azsa eksik |
| Parti | `0xCBEBC` | daveti ayara göre kabul veya ret |

### Kontrol sunucusu ve giriş bilgileri

- Trafik AES-GCM ile şifreli (`0xC63EC`, `0xC62E4`). Oturum anahtarı DLL'e gömülü RSA açık anahtarıyla şifreleniyor (`0xC6260`).
- `0x100CE0` karakter adı, bölge, seviye, sınıf, coin, konum ve bot durumunu bildiriyor.
- **OTP seed sunucuya gidiyor.** `0x133C4`, `Settings.ini` içindeki `[OTP] SEED` değerini `0x5132DC`'ye okuyor. Giriş ekranında kod istenince `0x1014D0` bu seed'i sunucuya gönderiyor. Cevap (`0x82`, en çok 15 karakter) `0x101484` ile saklanıp `0x127EC` ile OTP alanına yazılıyor. Kod yerelde üretilmiyor.
- Bu yol yalnızca OTP ayarı açık, seed dolu ve istemci türü 1 ise çalışıyor.
- Kullanıcı adı ve şifre tamponlarını (`0x55E3C8`, `0x55E3CC`) doğrudan okuyan tek yer oyunun giriş ekranını dolduran `0x128A4`. Bu modülde sunucuya gönderildiklerini gösteren bir yol bulunmadı. Loader'ın lisans girişi ayrı belgededir: [loader çözümlemeleri](FarmexBot_loader_cozumlemeler_20270101.md).

### Ortam doğrulamaları (`0xE8E1C`)

Beş denetim, kodu çalışma anında açılıp sonra yeniden karıştırılan bir bölgede duruyor (`0xE8CDC`):

| Fonksiyon | Ne yapıyor |
|---|---|
| `0xE7694`, `0xE7B28`, `0xE8930` | ilk komutlarda kendi bayrağını 1 yapıp dönüyor; gövdelerinin kalanı çalışmıyor |
| `0xE851C` | `xxd-0.xem` adlı süreci arıyor; süreç **yoksa** doğrulama başarısız. Adın XIGNCODE'a ait olduğu dosyadan değil, genel bilgiden |
| `0xE8BF0` | 14 karakterlik bir metnin sabit konumlarını karşılaştırıyor; metni yazan kod bu modülde bulunmadı |

Hata ayıklayıcı araması değil, botun beklenen oyun ortamında çalışıp çalışmadığının denetimi. İlk üçünün boş olması derleme tercihi mi, sonradan yapılmış bir değişiklik mi, dosyadan anlaşılmıyor.

### Nasıl kontrol edildi

- Loot süre ve uzaklıkları, liste bayrağı hatası, NPC durum geçişleri, %85 / 60 sn eşiği, rota eşikleri, NPC grup ID'leri ve OTP yolu disassembly'den doğrulandı. Diğer maddeler decompile çıktısına dayanıyor.
- Otomatik etiketlerden rastgele örnekler gövdeleriyle karşılaştırıldı. İlk turda kısa sarmalayıcılarda yanlış yayılan etiketler bulundu; kural değiştirilip etiketler yeniden üretildi.
- Sınıf adı geçen etiketler `nesne` sütunuyla ve cast yoluyla karşılaştırıldı; Warrior/Kurian karışıklığı bu aşamada düzeltildi.

### Hâlâ açık

- Sunucu tarafının davranışı ve lisans kararı.
- Oyun içi yapıların adresleri: loader veya sunucu çalışma anında dolduruyor.
- "kütüphane sınıfı" etiketli 229 fonksiyonun tek tek işlevi.
- Captcha zinciri incelenmedi; eksik.
