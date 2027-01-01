# FarmexBot Loader Çözümlemeleri (statik)

`FarmexUS_ST_Loader.exe` — SHA-256 `b13d1a0eec7b8250…`, 11.288.064 bayt, PE32 x86.
Çalıştırılmadı; tüm sonuçlar statik. Adresler dosya imaj tabanına göre sanal adrestir
(VA = RVA + `0x400000`). Disassembly Capstone iledir.

## 1. Genel yapı

- C++Builder/Delphi VCL uygulaması, RTL statik bağlı. İmza yok, ASLR/DEP kapalı.
- **Loader'ın kendi kodu küçük:** asıl mantık yalnızca `0x402200`–`0x40F800` aralığında
  (~54 KB). Geri kalan `.text` (toplam ~3,5 MB) C++Builder RTL/VCL ve Indy kitaplığıdır.
- `.rsrc` bölümü 7,3 MB ve entropisi ~8 — tamamı `RTL` kaynağındaki arşivden geliyor
  (aşağıda madde 7). Yüksek entropi paketleyiciden değil, sıkıştırılmış ZIP'tendir.

## 2. Akış (form + başlangıç)

1. **Form (`TfrmMain`):** `tabUyelik` sekmesinde `txtBotID`, `txtBotPW` (`TEdit`),
   `btnLogin` (Caption `LOGIN`), `FreeHourText`/`FreeHoursText` ("FarmexBot Ucretsiz
   Deneme Saati", "Herg​ün 19:00 - 22:00"). Yani loader, kullanıcı adı + şifre ile
   lisans giriş ekranıdır.
2. **Başlangıç (`0x403A94`, `FormCreate` yolu):**
   - `%LOCALAPPDATA%\FBTemp` ve `…\FBTemp\rtl` klasörlerini kurar (`0x402B76`, `0x402CE1`).
   - `RTL` kaynağındaki ZIP'i bu klasöre açar (`0x402E4C` + `0x403A94`), `CharcoalDarkSlate.vsf`
     VCL stilini yazar, **`SetDllDirectoryA`** ile DLL arama yolunu `…\FBTemp\rtl`'e çevirir.
   - Böylece gömülü C++Builder runtime paketleri (bpl'ler) diskten yüklenir.
3. **`0x403F84`:** `Settings.ini`'den `[LOADER] AUTOSTART` okunur; otomatik giriş
   açıksa kayıtlı `[BOT] ID`/`PW` ile `btnLogin` mantığı kendiliğinden tetiklenir.

## 3. Giriş isteği — `0x40DA70` (şifrenin gittiği yer)

`btnLoginClick` → `0x40AAAC` formdaki `txtBotID`/`txtBotPW` değerlerini alır ve
`0x40DA70`'e `(ID, PW)` olarak verir. `0x40DA70`:

1. **Yerel doğrulama** (hepsi hata kodu döndürür, sunucuya gitmeden):
   - ID/PW boş olamaz → kod 1/2; mesajlar `0x40E584`'te ("Kullanıcı Adı Boş Girilemez!",
     "Şifre boş girilemez !").
   - Karakter beyaz listesi `0123456789A-Za-z-` (`0x40C9E0`) → kod 3/4.
   - Her ikisi de ≤ 30 (`0x1e`) karakter → kod 3/4.
2. **bcrypt hazırlığı `0x40BE18`:** `bcrypt.dll` yüklenir, fonksiyon adresleri `0x40BCBC`'de
   alınır. Gömülü RSA public anahtarı (`RSAPUBLICBLOB`, `RSA1`) `BCryptImportKeyPair`
   ile içe aktarılır; GCM zincir modu kurulur (`ChainingModeGCM`).
   **Bu RSA anahtarı Damon DLL'indeki anahtarla birebir aynıdır** (2048 bit, exp 65537,
   modulus SHA-256 `6b1bc72970ed3f60…`). Yani loader ve Damon aynı kontrol sunucusuna bağlanır.
