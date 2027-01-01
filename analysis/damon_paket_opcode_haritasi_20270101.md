# Damon — Gönderilen paketler

Botun oyun sunucusuna gönderdiği paketler. Opcode baytları fonksiyonların içindeki şablonlardan ve "pakete alan
ekleme" çağrılarından okundu; canlı trafikle karşılaştırılmadı. Adresler RVA. Baytlar, `0xC7620` kuyruğuna verilen
ham gövdedir; kuyruk süresi gelince `0xC78B0` → `0x65694` ile oyunun gönderme fonksiyonuna gider.

## `00` — bağlantıyı kesme

| RVA | Paket ve işlev |
|---|---|
| `0xC7D1C` | `00`, 1 bayt |

## `08` — temel vuruş

| RVA | Paket ve işlev |
|---|---|
| `0xDB4C` | `08 01 01`, mesafe ve süre uygunsa |

## `10` — sohbet

| RVA | Paket ve işlev |
|---|---|
| `0xC9A84` | `10 <kanal> <uzunluk> <metin>` |
| `0xCA268` | `10 02`, seçilen kişiye PM |

## `12` — yeniden doğma

| RVA | Paket ve işlev |
|---|---|
| `0xC8C58` | `12 01` |

## `20` — NPC ile konuşma

| RVA | Paket ve işlev |
|---|---|
| `0xC8E8C` | `20 01`, 10 bayt |

## `21` — NPC alış/satış

| RVA | Paket ve işlev |
|---|---|
| `0xC94B4` | `21 01`, NPC'den alış |
| `0xC9068` | `21 02`, NPC'ye satış |
| `0xFDD64` | `21 01`, upgrade modunda alış (20 bayt) |

## `24 / 26` — loot

| RVA | Paket ve işlev |
|---|---|
| `0x1506C` | `24` + kutu kimliği |
| `0x150B8` | `26`, kutudan eşya alma (11 bayt) |

## `27` — kamp değiştirme

| RVA | Paket ve işlev |
|---|---|
| `0xC8550` | `27 04` |

## `2F` — parti

| RVA | Paket ve işlev |
|---|---|
| `0xCA680` | `2F 02 01`, daveti kabul |
| `0xCA6C4` | `2F 02 00`, daveti ret |
| `0xCA5A4` | `2F 03 <uzunluk> <ad>`, davet etme (iki paket) |

## `31` — skill

Alt opcode'lar: `01` hazırlık, `02` uçuş, `03` vuruş, `04` bitiş, `06` iptal (adlar sıradan çıkarımdır). `·` ayrı kolları ayırır.

