# Damon — Çekirdek motor

Statik analiz (`Damon_new.bin`, 2.064.896 B). Adresler VA (RVA + `0x400000`). Çağrılar, karşılaştırmalar
ve sıralar komut düzeyinde okundu; fonksiyon adları katalog etiketidir. Captcha zinciri incelenmedi; eksik.

## Omurga

```
0x470118  ana döngü (oyunun fonksiyon tablosuna kancayla konur)
   └─ 0x46fa0c  normal saldırı döngüsü
         ├─ 0x40d308  hedef seçimi
         ├─ 0x40e3ac  hareket
         └─ 0x40d63c  sınıfa göre saldırı dağıtımı
```

`0x470118`'in doğrudan çağıranı yoktur. Karakter seçim ekranı kancası onu `0x412D9F`–`0x412DAF`'ta
`[0x55e980]` girdisine `0x46c524` ile yazar; eski değer `[0x55e990]`'da saklanır ve döngü sonunda çağrılır.

## 1) Ana döngü — `0x470118`

1. `46f9a8` denetim bağlantısı ve ilk karşılama; `46f8c4` bot penceresini kurma.
2. `46f958` CPU tasarrufu beklemesi ve bütünlük denetimi; `408bf8` istatistikleri 200 ms'de bir güncelleme.
3. `4634b4` sunucuya bağlı mı; değilse `45a4ac` kopma kolu.
4. Yeniden giriş bayrağı `0x56f70c` açıksa silinir, `0x56f721` kurulur ve 5 sn sonra giriş sonrası işler
   başlar: `45aaec` PM/sohbet, `4f27bc` "Relog" rotası, `40ae2c` botu başlatma.
5. `4653f4` Wall Hack bayrağı; `4fce4c` skill beklemesi kaldırma kaydı.
6. `46ff34` captcha zinciri; incelenmedi.
7. `4597ac` bekleyen eşya kullanımları; `4c78b0` süresi gelen paketleri gönderme.
8. `50701c` VIP depo, `47168c` normal banka, `4f50b0` işaretli eşyaları silme.
9. `45b44c` etkinliklere katılma; `459ad4` koruma denetimleri (yalnız bot açıkken).
10. Skill meşgul bayrağı `0x56f483`, `0x56f488`'den beri `0x56f484` ms geçtiyse silinir.
11. Denetim bağlantısı kontrolü (aşağıda).
12. Mod dağıtımı, `[0x56f44c]` değerine göre:

| Değer | Fonksiyon | Mod |
|---|---|---|
| 0 | `0x46fa0c` | Normal saldırı |
| 2 | `0x47c36c` | Maden |
| 3 | `0x4fee20` | Upgrade / çanta doldurma |
| 4 | `0x46fdb0` | Pazar (flood, pazar tarayıcı, satış/alım) |
| 5 | `0x471e7c` | Eşya kırma |

### Denetim bağlantısı kontrolü

Rastgele aralıklarla (`4688ec`) `0x46f7f8` çağrılır. Bu fonksiyon son sunucu zamanına (`0x563354`) bakar:
bağlantı bayrağı `0x563218` açıksa sınır 30 dakika, kapalıysa 5 dakikadır. Sonuç olumsuzsa `0x470671` ve
`0x46fbf1`, oyunun tablo girdisine `0x46f8a0`'ı yazar. Bu kısa fonksiyon yalnız oyunun özgün fonksiyonunu
çağırır; yani botun ana döngüsü devreden çıkar.

## 2) Normal saldırı döngüsü — `0x46fa0c`

1. `417344` loot; bot kapalıysa buradan sonrası çalışmaz.
2. Karakter ölüyse `4f1c54` bekleme ve yeniden doğma; "Return" rotası (`4f27bc`).
3. `4f1dc4` rota yürütme; `4f3ea0` tedarik denetimi; `46df34` yabancı/düşman oyuncu tepkisi.
4. `4c6ca8` / `4c6af4` Monster Stone.
5. `4cb8c4` parti üyelerini okuma; `45ab98` Genie; `40f360` dönüşüm; `40fd0c` pet.
6. `459934` stat/skill puanı (500 ms); `40f2f0` pot; `40f548` DC/EXP Flash (2 sn); `40f62c` scroll/iksir (2 sn).
7. `40d308` hedef → `40e3ac` hareket → `40d63c` saldırı. Monster Stone bölgelerinde (`0x51`–`0x53`) hedefi
   `4c6a94` yeniler.

Flood (`45dc58`) ve pazar tarayıcı (`4c057c`) bu döngüde değil, pazar modundadır.

## 3) Hedef seçimi — `0x40d308`

`this` = `0x56f428`.

| Ofset | Anlamı |
|---|---|
| `+0x38` | saldırı açık (0 ise çıkar) |
| `+0x84` | 0 değilse çıkar |
| `+0x30` | hedef kipi |
| `+0x118` | hedef aktör işaretçisi |
| `+0x11c` | hedef kimliği |
| `+0x128` | hedef var bayrağı |

| Kip | Seçenek | Davranış |
|---|---|---|
| 1 | Manuel | oyunda seçili hedef (`4633ac`), `4659b0` ile saldırılabilirlik |
| 2 / 3 | İsme/ID'ye göre / otomatik | `40ba68` bırakma denetimi, `+0x68` ms bekleme, `40bc20` en yakın uygun mob |
| 4 | Başkana göre | parti ≥ 2 ise `[0x576ab2]` kimlikli liderin hedefi |
| 5 | Oto Z | `4658b0` ile oyunun en yakın düşman seçimi, sonra seçili hedef |

## 4) Saldırı dağıtımı — `0x40d63c`

Sınıf adı (`4634e4`) karşılaştırılır. `+0x64` (`rdUseLegalSkill`) hangi kolun çalışacağını belirler:

| Sınıf | Legal kol (`≠ 0`) | Paket kolu (`= 0`) |
|---|---|---|
| Rogue | `0x4e2198` | `0x4e4098` |
| Priest | `0x4d7800` | `0x4d765c` |
| Warrior | `0x5094c0` | `0x509268` |
| Mage | `0x49c498` | `0x49c640` |
| Kurian | `0x472620` | `0x47254c` (yalnız temel vuruş) |

Legal kol oyunun cast fonksiyonunu çağırır; paket kolu `31 xx` paketlerini kuyruğa koyar. Ayrıntı:
[damon_legal_paket_mekanigi_20270101](damon_legal_paket_mekanigi_20270101.md). Temel vuruş `0x40db4c`, paketi `08 01`.

İlgili: [damon_paket_opcode_haritasi_20270101](damon_paket_opcode_haritasi_20270101.md), [damon_skill_id_kodlamasi_20270101](damon_skill_id_kodlamasi_20270101.md),
[damon_rota_ve_formlar_20270101](damon_rota_ve_formlar_20270101.md).