3. **Paket kurulumu:** rastgele/oturum verisi ile ID ve PW, `0xAA 0x55 … 0x07 … 0x55 0xAA`
   çerçevesine konur. `0x07` tür alanı = **loader lisans girişi (tip 7)**. İçerik
   `0x40C1F0` (AES-GCM, `BCryptEncrypt`, `[0x768728]`) ile şifrelenip simetrik anahtar RSA ile sarılır.
4. **Ağ:** `0x40C528` → `185.106.209.68` : **19000** (adres/port `0x768ae4`/`0x768ae8`).
   Soket TCP'dir (`socket(2,1,6)`), non-blocking (`ioctlsocket FIONBIO`), `connect`/`send`/
   `recv` hepsi `select` zaman aşımıyla. `send` = `0x40C738`, `recv` = `0x40C834`.
5. **Cevap:** `0xAA 0x55` çerçevesi doğrulanır, gövde `0x40C274` (AES-GCM çözme: `BCryptGenerateSymmetricKey` + `BCryptDecrypt` `[0x76872c]`) ile
   çözülür. Cevabın ilk 32 baytı `0x778C9C`'ye kopyalanır — **bu, SLV çözme anahtarıdır**
   (madde 4). Durum baytı `0x66/0x67/0x68` → dönüş 6/7/8, diğer hatalar 5.
