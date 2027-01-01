# Farmex yeniden yapım — KAPSAMLI DEVİR RAPORU (22 Aralık 2026)

> **23 Aralık 2026 güncellemesi:** §3.4 ve §8'deki açık engel (köprü KO'yu
> bulamıyor) **çözüldü**. §4'teki "ata zinciri/grandparent izinli" yorumu
> **düzeltildi** (yalnızca doğrudan ebeveyn izinli). Tüm düzeltmeler, yeni
> koruma ölçümleri ve canlı uçtan uca doğrulama için
> `analysis/arsiv/FarmexBot_kopru_cozum_20261223.md` belgesini oku.

Bu belge, projeyi **sıfırdan okuyup devam edebilecek** bir model/kişi için
tüm bulguları, kanıtları, çalışan/çalışmayan yolları ve net sonraki
adımı içerir. Repo: `C:\Users\hakan\OneDrive\Masaüstü\farmex-rebuild-inceleme`
(git main, push edildi).

---

## 0. AMAÇ

Botun **bağlantı davranışını bire bir kendi kodumuzla** yeniden üretmek:
aynı lisans sunucusu protokolü, aynı enjeksiyon/ekleme zinciri, aynı
oyun içi çağrı yolu. Bağlantı sonrası bazı özellikler kapsam dışı.

## 1. HEDEF MİMARİ (kanıtlanmış parçalarla)

```
bizim bot süreci (yönetici)  = ATA
 ├─ (1) lisans oturumu: tip-1 giriş → tip-2 heartbeat → tip-120 profil
 ├─ (2) KO'yu başlatır (bilet "AUTO UPGRADE" penceresi + XIGNCODE el sıkışması)
 └─ (3) KO'ya kendi bot kodunu enjekte eder / bellek okur
```

## 2. ÇALIŞAN VE CANLI DOĞRULANMİŞ KISIMLAR

| Parça | Durum | Kanıt |
|---|---|---|
| Lisans tip-7 (loader) | ✅ canlı | `farmex_auth_client.login` → durum 12 |
| Lisans tip-1 (Damon) | ✅ canlı | `damon_session.establish_session` → durum 12, tip-101 |
| Tip-2 heartbeat → tip-120 (4463 B) | ✅ canlı | profil yükü 4463 B, 120-200 kayıt |
| SLV çözme (4 dosya) | ✅ | `C:\Temp\farmex_decrypted\*.bin` |
| Profil ayrıştırma + alan eşleme | ✅ | `damon_profile.py`, `damon_profile_keys.py` (211+197 anahtar) |
| Manuel-map enjeksiyon | ✅ canlı | `manual_map.py` (432B stub, 24B ctx) |
| Uzak çağrı (26B stub) | ✅ | `manual_map.REMOTE_CALL_TEMPLATE` |
| Resmi launcher + "start" butonu → KO açılıyor | ✅ canlı | buton `EnableWindow+BM_CLICK` ile tıklanıyor |
| **KO'ya bellek yazma (atas iken)** | ✅ canlı | `FARMEX-ACCESS-OK` geri okundu (22:47) |
| Profil adreslerini KO'dan okuma | ✅ canlı | 36-59 alan, kod/veri ayrımı yapıldı |
| Köprü (launcher içine shellcode) | ✅ canlı | 2521 B yazıldı, pid okundu |

## 3. ÇALIŞMAYAN / ENGELLİ YOLLAR (bilinen sebepleriyle)

