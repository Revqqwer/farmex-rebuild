# Farmex yeniden yapım — DEVİR BELGESİ (22 Aralık 2026)

Bu belge, "FarmexBot yeniden yapım" projesinin **tüm doğrulanmış bulgularını,
canlı ölçümlerini, mevcut kodunu ve kalan işlerini** tek yerde toplar.
Bilgisayar yeniden başlatılsa bile proje bu belge + git deposu ile
devam edebilir.

Repo: `C:\Users\hakan\OneDrive\Masaüstü\farmex-rebuild-inceleme` (git main,
push edildi). Son commit: bu belgenin eklendiği commit.

---

## 1. Amaç

Botun **bağlantı davranışını bire bir kendi kodumuzla** yeniden üretmek:
aynı lisans sunucusu protokolü, aynı enjeksiyon/ekleme zinciri, aynı
oyun içi çağrı yolu. Bağlantı sonrası bazı özellikler kapsam dışı.

Orijinal bot = `FarmexUS_ST_Loader.exe` (bot arayüzü + lisans girişi) →
gömülü resmi `Launcher2_USA` (oyunu başlatır) → `xldr_*` (XIGNCODE) →
`KnightOnLine.exe` (KO) → içine enjekte edilen `Salvatore` → `Damon`
(bot DLL'i, 2 MB Delphi PE).

## 2. CANLI DOĞRULANMIŞ MİMARİ (asıl keşif)

```
bizim bot sürecimiz (yönetici)          <- %SystemRoot% yönetici
 ├─ 1) lisans oturumu (kendi kodumuz)   -> tip-1 + tip-2 + tip-120
 ├─ 2) resmi Launcher.exe'yi BAŞLATIR   -> bizim çocuğumuz
 ├─ 3) launcher'ın İÇİNE 47 bayt shellcode enjekte eder:
 │        EnableWindow(start_btn,TRUE) + SendMessageW(start_btn,BM_CLICK)
 │      -> launcher oyunu doğru biletle başlatır; KO, launcher'ın çocuğu
 └─ 4) KO doğunca biz BÜYÜKBABA oluruz -> XIGNCODE koruması bize izin
         verir (RPM/WPM/CreateRemoteThread serbest) -> oyun içi okuma/çağrı
```

### 2.1 Koruma kuralı (ölçüldü, tekrarlanabilir)

| Çağıran | İlişki | KO'ya bellek yazma |
|---|---|---|
| Yabancı süreç (64-bit Python, 32-bit Go, oyun klasöründeki kopya) | — | ❌ `ERROR_ACCESS_DENIED` (err=5) |
| KO'nun **atası** (KO'yu kendimiz başlattık) | çocuk | ✅ |
| KO'nun **büyükbabası** (atası bizim başlattığımız launcher) | torun | ✅ |

→ XIGNCODE koruması **hedefin ata zincirindeki** süreçlere izin veriyor.
`OpenProcess` başarılı; yalnızca bellek yazma/okuma engelleniyor.
Orijinal bot da KO'nun büyükbabası (Loader→Launcher→xldr→KO) — bu yüzden
çalışıyor. *Kaynak: `analysis/arsiv/FarmexBot_damon_statik_20261221.md` §13, §15.*

### 2.2 Resmi launcher'ın gizli "start" butonu

`C:\NTTGame\KnightOnlineEn\Launcher.exe` (= `Launcher2_USA`,
PDB `D:\Work\Launcher\Launcher_vc2022\Release_USA\Launcher2_USA.pdb`)
bir GUI'dir. Açılışta `#32770` sınıfı, **`" AUTO UPGRADE"`** başlıklı
pencere açar; içinde düğmeler: `start` (id=1000), `link`, `Option`, `Exit`,
`HanGameLink`, `MgameLink`; statik metin: *"Checking version and preparing
to launch game."*

- Sürüm kontrolü bu ortamda **hiç tamamlanmıyor** → `start` **devre dışı**
  kalıyor → launcher tek başına oyunu başlatmıyor.
- Dışarıdan `EnableWindow` **reddediliyor**; ama launcher'ın *içine*
  enjekte edilen kod `EnableWindow(btn,TRUE)+SendMessageW(btn,BM_CLICK)`
  çağrılarını başarıyla yapıyor → **KO doğdu** (ölçüldü: pid 44424).
- Bot bu akışı kendi içinden sürüyor (aynı pencere/buton).

