# FarmexBot — Dosya Bağlantı Haritası

Kurulum klasöründeki tüm dosyalar ve aralarındaki bağlar. Statik analiz; hiçbir şey çalıştırılmadı.
Captcha algılama/çözme zinciri bilinçli olarak kapsam dışıdır.

## Dosyalar

| Dosya | Ne | Durum |
|---|---|---|
| `FarmexUS_ST_Loader.exe` = `Loader.exe` | Lisans giriş arayüzü + modül yükleyici | bayt bayt aynı, tam çözüldü |
| `Data/Stephan.slv` | Birinci aşama modül (loader yükler) | `FMX1`+AES-GCM, sunucu anahtarı gerekir → içerik elde yok |
| `Data/Salvatore.slv` | İkinci aşama modül | `FMX1`+AES-GCM, içerik elde yok |
| `Data/Damon.slv` | Bot motoru (oyun içi otomasyon) | çözülmüş kopya var, tam çözüldü |
| `Data/Richard.slv` | Bot motoru — **Damon ile birebir aynı PE** | çözülmüş, `sha e6f783da…` |
| `Settings.ini` | Tüm yapılandırma | tam haritalandı (değerler gizli) |
| `PathHistory.txt` | Bulunan KO kurulum yolları | düz metin, iki yol |

`Data/*` iki kez bulunur (kök ve `FarmexBot/` alt klasörü): Salvatore/Stephan iki kopyada
aynı, Damon/Richard `.slv` halleri farklı (farklı sunucu anahtarı/nonce) ama **çözülünce aynı PE**.

## Aşamalı şifre çözme zinciri (her `.slv` bir sonrakini açar)

Her `.slv`: `FMX1`(4) + nonce(12) + GCM tag(16) + ciphertext. AES-256-GCM, AAD her modül için ayrı
(`FARMEX-<AD>-1`). Çözme anahtarı o aşamanın **sunucu giriş cevabından** gelen 32 bayttır —
yani dosyalar ancak canlı, meşru oturumla açılır.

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

(Aşama türleri tip 7–10 önceki canlı doğrulama notundan; loader tarafı bu turda statik doğrulandı.)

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
| `[MAC]` | ENABLED, FULLMAC | MAC adresi sahteleme (donanım parmak izi değiştirme) |
| `[CAPTCHA]` | ENABLED, SERVICE, DETAIL | Captcha alt sistemi yapılandırması — **kapsam dışı** |
| `[OTP]` | ENABLED, PASSWORD, PATH, SEED | Tek kullanımlık şifre; Damon `SEED`'i okuyup sunucuya gönderir, dönen OTP'yi giriş alanına yazar |

`[BOT] PW`, `[USKO]/[STEAMLOGIN] PW/ID`, `[PROXY] PASS`, `[OTP] SEED/PASSWORD` gizli değerlerdir;
bu analizde hiçbiri yazdırılmadı. OTP SEED sunucuya gönderildiği için sıfırlanması önerilir.

## PathHistory.txt → oyun hedefi

İki Knight Online kurulum yolu: `C:\NTTGame\KnightOnlineEn\KnightOnLine.exe` ve Steam sürümü
`…\steamapps\common\Knight Online\KnightOnLine.exe`. Bot bu yollardan KO'yu bulur; `[GAME] PATH`
ile eşleşir.

## Ortam gizleme / algılama karşıtı (oyun içi modül)

- `0xD2D9B` — `NtPowerInformation` hook'u: pil yokken pil varmış gibi yanıt verir (masaüstü/VM'i
  dizüstü gibi göstererek ortam kontrollerini atlatma).
- `0xE851C` — ortam doğrulaması: `xxd-0.xem` adlı sürecin çalışıp çalışmadığını kontrol eder
  (botun kendi bileşeni; yoksa davranış değişir).
- `0x4DEF10` — **giriş ekranı** gelen paket ara-işleyicisi (oyun içi: `0x4DDEA4`): opcode `2B` (3 bayt) yakalar, `C0 01`'i captcha alt
  sistemine yönlendirir (kapsam dışı), kalanı değiştirmeden geçirir.

## Özet bağ grafiği

```
PathHistory.txt ─┐
Settings.ini ────┤→ Loader.exe ──(185.106.209.68:19000, RSA+AES-GCM)── kontrol sunucusu
   [OTP SEED] ───┘        │
                          └─ Stephan.slv → Salvatore.slv → Damon.slv (= Richard.slv)
                                                              │
                                   oyun (KO) ⇄ Damon: 31 03 skill, 68 pazar, 5F etkinlik,
                                   64 kırma, 86 kazı, rota yorumlayıcısı, OTP, MAC sahteleme
```
