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

1. Kazı alanı seçimi 3 ise "Mine" adlı kayıtlı rota yükleniyor ve tablodaki rota seçimi atlanıyor. 2. adımdaki `/Town` yine veriliyor.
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

**Hata:** son üç satırda hiçbir rota seçilmiyor, doğrudan maden rotası da. Kasaba noktasına 50 birimden uzaksa `/Town` bu
durumda da veriliyor; bot kasabada rotasız kalıyor.

## Skill seçicileri

| Seçici | En çok uzaklık (menzil `0x56F49C`) |
|---|---|
| Warrior `0x108594` | menzil ile 8'in küçüğü |
| Hançer `0xE33D4` | menzil ile 12'nin küçüğü |
| Mage tek hedef `0x9B0D4` | menzil 8'den küçükse menzil, değilse 45; skill grupları 9,5, 29 ve 38 birimde ayrılıyor |

Seçiciler skilleri sabit sırayla deniyor; skill puanı veya seviye, MP ve bekleme süresi tutan ilk skill atılıyor.

**Hata (Warrior, Leg Cutting 520):** bekleme denetimi `+0x68` sayacına bakıyor (`0x108C5E`), atıştan sonra zaman `+0x60`'a
yazılıyor (`0x108C94`). `+0x68` Sever'in (530) sayacı. Sonuç: Leg Cutting kendi 5,1 sn'lik beklemesine uymuyor, yalnız son
Sever'den 5,1 sn geçmiş mi diye bakıyor. Diğer sınıflardaki sayaç hataları: [Skill seçiminde bulunan hatalar](#skill-seçiminde-bulunan-hatalar).

### Deneme sıraları

Sayılar skill sonekidir; adları ve koşulları [skill tablosunda](damon_skill_tablosu.md).

**Warrior `0x108594`:** 775, 760, 735, 725, 820, 815, 575, 802, 752, 554, 745, 540, 733, 530, 520, 510, 500, 9, 5, 3, 782,
580, 570, 758, 560, 757, 557, 555, 545, 737, 535, 727, 525, 717, 515, 715, 707, 505, 1.

**Mage `0x9B0D4`:** grup, hedef yazılı uzaklıkta veya daha yakındaysa deneniyor; gruplar yukarıdan aşağıya işleniyor.

| Uzaklık | Sıra |
|---:|---|
| 29 | 674, 575, 670, 570, 770, 657, 557, 757, 554, 754, 651, 551, 751, 639, 539, 739 |
| 38 | 635, 535, 735, 627, 527, 727, 615, 515, 715 |
| 9,5 | 656, 556, 756, 643, 543, 743 |
| 9,5 | 572, 672, 772, 542, 642, 742, 10, 1 (staff vuruşları) |
| 29 | 618, 518, 718 |
| 9,5 | 603, 503, 703 |
| 29 | 9, 7, 5, 3, 2 |

Yakındaki hedefte staff vuruşları, koşulu tutan büyülerden sonra deneniyor.

## NPC'ye satış (`0xF5710`)

Çanta gözleri tek tek geziliyor. Bir eşya aşağıdakilerin hepsinden geçerse satış listesine ekleniyor:

1. `0x464554` süzgeci: gözün `+0x18` alanı 1, 2, 3, 4 veya 8 değil; eşya tablosunun `+0x53` alanı 12, 20, 50, 70, 73, 74
   veya 76 değil; kimliğin 1.000.000.000'e bölümünden kalan 900.000.000'dan büyük değil.
2. Korunan eşya listesinde ve supply listesinde yok.
3. `chLootUpgradeBank` açıkken derecesi bankalık sınırın altında (tür 3 bu kuralın dışında).
4. Ganimet tablosunda var ve "sat" sütunu EVET.

Maden modunda 2–4 yerine maden tablosunun "sat" sütununa bakılıyor. Liste 14 eşyaya ulaşınca veya çanta bitince tek `21 02`
paketiyle gönderiliyor. Paketler arası bekleme `0x55E5AC` bayrağı açıkken 1 sn, kapalıyken 2,4–2,9 sn. Sunucu cevabı denetlenmiyor.

## NPC'den alış (`0xF65A0`, `0xC94B4`)

- Alışveriş listesinden, o NPC'nin grubuna ait ve etkin satırlar en az 500 ms arayla toplanıyor; sonunda tek `21 01` paketi gidiyor.
- Miktar = istenen − çantadaki. Çantada eşyanın **yalnız ilk gözü** sayılıyor; hiç yoksa ilk boş göz kullanılıyor.
- Ağırlığı, parayı veya boş gözü tutmayan satır atlanıyor, diğerlerine devam ediliyor.

## Onarım (`0xF4A50`)

Önce giyili yuvalar (1, 4, 6, 8, 10, 12, 13), sonra silah değiştirme veya kazma seçenekleri açıksa çantadaki yedekler onarılıyor.
Dayanıklılığı en yüksek değerin altında olan her eşya için `3B` paketi gidiyor ve **cevap beklenmeden sonrakine geçilmiyor**;
cevap hiç gelmezse bu fonksiyonda bir zaman aşımı yok.

