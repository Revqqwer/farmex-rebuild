# Damon — Maden (Mining) Modu Derin Analizi

> Adres notu: büyük harfli `0x1E8F0` biçimindeki katalog adresleri **RVA**'dır (VA = RVA + 0x400000).

Statik analiz (Damon_new.bin). Kare-başı ana döngünün mod dağıtıcısından çağrılan maden modu
(`0x47c36c`) iç döngüsü. Omurga için bkz. [[damon_cekirdek_motor_20270101]]. Adresler VA.

## Ana döngü — `0x47c36c` (sıra)

1. `4c8c58` ölünce yeniden doğma paketi (12 01).
2. `47bef4` yürürken hız skilli (sprint).
3. `4f1dc4` rota yürütme (kaçış, tedarik mesajı, slota dönüş).
4. **`47b18c` maden kontrolleri** (alet/çanta/dayanıklılık kapıları — aşağıda).
5. **`47a8e0` cevher kırma kolu** (Miner NPC'ye gidip cevheri kırdırma — aşağıda).
6. `463f24` kazma durumu; `4646cc` çantada gerekli eşya var mı.
7. **`4c81a0` maden skilli (31 03, skill 500010) + iptal (31 06)**.
8. `464220`/`464308` yuva eşya kimliği/dayanıklılığı; `46483c` çanta dolu mu.
9. `468418` oyun köprüsü: kazma durumu; **`4c7f7c` 86 01/03 kazı paketi**.
10. `462e18`/`462e38` bölge no → ad (Moradon, Luferson, EMC…); `463328`/`463354` kendi X/Y.
11. Arayüz (düğme) metni güncelleme.

## Kazı paketi — `0x4c7f7c` (opcode 86)

- Paket opcode word'ü global `[0x54f3af]`'ten alınır (2 bayt).
- Param `[ebp+0xc]`:
  - `== 1` → kazma durumu (463f24) **kazmıyorsa**, 2 baytlık **`86 01`** (kazmaya başla) paketini
    gecikmeli kuyruğa (`4c7620`) bırak.
  - `== 0` → kazma durumu **== 1 ise**, paketin 2. baytını `3` yapıp (**`86 03`**) gönder.
- Yani `86 01` = kazmayı başlat, `86 03` = durum/bitiş. Uzunluk 2, gecikmeli gönderim.

## Maden skilli — `0x4c81a0` (skill 500010)

- Skill kimliği **`0x7a50a` = 500010** (`mov [ebp-0x2c], 0x7a50a`).
- Sabit `31 03` skill-paket şablonu `0x54f3cc`'ten (7 dword + word) ve `0x54f3ea`'dan kopyalanır;
  içine kendi karakter kimliği (`4633cc`) ve skill 500010 `_memcpy` ile gömülür.
- Kazma bittiğinde skill iptal paketi (`31 06`, `0xC8298`) gönderilir.

## Maden kontrolleri — `0x47b18c`

- VIP depo / banka penceresi açık mı.
- Yuva eşya adı/kimlik/dayanıklılık okuma → dayanıklılık bitince **`4780b4` yedek kazma arama**
  → **`465f00` otomatik kuşanma/değiştirme** (alet aşınınca yenisini tak).
- `4633cc` kendi kimliği → **`466384` oyunun kendi cast fonksiyonunu çağırma** (legal tarz).
- **Çanta dolu mu (`46483c`) → `404278` alarm çal + `40ae2c` botu durdur** (ayara göre).
- `4782e0` çantadaki cevher sayısı; `47854c` kırma kolunu başlat; `465a94` oyun içi bilgi kutusu.

## Cevher kırma kolu — `0x47a8e0`

- Bölge tespiti (Moradon / Luferson / EMC / Mine).
- **`47a4f8` Miner NPC bulma** + **`4666a4` ada göre NPC arama (80 birim içinde)** ([Miner]).
- `4612c4` uzaklık ölçme; `4663bc` /Town; `465430` koordinata yürüme.
- Miner NPC'ye yürüyüp çantadaki cevheri kırdırır (ham cevher → kullanılır eşya); `4782e0` sayım.

## Ayarlar (INI + arayüz)

`0x4F84C` INI yaz/oku, `0x76E6C` 31 maden ayarını arayüzden okur. Başlıca seçenekler:

| Ayar | Anlamı |
|---|---|
| `rdMiningStartKord` | başlangıç koordinat kipi |
| `chMiningChangeMattock` | alet aşınınca otomatik değiştir |
| Mattock / Golden Mattock / **Magic Hammer** | kullanılan kazma aleti türü |
| `chMiningUseMagicHammer` / `chMiningMHBotStop` | Magic Hammer kullan / bitince botu durdur |
| `chMiningAutoBank` / `chMiningAutoSell` | cevheri otomatik bankala / sat |
| `chMiningVipStorage` | VIP depoya koy |
| `chOreFullAlarm` | çanta dolunca alarm |
| `chGoCrash` / `chGoCrashWait` / `txtGoCrashWait` | kırma NPC'sine git + bekleme süresi |
| `chPitmanFollow` | madenci (Pitman) takibi |
| `chMiningGoRPR` | ölünce RPR'a dönüş |
| `rdUseSprint` | koşu (hız skilli) |
| `chOreCrashWS` / `txtOreCrashSpeed` | tek cevher kırma hız (Mysterious gold mine / Mysterious Ore) |
| Dönüş rotası | Mine / EMC / Luferson / Moradon |

## Özet

Maden modu: sprint ile rotada ilerle → kazma aletini (Mattock/Golden Mattock/Magic Hammer)
dayanıklılık bitince otomatik değiştir → skill 500010 (`31 03`) + `86 01` kazı paketiyle kaz →
çanta dolunca Miner NPC'ye gidip cevheri kır (`47a8e0`) veya bankala/sat/VIP-depola, ya da alarm
verip dur. Zamanlama GetTickCount kapılarıyla; hedef NPC arama ada ve mesafeye (80 birim) göre.
