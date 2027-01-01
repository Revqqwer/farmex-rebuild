# Yerel uygulama incelemesi — 20 Aralık 2026

Referans: main `085e3b7`. Bu inceleme profil dosyaları, arayüz envanteri
ve kendi yerel regresyon testlerini kapsar.

## Profil dosyası bulgusu

`farmex_rebuild/profiles.py` içindeki `Profiles.load_document`,
JSON nesnelerini standart `json.loads` ile okuyordu. Aynı alan bir nesnede
iki kez yazıldığında ayrıştırıcı son değeri seçiyor, profil doğrulayıcısı ise
önceki çelişkili değeri göremiyordu. Bu durum hem profil sürümü hem ayarlar,
listeler ve rota metadatası için geçerlidir.

Profil okuyucusu artık `object_pairs_hook` ile her JSON nesnesinde alan
benzersizliğini denetler. Tekrar eden alan açık bir `ValueError` üretir.
Hata, mevcut profil metadatası değiştirilmeden önce oluşur. Geçerli v1, v2 ve
v3 belgeleri aynı biçimlerde okunmaya devam eder.

`test_route_profile_choices.py` içine eklenen regresyon; tekrarlanan sürüm,
ayar, liste ve rota klasörü alanlarını reddeder. Mevcut rota seçeneklerinin,
seçim sınırlarının, klasörün, kod sayfasının ve ayarların değişmediğini sınar.
36 hedefli profil ve arayüz-türetme testi ile genel 5040 Python testi
geçti. Tam gizli arayüz testi 1037 kontrol, 11 form ve 18 sekme ile geçti.
Ayrı hedefli arayüz kontrolünde bozuk profil, kullanıcıya hata olarak
gösterildi ve etkin ayar/liste nesneleri ile rota metadatası korundu.

## Panel envanteri

25 Ekim tarihli `FarmexBot_panel_bag_eksikleri.json` içindeki 136 dış yolu
yeniden grupladık. İki kaynak özelliğinin kesişimi şöyle:

| Tasarım durumu | Olay metadatası var | Olay metadatası yok |
| --- | ---: | ---: |
| Etkin | 57 | 32 |
| Devre dışı | 19 | 28 |

İncelemeye öncelik verilebilecek 57 etkin ve olay metadatası bulunan yolun
52'si genel dış envanterde, 3'ü Merchant sonuçlarındaki kısmi arayüz
kapsamında, 2'si daha önce API düzeyinde işaretlenmiş alanlardır.
Bu sınıflandırma aday seçmek için kullanılır; aynı özelliğe ait birden fazla
kontrol, alias veya mevcut yerel model bulunabilir.

| Ana sekme | Etkin ve olay metadatası bulunan dış yol |
| --- | ---: |
| Genel | 12 |
| Kontrol | 9 |
| Bot | 8 |
| Merchant Tarama | 8 |
| Item | 4 |
| Job | 3 |
| Maden | 3 |
| Tedarik | 2 |
| Buy Merchant | 2 |
| Görevler | 2 |
| Sell Merchant | 2 |
| Diğer | 1 |
| Log | 1 |
| **Toplam** | **57** |

Sonraki yerel incelemelerde önce aynı kontrolün mevcut panel ve profil
yoluna bağlı olup olmadığı, aynı davranışın başka bir modelde bulunup
bulunmadığı ve güvenilir yerel gözlemle sınanıp sınanamadığı denetlenecektir.
Eksik envanter satırları otomatik olarak eksik veya tamamlanmış özellik
ilan edilmeyecektir.

## Rota dosyaları ve maden kataloğu

Yerel rota JSON yükleyicisi de tekrar eden nesne alanlarını kabul ediyordu.
Ayrıca çok büyük bir tam sayı `math.isfinite` dönüşümünde
`OverflowError` üreterek normal rota hata yönetiminin dışına çıkabiliyordu.
Maden rota kataloğunda iki kayıt aynı adı taşıdığında son kayıt öncekinin
yerini alıyor; boolean şema sürümü de sayısal 1 olarak kabul ediliyordu.

Benzersiz JSON alanı denetimi `json_documents.py` içinde ortaklaştırıldı.
Profil okuyucusu, rota JSON ayrıştırıcısı ve maden kataloğu bu doğrulamayı
kullanır. Rota JSON aktarımı mevcut şema doğrulamasından önce çelişkili alanı
reddeder; temsil edilemeyen sayı bir rota doğrulama hatasıdır. Maden kataloğu
kesin tam sayı şema sürümü, kayıt listesi ve benzersiz boş olmayan adları
denetler. Mevcut maden kayıtları veya yerel davranış modelleri değişmedi.