**Hata:** "onarılacak eşya var mı" denetimi (`0xF475C`) yuva 1, **3**, 6, 8, 10, 12, 13'e bakıyor. Tedariğe çıkma denetimi
(`0xFA324`) ve onarım adımları ise 1, **4**, 6, 8, 10, 12, 13'ü kullanıyor. Yalnız yuva 4'teki zırh yıprandıysa bot tedariğe
gidiyor, NPC'de onarılacak bir şey bulmuyor ve zırh onarılmadan dönüyor. Başka bir parça da yıpranmışsa yuva 4 de onarılıyor.

## Tedariğe çıkma sırası (`0xF3EA0`)

VIP depo veya banka penceresi açıkken hiçbiri denenmiyor. İlk tutan koşul işleniyor:

1. Çantada en çok 3 boş göz kalmışsa veya ağırlık %85 ve üstüyse: işaretli eşyaları silme turu, en çok 60 sn'de bir.
2. Silah kırık ve `chweaponchange` açık: çantadaki sağlam yedeği giyme.
3. `chMStoEXP`: Monster Stone'u EXP'ye çevirme, en az 500 ms arayla.
4. `chrprgit`: giyili bir parçanın dayanıklılığı 0. `chnomh` da açıksa çantada 379099000 kimlikli eşya varken gidilmiyor.
5. `chTedarikWeight`: ağırlık sınırı.
6. Çanta dolu: önce VIP depo (`chvipstorageat`; son denemeden 1 sn geçtiyse), değilse `chinvfull` ile rota.
7. Eksik alışveriş eşyası: önce VIP depodan alma, değilse `chitemal` ile rota.

Rota gereken her durumda `chSupplyTownAlarm` açıksa rota yerine bot duruyor, `/Town` veriliyor ve alarm çalıyor.

## Banka ve VIP depo

| İşlem | Korunan eşya | Supply listesi | Yüksek derece kuralı | Ganimet tablosu |
|---|---|---|---|---|
| Bankaya koyma `0x7117C` | atlanıyor | atlanıyor | konuyor | "banka" EVET ise |
| Satış için VIP'den alma `0x106778` | atlanıyor | bakılmıyor | alınmıyor | "sat" EVET ise |
| Banka için VIP'den alma `0x106778` | atlanıyor | bakılmıyor | alınıyor | "banka" EVET ise |
| VIP'ye koyma `0x106D04` | atlanıyor | **bakılmıyor** | **bakılmıyor** | "sat" veya "banka" EVET ise |
| Silme `0xF50B0` | atlanıyor | atlanıyor | silinmiyor | "sil" EVET ise |

- VIP'ye koymada derece kuralı olmadığı için, yalnız derecesi yüzünden bankalık sayılan eşya VIP'ye gitmiyor ve çantada kalıyor.
- Supply listesindeki bir eşya ganimet tablosunda "sat" veya "banka" işaretliyse çanta dolunca VIP'ye konabiliyor.
- Miktar penceresi açılırsa tam adet yazılıp onaylanıyor; pencere hâlâ açıksa yarısı deneniyor, yine açıksa kapatılıyor.
- Silmeler arası bekleme `0x55E5AC` açıkken 0,5–1 sn, kapalıyken 1,3–2,5 sn arasında rastgele.

## Tedarik eşya tablosu (`0xEC750`)

Alışverişte kullanılan eşya, yer, ağırlık ve fiyatlar programın içinde sabit; NPC penceresinden okunmuyor. Oyunda biri
değişirse ağırlık ve para denetimi eski değerle yapılır.

| Eşya | Kimlik | NPC | Sayfa / göz | Ağırlık | Fiyat |
|---|---:|---|---|---:|---:|
| Water of Life (90 HP) | 389011000 | Potion | 0 / 1 | 30 | 121 |
| Water of Love (180 HP) | 389012000 | Potion | 0 / 2 | 35 | 462 |
| Water of Grace (360 HP) | 389013000 | Potion | 0 / 3 | 40 | 1540 |
| Water of Fav. (720 HP) | 389014000 | Potion | 0 / 4 | 45 | 5390 |
| Potion Spirit (90 MP) | 389016000 | Potion | 0 / 6 | 11 | 121 |
| Potion of Inte. (180 MP) | 389017000 | Potion | 0 / 7 | 12 | 462 |
| Potion of Sagaci.(480 MP) | 389018000 | Potion | 0 / 8 | 13 | 1540 |
| Potion of Wisdom (960 MP) | 389019000 | Potion | 0 / 9 | 14 | 5390 |
| Potion of Soul (1920 MP) | 389020000 | Potion | 0 / 10 | 15 | 11550 |
| Arrow | 391010000 | Sundries | 0 / 0 | 0 | 1 |
| Stone of Life | 379006000 | Sundries | 0 / 6 | 1 | 22000 |
| Blood of wolf | 370004000 | Sundries | 0 / 7 | 5 | 528 |
| Prayer of gods power | 389026000 | Sundries | 0 / 11 | 50 | 2640 |
| Transformation Scroll | 381001000 | Sundries | 0 / 19 | 0 | 440000 |
| Stone of Rogue | 379060000 | Sundries | 0 / 21 | 0 | 572 |
| Stone of Mage | 379061000 | Sundries | 0 / 22 | 0 | 572 |
| Stone of Priest | 379062000 | Sundries | 0 / 23 | 0 | 572 |
| Transformation Gem | 379091000 | Sundries | 1 / 2 | 1 | 11000 |
| Blessing Potion | 370005000 | Sundries | 0 / 9 | 150 | 528 |
| Cure Potion | 370006000 | Sundries | 0 / 10 | 150 | 528 |
| DC Water of Favors | 399284000 | DC Sundries | 0 / 0 | 30 | 3850 |
| DC Potion of Soul | 399285000 | DC Sundries | 0 / 1 | 10 | 5950 |

