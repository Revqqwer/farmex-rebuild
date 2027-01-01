# Damon — Legal kol ve paket kolu

Statik analiz (`Damon_new.bin`). Adresler aksi yazmadıkça VA. Arayüzdeki adlar: "Legal" ve "Skilleri Normal Kullan".

## 1) Seçici

`rdUseLegalSkill`, `0x40A3B4`'te arayüzden okunur ve `0x40AB70` içinde `this+0x64`'e (`0x56F48C`) yazılır
(`0x40ac2a`). `0x40d63c` buna göre dallanır:

```
40d66c  cmp byte ptr [this+0x64], 0
40d670  je  0x40d8c8        ; 0 → paket kolu, değilse legal kol
```

`0x40AB70` ayrıca iki kol için ayrı mesafe ve hız ayarı seçer: `txtL…` / `chL…` (legal) ve `txtN…` / `chN…` (normal).

## 2) Legal kol

- Örnek (Rogue): `0x4e2198` → `0x4e14b8` → `0x4e0dec` → `0x46632c`.
- Cast: `ecx = *(*[0x55e5e8] + [0x55e808])`, `call [0x55e64c]`. Oyunun kendi cast fonksiyonudur; animasyonu o oynatır.
- Mage için `0x49c498`: destek skilleri `0x49a6f8`, TP `0x49a190` / `0x49a02c`, sonra R/W/S komboları `0x49be88`.

## 3) Paket kolu

- Örnek (Mage) `0x49c640`: aynı destek ve TP fonksiyonları, temel vuruş `0x40db4c`, büyü seçimi `0x49c80c`.
- Skill paketleri kurulup gecikmeli kuyruğa (`0x4C7620`) konur; oyunun cast fonksiyonu çağrılmaz.
- Destek fonksiyonu `0x49a6f8` ortaktır: sonunda `0x56f48c`'ye bakıp ya cast fonksiyonunu çağırır ya paket kurar.

Paketler: [damon_paket_opcode_haritasi_20270101](damon_paket_opcode_haritasi_20270101.md).

## 4) Ortak parçalar

- **Skill kimliği:** `sınıf kodu × 1000 + sonek` ([damon_skill_id_kodlamasi_20270101](damon_skill_id_kodlamasi_20270101.md)).
- **Skill meşgul bayrağı:** cast sonrası `0x56f483 = 1`, `0x56f484` = skill süresi, `0x56f488` = başlangıç. Süre
  dolunca ana döngü bayrağı siler; bayrak açıkken iki kol da yeni skill başlatmaz.
- **Atak aralığı (Mage):** legal `[0x55e598]/[0x55e594]`, paket `[0x55e5a0]/[0x55e59c]`; destek skillinden sonra 650 ms.
- **Oyun verisi:** `45eb30` / `45eac8` / `45eca4` ([damon_oyun_bellek_haritasi_20270101](damon_oyun_bellek_haritasi_20270101.md)).

## 5) `0x46c524` ile ilişkisi

`0x46c524(saklama yuvası, hedef adres, yeni değer)`: yuva boşsa hedefteki 4 baytı saklar, sonra yeni değeri yazar.
Oyunun vtable girdilerini değiştiren kanca kurucusudur; kol seçimiyle ilgisi yoktur.

| Çağıran | Yazılan |
|---|---|
| `0x412daf` | `0x470118` (ana döngü) |
| `0x470671`, `0x46fbf1` | `0x46f8a0` (yalnız özgün fonksiyonu çağıran geçiş; bkz. [damon_cekirdek_motor_20270101](damon_cekirdek_motor_20270101.md) §1) |

## Özet

| | Legal kol | Paket kolu |
|---|---|---|
| `rdUseLegalSkill` | ≠ 0 | 0 |
| Eylem | oyunun cast fonksiyonu | `31 xx` paketleri kuyruğa |
| Ayarlar | `txtL…`, `chL…` | `txtN…`, `chN…` |
| Skill kimliği | ortak formül | ortak formül |
