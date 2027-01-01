# FarmexBot Damon — Skill ID Kodlaması ve Sınıf Offset'leri

Skill paketleri sabit `31 03` opcode'uyla gönderilir (bkz. paket opcode haritası).
Gönderilen **skill ID** şöyle hesaplanır (statik olarak doğrulandı):

```
skillID = sinifDegeri × 1000 (0x3e8)  +  sabitOffset
```

- `sinifDegeri` çalışma anında bir global'den okunur (`0x4632e8` çağrısı; her skill için
  ayrı bir ayar/alan). Mutlak değeri statik olarak bilinemez (karakter sınıfına/tree'sine bağlı).
- `sabitOffset` fonksiyon başına gömülü sabittir (`imul edx, eax, 0x3e8` sonrası `add edx, 0xNNN`).
  Bu, Knight Online'ın skill numaralandırmasındaki "son üç hane"ye karşılık gelir.

Yani her sınıf için botun kullandığı offset kümesi aşağıdadır. Absolut ID = `(sınıf)×1000 + offset`.

## Sınıf başına kullanılan skill offset'leri

| Sınıf | Offset'ler (onluk) | Kaynak fonksiyon |
|---|---|---|
| **Mage** | 612, 724, 802, 826; kendine +802; üye çekme (TP) +004 | `0x9A6F8`, `0x9F39C`, `0x9F438` |
| **Priest** (paket yolu) | 12, 521, 529, 548, 580; hazırlıklı +004 | `0xD6928`, `0xD8DE4`/`0xD9124` |
| **Priest** (legal yol) | 12, 503, 530, 570, 629 | `0xD7B28` |
| **Rogue** | 002, 030, 645, 700, 705, 710, 715, 725, 730, 735, 760, 802 | `0xE03D8`, `0xE2474`, `0xE6A70`–`0xE7588` |
| **Warrior** | 002, 645, 705, 730 | `0x107DE8`, `0x109DA0`, `0x10AE90` |
| **Kurian** | 715, 755 | `0x72830` |
| **Okçu (Archer)** | 515 (3'lü ok), 555 (5'li ok) | `0xE4318`, `0xE4A10` |

"legal yol" = oyunun kendi cast fonksiyonunu çağırma; "paket yolu" = `31 03` paketini elle kurup
gönderme. İki yol aynı skill offset'lerini kullanır, yalnızca iletim biçimi farklıdır.

## İlgili yardımcılar

- `0x6570C` — oyunun skill tablosu arama fonksiyonuna köprü.
- `0x66384` — oyunun kendi cast fonksiyonunu çağırma (tam skill kimliğiyle).
- `0x652E0` — 36 skill'lik listeden etkin olan ilkini bulma.
- `0x6520C`/`0x65280` — skill bekleme (cooldown) süresinde mi.
- `0xFCBAC` — sınıfın 0–1000 arası skill soneklerini tarayıp tablo kurma.
- `0xFD054` — skill tablosundaki `+0xA8` alanını 100 yapma (cooldown sıfırlama etkisi).
