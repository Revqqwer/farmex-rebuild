# Damon — Gelen Paket İşleyicileri

> Adresler VA'dır; `0x718BC` gibi 5 haneli katalog adresleri RVA'dır (VA = RVA + 0x400000).
> **Güven:** "Doğrulanan" bölümleri 2027-01-01'de komut düzeyinde okundu. Fonksiyon adları katalog
> etiketidir. Captcha zinciri incelenmedi; eksik.

> **Düzeltme:** İlk sürümdeki opcode tablosu yanlıştı. Tarama `0x4DEF10`'un sonunu (`0x4DEFAC`) aşıp
> sonraki Rogue fonksiyonlarına taşmıştı. Oradaki `0x64` MP sınırı, `0x30`/`0x24` skill puanı,
> `0x0A`/`0x1E` seviye karşılaştırmasıdır; hiçbiri opcode değildir. Oyun içi asıl işleyici `0x4DDEA4`'tür.

## Kurulum (doğrulanan)

İki ayrı kanca var; ikisi de başlatma iş parçacığından (`0x425064`) kurulur:

| | Giriş ekranı | Oyun sunucusu |
|---|---|---|
| Kurucu | `0x4DEFAC` | `0x4DEEB0` |
| Oyun nesnesi | `[0x55e6a4]` | `[0x55e5e8]` |
| Köprü kodu | `0x4DEF88` | `0x4DEE8C` |
| İşleyici | `0x4DEF10` | **`0x4DDEA4`** |
| Eski adres | `[0x55e998]` | `[0x55e994]` |

Yöntem: nesnenin vtable'ında **+8** girdisi okunur, saklanır ve `_memcpy` ile köprü adresiyle
değiştirilir. `0x46c524` burada kullanılmaz. Köprü, işleyiciyi çağırır: **0 dönerse paket oyuna
verilmez**, aksi halde eski fonksiyona atlanır. Paket verisi `[arg+8]`, uzunluğu `[arg+4]`'tür.

## Giriş ekranı — `0x4DEF10`

`2B`: paketin 2. ofsetinden 3 baytı yerel tampona kopyalar. `C0`: captcha dalı (incelenmedi).

## Oyun içi — `0x4DDEA4` (doğrulanan)

| Opcode | Yaptığı |
|---|---|
| `08` | hedef alanı bot karakteriyse saldıranı bulur, saldırılabilirse karşı saldırı hedefi olarak saklar (`[0x56f540]`, `[0x56f550]`) |
| `10` | sohbet: `0x4569FC` işler; tür süzgeçte kapalıysa paketi düşürür |
| `11` | varlık kendi karakteriyse `[0x56f463]=1` ve zaman damgası (yeniden doğma) |
| `12` | `[0x56f463]=0`, zaman damgası, günlüğe "Karakter öldü !" |
| `14` | her zaman düşürülür |
| `15 01` | `[0x56f795]` açıksa düşürülür |
| `17`, `18`, `1A`, `1B` | değiştirilmeden geçirilir |
| `21 01` | para değerini günceller |
| `23` / `24` / `26` | oto-loot açıksa: kutu ekleme / içerik yazma / alındı işaretleme |
| `27` | bölge değişimi: ayara göre botu durdurma, GM ışınlaması uyarısı (ayara göre durdurma veya bağlantı kesme), `0x5C` bölgesinde (hapis) diğer oyun süreçlerini kapatma |
| `29` | kendi karakterinin durum değişimi → `[0x56f462]` |
| `2F` | parti daveti kabul/ret |
| `31 03` | üzerine skill atanı `08` gibi karşı saldırı hedefi yapar |
| `35` | PM kontrolü: gelen adı PM listesiyle karşılaştırma (`0x457F74`) |
| `3B` | onarım sonucunu dayanıklılığa yazma |
| `3C 11` | klan daveti; ayar açıksa otomatik yanıt |
| `68` | pazar: tarayıcı açıkken `05`/`23` içeriği okunur (`0x4BD1F0`); ayrıca kendi pazarının adım bayrakları |
| `75` | `[0x56f793]` açıksa `75 04` yanıtı gönderir ve paketi düşürür |
| `97` | Genie başlama/bitme zamanı; `[0x56f79a]` açıksa paketteki süre alanını oyuna verilmeden değiştirir |
| `98` | `[0x56f461]=1` |
| `C0` | captcha dalı (incelenmedi) |

Hastalık, zararlı etki ve skill bekleme durumu bu işleyiciden gelmez; ilgili fonksiyonlar
(`0x465174`, `0x4651C0`, `0x46520C`) bunları oyun belleğinden okur.

## Gelen sohbet — `0x4569FC` (doğrulanan)

- Mesajı kanal adıyla günlüğe yazar (All, Party, Shout, Clan, Merchant, Noah Knights).
- **Uzaktan komutlar:** mesaj ayardaki metne eşitse ve ilgili onay açıksa: bağlantıyı kesme, yürüme,
  botu başlatma/durdurma, Genie açma/kapatma, yeniden doğma, /Town. Parti dışı mesajda ayrıca partiye
  davet isteği (izin listesine bakılır). Diğer komutlarda gönderenin kim olduğunu denetleyen bir
  karşılaştırma görülmedi.
- **Buff istekleri:** sınıf Mage, Rogue veya Priest ise eşleşen istek için bayrak kaldırır; skill'i
  başka fonksiyonlar atar.
- **Duyuru (tür 7):** metinde "illegal software" aranır; bulunursa sayaç ve günlük güncellenir
  ("DK" budur). Ayara göre alarm, bağlantı kesme, durdurma + /Town, "Notice" rotası veya süreci kapatma.

## Bağlantı

Giden paketler: [damon_paket_opcode_haritasi_20270101](damon_paket_opcode_haritasi_20270101.md). Ana döngü: [damon_cekirdek_motor_20270101](damon_cekirdek_motor_20270101.md).
