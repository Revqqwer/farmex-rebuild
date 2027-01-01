# FarmexBot: REA ile statik analiz (1 Ocak 2027)

REA 7.2.0 (`rea-agents`), Windows 11. Hiçbir dosya çalıştırılmadı; incelemeler kopyalar üzerinde yapıldı.

İki aşama yapıldı: motor gerektirmeyen PE incelemeleri ve Ghidra 12.2 (Temurin JDK 25.0.5.1) ile decompile. Fonksiyon düzeyindeki bulgular ayrı dosyada: [Damon çözümlemeleri](FarmexBot_damon_cozumlemeler_20270101.md).

## Dosyalar

| Dosya | Boyut | Entropi | SHA-256 (ilk 16) | Sonuç |
|---|---|---|---|---|
| `FarmexUS_ST_Loader.exe` | 11.288.064 | 7,7503 | `b13d1a0eec7b8250` | PE32 x86 |
| `Data/Damon.slv` | 2.064.928 | 7,9999 | `f8dd315e6fcd2c25` | `FMX1`, şifreli |
| `Data/Richard.slv` | 2.064.928 | 7,9999 | `c3ae46c6dbe2d982` | `FMX1`, şifreli |
| `Data/Salvatore.slv` | 123.936 | 7,9984 | `22b5fded8262c6a9` | `FMX1`, şifreli |
| `Data/Stephan.slv` | 234.016 | 7,9992 | `c8fb69149cf927b8` | `FMX1`, şifreli |
| `Damon_new.bin` (çözülmüş) | 2.064.896 | 6,2717 | `e6f783da36da8629` | PE32 x86 DLL |
| `Richard_new.bin` (çözülmüş) | 2.064.896 | 6,2717 | `e6f783da36da8629` | Damon ile aynı |

- `Loader.exe` ve iki `FarmexUS_ST_Loader.exe` kopyası bayt bayt aynı.
- Çözülmüş Damon ve Richard aynı dosya, ama `.slv` halleri farklı.
- Damon ve Richard'ın `.slv` hali çözülmüşünden 32 bayt uzun. Fark: `FMX1` (4) + nonce (12) + GCM etiketi (16); bkz. [.slv formatı](FarmexBot_slv_cozme_formati_20270101.md).
- Klasördeki iki kurulumda Damon ve Richard `.slv` dosyaları farklı, Salvatore ve Stephan aynı. Eldeki çözülmüş dosyanın hangi kopyadan çıktığı doğrulanmadı.
- Entropi tek başına şifrelemeyi kanıtlamaz; sıkıştırma da aynı değeri verir. "Şifreli" ifadesi başlık, entropi ve çözülmüş kopyanın varlığından çıkarımdır.

## Loader

- **Yapı:** C++Builder/Delphi VCL. İmza yok, hata ayıklama kaydı yok, ASLR ve DEP bayrakları kapalı. Loader'ın kendi mantığı yalnızca `0x402200`–`0x40F800` aralığında (~54 KB); geri kalanı RTL/VCL/Indy kitaplığıdır.
- **Kaynaklar:** En büyüğü `RTL` adlı RCDATA, 7.158.473 bayt — **bir ZIP arşivi** (`PK\x03\x04`). İçinde C++Builder 26 runtime paketleri var: `borlndmm.dll`, `cc32260mt.dll`, `IndyCore/Protocols/System260.bpl`, `opengl32.dll`, `rtl260.bpl`, `vcl260.bpl`, `vclimg260.bpl`, `vclx260.bpl`. Başlangıçta `%LOCALAPPDATA%\FBTemp\rtl`'e açılıp `SetDllDirectoryA` ile oradan yüklenir.
- **Giriş ve ağ:** Form `txtBotID`/`txtBotPW` → `0x40DA70` → AES-GCM + gömülü RSA ile şifrelenip yalnızca `185.106.209.68:19000`'e (tip 7 lisans girişi) gönderilir. RSA public anahtarı **Damon'unkiyle birebir aynıdır**. Ayrıntı: `FarmexBot_loader_cozumlemeler_20270101.md`.
- **SLV çözme:** `Data\Stephan.slv` = `FMX1`(4) + nonce(12) + GCM tag(16) + ciphertext; AAD `FARMEX-LOADER-1\0`; anahtar sunucudan gelen giriş cevabının ilk 32 baytı (`0x40A424`).
- **Süreç işlemleri:** Çözülen Stephan PE'si `0x40BB34`'te **loader'ın kendi sürecine** elle eşlenir (`VirtualAllocEx`/`WriteProcessMemory`/`CreateRemoteThread` + relocation/import stub). Başka sürece enjeksiyon yapan kod yok.
- **Metinler:** `FARMEX-LOADER-1`, `Data\Stephan.slv`, `Settings.ini`. Diğer üç modülün adı düz metin olarak bulunmadı.

