# FarmexBot Damon — Rota Sistemi ve Formlar

Statik analiz. Captcha formu/alt sistemi kapsam dışıdır.

## Rota sistemi

Rotalar adım dizisidir; kullanıcı arayüzden adım ekler (`0xABA20`–`0xAC358`), dosyaya kaydedilir
(`0xAD29C`/`0xF0B38`, kapılar dahil seçeneği `0xAEED8`), adım dizilerine aktarılır (`0xF2510`) ve
`0xF926C` yorumlayıcısı her adımı sırayla yürütür. Yürütme durumu `0xF1888` ile sıfırlanır;
`0xF1DC4` kaçış/tedarik mesajı/slota dönüş mantığını taşır.

Her adımın struct'ında bayrak (`+0x5e8`), indeks (`+0x5ec`), zamanlayıcı bayrağı (`+0x5f4`) ve
son-işlem zamanı (`+0x5f8`, `GetTickCount` ile karşılaştırılır) alanları var.

### Rota adım (komut) türleri

Yorumlayıcının tanıdığı komut anahtar kelimeleri:

| Komut | İşlev |
|---|---|
| `Koordinat` | Belirtilen (x,y) koordinatına yürü |
| `Town` | Şehre dön (`48 00` paketi) |
| `Bekle` | Belirtilen süre bekle |
| `Otur` / `Kalk` | Karakteri oturt / kaldır (HP/MP yenileme) |
| `NPC` | Seçili NPC ile etkileşim (tür sorularak eklenir, `0xAC358`) |
| `Arrow` | Ok/yön adımı |
| `Change Camp` | Kamp/bölge değiştirme (`27 04`) |
| `Gate` / `Gate Open` / `Gate Skill` | Kapı kullanımı / kapı açma / kapı skill'i |
| `Delos Gate` / `Delos Gate Open` / `[Teleport Gate]` | Delos kalesi / teleport kapıları |
| `Randomize` | Rota listesini rastgeleleştirme |

Rastgele rota listeleri üç kategoride tutulur: maden (`0xC5844`), dönüş (`0xDF0C4`),
tedarik (`0xEBA3C`). Böylece bot birden çok rotayı dönüşümlü/rastgele kullanabilir.

## Formlar (arayüz pencereleri)

Damon modülü 11 VCL formu içerir (PE export'larında `frm…`). İşlevleri:

| Form | İşlev |
|---|---|
| `frmMain` | Ana bot kontrol paneli (tüm sekmeler, skill/koruma/chat/maden ayarları) |
| `frmFirst` | Açılış / ilk çalıştırma penceresi |
| `frmBlackList` | Kara liste: saldırılmayacak veya kaçınılacak hedef/oyuncu adları |
| `frmCoordList` | Koordinat listesi: rota/konum noktaları |
| `frmMiningRoutes` | Maden rotaları listesi |
| `frmReturnRoutes` | Dönüş rotaları listesi |
| `frmSupplyRoutes` | Tedarik (supply) rotaları listesi |
| `frmNoticeNickList` | Belirli nick'ler görününce uyarı verilecek liste |
| `frmPMList` | Özel mesaj (PM) listesi / otomatik yanıt hedefleri |
| `frmDCWindow` | Bağlantı kopması (DC) / yeniden bağlanma penceresi |
| `frmCaptcha` | Captcha penceresi — **kapsam dışı, incelenmedi** |

Liste formları (BlackList, CoordList, *Routes, NoticeNickList, PMList) az sayıda olay
fonksiyonuyla ilgili listeyi düzenler; asıl otomasyon mantığı `frmMain` ve bot motorundadır.
