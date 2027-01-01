# Damon — Oyun belleğine erişim

Statik analiz (`Damon_new.bin`). Adresler VA.

> Belgenin ilk sürümündeki "istemci nesne düzeni" ve "sabit istemci adresleri" bölümleri yanlıştı ve kaldırıldı:
> `[0x55e164]`, Damon'ın kendi ana penceresidir (`_frmMain`). `+0x748…` alanları ve `vtable+0x130` çağrıları
> botun arayüz denetimlerini okur.

## Okuma yardımcıları

| Fonksiyon | Yaptığı |
|---|---|
| `0x45eb30` | adres 0 değilse `VirtualProtect(adres,4,0x40)`, başarılıysa 4 baytı doğrudan okur |
| `0x45eac8` | aynı kalıp, 1 bayt |
| `0x45eca4` | aynı kalıp, float |

Oyun süreci içindeki okumalarda `ReadProcessMemory` kullanılmaz. Okunan sayfa RWX (`0x40`) olur. Başka oyun
süreçlerinden okuma `45ea88` / `45eaa8` ile yapılır (bağlantı kopması kolu).

## Oyunun cast fonksiyonu

`0x46632c` ve `0x466384`: `ecx = *(*[0x55e5e8] + [0x55e808])`, `call [0x55e64c]`.

## Taban ve ofset globalleri

`0x55e5e4`, `0x55e5e8`, `0x55e64c`, `0x55e7xx` statik dosyada sıfırdır. Hepsi `0x55e5a4` tabanlı profil
yapısının alanlarıdır ve denetim sunucusundan gelen profille dolar; yazım taban+ofset üzerinden olduğu için
mutlak adres araması yazanı bulmaz. Doldurucular `0x504744` ve `0x4ea91c`:
[Damon statik raporu](arsiv/FarmexBot_damon_statik_20261221.md) ve `farmex_rebuild/damon_profile.py`.

Canlı okunan bazı değerler: [birebir giriş gözlemi](arsiv/FarmexBot_birebir_giris_20261224.md).

## Sabitle yazılan globaller

| Global | Değer | Kullanım |
|---|---|---|
| `0x55e594`, `0x55e59c` | 650 | Mage atak aralığı (legal / paket), ms |
| `0x55e4c0` | 100 / 500 / 650 | Kurian legal kolunda atak aralığı, ms |
| `0x55e3a4` | 50 / 3000 | pot döngüsü aralığı, ms |
| `0x56f484` | 1200–3500 | son kullanılan skillin meşgul süresi, ms. Değer skille birlikte sabit seçilir, rastgele değildir |
| `0x55e4e8` | 640 | `GetAdaptersInfo` tampon boyutu |
| `0x5631f4` | 1644, 2851, 3852, 5843, 7175, 9176 | denetim sunucusundan gelen komutu işlerken (`0x501ad7`–`0x501b70`) yazılan kod; sunucunun 102–107 yanıt türlerine karşılık gelir; okuyan komut bulunmadı |
| `0x55e5b0` | `0x10097f` / `0x1009d4` | oyun türüne (`0x55e5ae` = 2 / 1) göre seçilir; yalnızca yazılıyor, okuyan komut bulunmadı |