6. **Sonuç (`0x40AAAC`/`0x40AF2C`):** dönüş `0xC` (12) = başarı → `0x40A424` (Stephan çöz+yükle).
   Dönüş 5 → "Bağlantı Hatası !", diğerleri `0x40E584`'teki lisans/şifre/süre mesajları
   ("Kullanıcı Bulunamadı !", "Şifre Hatalı !", "Hesabınızda Süre Kalmamış !", "HATA KODU :
   PC_01" vb.). Şifre burada düz metin olarak **diske yazılmaz**; yalnızca AutoLogin açıkken
   `[BOT] PW` alanına geri yazılır (`0x40B010`).

**Özet:** Kullanıcının girdiği şifre form alanından `0x40DA70`'e, oradan AES-GCM ile
şifrelenip RSA ile sarılarak `185.106.209.68:19000`'e gider. Loader'ın kendi kodunda
başka bir hedef bulunmadı.

## 4. SLV çözme — `0x40A424`

`.slv` dosya biçimi (statik olarak doğrulandı):

| ofset | uzunluk | içerik |
|---|---|---|
| 0 | 4 | `FMX1` sihirli imza |
| 4 | 12 | AES-GCM nonce |
| 0x10 | 16 | AES-GCM doğrulama etiketi (tag) |
| 0x20 | … | şifreli içerik (ciphertext) |

`0x40A424` akışı:
1. `Data\Stephan.slv` okunur (`0x4051B8`), boyut ≥ 0x20 ve ilk 4 bayt `FMX1` kontrol edilir;
   değilse `TerminateProcess`.
2. `0x40C274` çağrılır: anahtar = sunucudan gelen 32 bayt (`0x778C9C`), nonce = buf+4,
   tag = buf+0x10, ciphertext = buf+0x20, **AAD = `FARMEX-LOADER-1\0` (16 bayt)**.
3. GCM doğrulaması geçerse çözülmüş PE `0x40BB34`'e verilir.

Yani `.slv` dosyaları sunucu oturum anahtarı olmadan açılamaz; anahtar yalnızca
başarılı giriş cevabında gelir. (Bu, daha önceki "28/32 bayt fazlalık" tahminini kesinleştirir:
fazlalık = 12 nonce + 16 tag + 4 imza.)

## 5. Kendi sürecine manuel yükleme — `0x40BB34`

Çözülmüş Stephan PE'si **başka bir sürece değil, loader'ın kendi sürecine** elle eşlenir:
- `GetCurrentProcess` + `VirtualAllocEx` ile `SizeOfImage` kadar yer ayrılır, başlıklar ve
  bölümler `WriteProcessMemory` ile yazılır.
- İkinci bir `VirtualAllocEx` bloğuna küçük bir gömülü stub (`0x40B97C`–`0x40BB2C`) ve
  `LoadLibraryA`/`GetProcAddress` adresleri yazılır; `CreateRemoteThread` bu stub'ı çalıştırır.
- Stub (`0x40B970` gövdesi) yeniden konumlandırmaları (base relocation) uygular ve import
  tablosunu çözer. Stephan loader sürecinde çalışır; görevi modülleri güncellemek ve
  Salvatore'yi çözmektir. Bot motoru Stephan değil, oyuna enjekte edilen Damon'dır.

## 6. Ayarlar, yeniden başlatma, lisans süresi

- **`Settings.ini` bölümleri:** `[LOADER] AUTOSTART`, `[BOT] ID/PW/ENDDATE/REMAINTIME/TOTALHOUR`.
  Okuma `GetPrivateProfileStringA` (`0x405020`), yazma `WritePrivateProfileStringA` (`0x404F0C`).
- **Lisans süresi:** sunucu cevabından gelen bitiş tarihi/kalan süre `0x40CB1C`'de biçimlenip
  (`Ocak`…`Aralık`, "Gün/Saat/Dakika") `[BOT] ENDDATE/REMAINTIME/TOTALHOUR`'a yazılır.
- **AutoLogin yeniden başlatma `0x40A8A0`:** `GetTickCount`/`Sleep` ile ~30 sn bekler,
  sonra `ShellExecuteExA` ile kendini `runas` (yükseltilmiş) + `AutoLogin` argümanıyla
  yeniden başlatıp mevcut süreci sonlandırır.

## 7. `RTL` kaynağı çözüldü (önceki açık madde)

`RTL` adlı RCDATA (`0x3CEE38`, 7.158.473 bayt) bir **ZIP arşividir** (`PK\x03\x04`). İçeriği
standart C++Builder 26 (RAD Studio 10.3, 2019) runtime paketleridir:

```
borlndmm.dll, cc32260mt.dll, IndyCore260.bpl, IndyProtocols260.bpl,
IndySystem260.bpl, opengl32.dll, rtl260.bpl, vcl260.bpl,
vclimg260.bpl, vclx260.bpl
```

Loader bunları başlangıçta `%LOCALAPPDATA%\FBTemp\rtl`'e açıp `SetDllDirectoryA` ile oradan
yükler. Kaynak, tek başına dağıtım için gömülmüş Embarcadero çalışma kitaplıklarıdır. (`PLATFORMTARGETS` kaynağı da bir PK başlığı taşır.)

## 8. İçe aktarılan ağ/süreç API'leri (yalnız loader'ın kendi kodu)

Statik çağrı eşlemesine göre, ağ ve süreç enjeksiyon API'lerini **yalnızca yukarıda adı geçen
fonksiyonlar** çağırır:

- Ağ: `WSAStartup/socket/setsockopt/ioctlsocket` (`0x40C3B0`/`0x40C408`),
  `gethostbyname/connect` (`0x40C528`), `send` (`0x40C738`), `recv` (`0x40C834`).
- Enjeksiyon: `VirtualAllocEx/WriteProcessMemory/CreateRemoteThread` yalnızca `0x40BB34`.
- `CopyFileA` yalnızca `0x402FD2` (runtime dosyalarının açılması).
- `GetVolumeInformationW`, `RegSetValueExW`, `GetClipboardData`, `SetWindowsHookExW` çağrıları
  yalnızca gömülü VCL/RTL kodundadır (form, pano, stil); loader'ın kendi giriş/ağ akışında
  kullanılmaz.

## 9. Özet zinciri

```
Form (ID+PW) → 0x40DA70 → AES-GCM+RSA → 185.106.209.68:19000 (tip 7 lisans girişi)
   → cevap durum 12 + 32 baytlık SLV anahtarı
   → 0x40A424: Data\Stephan.slv (FMX1|nonce|tag|ct, AAD=FARMEX-LOADER-1) AES-GCM çöz
   → 0x40BB34: çözülen PE'yi loader sürecine manuel eşle + CreateRemoteThread stub
   → Stephan loader içinde çalışır (güncelleme + Salvatore.slv çözme)
```