| RVA | Alt opcode | İşlev |
|---|---|---|
| `0x10AA20` | 03 · 01+03 | Warrior skill paketleri |
| `0x10AD3C` | 03 | Warrior tek adım skill paketi |
| `0x10AE90` | 01+03 | Warrior sınıf+645 skill paketi (0,5 sn) |
| `0x9E30C` | 03 | Mage skill paketi: tek hedef, tek adım |
| `0x9E414` | 01+02+03+04 | Mage skill paketi: hazırlık ve vuruş, uçan büyü biçimi |
| `0x9E804` | 01+03 | Mage skill paketi: hazırlık ve vuruş |
| `0x9EC38` | 01+02+03+04 | Mage skill paketi: hazırlık ve vuruş, alan büyüsü biçimi |
| `0x9EF74` | 01+03 | Mage skill paketi: hazırlık ve vuruş |
| `0x9F1A0` | 01+03 | Mage skill paketi: hazırlık ve vuruş |
| `0x9F39C` | 03 | Mage kendine skill paketi (sınıf+802) |
| `0x9F438` | 01+03 | Mage: üye çekme (TP) skill paketi (sınıf+004, 1,5 sn) |
| `0xC7E3C` | 01+03 | Button42 düğmesinin sabit skill paketleri |
| `0xC81A0` | 03+06 | maden modunda skill kullanma ve iptal paketi |
| `0xC8298` | 06 | etkin skilli iptal paketi |
| `0xC831C` | 03 | dönüşüm döngüsündeki sabit skill paketi |
| `0xC83F4` | 03 | kendine skill paketi |
| `0xC847C` | 03 | sınıf+001 skill paketi, hedefe |
| `0xC8C94` | 01+03 | rotadaki Gate Skill: Mage/Priest sınıf+700, 1,5 sn |
| `0xD8960` | 03 | Priest skill paketi: tek adım |
| `0xD8A24` | 01+03 | Priest skill paketi: hazırlık ve vuruş |
| `0xD8DE4` | 01+03 | Priest hazırlıklı skill paketi, partiye veya kişiye |
| `0xD8FE0` | 01+03 | Priest hazırlıklı skill paketi (1,5 sn) |
| `0xD9124` | 01+03 | Priest sınıf+004 skill paketi (1,5 sn) |
| `0xE4318` | 01+02+3×03+04 | okçu 3lü ok paketi (sınıf+515): hazırlık ve 3 vuruş |
| `0xE4714` | 01+02+3×03+04 | okçu 3lü ok paketi, başka hedefe |
| `0xE4A10` | 01+02+5×03+04 | okçu 5li ok paketi (sınıf+555): hazırlık ve 5 vuruş |
| `0xE4F4C` | 01+02+5×03+04 | okçu 5li ok paketi, başka hedefe |
| `0xE5348` | 03 · 01+02+03+04 | okçu skill paketi; 552 ve 575 için tek `31 03` |
| `0xE5690` | 01+02+03+04 | okçu tek ok paketi |
| `0xE59D4` | 01+03 | hançer skill paketleri (610, 630, 650, 656, 685…) |
| `0xE6A70` | 03 | Rogue sınıf+002 skill paketi |
| `0xE6B08` | 01+03 | Swift paketi (sınıf+010, 1,5 sn) |
| `0xE6C08` | 03 | Rogue sınıf+725 skill paketi |
| `0xE6CA4` | 03 | Rogue sınıf+710 skill paketi |
| `0xE6D40` | 03 | Rogue sınıf+730 skill paketi |
| `0xE6DDC` | 03 | Rogue sınıf+760 skill paketi |
| `0xE6E78` | 01+03 | Rogue sınıf+715 skill paketi (1,5 sn) |
| `0xE6F70` | 01+03 | Rogue sınıf+735 skill paketi (2 sn) |
| `0xE7068` | 01+03 | Rogue sınıf+700 skill paketi (1,5 sn) |
| `0xE716C` | 01+03 | Rogue sınıf+645 skill paketi (3 sn) |
| `0xE7264` | 01+03 | Light Feet paketi (sınıf+030, 1,7 sn) |
| `0xE73CC` | 03 | Minor Healing paketi (sınıf+705) |
| `0xE7468` | 01+03 | zehir/hastalık giderme paketi (1,2 sn) |
| `0xE7588` | 01+03 | Rogue sınıf+802 skill paketi (1 sn) |

## `33 / 4B` — kapı

| RVA | Paket ve işlev |
|---|---|
| `0xF926C` | `33` Gate Open, `4B` Gate; rota yorumlayıcısı, 5 bayt |

## `35` — PM hedefi

| RVA | Paket ve işlev |
|---|---|
| `0xCA130` | `35 01 <uzunluk> <ad>` |

## `3B` — onarım

| RVA | Paket ve işlev |
|---|---|
| `0xC8EEC` | `3B 01`, giyili eşya |
| `0xC8F88` | `3B 02`, çantadaki eşya |

## `3C` — klan

| RVA | Paket ve işlev |
|---|---|
| `0xCA708` | `3C 11`, klan daveti yanıtı |

## `3F` — eşya silme

| RVA | Paket ve işlev |
|---|---|
| `0x65C70` | `3F 02` |

## `48` — /Town

| RVA | Paket ve işlev |
|---|---|
| `0xC8514` | `48 00` |

## `55` — NPC iletişim kutusu