### 2.3 "NullParam" bileti

KO, launcher'dan başlatılmadıysa *"Please execute Knight Online via the
Launcher!-(NullParam)"* diyaloğu gösterir. Sahte pencere (tam başlık
`" AUTO UPGRADE"`, sınıf `#32770`) yetmedi → KO pencereden **yanıt**
bekliyor. **Çözülmedi**; ancak resmi launcher'ı kullanınca sorun
kayboluyor (bilet launcher'da çözülüyor).

### 2.4 Yeni bulgu: XIGNCODE yükleyicisi diskte (potansiyel alternatif yol)

Bot akışındaki zincirin ortasındaki XIGNCODE bileşenleri diskte:

- `C:\NTTGame\KnightOnlineEn\XIGNCODE\xldr_KnightOnline_NA_loader_win32.exe`
  (22.321.608 B, 19.10.2026)
- `C:\Program Files\Common Files\Wellbia.com\xldr_KnightOnline_NA.exe`
  (8.771.016 B, 31.10.2026)

Bot akışı: `Loader → Launcher.exe → xldr_..._loader_win32 → xldr_... → KO`.
**Bu yükleyiciyi biz doğrudan başlatırsak** KO onun çocuğu olur, biz
büyükbaba kalırız → koruma izni yine geçerli olur ve resmi launcher'a
(ve "start" butonuna) ihtiyaç kalmayabilir. KO'nun NullParam kontrolü
launcher'ın "AUTO UPGRADE" penceresine bağlı olduğundan, bu yolun
çalışması için pencerenin/protokolün karşılanması gerekir — **test
edilmemiş, ilk denenecek şey bu olmalı**.

### 2.5 Launcher tıklaması denemelerinin sonucu

- **Resmi 5,3 MB launcher** (carve'den geri yüklenen): `start` butonu
  devre dışı; içine shellcode ile tıklanınca launcher **kendi kendini
  kapatıyor** (güncelleme akışına geçiyor), KO doğmuyor.
- **Botun kendi launcher'ı** (2,4 MB; bot "Oyunu Başlat" sırasında oyun
  klasörüne `Launcher.exe` olarak yazıyor) → tıklama ile **KO doğdu**
  (ölçüldü, pid 44424). Bu dosya bot çalıştırılınca yeniden elde
  edilir (bot gömülü payload'ı `FBTemp\update\` altına indirir:
  `Damon.slv`, `Salvatore.slv`, `Stephan.slv`, `Richard.slv` +
  `Control.ini` hash/boyut listesi + `Settings.ini`
  `[SETTINGS] CFG=Otomatik, LOADERPATH=...`).

→ Test planı: bot bir kez çalıştırılıp oyun klasöründeki `Launcher.exe`
(2,4 MB) yedeklenmeli; sonra `farmex_bot.py` bu launcher'ı kullanmalı.

### 2.6 Temizlik notu

Oyun klasöründeki `Launcher.exe` 22 Aralık'ta test matrisimiz
yanlışlıkla ezildi (5.323.832 B → 2.402.816 B). **Carve imajından geri
yüklendi** (`C:\Temp\farmex\carved\pe_0x7b3ebc1_base0x400000_5357568.bin`,
5.357.568 B; geçerli PE, "AUTO UPGRADE" arayüzü çalışıyor). Bot
çalıştırıldığında kendi launcher'ını yeniden yazar.

## 3. Lisans protokolü (kendi kodumuz — canlı doğrulandı)

`farmex_rebuild/farmex_auth_client.py` + `farmex_rebuild/damon_session.py`

- Sunucu: `185.106.209.68:19000`.
- Frame: `AA55 | obfLen(u16) | tip(u8) | ... | 55AA`;
  `obfLen`: çift → `len+0x3AFC`, tek → `len+0x1F40` (decode'de tersi).
- Şifreleme: **AES-256-GCM**; anahtar/AAD çağırıdan gelir.
  AAD'ler: Loader `FARMEX-LOADER-1\0` (16B), Stephan/Salvatore
  `FARMEX-SALVAT-1\0` (16B), Damon `FARMEX-DAMON-1\0\0` (17B),
  Richard `FARMEX-RICHARD-1` (15B).
- RSA: **OAEP-SHA1** (BCrypt `dwFlags=4` = `BCRYPT_PAD_OAEP`; eski
  PKCS#1 varsayımı düzeltildi). Anahtar: loader `0x7685f4`/Stephan
  `0x3c9635c` + 27.
- SLV dosyaları: `FMX1` + AES-GCM (nonce@+4, tag@+0x10, ct@+0x20).
  Dört SLV canlı çözüldü: `Stephan.bin`, `Salvatore.bin`,
  `Damon.bin`(= `Richard.bin` birebir aynı PE, sha256
  `98ea19c1…d71fe`).
- Tip-1 (Damon) giriş: düz metin `[32B key][16B AAD][b1][b2]` +
  `[u8 len][dize]` alanları. **b1 = mod** (1 = Steam dışı, 2 = Steam;
  `steam_api.dll` kontrolü `0x4a237c`), **b2 = 1** (doğrulanmış).
  Yanıt: tip **101**, 21 B yük.
- Tip-2 heartbeat → yanıt tip **120**, **4463 B** profil haritası.
  Biçim: `[u16le kayıtSayısı]` + n×`[u8 anahtarUzunluk][anahtar][u32le değer]`
  (ayrıştırıcı `0x4cd9e4`, düğüm değeri `+0x28`).
  **Değerler güncel KO build'inin adresleridir** (0x00400000–0x01200000
  aralığında) → offset'leri elle çözmeye gerek yoktur.
- **Sunucu aynı hesap için eşzamanlı oturuma izin vermiyor**: ikinci
  giriş `status=5` (generic hata) veya takılıyor → lisans oturumu
  **tek seferlik açılıp heartbeats ile sürdürülmeli**.

## 4. Statik bulgular (Damon) — `analysis/arsiv/FarmexBot_damon_statik_20261221.md`

- **Global yazıcıları çözüldü**: kök/bağlam/işlev globalleri
  (`0x55e5e4` / `0x55e5ec` / `0x55e5f8`) ayrı değişkenler değil;
  `0x55e5a4` tabanlı **profil yapısının alanlarıdır**.
  Yazıcılar: mod 1 → `0x504744` (211 alan), mod 2 → `0x4ea91c` (197 alan).
  Değerler sunucudan gelen anahtar tablosuyla doldurulur
  (getter `0x4cf2e8`/`0x4cf068`; eksik anahtar → 0).
- **Anahtar tabloları çıkarıldı**: `farmex_rebuild/damon_profile_keys.py`
  (mode1 `0x55c094`, mode2 `0x555374` tablolarından; 17B kayıtlar).
  Canlı: mod 1'de 211 anahtardan **111'i** gelen profille eşleşti
  (mod 2 → 0). Profil oturumlar arası **değişken** (139→119 kayıt,
  105→25 KO adresi) → eşleşen çekirdek (adres alanları) sabit,
  fazladan ~28 anahtar her seferinde değişiyor.
- Profil ayrıştırma/doldurma: `farmex_rebuild/damon_profile.py`
  (`parse_profile_payload`, `apply_profile`, `profile_global_values`).
- Diğer çözülenler: süreç bulma (`0x45ca20`), RPM sarmalayıcıları
  (`0x45ea88`/`0x45eaa8`/`0x461274`), uzak çağrı kurucusu (`0x4655b0`,
  26B stub `0x52b69c`: `pushal; mov ecx,[ctx]; push len; push buf;
  mov edi,fn; call edi; popal; ret`), paket dağıtıcısı (`0x4e9394`),
  KO kancası (`0x6bc410`), profil alanlarının `+0x40/+0x48/+0x54` vb.

## 5. KOD HARİTASI

### `farmex_rebuild/` (ana kod)
| Dosya | İçerik |
|---|---|
| `farmex_auth_client.py` | lisans sunucusu protokolü (frame, RSA-OAEP, AES-GCM) |
| `damon_session.py` | tip-1 giriş, tip-2 heartbeat, tip-120 profil |
| `damon_profile.py` | profil ayrıştırma + alan doldurma |
| `damon_profile_keys.py` | 211+197 profil anahtarı (statik çıkarım) |
| `manual_map.py` | manuel-map enjeksiyonu + 26B uzak çağrı + yama yardımcıları |
| `ko_bridge.py` | forwarder çözümlü 32-bit API adresleri, PIC shellcode, launcher tıklama enjeksiyonu, worker |
| `x86_asm.py` | mini x86 assembler (gereken komut kümesi) |
| `ko_launch.py` | launcher başlat / KO bekle / enjeksiyon (yüksek seviye) |
| `farmex_bot.py` | **uçtan uca bot iskeleti** (aşağıya bak) |
| `connection_ui.py` | Tk lisans arayüzü |

### `farmex_rebuild/tools/` (ölçüm/deney betikleri — hepsi Temp'ten repoya kopyalandı)
`ko_full_probe.py`, `ko_spawn_watch.py`, `full_chain_test.py`,
`click_test.py`, `launcher_chain_test.py`, `launcher_dialog_probe.py`,
`bot_chain.py`, `chain_access.py`, `gp_write_test.py`, `profile_check.py`,
`profile_values.py`, `win_watch.py`, `observe_original.py`, `spawn_chain.py`,
`force_start.py`, `ticket_test.py`, `go/{wtest,victim,host,resolve,kolaunch}.go`.

### `analysis/`
`FarmexBot_damon_statik_20261221.md` (asıl teknik rapor, §1–16),
`FarmexBot_yol_haritasi_20261221.md`, `FarmexBot_baglanti_zinciri_20261220.md`,
`FarmexBot_canli_dogrulama_20261221.md`, `FarmexBot_devir_20261222.md` (bu belge).

## 6. `farmex_bot.py` — uçtan uca bot iskeleti (mevcut hali)

Akış: kimlik (Settings.ini `[BOT] ID/PW`, ekrana yazdırılmaz) → lisans
oturumu (tip-1 + tip-120) → resmi launcher'ı başlat → `start` butonuna
shellcode ile tıkla → KO'yu bekle → KO'yu aç (büyükbaba erişimi) →
profil adreslerini oku → HP/MP adaylarını yazdır.

Son koşu (14:46): lisans ✓ (durum 12, 4463 B), profil ✓ (119 kayıt),
launcher ✓, tıklama ✓, **ama KO doğmadı** (120 sn) → muhtemelen restore
edilen launcher'da `start` butonu daha geç etkinleşiyor; tıklamayı
periyodik tekrarlamak ve butonun `IsWindowEnabled` durumunu beklemek
gerekiyor (bkz. `tools/full_chain_test.py` → `start_enabled` logu).

## 7. KALAN İŞLER (öncelik sırasıyla)

0. **Canlı test (beklemede)**: `farmex_bot.py` artık köprü→ajan
   zincirini kuruyor. Sandbox'ta uçtan uca doğrulandı ✓. Gerçek KO'da
   ajanın **ne yazacağı** kaldı:
   - Seçenek A: ajan KO modülünün `.data` bölümünü diske döker
     (adresler profil bilgisiyle doğrulanmalı).
   - Seçenek B: ajan profildeki KO fonksiyon adreslerini **çağırıp**
     dönüş değerlerini dosyaya yazar (HP/MP getter'ları bu yolla
     bulunur; risk: yanlış fonksiyon KO'yu çökertir → birer birer
     denenmeli, sonuç her çağrıdan sonra yazılmalı).
1. **HP/MP alanlarını sabitle** → `damon_profile` ile okuma.
2. **Oyun içi çağrı yolu**: `manual_map.REMOTE_CALL_TEMPLATE` (26B).
3. **Bot arayüzü**: orijinal `TfrmMain` benzeri kendi arayüzümüz
   (KO içinde ya da ayrı süreçte) — şu an yok.
0.b. **Alternatif yol**: `xldr_KnightOnline_NA_loader_win32.exe`'yi
   doğrudan başlatmak (resmi launcher'a gerek kalmadan).

## 8. ORTAM / KURALLAR

- **Yönetici şart**: launcher, KO ve XIGNCODE koruması yönetici ister.
  Bizim süreç yükseltilmiş olmalı (betikler kendini `ShellExecuteW
  "runas"` ile yükseltir). UAC'de onay gerekir.
- **Derleyici yok**, ama **Go 1.x var** (`go.exe`) → 32-bit yardımcı
  EXE'ler üretilebilir (`GOOS=windows GOARCH=386 CGO_ENABLED=0`).
  Go, DLL üretemez (cgo'suz) → shellcode/manuel-map yolu tercih edildi.
- **Koruma zamanlaması**: KO'yu **askıda** (CREATE_SUSPENDED) açıp
  enjeksiyon yapılabilir; koşan KO'ya dışarıdan erişim yok.
- **Tek örnek kilidi**: aynı anda tek KO çalışır; testlerden önce
  eski KO'ları kapat (`taskkill /PID <pid> /F`, yönetici gerekebilir).
- **Lisans**: aynı hesap için tek oturum; `status=5` çoğunlukla
  "ikinci oturum" demektir → bekleyip yeniden dene.
- **Sırlar**: Settings.ini'deki ID/PW, oturum anahtarları, SLV içerikleri
  **sohbete yazılmaz**, repoya konmaz. Bot yalnızca okur.
- **Test**: `python3 -m unittest discover` (5100+ test, hepsi geçiyor).

## 9. SHELLCODE YAZARKEN TİPİK HATALAR (22 Ara'da bulunanlar)

Bunlar **saatlerce** yanlış yönlendirdi; canlı testlerde tek tek
ayıklandı ve `farmex_rebuild/test_x86_asm.py` ile regresyona bağlandı.

1. `call dword ptr [X]` **IAT stili**dir: `[X]` içindeki *değeri* çağırır.
   Düz adres çağırmak için `mov eax, addr; call eax` (`x86_asm.call_abs`).
2. `push [base+disp]` *değeri* iter; **adres** için `lea` gerekir
   (`x86_asm.push_addr_base`).
3. **Koşul atlamaları 32-bit ofsetle `0F 8x rel32` kodlanır**, tek
   baytlık `85` (rel8) değil. `85` kullanılırsa CPU ofsetin sadece
   1 baytını okur ve çöp adrese atlar → `STATUS_ILLEGAL_INSTRUCTION`
   (0xC000001D). Aynı şekilde **rel32 alanı `opcode+2`'dedir**
   (0F 8x = 2 bayt) ve "sonraki komut" ofseti `pos+6`'dır.
4. **stdcall parametre sırası ters**: son push edilen = ilk parametre.
   `OpenProcess(dwDesiredAccess, bInheritHandle, dwProcessId)` →
   push sırası: pid, 0, 0x1FFFFF. Yanlış sırada çağrı sessizce
   başarısız olur (handle=0) — hata ayıklamada en çok zaman kaybettiren
   hata buydu.
5. PIC shellcode'da taban kaydı `eax` **API çağrılarında ezilir** →
   `ebx` (callee-saved) kullan; `ebx`'i handle olarak da kullanma.
6. `call $+5 ; pop reg` → `reg = kod+5`; ofsetler buna göre `-5`.
7. Kernel32 export'larının çoğu **forwarder**'dır (KernelBase'e
   yönlendirilir) → RVA hesabı çökme yaratır; `ko_bridge.resolve_export`
   forwarder'ı çözer, `module_bases_32()` hedef DLL'in **gerçek**
   tabanını ölçer (kernel32 ≠ kernelbase tabanı!).
8. `WriteFile`'ın `lpNumberOfBytesWritten` parametresi **NULL olamaz**
   (WriteProcessMemory'da olabilir) → 0 bayt yazılır.
9. Shellcode'da "sonuç yuvası" (yazılan bayt/thread handle) yazmak,
   hata ayıklamayı 10 kat hızlandırır — `BRIDGE_RESULT_OFF`.

## 9.1 Doğrulanmış çalışan zincir (sandbox)

```
atas (launcher) içine köprü yaz → pid yuvasına KO pid'ini yaz
  → köprü: OpenProcess → VirtualAllocEx → WriteProcessMemory → CreateRemoteThread
    → ajan (KO içinde) dosyaya yazdı  ✓ (uçtan uca doğrulandı)
```

## 10. KANIT DOSYALARI (bilgisayar dışında, korunuyor)

- `C:\Temp\farmex_decrypted\{Stephan,Salvatore,Damon,Richard}.bin`
  (çözülmüş SLV PE'leri)
- `C:\Temp\farmex\carved\pe_0x7b3ebc1_base0x400000_5357568.bin`
  (resmi launcher'ın bellek imajı — `Launcher.exe` geri yükleme için)
- `C:\Temp\farmex\fx-1.dmp`, `fx.dmp`, `C:\Temp\farmex_decrypted\`
  (dump'lar), `C:\Users\hakan\AppData\Local\Temp\farmex_dump\`
  (loader dump'ları), `C:\Users\hakan\OneDrive\Masaüstü\farmex_login2.pcapng`
- `C:\Users\hakan\Downloads\FarmexBot\{Settings.ini, Data\*.slv}`