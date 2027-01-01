# Damon — Oyun Bellek Haritası (Legal Yolun Bağımlılıkları)

Statik analiz (Damon_new.bin). Legal yolun ([[damon_legal_paket_mekanigi_20270101]]) oyun
istemcisini okumak/sürmek için kullandığı bellek yapıları: okuma köprüleri, istemci nesne
düzeni (vtable/alan ofsetleri), sabit-kodlu istemci adresleri ve çalışma-zamanı doldurulan
globaller. Adresler VA (Damon imaj tabanı 0x400000).

## Okuma köprüleri (oyun belleğine erişim)

Damon oyun sürecine enjekte olduğu için istemci belleğini doğrudan okur. Üç köprü:

| Fonksiyon | İşlev |
|---|---|
| `0x45eb30` | adresten **4 bayt** oku (`ReadProcessMemory`, len=4; adres 0 ise 0 döner) |
| `0x45eac8` | adresten **1 bayt** oku |
| `0x45eca4` | adresten **float** oku |

Kullanım kalıbı (legal yol): `taban = [global]; alan = *(taban) + ofset; deger = oku(alan)`.

## İstemci nesne düzeni (statik — vtable + alan ofsetleri)

Oyun-arayüz nesnesi global `0x55e164` üzerinden erişilir → statik yuva `0x57d00c`
(çalışma zamanında istemci nesne işaretçisiyle doldurulur). Okuma fonksiyonu `0x46c550`
şu düzeni **sabit** kullanır:

- **Sanal metot indeksi:** `call dword ptr [vtbl + 0x130]` — istemci nesnelerinde durum
  okumak için çağrılan sanal metot hep **+0x130**.
- **Ana nesnede alt-nesne/alan ofsetleri** (4 bayt adımlı bitişik blok):
  `+0x120`, `+0x748`, `+0x74c`, `+0x750`, `+0x754`, `+0x758`, `+0x75c`, `+0x760`, `+0x764`…
  `+0x78c` (≈18 ardışık alan), ayrıca `+0x7d8` ve `+0xb28`.
  Bot bu blokları `0x46c550`'de topluca okuyup bot-durum nesnesine (`+0x39`, `+8`, `+9`…) yazar.

Bu ofsetler **belirli bir Knight Online istemci derlemesine** özgüdür; başka sürümde kayar.

## Sabit-kodlu istemci adresleri (sürüme özel)

Statik imajda bulunan, KO istemci adres aralığına (~0x100000) düşen tek sabit çift:

| Global | Değer(ler) | Yorum |
|---|---|---|
| `0x55e5b0` | `0x10097f`, `0x1009d4` | istemci kod/veri adresleri (okuma tabanı tohumları); sürüme bağımlı |
| `0x57d5b8` | `0x51010c` | Damon kendi .data işaretçisi (istemci değil) |

## Zamanlama / mesafe sabitleri (statik)

`c7 05` ile atanan başlıca ayar sabitleri:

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

## Çalışma-zamanı doldurulan globaller (statik imajda YOK)

Aşağıdaki çekirdek globaller `.data`'nın **BSS kuyruğunda** (yükte sıfır) ve imajın hiçbir yerinde
mutlak store ile yazılmıyor → enjeksiyon sonrası, oyun modül tabanı çözülünce çalışma zamanında
doldurulur. Sayısal değerleri statik ikilide bulunmaz:

| Global | Rol |
|---|---|
| `0x55e5e4` | oyuncu/varlık nesnesi **taban adresi** (okuma tabanı) |
| `0x55e164` | oyun-arayüz nesnesi işaretçisi (yuva `0x57d00c`) |
| `0x55e794`, `0x55e798`, `0x55e79c` | varlık yapısındaki **alan ofsetleri** (taban'a eklenir) |
| `0x55e594`/`0x55e598` | saldırı aralığı / son-vuruş GetTickCount damgası |

## Sonuç

Statik imaj, botun istemci **nesne düzenini** (vtable +0x130, alan bloğu +0x748…+0x78c, +0xb28)
ve birkaç sabit istemci adresini (`0x10097f`, `0x1009d4`) içerir; bunlar botu **belirli bir KO
istemci derlemesine** sabitler. Ancak asıl taban-işaretçi ve alan-ofset globalleri (`0x55e5e4`,
`0x55e79x`) sıfır-başlangıçlı BSS olup enjeksiyon sonrası çözülür — tam sayısal ofset tablosu
statik ikilide bulunmaz (dürüst sınır). Yani "hangi sürüme bağlı" sorusunun cevabı: layout
ofsetleri + `0x100xxx` sabit adresleri tek bir istemci sürümünü işaret eder, fakat kesin sürüm
etiketi ancak bu adresler o sürümün istemcisiyle eşleştirilerek doğrulanabilir.
