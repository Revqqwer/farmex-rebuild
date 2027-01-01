# Damon — Oyun Bellek Haritası (Legal Yolun Bağımlılıkları)

Statik analiz (Damon_new.bin). Legal yolun ([[damon_legal_paket_mekanigi_20270101]]) oyun
istemcisini okumak/sürmek için kullandığı bellek yapıları: okuma köprüleri, istemci nesne
düzeni (vtable/alan ofsetleri), sabit-kodlu istemci adresleri ve çalışma-zamanı doldurulan
globaller. Adresler VA (Damon imaj tabanı 0x400000).

> **Düzeltme (2027-01-01):** Bu belgenin ilk sürümündeki "istemci nesne düzeni" ve "sabit istemci
> adresleri" bölümleri **yanlıştı** ve kaldırıldı. `[0x55e164]` değeri `0x57d00c`'dir; bu adres
> Damon'ın kendi `_frmMain` export'udur (botun ana penceresi). `0x46c550`'nin okuduğu `+0x748…`
> alanları ve `vtable+0x130` çağrıları botun **arayüz denetimlerini** okur (katalog: "koruma
> (AntiCR, enemy) ayarlarını arayüzden okuma"), oyunun bellek düzenini değil.

## Okuma yardımcıları

| Fonksiyon | Yaptığı (komut düzeyinde) |
|---|---|
| `0x45eb30` | adres 0 değilse `VirtualProtect(adres,4,0x40)`, başarılıysa 4 baytı doğrudan okur |
| `0x45eac8` | aynı kalıp, 1 bayt |
| `0x45eca4` | aynı kalıp, float |

`ReadProcessMemory` kullanılmaz; Damon süreç içinde çalıştığı için işaretçiyi doğrudan okur.
Yan etki: okunan sayfa RWX (`0x40`) yapılır. `0x46c524` bu sayede `_memcpy` ile yazabilir.

## Oyunun cast fonksiyonu

`0x46632c` ve `0x466384`, oyundaki bir fonksiyonu işaretçiyle çağırır:
`ecx = *(*[0x55e5e8] + [0x55e808])`, `call [0x55e64c]`. Bu globallerin sayısal değerleri
bu analizde çıkarılmadı.

## `0x55e5b0`

`0x49fffd`/`0x4a0011`, bir bayrağa göre `0x10097f` veya `0x1009d4` yazar. Anlamı **belirlenmedi**;
istemci adresi olduğuna dair kanıt yoktur.

## Zamanlama / mesafe sabitleri (statik)

`c7 05` ile atanan sabitler. Değerler koddan okundu; **"Yorum" sütunu tahmindir**, kullanım yerleri doğrulanmadı.

| Global | Değer(ler) | Yorum |
|---|---|---|
| `0x55e594`, `0x55e59c` | `0x28a` = 650 | saldırı aralığı (ms) |
| `0x55e4c0` | `0x64,0x1f4,0x28a` = 100/500/650 | mesafe/gecikme kademeleri |
| `0x55e4e8` | `0x280` = 640 | gecikme (ms) |
| `0x55e3a4` | `0x32,0xbb8` = 50/3000 | aralık sınırları (ms) |
| `0x56f484` | `0x4b0..0xdac` = 1200,1300,1500,1600,1700,1800,2000,2100,2400,2500,3000,3500 | **rastgele gecikme havuzu** (ms) — insan benzeri zamanlama |
| `0x5631f4` | `0x66c..0x23d8` = 1644,2851,3852,5843,7175,9176 | artan eşik dizisi (mesafe/EXP) |

Rastgele gecikme havuzu ([[damon_cekirdek_motor_20270101]] içindeki `4688ec` "aralıktan rastgele
sayı" ile birlikte), botun sabit ritimden kaçınıp insan gibi görünmesini sağlar.

## Taban ve ofset globalleri

`0x55e5e4`, `0x55e794`, `0x55e798`, `0x55e79c` yükte sıfırdır (`.data`'nın ham veri dışındaki kısmı).
Taranan mutlak yazma ve `push adres` kalıplarında bunları dolduran komut **bulunamadı**. Dolaylı bir
yazma (işaretçi/taban+ofset üzerinden) olabilir; ne zaman ve nereden doldurulduğu bilinmiyor.

## Sonuç ve sınır

Botun hangi istemci sürümüne bağlı olduğu bu analizden **çıkarılamadı**. Kesin olan: süreç içi
doğrudan okuma, oyunun cast fonksiyonunun işaretçiyle çağrılması ve taban/ofsetlerin statik imajda
hazır değer olarak bulunmaması.
