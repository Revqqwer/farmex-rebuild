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
