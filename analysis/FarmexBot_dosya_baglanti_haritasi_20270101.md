# FarmexBot — Dosya Bağlantı Haritası

Kurulum klasöründeki tüm dosyalar ve aralarındaki bağlar. Statik analiz; hiçbir şey çalıştırılmadı.
Captcha zinciri incelenmedi; eksik.

## Dosyalar

| Dosya | Ne | Durum |
|---|---|---|
| `FarmexUS_ST_Loader.exe` = `Loader.exe` | Lisans giriş arayüzü + modül yükleyici | bayt bayt aynı, tam çözüldü |
| `Data/Stephan.slv` | Güncelleyici; Salvatore'yi çözer (loader yükler) | çözülmüş kopya incelendi |
| `Data/Salvatore.slv` | Damon/Richard'ı çözüp oyuna yükleyen modül | çözülmüş kopya incelendi |
| `Data/Damon.slv` | Bot motoru (oyun içi otomasyon) | çözülmüş kopya incelendi; captcha eksik |
| `Data/Richard.slv` | Bot motoru — **Damon ile birebir aynı PE** | çözülmüş, `sha e6f783da…` |
| `Settings.ini` | Tüm yapılandırma | tam haritalandı (değerler gizli) |
| `PathHistory.txt` | Bulunan KO kurulum yolları | düz metin, iki yol |

`Data/*` iki kez bulunur (kök ve `FarmexBot/` alt klasörü): Salvatore/Stephan iki kopyada
aynı, Damon/Richard `.slv` halleri farklı (nonce ve anahtar her üretimde değişir). Çözülmüş Damon ve Richard aynı PE'dir;
ikinci kurulumun `.slv` dosyalarının çözülmüş hali incelenmedi.

## Aşamalı şifre çözme zinciri (her `.slv` bir sonrakini açar)

Her `.slv`: `FMX1`(4) + nonce(12) + GCM tag(16) + ciphertext. AES-256-GCM, AAD her modül için ayrı
(`FARMEX-<AD>-1`). Çözme anahtarı o aşamanın **sunucu giriş cevabından** gelen 32 bayttır —
yani dosyalar ancak canlı oturumla açılır.

```
Kullanıcı ID+PW
  └─ Loader → kontrol sunucusu 185.106.209.68:19000  (tip 7 lisans girişi, AES-GCM+RSA)
       └─ cevap: durum 12 + 32 baytlık anahtar (AAD FARMEX-LOADER-1)
            └─ Data/Stephan.slv çöz → loader kendi sürecine eşler (0x40BB34)
                 └─ Stephan girişi (tip 8)  → anahtar → Data/Salvatore.slv çöz
                      └─ Salvatore girişleri (tip 9, tip 10) → anahtarlar
                           ├─ Data/Damon.slv  çöz  (AAD FARMEX-DAMON-1)
                           └─ Data/Richard.slv çöz (AAD FARMEX-RICHARD-1)  [aynı PE]
```

(Tip 7 loader'da, tip 9/10 Salvatore'de koddan okundu; tip 8 canlı doğrulama notundan.)

## Ortak sırlar ve sunucu

- **Tek kontrol sunucusu:** `185.106.209.68:19000` (TCP, non-blocking + select). Loader ve
  gömülü modüller aynı sunucuya bağlanır.
- **Ortak RSA public anahtarı:** Loader ve Damon DLL'i **birebir aynı** 2048-bit RSA anahtarını
  taşır (modulus SHA-256 `6b1bc72970ed3f60…`, exp 65537). Oturum simetrik anahtarı bununla sarılır.
- Trafik AES-GCM (bcrypt); her pakette `AA 55` çerçeve baytı.

## Settings.ini → hangi bileşen okur

| Bölüm | Anahtarlar | Kullanan / işlev |
|---|---|---|
| `[LOADER]` | AUTOSTART | Loader: otomatik giriş + kendini `runas` yeniden başlatma (`0x40A8A0`) |
| `[BOT]` | ID, PW, ENDDATE, REMAINTIME, TOTALHOUR | Loader: giriş alanları + sunucudan gelen lisans süresi (`0x40CB1C`) |
| `[GAME]` | PATH, CFG | KO yürütülebiliri ve yapılandırma yolu (PathHistory ile uyumlu) |
| `[SAVECPU]` | ENABLED, VALUE | CPU tasarruf/uyku ayarı |
| `[PROXY]` | ENABLED, IPADRESS, TYPE, PORT, PROXYAUTH, ID, PASS | Bağlantıyı proxy üzerinden geçirme |
| `[USKO]` / `[STEAMLOGIN]` | LOGIN, ID, PW, FULLLOGIN, SERVERINDEX, CHANNELINDEX, CHARINDEX | Oyun/Steam hesabı otomatik girişi ve karakter seçimi |
| `[MAC]` | ENABLED, FULLMAC | MAC adresi değiştirme ayarı |
| `[CAPTCHA]` | ENABLED, SERVICE, DETAIL | Captcha alt sistemi yapılandırması; alt sistem incelenmedi |
| `[OTP]` | ENABLED, PASSWORD, PATH, SEED | Tek kullanımlık şifre; Damon `SEED`'i okuyup sunucuya gönderir, dönen OTP'yi giriş alanına yazar |

`[BOT] PW`, `[USKO]/[STEAMLOGIN] PW/ID`, `[PROXY] PASS`, `[OTP] SEED/PASSWORD` gizli değerlerdir;
bu analizde hiçbiri yazdırılmadı.

## PathHistory.txt → oyun hedefi

İki Knight Online kurulum yolu: `C:\NTTGame\KnightOnlineEn\KnightOnLine.exe` ve Steam sürümü
`…\steamapps\common\Knight Online\KnightOnLine.exe`. Bot bu yollardan KO'yu bulur; `[GAME] PATH`
ile eşleşir.

## Ortamla ilgili kancalar ve denetimler (oyun içi modül)

- `0xD2D9B` — `NtPowerInformation` hook'u: pil yokken pil varmış gibi yanıt verir. Amacı
  kodda yazmıyor.
- `0xE851C` — ortam doğrulaması: `xxd-0.xem` adlı sürecin çalışıp çalışmadığını kontrol eder;
  süreç yoksa doğrulama başarısız sayılır.
- `0x4DEF10` — **giriş ekranı** gelen paket ara-işleyicisi (oyun içi: `0x4DDEA4`): opcode `2B` (3 bayt) yakalar, `C0 01`'i captcha alt
  sistemine yönlendirir (incelenmedi), kalanı değiştirmeden geçirir.

## Özet bağ grafiği

```
PathHistory.txt ─┐
Settings.ini ────┤→ Loader.exe ──(185.106.209.68:19000, RSA+AES-GCM)── kontrol sunucusu
   [OTP SEED] ───┘        │
                          └─ Stephan.slv → Salvatore.slv → Damon.slv (= Richard.slv)
                                                              │
                                   oyun (KO) ⇄ Damon: 31 03 skill, 68 pazar, 5F etkinlik,
                                   64 kırma, 86 kazı, rota yorumlayıcısı, OTP, MAC ayarı
```
