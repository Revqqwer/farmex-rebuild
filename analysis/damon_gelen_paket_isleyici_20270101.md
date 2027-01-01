# Damon — Gelen Paket İşleyici (Inbound Hook)

> Adres notu: büyük harfli `0x1E8F0` biçimindeki katalog adresleri **RVA**'dır (VA = RVA + 0x400000).

Statik analiz (Damon_new.bin). Giden opcode haritasını ([[damon_paket_opcode_haritasi_20270101]])
tamamlayan **okuma tarafı**: sunucudan gelen paketleri gözetleyip bot durumunu güncelleyen hook
(`0x4DEF10`). Adresler VA. Captcha opcode'u (`0xC0`) burada yalnızca yönlendirme düzeyinde anılır.

## Kurulum — çalışma zamanı detour

`0x4DEF10`'un statik `call` çağıranı yoktur; imajda tek mutlak referansı kendi gövdesindedir. Yani
oyunun paket-işleme tablosuna **çalışma zamanında bir geri-çağırım olarak** yerleştirilir — kare-başı
döngünün kullandığı fonksiyon-tablosu yaması (`0x46c524`, [[damon_legal_paket_mekanigi_20270101]])
mekaniğiyle tutarlı. Enjekte edilen Damon, istemcinin gelen-paket akışına böyle kancalanır.

## Dağıtım

Fonksiyon gelen paketin **ilk baytını (opcode)** okur (`[[arg]+8] → ptr; *ptr`) ve karşılaştırma
zinciriyle dallanır. Karşılaştırılan opcode'lar kesindir. Sağdaki anlamlar ise yalnızca her dalda **ilk çağrılan
yardımcıya** bakılarak verilmiş **tahmindir**; bu yardımcılar okuma işlevidir, hangi durumun
güncellendiği komut düzeyinde doğrulanmadı.

| Opcode | İşlev (gözetlenen) |
|---|---|
| `0x0A` | hedef/varlık güncellemesi → seçili hedef kimliği (`4633ac`) |
| `0x1E` | hedef/varlık güncellemesi → seçili hedef kimliği |
| `0x24` | durum → üzerinde **zararlı etki** bayrağı (`465174`) |
| `0x2B` | küçük sabit paket → 3 bayt `_memcpy` (durum kopyalama) |
| `0x30` | durum → **hastalık (disease)** etkisi (`4651c0`) |
| `0x64` | skill/öğe → **skill bekleme (cooldown)** durumu (`46520c`) |
| `0xC0` | **captcha tetikleyici → captcha alt sistemine yönlendirilir (KAPSAM DIŞI, incelenmedi)** |

Bu gözetlenen değerler, bot-durum nesnesindeki bayraklara yazılır ve savaş/destek kararlarını
besler: ör. zararlı etki/hastalık bayrakları koruma zincirindeki yardım-sohbeti (cure isteme)
tetikler ([[damon_koruma_ve_yeniden_baglanma_20270101]]); skill cooldown durumu legal/paket saldırı
zamanlamasını etkiler ([[damon_legal_paket_mekanigi_20270101]]); hedef kimliği hedef-edinme durum
makinesini besler ([[damon_cekirdek_motor_20270101]]).

## Gelen sohbet işleyici — `0x569FC` (ayrı)

Gelen sohbet mesajlarını işleyen ayrı bir yol (ayarlar `chChatAC/Buff/Cure/SW`, `chChatTP`,
`chChatInfoLog`, `chAnyPMAlarm`, `chPartyChatInviteListControl` …):
- Mesajı günlüğe yazma; kanal türü süzgeci (`0x56948`: All/Party/Shout/Clan/Merchant…).
- **Uzaktan komutlar**: parti/PM üzerinden gelen komutları işleme (buff/cure/TP istekleri vb.).
- DK (Draki) duyurusu, hastalık/undying bildirimleri.

Bu, botun parti üzerinden **uzaktan yönlendirilebildiğini** gösterir (ör. bir Priest botuna sohbetle
buff/cure komutu).

## Bağlantı

Gelen hook (`0x4DEF10`) + gelen sohbet (`0x569FC`), giden opcode üreticileriyle
([[damon_paket_opcode_haritasi_20270101]]) birlikte botun **tam paket katmanını** oluşturur:
giden = eylem (skill/kazı/market/upgrade/kırma), gelen = durum (hedef/debuff/cooldown) + komut
(sohbet) + captcha tetikleme (dışarıda). Hook, istemcinin paket tablosuna çalışma zamanında
yamanır; bu da enjeksiyon + fonksiyon-tablosu detour mimarisini
([[ANA_INDEKS_ve_baglanti_grafigi_20270101]]) bir kez daha doğrular.
