# Damon: uzun fonksiyonların ayrıntıları (1 Ocak 2027)

Bu belgedeki maddeler fonksiyonların komutlarından okundu; bot çalıştırılmadı. Adresler RVA (`0x56…`/`0x57…` alanları VA).

## Ölü kod

Captcha zinciri dışındaki fonksiyonlarda giriş noktasından ulaşılamayan kollar tarandı. Derleyicinin hata yakalama
blokları ve atlama tabloları çıkarıldığında ulaşılamayan bot kodu şu yerlerde kalıyor:

| Fonksiyon | Ulaşılamayan aralık | İçerik |
|---|---|---|
| `0xE9394` | `0xE9ED7`–`0xE9F1D` | giden `86` paketi: yeniden giriş bayrağı açıksa veya son 5 sn içindeyse paketi durdurma |
| `0xE9394` | `0xE9F5D`–`0xEA215` | giden `97` paketi (Genie): aşağıdaki dört gönderim |
| `0xE7694`, `0xE7B28`, `0xE8930` | ilk satırdan sonrası | ortam doğrulamaları; bayrağı 1 yapıp çıkıyorlar |
| `0x6579C` | `0x657A6`–`0x658A7` | oyunun en yakın NPC seçimine köprü; fonksiyonun başındaki `jmp` gövdeyi atlıyor |

`0x6579C` bu yüzden çağrıldığında hiçbir şey yapmadan dönüyor; NPC seçtirmiyor. Tek çağıranı etkinlik katılımı
(`0x5B44C`; FT, UTC, JR). Seçili hedef yoksa o kol NPC seçemiyor ve katılma paketi göndermiyor; paketler ancak kimliği
3000'den büyük bir hedef başka bir yolla seçilmişse gidiyor.

### `0xE9394` içindeki dört gönderim

4 bayttan uzun `97` paketinde fonksiyon `0xE9F46`'da "geçir" sonucuyla dönüyor; arkasındaki kod çalışmıyor. Free Genie
ayarı orada karşılaştırılıyor ama sonucu bir dallanmada kullanılmıyor; aşağıdaki kol ayrımı kodun diziliminden çıkarıldı:

| 2. ofset | Koşul | Gönderilen |
|---|---|---|
| `01` | Free Genie kolu | `06` + paketin 3. ofsetten sonrası |
| `02` | Free Genie kolu | yok; paket durduruluyor |
| `03` | Free Genie kolu, boy ≤ 13 | `08` + 3. ofsetten sonrası |
| `04` | Free Genie kolu | `31` + 3. ofsetteki bayt + 4. ofsetten sonrası |
| `01` | Speed Hack açık (`0x56F415`) | `06` + 3. ofsetten sonrası |

`chFreeGenie` ayarının bu fonksiyondaki tek okuması ve `chsh` ayarının bu fonksiyondaki okuması ölü kodda. Free Genie'nin
`0xDDEA4`'teki, Speed Hack'in `0xAEDA8`'deki okumaları bundan etkilenmiyor.

## Kullanılmayan alanlar

- **`0x56F706`:** `0x5A4AC` bu bayrağa Genel nesnesi `+0x6E` olarak bakıyor. Kod bölümünün tamamında bu alana yazan komut
  yok (mutlak adres, nesne `+0x6E` ve bot nesnesi `+0x2DE` biçimleri arandı); başlangıç değeri 0. Ona bağlı geri sayım kolu
  (31 veya 1 sn) bu sürümde çalışmıyor. Yeniden giriş ayarlardan yürüyor: `chDCControl` ve
  `chDCControlProc` açık, `cmbDCControlProcIndex` 2.
- **`0x5631F4`:** kod bölümündeki altı başvurunun hepsi yazma; okuyan komut yok.

## Ganimet kararı (`0x158CC`)

`+0x4` seçimine göre:

| Değer | Davranış |
|---|---|
| 1 | Kutudaki sekiz gözün hepsi istenir |
| 2 | Yalnız ilk göz, o da coin ise (kimlik 900000000) |
| 3 | Liste ve ölçütler |

Değer 3'te bir eşya şu koşulla alınıyor: **coin ise** ya da **en az bir ölçüt tutuyor ve listede "EVET" ise**. Ölçütler:

- Upgrade: eşya türü 3 değilse ve derecesi ayardaki değere eşit veya büyükse. Bu tutarsa diğerlerine bakılmıyor.
- Sayılabilir: tür 0 ve `chLootCountable` açık.
- Unique: tür 4 ve `chLootUnique` açık.
- NPC fiyatı: `chLootNpcPrice` açık ve fiyat ayardaki değere eşit veya büyük.

Hiçbir ölçüt açık değilse listede "EVET" olan eşya da alınmıyor. Adında "Her Zaman" geçen Unique ve Sayılabilir
seçenekleri de listedeki "EVET" şartına bağlı.

## Hammer, MP ve HP (`0xE898`)

Her çağrıda en çok bir iş yapılıyor; sıra hammer, MP, HP. Normal modda `31 03` paketi, legal modda oyunun cast fonksiyonu kullanılıyor.

**Hammer:** `chmhzırh` kapalıyken yuva 6 veya 8'deki silahın, açıkken yuva 1, 4, 10, 12 veya 13'teki zırhlardan **herhangi
birinin** dayanıklılığı 0 olunca çalışıyor. Magic Hammer seçiliyse skill 490202; ikinci seçenekte eşya 810935000 için
492082, 810227000 için 500100.