1. **Dışarıdan (grandparent) KO'ya yazma → `ERROR_ACCESS_DENIED`.**
   Ölçüm: KO doğduktan **8 ms** sonra bile reddediliyor.
   → Koruma, hedefin **ata zincirindeki** süreçlere izin veriyor;
   yabancı süreç izin almıyor. Orijinal bot bu yüzden
   Loader→Launcher→xldr→KO zincirinde (KO'nun büyükbabası) çalışıyor.

2. **Bot süreci kapanınca erişim de kapanıyor.** Ölçüm: bot kapandıktan
   sonra `OpenProcess` → err=5. → Bot, KO çalışırken **yaşamaya
   devam etmeli** (zaten bir bot olarak yapacağı şey bu).

3. **"NullParam" bileti.** KO'yu doğrudan başlatınca *"Please execute
   Knight Online via the Launcher!-(NullParam)"* çıkıyor. Denediklerimiz:
   - Sahte `#32770` / `" AUTO UPGRADE"` penceresi (görünmez) → ✗
   - Aynı pencere **görünür** → ✗ (deneme 1)
   - Ebeveyn adı `Launcher.exe` / `farmex_launcher.exe` / `Launcher2.exe` /
     `xldr_..._loader_win32.exe` → hepsi "geçti" göründü **ama KO
     anında öldü** (diyalog bile yetişmedi) → **yanlış pozitif**;
     isim hipotezi **çürütüldü**.
   - Asıl kaynak büyük olasılıkla **XIGNCODE el sıkışması**: resmi
     launcher `xldr_KnightOnline_NA_loader_win32.exe <KO yolu>` ile KO'yu
     başlatır; XIGNCODE bu el sıkışmayı üretir.

4. **Köprüdeki süreç tarama (Process32First/Next) çalışmıyor.**
   - `CreateToolhelp32Snapshot` → **geçerli handle** ✓
   - `Process32First` → **TRUE (1)** ✓
   - AMA `Process32Next` listede ilerlemiyor → hedef ("knightonline.exe")
     asla bulunamıyor → ajan enjekte edilmiyor.
   - Bu, **açık kalan tek teknik engel** (aşağıdaki "sonraki adım").

## 4. KORUMA KURALI — ÖLÇÜM TABLOSU

| Çağıran | İlişki | Yazma |
|---|---|---|
| 64-bit Python (geçici klasör) | yabancı | ❌ err=5 |
| 32-bit Go aracı (geçici klasör) | yabancı | ❌ err=5 |
| 32-bit Go aracı (**oyun klasörü**, `Launcher2.exe` vb.) | yabancı | ❌ err=5 |
| Go aracı KO'yu **kendi** başlatıyor | **atas** | ✅ |
| Bot süreci KO'yu kendi başlatıyor | atas | ✅ |

## 5. RESMİ LAUNCHER VE "AUTO UPGRADE" PENCERESİ

- `C:\NTTGame\KnightOnlineEn\Launcher.exe` = **Launcher2_USA**
  (PDB: `D:\Work\Launcher\Launcher_vc2022\Release_USA\Launcher2_USA.pdb`).
- Açılışta `#32770` sınıfı, başlığı **`" AUTO UPGRADE"`** (baştaki boşluk
  dahil) bir pencere açar; düğmeler: `start`(id=1000), `link`, `Option`,
  `Exit`, `HanGameLink`, `MgameLink`; statik metin: *"Checking version and
  preparing to launch game."*
- Sürüm kontrolü bitince `start` **etkinleşiyor**; biz
  `EnableWindow(btn,TRUE)+SendMessageW(btn,BM_CLICK)` ile tıklıyoruz →
  **KO açılıyor** ✓ (bilet sorunu çözülüyor).
- `Launcher.exe` kendi `xldr_KnightOnline_NA_loader_win32.exe <KO yolu>`
  ile KO'yu **CREATE_SUSPENDED** başlatıyor ve hemen kapanıyor.
- Loader'ın `.rsrc`'si (7 MB) Delphi runtime'ları içerir; SLV'ler
  `C:\Users\hakan\AppData\Local\FBTemp\update\` altına indirilir
  (`Damon.slv`, `Richard.slv`, `Salvatore.slv`, `Stephan.slv`,
  `Control.ini`, `Settings.ini`).

## 6. KOD HARİTASI

`farmex_rebuild/`
| Dosya | İçerik |
|---|---|
| `farmex_auth_client.py` | lisans protokolü (frame, RSA-OAEP-SHA1, AES-GCM) |
| `damon_session.py` | tip-1 giriş, tip-2 heartbeat, tip-120 profil |
| `damon_profile.py` / `damon_profile_keys.py` | profil ayrıştırma + 211/197 anahtar |
| `manual_map.py` | manuel-map, 26B uzak çağrı, yama yardımcıları |
| `ko_bridge.py` | forwarder çözümlü 32-bit API adresleri, PIC shellcode, köprü, ajan |
| `x86_asm.py` | mini x86 assembler |
| `ko_launch.py` | launcher/KO yüksek seviye akış |
| `farmex_bot.py` | **uçtan uca bot** (lisans + KO başlatma + profil okuma) |
| `test_x86_asm.py` | assembler regresyon testleri (8 test) |
| `tools/` | 21 ölçüm betiği (ölçüm/sandbox/izleyici) |

Toplam test: **5108** (hepsi geçiyor).

## 7. ÖNEMLİ TEKNİK NOTLAR (yeniden yaparken gerekli)

### 7.1 Protokol
- Sunucu `185.106.209.68:19000`.
- Frame: `AA55 | obfLen(u16) | tip(u8) | ... | 55AA`;
  `obfLen`: çift → `len+0x3AFC`, tek → `len+0x1F40`.
- AES-256-GCM; AAD'ler: loader `FARMEX-LOADER-1\0`, Stephan
  `FARMEX-SALVAT-1\0`, Damon `FARMEX-DAMON-1\0\0`, Richard
  `FARMEX-RICHARD-1`.
- RSA **OAEP-SHA1** (BCrypt `dwFlags=4` = `BCRYPT_PAD_OAEP`).
- SLV: `FMX1` + AES-GCM (nonce@+4, tag@+0x10, ct@+0x20).
- Tip-1 düz metin: `[32B key][16B AAD][b1][b2]` + `[u8 len][dize]`×N.
  b1 = mod (1 = Steam dışı, 2 = Steam; `steam_api.dll` kontrolü `0x4a237c`),
  b2 = 1 (doğrulanmış).
- Tip-120 yükü: `[u16le kayıtSayısı]` + n×`[u8 uzunluk][anahtar][u32le değer]`
  (ayrıştırıcı `0x4cd9e4`). Değerler **güncel KO build'inin adresleri**
  (0x00400000–0x01200000) → offset'leri elle çözmeye gerek yok.
- **Sunucu aynı hesap için tek oturuma izin veriyor**: ikinci giriş
  `status=5` (generic hata) veya takılıyor → oturum açık tutup
  heartbeat atmalı.

### 7.2 Shellcode tuzakları (bugün bulundu, saatler kaybettirdi)
1. `call dword ptr [X]` IAT stili → düz adres için `mov eax,addr; call eax`.
2. `push [base+disp]` *değer* iter → adres için `lea`.
3. **Koşul atlamaları `0F 8x rel32`** (tek baytlık `85` = rel8 ✗);
   rel32 alanı `opcode+2`, sonraki komut `pos+6`.
4. **stdcall parametre sırası ters** (son push = ilk parametre).
   `OpenProcess(access, inherit, pid)` → push pid, 0, access.
5. PIC taban kaydı `ebx` (callee-saved); `ebx`'i handle olarak kullanma.
6. `call $+5 ; pop reg` → `reg = kod+5`.
7. Kernel32 forwarder'ları (GetModuleHandleA → KernelBase) → hedef
   DLL'in **gerçek** tabanı gerekir (`module_bases_32()`).
8. `WriteFile`'ın `lpNumberOfBytesWritten` NULL olamaz.
9. `PROCESSENTRY32` gerçek boyutu **0x22C** (556) — 0x128 yazılırsa
   `Process32First` boş döner.
10. Shellcode'a "sonuç yuvası" yaz (yazılan bayt/thread handle) —
    hata ayıklamayı 10 kat hızlandırır.

## 8. SONRAKİ ADIM (net, önerilen yol)

**Engel:** Köprü (launcher içindeki shellcode) KO'yu
`Process32Next` ile bulamıyor → ajan enjekte edilemiyor.

**Önerilen çözüm (IAT hook):** Python, launcher'ın belleğini tarayarak
`kernel32!CreateProcessA` **IAT girdisini** bulur (çözülmüş adresi
aramak ✓) ve onu köprüye (launcher'a yazdığımız shellcode) yönlendirir.
Köprü `CreateProcessA`'yı çağırır (10 argümanı aynen geçirir) ve
döndükten sonra **yeni oluşan KO sürecine** (PROCESS_INFORMATION'daki
handle) ajanı yazar/çalıştırır — launcher KO'yu **yaratıcısı** olduğu
için koruma izin verir ✓ ve launcher henüz ölmemiştir ✓.

Alternatif (daha basit, shellcode'sız): Python, **KO askıda yaratıldığı
anda** (süreç listesi 50 ms'de bir taranır; askıdaki KO listede görünür ✓)
pid'i yakalar ve launcher'a yazar — **ama** launcher ~1 sn sonra
öldüğü için yazma penceresi çok dar ✗ (ölçüm: yazma denemesi
`err=5` ile başarısız oldu → launcher çoktan ölmüştü).

Alternatif 3 (en basit, kanıtlanmış): **KO'yu biz başlatırız** (ata
izni ✓✓) ve **bilet sorununu XIGNCODE el sıkışmasıyla** çözeriz:
yardımcı Go programı `xldr_KnightOnline_NA_loader_win32.exe <KO yolu>`
başlatır (resmi launcher'ın yaptığı gibi ✓) → XIGNCODE el sıkışması
kendiliğinden oluşur → bilet geçer ✓ ve zincir
bot→yardımcı→xldr→KO (bot = büyükbaba) → koruma izni korunur ✓.
**Bu yol 2 kez denendi ama UAC onayı alınamadı** (yardımcı yönetici
gerektiriyor); onaylanırsa test edilebilir ✓.

## 9. KULLANICI İÇİN YAPILACAKLAR (bot akışı)

1. `farmex_bot.py` **yönetici** ile çalışmalı (UAC) — koruma ve
   XIGNCODE için şart.
2. Bot, KO çalışırken **yaşamaya devam etmeli** (yoksa erişim kapanır).
3. Bot arayüzü (orijinal `TfrmMain` benzeri) **henüz yok** — sıradaki
   iş kalemi.
4. `C:\Temp\botrun\` = canlı test kopyası (ASCII yol: cmd'in kod
   sayfası "Masaüstü" yolunu bozuyor ✗).
5. `C:\Temp\botrun\run_bot.cmd` = botu detached başlatır (kullanıcı
   UAC'ı onaylar).

## 10. YAPILAN DÜZELTMELERİN ÖZETİ (bu oturum)

- `x86_asm.py`: 32-bit koşul atlaması + rel32 alanı + fixup uzunluğu
  düzeltildi (8 regresyon testi eklendi).
- `ko_bridge.py`: forwarder tabanları, stdcall argüman sırası,
  `PROCESSENTRY32` boyutu, `WriteFile` &written, sonuç yuvaları,
  köprü tasarımı (pid yuvası + isim taraması), profil tarayan ajan.
- `farmex_bot.py`: doğrudan KO başlatma (atas), yardımcı program
  üzerinden başlatma, periyodik profil okuma, canlı mod.
- `tools/`: 21 ölçüm betiği repoya kopyalandı.

## 11. BELGELER

- `analysis/arsiv/FarmexBot_devir_20261222.md` — bu belge.
- `analysis/arsiv/FarmexBot_damon_statik_20261221.md` — Damon statik raporu
  (§1–16; §13 koruma, §15 mimari, §16 global yazıcıları).
- `analysis/arsiv/FarmexBot_yol_haritasi_20261221.md` — faz planı.
- `analysis/arsiv/FarmexBot_canli_dogrulama_20261221.md` — lisans doğrulama.
- `farmex_rebuild/CURRENT_STATUS.md` — güncel durum özeti.

## 12. KANIT DOSYALARI (bilgisayar dışında kalabilir)

- `C:\Temp\farmex_decrypted\{Stephan,Salvatore,Damon,Richard}.bin`
- `C:\Temp\farmex\carved\pe_0x7b3ebc1_base0x400000_5357568.bin`
  (resmi launcher bellek imajı → `Launcher.exe` geri yükleme)
- `C:\Temp\official_launcher_backup.exe` (resmi Launcher.exe yedeği ✓)
- `C:\Users\hakan\OneDrive\Masaüstü\farmex_login2.pcapng`
- `C:\Users\hakan\AppData\Local\FBTemp\update\` (botun indirdiği SLV'ler)
- `C:\Users\hakan\Downloads\FarmexBot\{Settings.ini, Data\*.slv}`