78 hedefli test ve genel 5043 Python testi geçti. Gizli rota arayüzü
kontrolünde bozuk JSON ve aşırı büyük koordinatın etkin rotayı durdurmadığı,
geçerli dosyanın ise rotayı değiştirdiğinde yerel simülasyonu durdurduğu
doğrulandı. Tam yerel GUI 1037 kontrol, 11 form ve 18 sekme ile geçti.

## Kullanıcının indirdiği paket kimliği

20 Aralık'ta kullanıcı tarafından bildirilen `FarmexBot.zip` arşivi
9.135.161 bayttır; SHA-256:
`d3bdf2d74f261deb36010148c488aa54119eefbb0c27727c534074ddf6cae1f3`.
ZIP içeriği doğrudan arşivden okunup dosya özeti hesaplandı.

| Arşiv üyesi | Boyut | Arşiv içi tarih | SHA-256 |
| --- | ---: | --- | --- |
| FarmexBot/FarmexUS_ST_Loader.exe | 11288064 | 2026-10-29 07:39:16 | `b13d1a0eec7b825005e3c62db1616e2277b1c7ec4667d9bc2a7967748a859d93` |
| FarmexBot/Data/Stephan.slv | 234528 | 2026-10-29 10:44:54 | `00401d52b4c6be62aad79a560c506d19d9239d836e7164efb2042538a3e0e39e` |

Arşivde başka dosya üyesi bulunmadı; önceki kaynak paketindeki Damon ve
Richard burada yok. Her iki üyenin özeti, 3 Kasım tarihli mevcut açılmış
yerel kopyasıyla eşleşti. `CURRENT_SOURCE_IDENTITY.md` içindeki 21 Ekim
Loader/Stephan kayıtlarından farklıdır. Dolayısıyla önceki ikili kanıtlar
bu pakete doğrudan aktarılmış sayılamaz. Arşiv içi tarihler ve yerel
indirme zamanı, üreticinin yayımladığı en son sürüm olduğunu tek başına
doğrulamaz.

Bu kayıtta yalnız dosya adları, boyutları, tarihler ve SHA-256 özetleri
yer alır. Arşiv veya üyeleri çalıştırılmadı; ikili dosyalar repoya eklenmedi.

## Yerel Windows dosya yolu kimliğinin korunması

Rota okuma/yazma adaptörleri host ANSI kod sayfasıyla dosya yolu üretirken
yalnız yedek karakter kullanımı bayrağını denetliyordu. Kendi Windows
1254/1252 dönüşüm örneklerinde bazı Unicode karakterler farklı ANSI
karakterlere eşlendiği hâlde bayrak false kaldı. Böyle bir dönüşüm,
istenen Unicode yolundan farklı bir dosyaya işaret edebilir.

`name_codec.py` içine iki açık yerel yol kontrolü eklendi. Yolun
drive/share tabanı ile mutlak olması gerekir. Host ACP dönüşümünden sonra
UTF-16 kimliği özgün dosya yoluyla birebir eşleşmelidir. Rota okuyucuları ve
yazıcısı, değiştirilmiş dosya yolunu Windows profil API'lerine veya dosya
kaldırma yordamına iletmez. Yerel CFG, rota klasörü ve ekran girişleri de
aynı mutlak yol kuralını kullanır.

Kendi geçici klasöründeki iki farklı dosya ile yapılan regresyon, kayıplı
adı okuma/yazma için reddetti ve her iki dosyanın içeriğini korudu.
Geçerli Türkçe dosya yolu dönüşümü ve mevcut rota API sırası korundu.
72 hedefli test, genel 5046 Python testi ve tam yerel GUI1037 kontrol/11form/18sekme
geçti.

## Yayınlanan kanıt envanterinin yeniden denetlenmesi

`SNAPSHOT_MANIFEST.json` var olan kaynak ve kanıt dosyalarının boyut ve
SHA-256 değerlerini listeler. Bu kaydı yeniden denetleyen, salt okunur
`farmex_rebuild/verify_snapshot_manifest.py` komutu eklendi.
Dosya yollarının kanonik ve kök içinde kalması, benzersiz alanlar ve
Windows'ta aynı ada dönüşen kayıtlar denetlenir. `--check-git` seçeneği
izlenen dosya envanterindeki eksik/fazla kayıtları da bildirir.

Beş yeni test, geçerli kayıt, değiştirilmiş/eksik dosya, yinelenen yol,
kök dışı yol, bozuk özet ve Git envanteri uyuşmazlıklarını kapsar.
5051 Python testi geçti. Bu bağımsız doğrulayıcı arayüz davranışına
bağlanmadı; 5046 aşamasındaki tam GUI kaydı önceki kapsamını korur.