| RVA | Paket ve işlev |
|---|---|
| `0xC7FF4` | `55 00/01 10 "31511_Pitman.lua"`, kırma (önce `64 07`) |
| `0xCA8C0` | `55 00 0F "160…"`, eşya kırma (önce `64 07`) |
| `0x5B44C` | `55 00 …`, FT / UTC / JR katılımı |
| `0xF6E78` | `55 [seçim] 12 "3150x_yEnchant.lua"`, 21 bayt, anvil/kapı NPC'si |
| `0xF926C` | `55 00 10 "70…"`, Delos Gate |

## `5B` — upgrade

| RVA | Paket ve işlev |
|---|---|
| `0xFDCA0` | `5B 02 01`, 57 bayt |

## `5F` — etkinlik / Monster Stone

| RVA | Paket ve işlev |
|---|---|
| `0xC7D58` | `5F 08 18 00`, Chaos |
| `0xC7D94` | `5F 08 02 00` / `5F 08 01 00`, BDW (ırka göre) |
| `0xCA7B8` | `5F 0B`, Monster Stone → EXP |
| `0xCA810` | `5F 06`, Monster Stone kullanma |

## `64` — görev

| RVA | Paket ve işlev |
|---|---|
| `0xDB504` | `64 07` + iki kez `55 00`, görev alma |
| `0xDB92C` | `64 06`, görev alma; `0xDB504` NPC üzerinden alamayınca çağırıyor |
| `0xDBA94` | `64 05`, seçili görevi bırakma |
| `0xDBC04` | `64 07` + `55 00`, görev teslimi |

## `68` — pazar

| RVA | Paket ve işlev |
|---|---|
| `0x21630` | `68 02` / `68 27` kapatma, `68 01` açma; satış pazarı |
| `0x227FC` | `68 02` / `68 27` kapatma; alım pazarı |
| `0x20FA0` | `68 21` + `68 22`, alım listesi |
| `0x211E0` | `68 03`, eşya ekleme (liste sırası) |
| `0x213DC` | `68 03`, eşya ekleme (çanta sırası) |
| `0xC011C` | `68 08` / `68 27` |
| `0xC0170` | `68 11` / `68 51`, başka oyuncunun pazarını açma |

## `6A` — alış sonrası

| RVA | Paket ve işlev |
|---|---|
| `0xC902C` | `6A 02`, upgrade modunda `21 01`'den hemen sonra |

## `75` — savaş daveti

| RVA | Paket ve işlev |
|---|---|
| `0xCA77C` | `75 04`, ret |

## `76` — pet

| RVA | Paket ve işlev |
|---|---|
| `0xC7EF4` | `76 01 05 xx`, davranış kipi (3 / 4 / 8) |

## `86` — kazı

| RVA | Paket ve işlev |
|---|---|
| `0xC7F7C` | `86 01` başlat / `86 03` durdur |

## `97` — Genie

| RVA | Paket ve işlev |
|---|---|
| `0xCA3D4` | `97 01 04` başlat / `97 01 05` durdur |
| `0xCA498` | `97 01 01`, Spirit of Genie kullanma (7 bayt) |

## `99` — başarım

| RVA | Paket ve işlev |
|---|---|
| `0xCA868` | `99 02`, ödül alma |

## `B7` — etkinlik

| RVA | Paket ve işlev |
|---|---|
| `0xC7DF8` | `B7 07 01`, Knight Royale |

## Giden paketleri inceleyen fonksiyon

`0xE9394` oyunun kendi gönderdiği paketlere bakar (hareket, bölge geçişi, rota kaydı, Genie). İçinde `06`, `08` ve
`31` ile başlayan dört gönderim daha var; bunlar ölü kodda ve çalışmıyor
([ayrıntı](damon_fonksiyon_ayrintilari_20270101.md)).

## Gelen paketler

- Oyun içi işleyici `0xDDEA4`: [damon_gelen_paket_isleyici_20270101](damon_gelen_paket_isleyici_20270101.md).
- Giriş ekranı işleyicisi `0xDEF10`: `2B` paketinin 2. ofsetinden 3 bayt alır, `C0 01`'i captcha alt sistemine
  (`0x25F20`) verir, diğerlerini oyuna geçirir. Captcha alt sistemi incelenmedi; eksik.
