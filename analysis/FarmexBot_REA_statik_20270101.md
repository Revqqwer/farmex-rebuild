# FarmexBot: REA ile statik analiz (1 Ocak 2027)

REA 7.2.0 (`rea-agents`), Windows 11. Hiçbir dosya çalıştırılmadı; incelemeler kopyalar üzerinde yapıldı.

**Sınır:** Ghidra veya IDA kurulu olmadığı için REA'nın decompile, fonksiyon listesi ve çapraz referans komutları kullanılmadı. Bu rapor yalnızca motor gerektirmeyen komutlara dayanır. Fonksiyon düzeyindeki bulgular ayrı dosyada: [Damon çözümlemeleri](FarmexBot_damon_cozumlemeler_20270101.md).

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
- Damon ve Richard'ın `.slv` hali çözülmüşünden 32 bayt uzun. İlk 4 bayt `FMX1`; kalan 28 baytın ne olduğu çözülmedi.
- Klasördeki iki kurulumda Damon ve Richard `.slv` dosyaları farklı, Salvatore ve Stephan aynı. Eldeki çözülmüş dosyanın hangi kopyadan çıktığı doğrulanmadı.
- Entropi tek başına şifrelemeyi kanıtlamaz; sıkıştırma da aynı değeri verir. "Şifreli" ifadesi başlık, entropi ve çözülmüş kopyanın varlığından çıkarımdır.

## Loader

- **Yapı:** C++Builder/Delphi VCL. İmza yok, hata ayıklama kaydı yok, ASLR ve DEP bayrakları kapalı.
- **Kaynaklar:** En büyüğü `RTL` adlı RCDATA, 7.158.473 bayt. Dosyanın `3764224` ofsetinden sonraki 7.225.344 baytlık yüksek entropili bölge büyük ölçüde buna denk geliyor. İçeriği çözülmedi; gömülü çalışma kitaplıkları olabilir.
- **Süreç işlemleri:** `CreateRemoteThread`, `VirtualAllocEx`, `WriteProcessMemory`, `SuspendThread`, `ResumeThread` import ediliyor. Bu, başka bir sürece kod yerleştirmeyle uyumlu; çağrı sırası bu raporda izlenmedi.
- **Diğer:** `GetVolumeInformationW`, `IsDebuggerPresent`, `ShellExecuteExA`, 15 `WS2_32` fonksiyonu.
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

Bu kontrol metin adreslerini ve kontrol adlarını doğrular. Fonksiyonların ne yaptığına dair yorumları bağımsız olarak doğrulamaz.

## Açık kalanlar

- `.slv` çözme yöntemi ve Salvatore ile Stephan'ın içeriği.
- Loader'daki `RTL` kaynağının içeriği.
- REA + Ghidra ile Damon'un tam fonksiyon listesi ve decompile çıktısı.

## Yeniden üretme

```powershell
npx rea-agents@7.2.0 inspect-pe-imports C:\yol\Damon_new.bin --json
```

Kullanılan diğer komutlar: `inspect-artifact`, `inspect-binary-hardening`, `inspect-byte-entropy`, `inspect-native-exports`, `inspect-pe-resources`, `inspect-pe-certificates`, `inspect-pe-overlay`, `inspect-pe-load-config`, `inspect-file-strings`. Node.js 24.15 reddedildi; 24.24.0 ile çalıştı.

Binary dosyalar, `Settings.ini` ve ham REA çıktıları repoya eklenmedi.