## Damon

- **İç ad:** export tablosunda `Gamecore.sys`. Uzantıya rağmen sürücü değil, 32 bit kullanıcı modu DLL'i; VCL ve `CC32260MT.DLL` kullanıyor.
- **Derleyici:** C++Builder; `rtl260`, `vcl260` ve Indy `260` paketleri.
- **Formlar (11):** `frmMain`, `frmFirst`, `frmCaptcha`, `frmBlackList`, `frmCoordList`, `frmDCWindow`, `frmMiningRoutes`, `frmNoticeNickList`, `frmPMList`, `frmReturnRoutes`, `frmSupplyRoutes`. `TFRMMAIN` tek başına 487.096 bayt.
- **Süreç ve bellek:** `CreateToolhelp32Snapshot`, `OpenProcess`, `ReadProcessMemory`, `WriteProcessMemory`, `CreateRemoteThread`, `VirtualProtect`, `OpenThread`.
- **Ortam bilgisi:** `GetAdaptersInfo` (MAC adresi), `EnumServicesStatusA`.
- **Koruma:** ASLR, DEP, SafeSEH dışı bırakma ve CFG bayrakları kapalı; imza yok.

## Önceki çözümlemeyle çapraz kontrol

REA'nın metin ofsetleri bölüm tablosuyla VA'ya çevrildi ve elle bulunan adreslerle karşılaştırıldı.

| Bulgu | VA | Sonuç |
|---|---|---|
| `13015_Iris.lua` (FT join) | `0x52949F` | aynı |
| `29190_Ereya.lua` (UTC join) | `0x5294B0` | aynı |
| `31511_Pitman.lua` (mining) | `0x54F3BC` | aynı |
| `<Suspicious Chest>` | `0x510E96` | aynı |
| `Mine Guard` | `0x510EA9` | aynı |
| `<Captured Girl>` | `0x510EB4` | aynı |

`chFTJoin`, `chFTJoinClick`, `bBotAktif`, `bBotAktifClick`, `rdUseLegalSkill`, `rdUseNormalSkill`, `chrunmob`, `chmerkezedon`, `rdotosec`, `rdautoz`, `chcounteratak` ve `chratak` adları da REA çıktısında var.

Bu kontrol yalnızca metin adreslerini ve kontrol adlarını doğrular.

## Ghidra decompile sonuçları (Damon)

Ghidra 4.380 yordam listeledi (importlar dahil). `0x401000–0x50FFFF` aralığındaki 3.373 fonksiyonun hepsi yazıldı, hata yok; 25'inin gövdesi boş veya çok kısa. Adresler bu bölümde VA.

**Çağrı zinciri:** Capstone ile bulunan 32 çağrı bağlantısı decompile çıktısında arandı, 32'si de var:

```
0x4AACDC, 0x4B3D2C → 0x40AE2C → 0x40AC30
0x470118 → 0x46FA0C, 0x45B44C, 0x4C78B0 → 0x465694
0x46FA0C → 0x417344, 0x40D308, 0x40E3AC, 0x40D63C
0x40D308 → 0x40BA68, 0x40BC20, 0x4658B0
0x40E3AC → 0x40E2EC → 0x465430 → 0x466C74;  0x465490 → 0x466C74
0x40D63C → 0x4E2198 → 0x4E14B8 → 0x4E0DEC → 0x46632C
0x40D63C → 0x4E4098 → 0x4E3E78 → 0x4E3938, 0x465490, 0x4E5348 → 0x4C7620
           0x4E4098 → 0x4E5E88 → 0x4E5690 → 0x4C7620
0x4B18F8 → 0x458228
```

**Doğrulanan mantık**
- Legal Rogue durum sayacı `0x57D468`: 0, 1, 3, 4, 5, 6, 7 adımları ve 460/650, 5, 100/1000/1280 ms beklemeleri aynı. Sayacı yalnızca `0x4E14B8` kullanıyor.
- Hedef seçiminin beş modu (`bot+0x30`), iki ağaç taraması ve hedefin `+0x118/+0x11C/+0x128` alanlarına yazılması aynı.
- `0x4666A4` saldırı döngüsünden çağrılmıyor; sekiz çağıranı var, hiçbiri bu zincirde değil.
- FT bayrağı `+0x69`'a yalnızca `0x458228` (yazan) ve `0x45B44C` (okuyan) erişiyor.

