# Damon — Skill kimliği ve kullanılan sonekler

```
skill ID = sınıf kodu × 1000 + sonek
```

Sınıf kodu oyundan okunur (`0x4632e8`; örnek: 208). Sonek koda gömülüdür: `imul …, 0x3e8` ardından `add …, sonek`,
legal kolda `0x46632c`'ye verilen argüman. Dark Pursuer: `208 × 1000 + 570 = 208570`.

## Destek fonksiyonlarındaki sonekler

Tablo bütün sınıf fonksiyonlarının taranmasıyla çıkarıldı (RVA). Atak skilleri burada yoktur; adları ve
koşullarıyla [skill tablosundadır](damon_skill_tablosu.md).

| Sınıf | Fonksiyon | Sonekler |
|---|---|---|
| Mage (iki kol ortak) | `0x9A6F8` | 506, 524, 548, 573, 606, 612, 624, 630, 648, 654, 673, 706, 724, 748, 773, 802, 815, 826 |
| Mage, üye çekme | `0x9F438`, `0x9A190`, `0x9A02C` | 4 |
| Priest, destek (iki kol aynı) | `0xD6928`, `0xD7B28` | 4, 12, 20, 503, 512, 521, 529, 530, 539, 548, 570, 575, 580, 629, 729 |
| Priest, cure | `0xD6690` | 525, 535 |
| Priest, sohbet isteği | `0xD4890` | 4, 525, 535, 654 |
| Rogue, destek (iki kol aynı) | `0xE03D8`, `0xE2474` | 2, 10, 30, 645, 700, 710, 715, 725, 730, 735, 760, 802 |
| Rogue, Minor Healing | `0xDFEB0`, `0xE73CC` | 705 |
| Rogue, zehir/hastalık | `0xDFF28` | 736, 748 |
| Okçu, 3'lü / 5'li ok | `0xE4318`, `0xE4A10` | 515 / 555 |
| Warrior, destek (iki kol aynı) | `0x107DE8`, `0x109DA0` | 2, 7, 705, 710, 720, 730, 731, 740, 750, 755, 770, 780, 781 |
| Warrior, Provoke | `0x10A770`, `0x10AE90` | 645, 725, 735, 760, 775 |
| Kurian, legal kol | `0x72830` | 7, 580, 710, 715, 730, 740, 755, 808 |

Bir sonekin listede olması kodda geçtiğini gösterir; hangi ayarda kullanıldığı için skill tablosuna bakın.

## Yardımcılar

| RVA | İş |
|---|---|
| `0x6570C` | oyunun skill tablosunda arama |
| `0x6632C` / `0x66384` | oyunun cast fonksiyonu (sınıf+sonek / tam kimlik) |
| `0x652E0` | 36 skillik listeden etkin olan ilkini bulma |
| `0x6520C`, `0x65280` | skill beklemede mi |
| `0xFCBAC` | sınıf kodu × 1000 + 0–1000 aralığında var olan skilleri toplama |
| `0xFD054` | skill kaydının `+0xA8` alanını 100 yapma |