## Yedek silah listesi (`0xEE82C`, `0xEF570`)

Çantadaki eşyalar, eşya tablosunun `+0x50` alanındaki türe göre listeleniyor:

| Sınıf | Listelenen türler |
|---|---|
| Rogue | 70, 71 |
| Mage | 110 |
| Warrior, Priest, Kurian | 32, 42, 52 |

Diğer türdeki silahlar yedek listesine hiç girmiyor. Silah kırılınca listedeki sırayla, çantada bulunan ve dayanıklılığı 0
olmayan ilk eşya giyiliyor.

## Priest iyileştirme, buff ve AC seçimi

Kutuda belirli bir skill seçiliyse yalnız MP'sine bakılıyor (`0xD43B4`); skill ağacı puanı denetlenmiyor. Otomatik seçimde:

**İyileştirme (`0xD3FD4`)**, eksik HP'ye göre:

| Eksik HP | Skill | 1. ağaç | MP |
|---:|---:|---:|---:|
| 1500 | 545 | 45 | 320 |
| 1000 | 536 | 36 | 160 |
| 700 | 527 | 27 | 80 |
| 300 | 518 | 18 | 40 |
| 100 | 509 | 9 | 20 |
| 60 | 500 | 1 | 10 |
| 30 | 5 | seviye 5 | 10 |

Eksik HP'ye denk gelen skill kullanılamıyorsa veya eksik 30'dan azsa kullanılabilen **en güçlü** skill seçiliyor; en sonda skill 2 (MP 5) var.

**Buff (`0xD4194`)**, 2. ağaç puanı / skill / MP: 78 / 675 / 690, 70 / 670 / 460, 57 / 657 / 360, 54 / 655 / 300,
42 / 642 / 240, 33 / 633 / 120, 24 / 624 / 60, 15 / 615 / 30, 6 / 606 / 15.

**AC (`0xD42B8`)**, aynı düzende: 76 / 674 / 300, 60 / 660 / 150, 51 / 651 / 100, 39 / 639 / 80, 30 / 630 / 80,
21 / 621 / 40, 12 / 612 / 20, 3 / 603 / 10.

Buff ve AC'de puanın yettiği en yüksek skill'in MP'si yoksa bir alt skill denenmiyor, o turda hiç atılmıyor.

## Görev listesi (`0xDC268`)

0–30000 arası görev kimlikleri oyun tablosunda aranıyor. Listeye girme koşulları: bulunulan bölgenin görevi olması (Moradon,
Luferson, EMC, Karus Eslant, Human Eslant), ırk ve sınıfa uyması, görev seviyesinin karakterinkinden yüksek olmaması (seviye
alanı 0 veya 100 olanlar eleniyor) ve durumunun 2 olmaması. Görevin `+0x1A` alanı 3 veya 4 olanlar, `+0x24` alanı 4
olmayanlar ve `[Familiar Tamer] Kate` görevleri de eleniyor.

## Denetim sunucusundan gelen mesajlar (`0x1016A0`)

Mesaj AES-GCM ile çözülüyor; ilk alan zaman, ikincisi mesaj türü. Zaman sırası ve tekrar denetleniyor. Bir öncekinden
en çok 10 sn sonra gelen mesajlar sayılıyor; art arda 10 tanede `0x5631F8`'e hata değeri yazılıyor.

| Tür | Etkisi |
|---:|---|
| 11 | oyun sürecini kapatma (`TerminateProcess`) |
| 12 | oyun bağlantısını kesme (`shutdown`) |
| 13 | işlem yok |
| 14 | botu başlatma |
| 15 | botu durdurma |
| 101 | kalan süre |
| 102–107 | `0x5631F4`'e sabit yazma (okuyan kod yok) |
| 120 | oyun adresleri tablosu (aşağıda) |
| 130 | giriş ekranında gösterilecek en çok 15 karakterlik kod |

Yani bu sunucu botu uzaktan başlatıp durdurabiliyor, oyunu kapatabiliyor ve bağlantısını kesebiliyor. Bağlantıda ilk giden
tanıtım paketi (`0x100684`) oturum anahtarını, oyun türünü, iki kayıtlı metin alanını (`0x562D14`, `0x562D18`), yerel IP adresini ve
bilgisayar adını RSA ile şifreli taşıyor.

### Oyun adresleri tablosu (tür 120)