**Pot:** MP veya HP, ayardaki yüzdeye eşit veya altındaysa kullanılıyor. Önce listeden seçilen pot aranıyor, yoksa otomatik sıra:

| Liste | HP eşya → skill | MP eşya → skill |
|---:|---|---|
| 1 | 389010000 → 490010 | 389016000 → 490016 |
| 2 | 389011000 → 490011 | 389017000 → 490017 |
| 3 | 389012000 → 490012 | 389018000 → 490018 |
| 4 | 389013000 → 490013 | 389019000 → 490019 |
| 5 | 389014000 → 490014 | 389020000 → 490020 |
| 6 | 900770000 → 492002 | 900800000 → 492005 |
| 7 | 900780000 → 492003 | 900810000 → 492006 |
| 8 | 900790000 → 492004 | 900820000 → 492007 |
| 9 | 389320000 → 500140, sonra 389390000 → 500145 | 389350000 → 500143, sonra 389400000 → 500146 |
| 10 | **kod yok** | 399285000 → 490140 |
| 11 | 810117000 → 490076 | 810118000 → 490084 |
| 12 | 931786000 → 520110 | 931787000 → 520111 |

- Otomatik HP sırası: 6, 7, 8, 1–5, 11, 900817000 (492025), 9, 399284000 (490074), 810265000 (500230), 810189000 (500082), 12.
- Otomatik MP sırası: 6, 7, 8, 1–5, 389130000 (490072), 900818000 (492026), 9, 11, 10, 810264000 (500226), 12.

**Hata:** HP listesindeki 10. seçenek "(720) DC Water of favors" hiç denetlenmiyor. Seçilirse bot otomatik sıraya geçiyor ve
çantada önce gelen başka bir pot varsa onu kullanıyor.

## Maden dönüş rotası (`0x78744`)

1. Kazı alanı seçimi 3 ise "Mine" adlı kayıtlı rota yükleniyor; aşağıdakilere bakılmıyor.
2. EMC, Luferson ve Moradon'da kasaba noktasına 50 birimden uzaksa oyunun `/Town` komutu veriliyor.
3. EMC ve Luferson'da iki kazı noktasından yakın olana göre rota takımı seçiliyor; Moradon'da tek takım var.
4. Takım içindeki rota, çantadaki ürüne ve ayarlara göre seçiliyor:

| Satılacak | Bankalık | Otomatik sat | Otomatik banka | Rota |
|---|---|---|---|---|
| yok | yok | fark etmez | fark etmez | doğrudan maden |
| var | var | açık | açık | satış ve banka |
| var | yok | açık | açık | satış |
| yok | var | açık | açık | banka |
| var | fark etmez | açık | kapalı | satış |
| fark etmez | var | kapalı | açık | banka |
| yok | var | açık | kapalı | **yok** |
| var | yok | kapalı | açık | **yok** |
| en az biri var | | kapalı | kapalı | **yok** |

**Hata:** son üç satırda fonksiyon hiçbir rota yüklemeden dönüyor; doğrudan maden rotası da seçilmiyor.

## Skill seçicileri

| Seçici | En çok uzaklık (menzil `0x56F49C`) |
|---|---|
| Warrior `0x108594` | menzil ile 8'in küçüğü |
| Hançer `0xE33D4` | menzil ile 12'nin küçüğü |
| Mage staff `0x9B0D4` | menzil 8'den küçükse menzil, değilse 45; skill grupları 9,5, 29 ve 38 birimde ayrılıyor |

Seçiciler skilleri sabit sırayla deniyor; skill puanı veya seviye, MP ve bekleme süresi tutan ilk skill atılıyor.

**Hata (Warrior, Leg Cutting 520):** bekleme denetimi `+0x68` sayacına bakıyor (`0x108C5E`), atıştan sonra zaman `+0x60`'a
yazılıyor (`0x108C94`). `+0x68` Sever'in (530) sayacı. Sonuç: Leg Cutting kendi 5,1 sn'lik beklemesine uymuyor, yalnız son
Sever'den 5,1 sn geçmiş mi diye bakıyor. Aynı hata, bakılan ve yazılan sayacı karşılaştırılabilen diğer skillerde bulunmadı.

## Pazar taraması (`0xC07FC`)

1'den 5000'e kadar her varlık kimliği aranıyor. Pazar bayrağı (`0x55E8B0`) açık olan karakterin türü, konumu, adı ve
üstünde görünen en çok **dört** eşya kimliği oyun belleğinden okunuyor. Bu tarama paket göndermiyor ve pazarın fiyatını veya
geri kalan eşyalarını okumuyor.

## Anvil ve kapı iletişim kutusu (`0xF6E78`)

NPC seçilip tıklandıktan sonra adımlar en az 500 ms arayla 21 baytlık `55` paketi gönderiyor:

`55 [seçim] 12 "3150x_yEnchant.lua"`

| Bölge | Dosya adı |
|---|---|
| Karus Eslant, Luferson | `31505_KEnchant.lua` |
| Human Eslant, EMC | `31507_EEnchant.lua` |
| Moradon | `31508_NEnchant.lua` |

Seçim baytı adıma göre değişiyor; bir kolda seviye 35 ve altı için 0, üstü için 1.