**Yeni bulgular**
- **`0x4DEF10` paket hook'u:** `C0 01` ile başlayan paketi `0x425F20`'ye veriyor, diğerlerinin hepsini geçiriyor. FT event'iyle ilgisi yok. `0x425F20` incelenmedi.
- **Chaos, BDW ve Knight Royale zamanlayıcısı ters görünüyor.** `0x45B44C`, FT/UTC/JR için son denemeden 200 ms'den **fazla** geçmesini isterken bu üçü için 200 ms veya **daha az** geçmesini istiyor (`0x45B491`: `cmp eax, 0xC8` / `jbe`). Ortak zamanlayıcı `0x55E470` diskte 0 ve yalnızca bu fonksiyon yazıyor. Koda göre sonuçları:
  - Yalnızca bu üç kutudan biri açıksa paket normalde hiç gönderilmez.
  - FT, UTC veya JR da açıksa ilk denemeden sonra bu grup hemen hemen her tick'te gönderir ve zamanlayıcıyı tazeler. Tick'ler 200 ms'den sık olduğu sürece FT/UTC/JR bir daha sıra bulamaz.

  Bu, koddan çıkarımdır; canlı denenmedi.

Ghidra çağrı argümanlarının ve kayan nokta değerlerinin çoğunu bu dosyada eksik gösteriyor (`in_ST0`, boş parametre listesi). Paket alanları ve mesafe sınırları için Capstone okuması esas alındı.

## Açık kalanlar

- `.slv` formatı çözüldü ([belge](FarmexBot_slv_cozme_formati_20270101.md)). Dört modülün de çözülmüş kopyası sonradan incelendi; anahtar sunucudan gelir.
- Loader'daki `RTL` kaynağı çözüldü: gömülü C++Builder runtime ZIP'i.
- **3.373 fonksiyonun 49'u (47'si captcha zinciri) dışında hepsine etiket verildi.** Etiketlerin büyük kısmı kalıp eşleştirmesine dayanır, tek tek doğrulanmadı (kanıtı "dolaylı" olanların denetimi: damon_fonksiyon_ayrintilari_20270101.md). Tam liste: `damon_fonksiyon_katalogu_20270101.md` (okunur) ve `damon_fonksiyon_dizini.csv` (satır ayrıntısı). Dağılım: botun kendi kodu 2.440, C++Builder RTL/VCL/STL kütüphanesi 884, gövdesi incelenmeyen 49. Kütüphane fonksiyonları grup etiketiyle (şablon/vector/iostream vb.), bot fonksiyonları tek tek verildi. "diğer" grubunda birkaç çalışma-zamanı yapıştırıcısı (delay-load, bellek kopyalama) da bot tarafında sayılmıştır.
- Kalıpla etiketlenip veri taşıyan 65 fonksiyon elle doğrulandı; 5'i (listeye hedef ekle butonları `0xADFB4/0xAE424/0xB1B5C`, istisna thunk'u `0xB5F76`, ayar nesnesi kurucusu `0xA2C50`) yeniden okunup düzeltildi, geri kalanı gerçekten STL/VCL şablon kodu çıktı.
- `0xA2C50` küçük bir kurucu; modül genel kurucusundan (`0x9FBD1`) çağrılıyor. Büyük görünmesinin nedeni ardındaki tür verisi.
- Ek dosyalar: skill ID kodlaması (`damon_skill_id_kodlamasi_20270101.md`), tüm dosya/bağlantı haritası (`FarmexBot_dosya_baglanti_haritasi_20270101.md`). Richard = Damon (aynı PE). Settings.ini tüm bölümleri ve PathHistory haritalandı.

## Yeniden üretme

```powershell
npx rea-agents@7.2.0 inspect-pe-imports C:\yol\Damon_new.bin --json
npx rea-agents@7.2.0 decompile-all C:\yol\Damon_new.bin --provider ghidra --output C:\yol\cikti --json
```

Decompile için `JAVA_HOME` ve `GHIDRA_INSTALL_DIR` ayarlı olmalı.

Kullanılan diğer komutlar: `inspect-artifact`, `inspect-binary-hardening`, `inspect-byte-entropy`, `inspect-native-exports`, `inspect-pe-resources`, `inspect-pe-certificates`, `inspect-pe-overlay`, `inspect-pe-load-config`, `inspect-file-strings`. Node.js 24.15 reddedildi; 24.24.0 ile çalıştı.

Binary dosyalar, `Settings.ini` ham REA çıktıları ve decompile dosyaları repoya eklenmedi.
