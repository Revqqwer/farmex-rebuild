# Damon — Legal Yol vs Paket Yolu: Tam Mekanik

Statik analiz (Damon_new.bin). [[damon_cekirdek_motor_20270101]] içinde bulunan ikiliğin
(her sınıf için iki saldırı işleyicisi) hangi ayarla seçildiği, legal yolun oyun istemcisini
nasıl kullandığı ve `0x46c524` fonksiyon-tablosu yamasıyla ilişkisi. Adresler VA.

## 1) Seçici bayrak ve ayar

- Ayar: **`rdUseLegalSkill`** (arayüzdeki radyo/onay kutusu), `0x40A3B4`'te okunur
  ("genel saldırı ayarlarını arayüzden okuma") ve bot-durum nesnesinde **`this+0x64`** alanına gider (alanı yazan komut: `0x40ac2a`).
- Dağıtıcı `0x40d63c`'de tek dallanma:

```
40d66c  cmp byte ptr [this+0x64], 0
40d670  je  0x40d8c8        ; == 0  → PAKET bloğu
        ...                 ; != 0  → LEGAL bloğu
```

| `this+0x64` | Yol | İşleyici bloğu |
|---|---|---|
| ≠ 0 | **Legal** (oyun fonksiyonu) | `0x40d676`–`0x40d8c8` |
| = 0 | **Paket** (ham soket) | `0x40d8c8`– |

Her iki blokta da aynı **sınıf adı string'i** karşılaştırması (Rogue/Priest/Warrior/Mage/Kurian)
yapılır; tek fark çağrılan işleyici kümesidir.

- Ek olarak `0x40AB70` legal/normal moda göre **ayrı mesafe ve hız** değerleri seçer:
  `txtLAtackDistance / txtLMobSelectDistance / txtLMobSelectSpeed / chLManuelAtackSpeed`
  (L = legal) vs `txtNAtackDistance / txtNMobSelectDistance / chNManuelAtackSpeed` (N = normal/paket).
  Yani iki mod için bağımsız zamanlama/mesafe ayarlanabiliyor.

## 2) Legal yol — oyun istemcisini sürme

Örnek: Mage legal işleyici `0x49c498` → skill cast köprüsü `0x49a6f8`.

- `[0x56f483]` global güvenlik/dur bayrağı (set ise atla) — hem `0x49c498` hem `0x49a6f8`'de.
- Oyun verisini süreç içinden okur: `45eb30` / `45eac8` / `45eca4` (`VirtualProtect` + doğrudan
  okuma), taban `[0x55e5e4]` ve ofset globalleri `[0x55e794]`, `[0x55e798]`, `[0x55e79c]`.
- Cast: `0x46632c` → `ecx = *(*[0x55e5e8] + [0x55e808])`, `call [0x55e64c]` (oyunun fonksiyonu).
- **Düzeltme:** ilk sürümdeki "`call [edx+0x130]` ile oyunun vtable'ı" ifadesi yanlıştı; o çağrılar
  botun kendi penceresindeki (`_frmMain`) denetimleri okur.
- Zamanlama kapısı: `GetTickCount - [0x55e598] >= [0x55e594]` (son vuruş / saldırı aralığı).
- SkillID **paket yoluyla aynı formül**: `imul classValue, 0x3e8` (×1000) `+ offset`
  (ör. `+0x28e`, `+0x276`) — bkz. [[damon_skill_id_kodlamasi_20270101]].
- Sonuçta oyunun **kendi skill-çalıştırma fonksiyonu** çağrılır; eylem gerçek istemci kodundan
  geçtiği için meşru oyuncu hareketi gibi görünür (tespiti zor).

## 3) Paket yolu — ham soket

Örnek: Mage paket işleyici `0x49c640`. Aynı skillID formülüyle `31 03` skill paketini kurar ve
gecikmeli gönderme kuyruğuna (`0xC7620`) bırakır; istemci kodunu atlar. Daha hızlı/garantili ama
sunucuya doğrudan paket gittiği için tespit edilebilir. Opcode ayrıntıları:
[[damon_paket_opcode_haritasi_20270101]].

## 4) `0x46c524` fonksiyon-tablosu yaması — ilişki

`0x46c524` **legal/paket seçiciyle doğrudan ilgili değildir**; genel bir **detour (yama) kurucusudur**:

```
args: [ebp+8]=orijinali saklama yuvası, [ebp+0xc]=oyundaki hedef adres, [ebp+0x10]=4 yeni bayt
- yuva boşsa: 45eb30 ile hedefteki orijinal 4 baytı oku, yuvaya sakla
- sonra _memcpy ile 4 yeni baytı hedefe yaz (fonksiyon-tablosu girdisini değiştir)
```

Yani oyunun bir fonksiyon-tablosu/işaretçi girdisini değiştirip eskisini geri-yükleme için saklar.
Kare-başı döngüden (`0x470671`) ve saldırı döngüsünden (`0x46fbf1`) çağrılır; botun istemciye
kanca takma (hook) altyapısıdır. **Legal yol bunu gerektirmez** — legal yol zaten oyunun
fonksiyonunu işaretçi üzerinden doğrudan çağırır. İkisi ayrı mekanizmalar:
biri istemciyi *sürer* (legal cast), diğeri istemci fonksiyon tablosunu *yamalar* (detour).

## Özet

| | Legal yol | Paket yolu |
|---|---|---|
| Seçici | `rdUseLegalSkill` ≠ 0 (`this+0x64`) | `rdUseLegalSkill` = 0 |
| Eylem | Oyunun skill fonksiyonunu çağırır | `31 03` paketini sokete yazar |
| Okuma | Oyun belleği (`[0x55e5e4]` + ofset globalleri) | (paket alanlarını doğrudan doldurur) |
| Ayarlar | `txtL…`, `chL…` (legal mesafe/hız) | `txtN…`, `chN…` (normal mesafe/hız) |
| Tespit (tahmin, sınanmadı) | Daha zor | Daha kolay |
| SkillID | `class×1000 + offset` (ortak formül) | `class×1000 + offset` (ortak formül) |

`0x46c524` her iki yoldan bağımsız, ayrı bir istemci-kanca (detour) aracıdır.
