# Damon — Legal Yol vs Paket Yolu: Tam Mekanik

Statik analiz (Damon_new.bin). [[damon_cekirdek_motor_20270101]] içinde bulunan ikiliğin
(her sınıf için iki saldırı işleyicisi) hangi ayarla seçildiği, legal yolun oyun istemcisini
nasıl kullandığı ve `0x46c524` fonksiyon-tablosu yamasıyla ilişkisi. Adresler VA.

## 1) Seçici bayrak ve ayar

- Ayar: **`rdUseLegalSkill`** (arayüzdeki radyo/onay kutusu), `0x4A3B4`'te okunur
  ("genel saldırı ayarlarını arayüzden okuma") ve bot-durum nesnesinde **`this+0x64`**'e yazılır.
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

- Ek olarak `0x4AB70` legal/normal moda göre **ayrı mesafe ve hız** değerleri seçer:
  `txtLAtackDistance / txtLMobSelectDistance / txtLMobSelectSpeed / chLManuelAtackSpeed`
  (L = legal) vs `txtNAtackDistance / txtNMobSelectDistance / chNManuelAtackSpeed` (N = normal/paket).
  Yani iki mod için bağımsız zamanlama/mesafe ayarlanabiliyor.

## 2) Legal yol — oyun istemcisini sürme

Örnek: Mage legal işleyici `0x49c498` → skill cast köprüsü `0x49a6f8`.

- `[0x56f483]` global güvenlik/dur bayrağı (set ise atla) — hem `0x49c498` hem `0x49a6f8`'de.
- Oyunun **varlık yapısını süreç belleğinden** okur:
  - `[0x55e5e4]` / `[0x55e164]` = oyun istemcisinin nesne baz işaretçileri (oyundan bir kez alınır).
  - `45eb30` (4 bayt oku) / `45eac8` (1 bayt) / `45eca4` (float) köprüleriyle, baz + sabit ofsetler
    (`[0x55e794]`, `[0x55e798]`, `[0x55e79c]` …) üzerinden HP/konum/durum alanları okunur.
  - `call dword ptr [edx+0x130]` — oyunun **kendi C++ vtable'ı** üzerinden sanal metot çağrıları
    (alt nesneler `+0xb28`, `+0x748`, `+0x754`): bot, istemcinin sınıf düzenini biliyor.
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
fonksiyonlarını/vtable'ını çözülmüş işaretçiler üzerinden doğrudan çağırır. İkisi ayrı mekanizmalar:
biri istemciyi *sürer* (legal cast), diğeri istemci fonksiyon tablosunu *yamalar* (detour).

## Özet

| | Legal yol | Paket yolu |
|---|---|---|
| Seçici | `rdUseLegalSkill` ≠ 0 (`this+0x64`) | `rdUseLegalSkill` = 0 |
| Eylem | Oyunun skill fonksiyonunu çağırır | `31 03` paketini sokete yazar |
| Okuma | Oyun belleği + vtable (`[0x55e164/5e5e4]` + ofsetler) | (paket alanlarını doğrudan doldurur) |
| Ayarlar | `txtL…`, `chL…` (legal mesafe/hız) | `txtN…`, `chN…` (normal mesafe/hız) |
| Tespit | Zor (gerçek istemci eylemi) | Kolay (ham paket) |
| SkillID | `class×1000 + offset` (ortak formül) | `class×1000 + offset` (ortak formül) |

`0x46c524` her iki yoldan bağımsız, ayrı bir istemci-kanca (detour) aracıdır.
