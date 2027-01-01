# FarmexBot Damon — Oyun Paketi Opcode Haritası

Botun Knight Online sunucusuna **gönderdiği** paketler. Opcode baytları `damon_fonksiyon_dizini.csv`'deki
95 paket fonksiyonunun gövdelerinden (statik) okunmuştur. KO giden paket gövdesi: `AA 55 <uzunluk> <opcode…> <veri>`;
alanlar `0x464220` benzeri 'pakete alan ekleme' yardımcılarıyla yığılır. Skill paketleri sabit `31 03` opcode'uyla,
asıl büyü seçimi `sınıf+offset` (ör. Mage+802, Rogue+710, okçu+515) ile belirlenir.

Toplam 95 fonksiyon, ilk opcode baytına göre gruplu.

## `00` — bağlantı kesme  (1)

- `0xC7D1C` **[00]** bağlantıyı kesme paketi

## `12` — yeniden doğma  (1)

- `0xC8C58` **[12 01]** yeniden doğma paketi

## `20` — NPC ile konuşma  (1)

- `0xC8E8C` **[20 01]** NPC ile konuşma paketi

## `21` — satın alma  (1)

- `0xFDD64` **[21 01]** 21 01 satın alma paketi

## `26` — kutu/eşya  (1)

- `0x150B8` **[26]** kutudan eşya alma paketi

## `27` — bölge/kamp değiştirme  (1)

- `0xC8550` **[27 04]** kamp/bölge değiştirme paketi

## `31` — skill / büyü kullanımı (tüm sınıflar, ok, hançer dahil)  (39)

- `0x10AA20` **[31 03]** Warrior skill paketleri
- `0x10AD3C` **[31 03]** Warrior tek adım skill paketi
- `0x10AE90` **[31 03]** Warrior sınıf+645 skill paketi
- `0x9E30C` **[31 03]** Mage skill paketi: tek hedef, tek adım
- `0x9E414` **[31 03]** Mage skill paketi: hazırlık ve vuruş, uçan büyü biçimi
- `0x9E804` **[31 03]** Mage skill paketi: hazırlık ve vuruş
- `0x9EC38` **[31 03]** Mage skill paketi: hazırlık ve vuruş, alan büyüsü biçimi
- `0x9EF74` **[31 03]** Mage skill paketi: hazırlık ve vuruş
- `0x9F1A0` **[31 03]** Mage skill paketi: hazırlık ve vuruş
- `0x9F39C` **[31 03]** Mage kendine skill paketi
- `0x9F438` **[31 03]** Mage: üye çekme  skill paketi
- `0xC7E3C` **[31 01]** Button42 düğmesinin sabit skill paketleri
- `0xC81A0` **[31 06]** maden modunda skill kullanma  ve iptal  paketi
- `0xC8298` **[31 06]** etkin skilli iptal paketi
- `0xC831C` **[31 03]** dönüşüm döngüsündeki sabit skill paketi
- `0xC83F4` **[31 03]** kendine skill paketi
- `0xC847C` **[31 03]** sınıf+001 skill paketi, hedefe
- `0xC8C94` **[31 03]** rotadaki Gate Skill: Mage/Priest sınıf+700, 1,5 sn
- `0xD8960` **[31 03]** Priest skill paketi: tek adım
- `0xD8A24` **[31 03]** Priest skill paketi: hazırlık ve vuruş
- `0xD8DE4` **[31 03]** Priest hazırlıklı skill paketi, partiye veya kişiye
- `0xD8FE0` **[31 03]** Priest hazırlıklı skill paketi
- `0xD9124` **[31 03]** Priest sınıf+004 skill paketi
- `0xE4318` **[31 03]** okçu 3lü ok paketi : hazırlık ve 3 vuruş
- `0xE4714` **[31 03]** okçu 3lü ok paketi, başka hedefe
- `0xE4A10` **[31 03]** okçu 5li ok paketi : hazırlık ve 5 vuruş
- `0xE4F4C` **[31 03]** okçu 5li ok paketi, başka hedefe
- `0xE5348` **[31 03]** hançer skill paketi
- `0xE5690` **[31 03]** okçu tek ok paketi
- `0xE6A70` **[31 03]** Rogue sınıf+002 skill paketi
- `0xE6C08` **[31 03]** Rogue sınıf+725 skill paketi
- `0xE6CA4` **[31 03]** Rogue sınıf+710 skill paketi
- `0xE6D40` **[31 03]** Rogue sınıf+730 skill paketi
- `0xE6DDC` **[31 03]** Rogue sınıf+760 skill paketi
- `0xE6E78` **[31 03]** Rogue sınıf+715 skill paketi
- `0xE6F70` **[31 03]** Rogue sınıf+735 skill paketi
- `0xE7068` **[31 03]** Rogue sınıf+700 skill paketi
- `0xE716C` **[31 03]** Rogue sınıf+645 skill paketi
- `0xE7588` **[31 03]** Rogue sınıf+802 skill paketi

## `3B` — eşya onarma  (2)

- `0xC8EEC` **[3B 01]** üzerindeki eşyayı onarma paketi
- `0xC8F88` **[3B 02]** çantadaki eşyayı onarma paketi

## `3C` — klan  (1)

- `0xCA708` **[3C 11]** klan davetine yanıt paketi

## `3F` — eşya silme  (1)

- `0x65C70` **[3F 02]** 3F 02 item silme paketi