Zaman sırası denetlenmeyen tek tür bu; tablo bir kez kabul ediliyor. `0xCD9E4` mesajın kalanını şöyle çözüyor:

`[2 bayt kayıt sayısı]`, ardından her kayıt için `[1 bayt ad uzunluğu] [ad] [4 bayt değer]`

Tablo `0x57D054`'te tutuluyor. Oyun türüne göre `0x104744` 212, `0xEA91C` 198 değeri 16 haneli onaltılık adlarla (`0xCF2E8`) okuyup
bot değişkenlerine yazıyor; ardından `0xCF1E4` tabloyu sıfırlıyor. Bulunmayan ad için 0 dönüyor ve eksik sayacı artıyor.
Başlatma iş parçacığı (`0x25064`) ile bağlantı durum makinesi (`0x103CF8`) tablonun alınıp alınmadığını `0xCF2BC` ile soruyor.

## Pazar taraması (`0xC07FC`)

1'den 5000'e kadar her varlık kimliği aranıyor. Pazar bayrağı (`0x55E8B0`) açık olan karakterin türü, konumu, adı ve
üstünde görünen en çok **dört** eşya kimliği oyun belleğinden okunuyor. Bu tarama paket göndermiyor ve pazarın fiyatını veya
geri kalan eşyalarını okumuyor. Kayda yazılan eşya kimliğindeki hata [aşağıda](#pazar-taramasında-eşya-kimliği).

Sonuçları `0xBB8BC` listeliyor: önce satış veya alış pazarı, sonra eşya türü (Magic 1, Rare 2, Craft 3, Unique 4, Upgrade 5,
Rebirth 11, Rebirth Unique 12), en son yazılan metin aranıyor. `0xBA598` görünen listeyi tarih ve karakter adını taşıyan bir
`.txt` dosyasına kaydediyor.

## Anvil ve kapı iletişim kutusu (`0xF6E78`)

NPC seçilip tıklandıktan sonra adımlar en az 500 ms arayla 21 baytlık `55` paketi gönderiyor:

`55 [seçim] 12 "3150x_yEnchant.lua"`

| Bölge | Dosya adı |
|---|---|
| Karus Eslant, Luferson | `31505_KEnchant.lua` |
| Human Eslant, EMC | `31507_EEnchant.lua` |
| Moradon | `31508_NEnchant.lua` |

Seçim baytı adıma göre değişiyor; bir kolda seviye 35 ve altı için 0, üstü için 1.

## Katalog etiketlerinin denetimi

Kanıtı "dolaylı" olan 938 fonksiyon, etiketleriyle gövdeleri karşılaştırılarak denetlendi. Şablon, sarmalayıcı ve arayüz
olaylarında çağrılan fonksiyon, eleman boyutu ve ayar nesnesi betikle; oyunla ilgili 287 fonksiyon çağrı, sabit ve alan
özetinden, uyuşmayanlar komut komut kontrol edildi. Kütüphane sınıfı olarak işaretli 77 fonksiyon ile genel C++ metin ve
kapsayıcı kodunda yalnızca kalıp benzerliğine bakıldı. Anlamı değişen başlıca etiketler:

| Fonksiyon | Eski etiket | Gövdenin yaptığı |
|---|---|---|
| `0x9838` | HP/MP/EXP metnini yazma | mob listesine yazılan adı, hedefin adını veya kimliğini ekleme |
| `0xB2B4`, `0xB5D8`, `0xB8B4` | mob listesi ve ada göre eleme | 5 sn'lik atlanan hedefler listesi: süresi dolanı silme, ekleme, sorgulama |
| `0x60480` | tabloda hücre metnini değiştirme | alt sütun metnini okuma |
| `0x70870`, `0x708FC` | banka gözündeki alanı okuma | oyunun banka penceresine, göz için `0x4000000` olayı gönderme |
| `0x105978`, `0x105A00` | VIP gözündeki alanı okuma | aynı olayı VIP depo penceresine gönderme |
| `0x67978`, `0x679B8` | oyun bayrağını açma/kapama | Party Block ve Trade Block ayarını oyun belleğine yazma |
| `0x1CDC8` ve dört komşusu | 16 / 24 baytlık eleman | 84 baytlık eleman |
| `0xA1F30` | `Settings.ini` yolunu oluşturma | `\update\` klasörünün yolunu oluşturma |
| `0xAA7F0` ve yedi benzeri | alandaki sayıyı düzeltme | alana kayıtlı ayar değerini geri yazma |

Katalogda 13 bot fonksiyonu yanlışlıkla kütüphane bölümündeydi; botun kendi fonksiyonlarına taşındı.

38 küçük şablon fonksiyonunda (ör. `0x10078` ve `0x1007E`) dizin tek fonksiyonu iki satıra bölmüş: ilk satır yalnızca üç komutluk
giriş parçası. Katalogda "giriş parçası" diye işaretlendi; 3.373 sayısı bu satırları da içeriyor.

### İkinci tur: kanıtı "doğrudan" olan veya bağlantısı bulunmayan fonksiyonlar

Etiketi gövde okunarak ya da önceki bölümlerden verilmiş 1.055 fonksiyon aynı yolla denetlendi: 616'sı çağrı, sabit ve alan
özetinden, 439 genel C++ kodu yalnızca kalıp benzerliğinden. Şüpheli görülenler komut komut okundu; paket kuran fonksiyonların
etiketleri gömülü başlık baytlarıyla karşılaştırıldı. Anlamı değişen etiketler:

| Fonksiyon | Eski etiket | Gövdenin yaptığı |
|---|---|---|
| `0xDB92C` | görev bırakma paketi | görev alma: NPC üzerinden alınamayınca `64 06` gönderme |
| `0x5D168`, `0x5D960` | flood kanal adını koda çevirme | flood mesajını kanala gönderme |
| `0xB2094` | flood satırını forma alma | seçili flood mesajını hemen gönderme |
| `0xEE004` | alışveriş listesini arayüze yazma | adetleri arayüzden okuma |
| `0x66C9C` | normal menzil seçme | temel saldırı aralığının alt sınırı (okçuda 1250, diğerlerinde 950 ms) |
| `0x105BA4` | VIP depodaki eşya adını oluşturma | VIP penceresinde çantadaki eşyanın adedini bulma |
| `0xADA9C` | parti bilgisini arayüze yazma | parti üyelerini ve Ban Notice ad listesini okuma |
| `0x612C4` | iki varlık arası uzaklık | kendi konumunun verilen noktaya uzaklığı |
| `0x101F74` | kalan süre tutarlı mı | süre bittiyse veya 5 kez azalmadıysa oturum durumunu değiştirme |
| `0xADB1C`, `0xB54C0` | listeyi sıralama | sıralama için iki satırı karşılaştırma |
| `0xA8C45`, `0x102352` | bayrak sıfırlama | program kapanırken statik metinleri silme |
| `0xB5F76` | istisna temizleme sarmalayıcısı | vector elemanlarını yeni belleğe kopyalama |

Ayrıca sekiz liste olayının etiketine temizleme veya seçili satırı silme adımı eklendi. Uzun fonksiyonlarda özet yalnızca baştaki
sabitleri ve çağrıları gösterdiği için ayrıntı düzeyindeki hatalar gözden kaçmış olabilir. Captcha zinciri incelenmedi; eksik.

### Üçüncü tur: kalıp, olay, sarmalayıcı ve kütüphane etiketleri

Etiketi kalıptan, olay adından, çağrıdan veya kütüphane adından gelen 1.880 fonksiyonun 874 farklı gövdesi var. Her gövdenin özeti
etiketiyle karşılaştırıldı. İlk iki turda yalnızca baş kısmı görülen uzun fonksiyonların kalan sabitleri ve çağrıları da gözden
geçirildi; bunlarda yanlış etiket bulunmadı.

Yalnızca "kütüphane" diye işaretli 229 satırın her birine ayrı işlev yazıldı. Onu aslında botun kendi kodu:

| Fonksiyon | Gövdenin yaptığı |
|---|---|
| `0xCD6B9`, `0xCD6EC`, `0xCD8AC`, `0xCD9E4`, `0xCF068`, `0xCF1E4`, `0xCF2BC`, `0xCF2E8` | sunucudan gelen oyun adresleri tablosu |
| `0x694D4` | gizlenmiş kısa metinleri açma: uzunluk çiftse her bayta `0x7C`, tekse `0x78` ekleme; öteki kipte çıkarma |
| `0x3BA8` | alarm oynatıcısını kurma |

Ayrıca upgrade ve pazar taraması için "durdur" düğmeleri "başlat" düğmelerinden, 1, 2 ve 4 baytlık oyun belleği yazma
fonksiyonları birbirinden ayrıldı. `0x24FD0` oyunun bir fonksiyon işaretçisine süreç kapatma fonksiyonunu yazıyor.

Bu üç tur, her fonksiyonun komut komut okunması anlamına gelmiyor.

### Dördüncü tur: dosyadaki tür kayıtları ve komut komut okuma

Dosyada tam bir sembol tablosu yok: dışa aktarılan yalnızca 14 ad var. Derleyicinin bıraktığı 270 C++ tür kaydı, 12 sanal fonksiyon
tablosu ve içe aktarma adları etiketlerle karşılaştırıldı. Tür kayıtları yıkıcı fonksiyonun adresini de tuttuğu için yıkıcı adları
kesin. `filebuf` sanal fonksiyonlarının etiketleri tabloyla uyumlu çıktı. Bu kayıtlarda geçmeyen iç kütüphane fonksiyonlarının adı
dosyadan doğrulanamıyor; onlarda etiket gövdeye dayanıyor.

İki etiket yer değiştirmişti: `0x6AE70` ostream, `0x6AEE4` istream yıkıcısı. `0xA5690` pazar taramasının değil ana bot nesnesinin (`BOT`),
`0xA4D8C` madenin değil `GUARD` nesnesinin yıkıcısı. Genel adla duran yıkıcılara gerçek tür adı yazıldı.

Ardından belgelerde hiç geçmeyen 211 bot fonksiyonu ile yalnızca bir kez geçen veya çok kısa olan 183 fonksiyon baştan sona okundu.
Okuma, komutlardan betikle üretilen sözde kod üzerinden yapıldı; şüpheli yerler ham komutlarla doğrulandı. Değişen etiketler:

| Fonksiyon | Eski etiket | Gövdenin yaptığı |
|---|---|---|
| `0xA100` | metni sayıya çevirme | ad veya kimlik mob listesinde mi |
| `0x7840C` | kazmayı çantaya çıkarma | eller boşsa kazmayı yeniden giyme; çıkaran `0x7854C` |
| `0x655B0`, `0x6E52C`, `0x6E998` | çıkış kodu çalıştırma | diğer oyun sürecinde 1 baytlık `01` paketi gönderme |
| `0x65A38` | mesaj kutusunu kapatma | mesaj kutusunu gösterme |
| `0x73F10`, `0x7472C` | MAC üretme, üretip kaydetme | GUID üretme; INI'deki `FULLMAC` değerini sahte ağ kartı kaydına yazma |
| `0x773D0`, `0xEFA08`, `0xEFC70`, `0xC89A8` | rastgele rota veya kamp | listede sıradakine geçme; rastgele sayı yok |
| `0x3E2C` | alarm sesini seçip çalma | dört alarm dosyasının yolunu kurma |
| `0x69704`, `0x5FA2C`, `0x6977C` | metin birleştirme | alt metin alma, metin taşıma |
| `0x6891C`, `0xBD154` | metin birleştirme, sunucu adını büyütme | genel küçük ve büyük harfe çevirme |
| `0x10C734` | sayıdan metin | geniş karakterli metinden AnsiString |

### Beşinci tur: önceden belgelenmiş büyük fonksiyonlar

Belgelerde en az iki kez geçen 331 bot fonksiyonu (89.484 komut) baştan sona okundu ve belgelerle karşılaştırıldı. Yöntem dördüncü
turdakiyle aynı: betikle üretilen sözde kod, şüpheli yerlerde ham komutlar. Adres tablosu dolduran `0xEA91C` ve `0x104744` daha önce
ayrıca çözüldüğü için yeniden okunmadı.

- Yanlış çıkan tek etiket `0xC81A0`: skill numarası 500010 değil **501002** (`0xC81BA`, `0x7A50A`).
- Skill tablosunda Scream, Exceed Break ve Shock Stun koşulu yalnız legal yolu anlatıyordu; iki yol ayrıldı.
- Yeni bulunan hatalar ve davranışlar [aşağıda](#komut-komut-okumada-çıkan-davranışlar).

### Altıncı tur: "kalıp" etiketlerinin tamamı

| Grup | Fonksiyon | Denetim |
|---|---:|---|
| Ayar olayları | 403 | hepsi aynı gövde; okuyucu ve ayar nesnesi etiketle uyuşuyor |
| İçe aktarma köprüleri | 365 | köprünün gittiği ad, dosyanın import tablosundaki adla (Winsock'ta sıra numarasıyla) uyuşuyor |
| Paket alanı okuma ve yazma | 265 | yön ve bayt sayısı gövdeyle uyuşuyor |
| Şablon kodu ve kısa işlevler | 364 | 131 farklı gövdeye iniyor; her birinden bir örneğin başı, kısa olanların tamamı okundu |

Etkinlik, parti ve savaş daveti paketlerinin sabit baytları da veri bölümündeki şablonlarla karşılaştırıldı. 85 kütüphane etiketi
düzeltildi veya kesinleştirildi; bot davranışına ilişkin bir etiket değişmedi:

- "metin uzunluğu" denen 17 fonksiyonun yalnız biri (`0x4D90`) metin uzunluğu. Ötekiler iterator'ün gösterdiği eleman, map'in
  eleman sayısı ve en soldaki düğümü, akışın tamponu ve bağlı akışı.
- "iterator alma" denen 22 fonksiyon içeriksiz bir tür etiketi döndürüyor.
- "eleman sayısı veya kapasite" etiketleri okunan alana göre (`+0x14` / `+0x18`) ikiye ayrıldı.

Captcha zinciri incelenmedi; eksik. Sonuçlar statik okumaya dayanıyor; oyunda denenmedi.

## Ana nesneler ve gerçek sınıf adları

Adlar tür kayıtlarından; adresler VA. "—" olanların tür kaydı yok, işlevi kullanımından çıkarıldı.

| Sınıf | Adres | Boyut | İşlev |
|---|---|---:|---|
| `PTR` | `0x55E5A4` | `0x410` | oyun adresleri |
| `USERLOGIN` | `0x55E9B4` | `0x49B0` | denetim sunucusu oturumu |
| `CAPTCHA` | `0x563364` | `0xC088` | incelenmedi; eksik |
| `PacketSystem` | `0x56F3EC` | `0x28` | paket kurma ve gönderme |
| `BOT` | `0x56F428` | `0x248` | ana bot, hedef ve saldırı |
| `MSBOT` | `0x56F670` | `0x28` | Monster Stone |
| `CONTROLS` | `0x56F698` | `0x118` | koruma ve POT |
| `LOOT` | `0x56F7B0` | `0x5E10` | ganimet |
| `TBL` | `0x5755C0` | `0x20` | skill tablosu |
| — | `0x5755E0`, `0x5756F4`, `0x575824`, `0x575BCC` | | Rogue, Priest, Warrior, Kurian ayarları |
| `MAGE` | `0x5759EC` | `0x1E0` | Mage ayarları |
| `SUPPLY` | `0x575CAC` | `0x910` | tedarik |
| `GUARD` | `0x5765FC` | `0x128` | AntiCR/DC |
| `CHAT` | `0x576724` | `0x348` | sohbet |
| `ALARMSYSTEM` | `0x576A6C` | `0x1C` | alarm |
| `PARTY` | `0x576A88` | `0x1F0` | parti |
| `CFG` | `0x576C78` | `0x6C` | ayar dosyası |
| `AUTOMERCHANT` | `0x576CE4` | `0x130` | pazar kurma |
| `FLOOD` | `0x576E14` | `0x58` | flood |
| `MSCAN` | `0x576E6C` | `0xB8` | pazar taraması |
| `UPGRADE` | `0x576F34` | `0x68` | upgrade |
| `MADEN` | `0x576F9C` | `0x6050` | maden |
| `QUEST` | `0x57CFEC` | `0x20` | görev |
| `cPointerTable` | `0x57D054` | `0x58` | sunucudan gelen adres tablosu |

## Komut komut okumada çıkan davranışlar

### Denetim bağlantısı

Mesaj çerçevesi (`0x1002E0` kurar, `0x10051C` açar):

`AA 55 [2 bayt uzunluk] [1 bayt tür] [12 bayt nonce] [2 bayt şifreli uzunluk] [şifreli] [16 bayt etiket] 55 AA`

- Şifreli uzunluğun dışında çerçeve 37 bayt; şifrelenecek içerik en çok 8000 bayt. İçerik 2 baytlık sayaçla başlıyor.
- Baştaki uzunluk gizleniyor: toplam çiftse 15100, tekse 8000 ekleniyor.
- Giden türler: 2 durum (`0x100CE0`), 6 canlı tutma (`0x101384`, geçen süreyi taşır), 16 OTP ayarı (`0x1014D0`).
- Durum mesajında mod (1 saldırı, 2 chaos, 3 maden, 4 upgrade, 255 diğer), durum kodu (1, 2, 9, 10, 51, 52, 53), bölge, seviye, sınıf,
  EXP yüzdesi, para, konum, ölü bayrağı, sunucu ve karakter adı var.
- `0x101CA0` iki mesaj arasını 25 sn ile 2 saat arasında bekliyor. `0x101DD0` öteki saat için 20 sn ile 2 saat arası istiyor; ayrıca saat,
  bilgisayarın saatinden en çok 7 gün geri veya 1 gün ileri olabiliyor. İkisinde de art arda 5 ihlal hata sayılıyor.
- `0x6F7F8`: bağlantı açıkken son mesaj 30 dakikadan, kapalıyken 5 dakikadan eskiyse oturum geçersiz.
- Geçersiz oturumda `0x102D7C` botu durduruyor, bir kez `/Town` gönderiyor ve 10 sn'de bir nedeni gösteriyor: hatalı kimlik, süre sonu,
  hesabın başka bilgisayarda kullanılması veya kullanımın durdurulması.

### Maden, kırma ve rota

- `0x7C614` madeni yalnızca Moradon, Luferson ve EMC'de başlatıyor. Botun başlatıldığı nokta seçiliyse, kazı durumu 68 değil
  ve kayıtlı nokta yoksa bot duruyor.
- `0x780B4` yedek kazmada dayanıklılığı biten kazmayı atlıyor, Golden Mattock'a öncelik veriyor.
- `0x7BEF4` yürürken hız skilli: Rogue'da 2, 10 (seviye 10) veya 725 (üçüncü dal 25 puan). Biri etkinse yenisi atılmıyor; denemeler en az 2 sn arayla.
- `0xE178` koordinat listesinde noktaya varınca ayarlanan saniye kadar bekleyip sıradakine geçiyor.
- `0xF1A94` tedarikte iki mesajı sırayla kullanıyor; PM seçiliyse kişiye, değilse seçili kanala.
- `0xC85A8` kampları: Luferson 1, 5, 6; EMC 2, 7; Moradon 21, 22, 23; Karus Eslant 11, 13; Human Eslant 12, 15.

### Monster Stone ve oyuncu

- `0xC6AF4` 81, 82 ve 83. bölgelerde çalışıyor; hedef yoksa (55, 55) noktasına dönüyor. `0xC6CA8` taşı en sık saniyede bir kullanıyor,
  taş bitince bot duruyor.
- `0xF2F0` POT döngüsü, pot kullandıysa 3 sn, kullanmadıysa 50 ms sonra yeniden bakıyor; banka ve VIP penceresi açıkken çalışmıyor.
- `0xE01BC` sohbetten istenen Swift için seviye 10, Light Feet için seviye 30 arıyor. Light Feet legal yolda isteyene atılıyor; paket
  yolundaki fonksiyon (`0xE7264`) isteyenin kimliğini almıyor ve skilli botun kendi karakterine gönderiyor.
- `0xEA300` hız alanını normalde 45, geri giderken `0xF1FF` yapıyor; durum değişmedikçe en sık 200 ms'de bir.

### Skill seçiminde bulunan hatalar

| Yer | Koddaki durum | Sonuç |
|---|---|---|
| Warrior destek, paket yolu `0x107DE8` | Battle Cry (781) için `0x10AA20` çağrılıyor; bu fonksiyon 781'i ayırıyor ama ona ait gönderme kolu yok (`0x10AAE7`–`0x10ABFF`) | Paket gitmiyor, 1,5 sn meşgul bayrağı kuruluyor. Skill etkin olmadığı için deneme yineleniyor; koşullar tuttukça vuruş ve saldırı skillerine sıra gelmiyor |
| Warrior seçici, legal yol `0x109640` | Usta ağacı yerine 3. ağaç puanı okunuyor (`0x10966E`) | 802, 815 ve 820 usta puanı yetmese de deneniyor. Paket yolu usta puanına bakıyor |
| Warrior destek, iki yol | 731'de MP denetimi yok | MP yetmese de deneniyor |
| Mage üye çekme, paket yolu `0x9A190` | 3 sn'lik bekleme üyenin sayacından okunuyor (`0x9A403`), zaman bir önceki üyenin sayacına yazılıyor (`0x9A6CE`) | Çekilen üye için 3 sn beklenmiyor; yalnız 1,5 sn'lik meşgul süresi kalıyor. Legal yolda sayaç doğru |
| Priest destek, paket yolu `0xD6928` | Past Restore (580) önce genel kola giriyor (`0xD700E`); kendi 120 sn sayacını yazan kola (`0xD70BC`) ulaşılamıyor | 120 sn'lik bekleme uygulanmıyor |
| Priest `0xD710C`, `0xD815C` | Tilt (712) için 3. ağaç yerine 2. ağaç puanına bakılıyor | 3. ağaç puanı yetse de 2. ağaç 12'nin altındaysa atılmıyor |
| Rogue HP emme, paket yolu `0xE2F34` | Throwing Knife (656) 10,3 sn'lik sayaca bakıyor (`0xE31F0`), sayacı yazan komut yok | Bekleme uygulanmıyor; diğer koşullar tuttukça yeniden deneniyor |

### Pazar taramasında eşya kimliği

`0xC07FC` bir pazarın dört eşyasını ayrı ayrı okuyor; ad ve derece doğru eşyadan geliyor. Kayıttaki kimlik alanına ise dördünde de
**ilk eşyanın** kimliği yazılıyor (`0xC10AD`, `0xC172F`, `0xC1DC3`, `0xC2457`).

### Hedef, pet ve rota

- `0xBC20` ada veya listeye göre seçim dışında şu adları hedef almıyor: `<Suspicious Chest>`, `Mine Guard`, `<Captured Girl>`,
  `<Captured Karus Warrior>`, `[Monster Strategist]`, `[Sundries]Ghost`, `<Girl's Father>`, `<Girl's Mother>`, `<Scorpion King>`,
  `<Princess of El Morad>`, `<Forgotten Royal Knight>`.
- `0xBA68` kutusu beklenen ölü hedefi, pet loot kipindeyse hemen, değilse hedef durumu 5 olunca bırakıyor.
- `0xFD0C` peti skill 500117 ile çağırıyor ve 10,5 sn meşgul sayıyor; pet kipi istenenden farklıysa en sık saniyede bir düzeltiyor.
- `0xF360` dönüşümü saniyede bir denetliyor; dönüşüm bitince ayardaki süre kadar bekleyip yineliyor.
- Rotada `Town` ve `Change Camp`, HP en az %50 olana kadar bekliyor.
- `0xF7CBC` Moradon'da (409, 555) noktasının yakınında Inn Hostess yerine adı `Kronil` geçen NPC'yi arıyor.

### Warrior yakın dövüş döngüsü (`0x10A350`)

Sıra: skill, 50 ms, R, 200 ms, ikinci R (W ve S kapalıysa), W veya S ile 20 ms kısa yürüme, 20 ms sonra R. Döngü skillden 900 ms sonra
başa dönüyor. W ve S birlikte açıksa ikisi dönüşümlü kullanılıyor. Yalnız S açıkken uzaklığa göre W de
kullanılabiliyor.

### Ağ

- `0xEA4EC` bloklamayan TCP soketi açıyor.
- `0xDA2CC` ve `0xDA464` oyunun `connect` ve `WSAConnect` çağrılarını proxy üzerinden geçiriyor. `TYPE` 0 ise HTTP `CONNECT` (`0xD9B6C`), değilse SOCKS5
  (`0xD9D34`); veri alma zaman aşımı 10 sn.
- `0x655B0` oyunun nesne ve fonksiyon adresini 26 baytlık koda yazıp diğer sürecin içinde çalıştırıyor. `0x6E52C` aynı karakter adını, `0x6E998`
  listedeki pencere adını arıyor; ikisi de yalnızca giriş ve karakter seçme ekranında olmayan, sunucuya bağlı oyunda işlem yapıyor.
