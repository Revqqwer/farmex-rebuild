# Damon — Rota sistemi ve formlar

Statik analiz. `0x4…` adresleri VA, diğerleri RVA. Captcha formu incelenmedi; eksik.

## Rota sistemi

Adımlar arayüzden eklenir (`0xABA20`–`0xAC358`), dosyaya kaydedilir (`0xAD29C` / `0xF0B38`), adım dizilerine
aktarılır (`0xF2510`). `0xF27BC` ada göre rota yükler, `0xF1888` durumu sıfırlayıp başlatır, `0xF1DC4` yürütür
(kaçış, tedarik mesajı, slota dönüş) ve her adım için `0xF926C` yorumlayıcısını çağırır.

Rota nesnesinin alanları: `+0x224` adım değerleri, `+0x5e8` adım durumu, `+0x5ec` adım sırası, `+0x5f4` bekleme
bayrağı, `+0x5f8` son işlem zamanı (64 bit).

### Adım türleri (`0x4f926c`)

| Adım | İşlev |
|---|---|
| `Town` | şehre dön (`48 00`), 2 sn bekleme |
| `Koordinat` | noktaya yürü, 2,0 birim yaklaşınca tamam |
| `Bekle` | ayardaki saniye |
| `Otur` / `Kalk` | oyunun `/Sit/Stand` komutu |
| `Gate Skill` | Mage/Priest sınıf+700 skilli (`31 01` + `31 03`) |
| `Gate Open` | `33` + 4 baytlık değer |
| `Gate` | `4B` + 4 baytlık değer |
| `Delos Gate Open` | `[Teleport Gate]` adlı NPC'ye yaklaş, `20 01` |
| `Delos Gate` | `55 00 10 "70…"` iletişim kutusu paketi |
| `Change Camp` | `27 04`; değer `Randomize` ise sıradaki kamp (`4c89a8`; rastgele sayı kullanılmıyor) |
| `NPC` | NPC ziyareti (`0xF7CBC`) |
| tanınmayan ad | işlem yapılmaz, adım tamamlanmış sayılır (`0x4fa2ed`) |

`Randomize` ayrı bir adım değil, `Change Camp` değeridir; `[Teleport Gate]` de adım değil, NPC adıdır.
Arayüz rotaya `Change Speed Hack` adımı ekleyebilir (`0xAC008`); yorumlayıcıda bu ada karşılık gelen dal yoktur, adım atlanır.

Rastgele rota listeleri maden (`0xC5844`), dönüş (`0xDF0C4`) ve tedarik (`0xEBA3C`) için ayrı tutulur.

## Formlar

| Form | İşlev |
|---|---|
| `frmMain` | ana pencere, bütün sekmeler |
| `frmFirst` | açılış penceresi |
| `frmBlackList` | kara liste |
| `frmCoordList` | gezinti koordinatları |
| `frmMiningRoutes` / `frmReturnRoutes` / `frmSupplyRoutes` | rastgele rota listeleri |
| `frmNoticeNickList` | Ban Notice kontrolünde duyuruda aranacak adlar (`0x6D4AC`, `0x6D944`) |
| `frmPMList` | PM kontrolünde aranacak adlar; hazır GM adları düğmesi var (`0x6D2FC`, `0xCC1E8`) |
| `frmDCWindow` | bağlantı kopunca DC edilecek karakterlerin listesi |
| `frmCaptcha` | captcha penceresi; incelenmedi |

Form işlevleri ad ve olay etiketlerinden çıkarıldı; olay gövdeleri tek tek doğrulanmadı.