## `48` — şehre dön (/Town)  (1)

- `0xC8514` **[48 00]** /Town paketi

## `5B` — upgrade (anvil)  (1)

- `0xFDCA0` **[5B 02 01]** 5B 02 01 upgrade paketi

## `5F` — etkinlik / Monster Stone  (3)

- `0xC7D94` **[5F 08 02]** BDW etkinliğine kayıt paketi
- `0xCA7B8` **[5F 0B]** Monster Stone'u EXP'ye çevirme paketi
- `0xCA810` **[5F 06]** Monster Stone kullanma paketi

## `64` — eşya kırma (anvil)  (2)

- `0xC7FF4` **[64 07]** 64 07 + 55 kırma paketleri
- `0xCA8C0` **[64 07]** eşya kırma paketleri

## `68` — kişisel pazar (merchant)  (11)

- `0x20FA0` **[68 22]** 68 21 + 68 22 alım listesi
- `0x211E0` **[68 03]** 68 03 item ekleme
- `0x213DC` **[68 03]** 68 03 item ekleme
- `0xC011C` **[68 27]** 68 27 pazar kapatma
- `0xC0170` **[68 11]** 68 11/51 pazar açma
- `0xC7D58` **[5F 08]** (düzeltme: pazar paketi değil)
- `0xC7DF8` **[B7 xx]** (düzeltme: pazar paketi değil)
- `0xC902C` **[6A 02]** (düzeltme: pazar paketi değil)
- `0xCA680` **[2F xx]** (düzeltme: pazar paketi değil)
- `0xCA6C4` **[2F xx]** (düzeltme: pazar paketi değil)
- `0xCA77C` **[75 04]** (düzeltme: pazar paketi değil)

## `76` — pet  (1)

- `0xC7EF4` **[76 01 05]** pet davranış kipi paketi

## `86` — kazı (mining)  (1)

- `0xC7F7C` **[86 01]** 86 01/03 kazı paketi

## `97` — Genie  (1)

- `0xCA3D4` **[97 01 00]** Genie açma/kapama paketi

## `99` — başarım  (1)

- `0xCA868` **[99 02]** başarım ödülü alma paketi

## belirsiz — opcode işlev metninde belirtilmemiş (görev, sohbet/PM, melee, pazar listesi, NPC al/sat)  (24)

- `0x1506C` kutu açma paketi
- `0x21630` satış pazarı
- `0x227FC` alım pazarı
- `0x5B44C` etkinliklere otomatik katılma
- `0xC9068` NPC'ye satış paketi kurma
- `0xC94B4` NPC'den alış paketi kurma: ağırlık, para ve adet denetimi
- `0xC9A84` sohbet paketi kurma, kanal türüne göre
- `0xCA130` PM hedefi seçme paketi
- `0xCA268` verilen ada PM gönderme
- `0xCA498` çantadaki Spirit of Genie eşyasını kullanma paketi
- `0xCA5A4` sohbetten istenince partiye davet paketi
- `0xDB4C` mesafe ve süre uygunsa temel vuruş  paketi gönderme
- `0xDB504` görev alma paketleri
- `0xDB92C` görev bırakma paketi
- `0xDBA94` seçili görevi bırakma paketi
- `0xDBC04` görev teslim etme paketleri
- `0xE59D4` okçu özel ok paketleri
- `0xE6B08` Swift paketi
- `0xE7264` Light Feet paketi
- `0xE73CC` Minor Healing paketi
- `0xE7468` zehir/hastalık giderme paketi
- `0xE9394` giden paketleri inceleme: hareket, bölge geçişi, rota kaydı, G
- `0xF6E78` bölgeye göre anvil/kapı NPC iletişim kutusu paketleri
- `0xF926C` rota yorumlayıcısı: her rota adımını yürütme


## Opcode'u statik olarak çıkarılamayanlar

Yukarıdaki "belirsiz" gruptaki 24 fonksiyonun (görev al/bırak/teslim, sohbet/PM, melee,
NPC al/sat, pazar listesi, rota yorumlayıcısı, Warrior/okçu bazı skill'leri) opcode baytı
işlev metninde yoktu ve gövdede düz `mov byte imm`/`push imm` olarak yazılmıyor — paket
tamponu `memcpy`/string kopyalarıyla kuruluyor. Opcode'ları ancak her fonksiyonun tamponunu
adım adım izleyerek çıkarılabilir; bu turda yapılmadı, tahmin yürütülmedi.

## Gelen paketler (alım tarafı)

Oyun içindeki asıl işleyici **`0x4DDEA4`**'tür; opcode tablosu [[damon_gelen_paket_isleyici_20270101]]
içindedir. `0x4DEF10` ise yalnızca **giriş ekranının** ara-işleyicisidir: her gelen paketin ilk opcode baytına bakar.

- **`2B`**: paketin 2. ofsetinden 3 bayt alınır (amaç ayrıca detaylandırılmadı).
- **`C0 01`**: captcha kontrol resmi bildirimi → captcha alt sistemine (`0x425F20`) yönlendirilir.
  Bu alt sistem (captcha algılama/çözme zinciri) **bilinçli olarak incelenmemiş ve
  belgelenmemiştir**; kapsam dışıdır.
- Diğer tüm opcode'lar değiştirilmeden geçirilir.

Oyun içi işleyici (`0x4DDEA4`) çok daha geniş bir kümeyi yakalar (sohbet, ölüm, ganimet, bölge, pazar…).
