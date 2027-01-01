# Farmex yeniden yapım — DEVİR BELGESİ (23 Aralık 2026, akşam)

Bu belge, projeyi devralacak model/kişi için **her şeyi** içerir: amaç,
doğrulanmış mimari, bugüne kadarki geliştirmeler, tam olarak nerede
takıldığımız, yol haritası ve yeniden yaparken düşülecek tuzaklar.

## 0. AMAÇ

Botun **bağlantı davranışını birebir kendi kodumuzla** yeniden üretmek:
aynı lisans sunucusu protokolü, aynı enjeksiyon/ekleme zinciri, aynı oyun
içi çağrı yolu. Bağlantı sonrası bazı özellikler kapsam dışı.

## 1. REPO VE ORTAM

- Repo: `C:\Users\hakan\OneDrive\Masaüstü\farmex-rebuild-inceleme`
  (git `main`, `origin https://github.com/Revqqwer/farmex-rebuild.git`).
  Son commit: `55ca413` + bu belgenin commit'i.
- Oyun: `C:\NTTGame\KnightOnlineEn`
  - `Launcher.exe` = resmi `Launcher2_USA` (PDB
    `D:\Work\Launcher\Launcher_vc2022\Release_USA\Launcher2_USA.pdb`).
  - `XIGNCODE\xldr_KnightOnline_NA_loader_win32.exe` (22 MB).
  - `KnightOnLine.exe` (~7 MB).
- Canlı test kopyası (ASCII yol şart): `C:\Temp\botrun`.
- Kimlik: `C:\Users\hakan\Downloads\FarmexBot\Settings.ini` (`[BOT] ID/PW`).
  **ID/PW ve oturum anahtarları asla loga/sohbete yazılmaz.**
- Testler: `cd farmex_rebuild; python -m unittest discover`
  → **5137 test geçiyor**.
- Yönetici (UAC) oyun ve bazı erişim işlemleri için şart.

## 2. DOĞRULANMIŞ MİMARİ (canlı)

```
bot (yönetici python)
 ├─ 1) lisans oturumu: tip-1 giriş → tip-2 heartbeat → tip-120 profil
 ├─ 2) resmi Launcher.exe'yi başlatır (bot'un çocuğu)
 ├─ 3) Launcher'ın İÇİNE köprü+ajan yazar; 'start' butonuna içeriden tıklar
 │      (EnableWindow + SendMessageW BM_CLICK)
 └─ 4) Launcher KO'yu DOĞRUDAN yaratır (KO ppid = Launcher) ve hemen kapanır
        → köprü (Launcher içinde) KO'nun doğrudan ebeveyni olduğundan
          KO'ya yazabilir; ajanı KO'ya enjekte eder
```

**Koruma kuralı (23 Ara canlı, DÜZELTİLDİ):** KO'ya bellek yazma
**yalnızca doğrudan ebeveyne** izinli. Torun (grandparent) →
`VirtualAllocEx err=5`. Önceki "ata zinciri/grandparent izinli" iddiası
**yanlıştı**: o `OK` satırları sahte KO (ping kopyası) testleriydi.
KO açıldıktan sonra Launcher belleğine dışarıdan RPM/WPM de `err=5` olur
(`OpenProcess` yine başarılı olabilir).

**Launcher ömrü:** KO doğduktan ~0,1–0,3 sn sonra **çıkış kodu 0** ile
kapanır. Bu yüzden `ExitProcess`/`TerminateProcess` IAT girdileri
`Sleep(-1)` hang stub'ına yönlendirilerek yaşatılır
(`ko_bridge.patch_remote_iat`, `build_hang_stub`).

## 3. ÇALIŞAN PARÇALAR (kendi kodumuz)

| Parça | Modül | Kanıt |
|---|---|---|
| Lisans tip-1/2/120 | `damon_session`, `damon_profile` | canlı durum 12, profil 4463 B |
| Profil ayrıştırma | `damon_profile`, `damon_profile_keys` | 133–208 kayıt, 36–61 KO adresi |
| Launcher başlatma + tıklama | `farmex_bot.find_launcher_dialog`, `build_click_shellcode` | canlı KO doğdu |
| Köprü (süreç bulma + enjeksiyon) | `ko_bridge.build_bridge_shellcode` | canlı: ajan KO'ya yazıldı |
| KO içi bellek okuma (döngü) | `build_profile_scan_agent` | canlı 34/36 değerli |
| KO içi çağrı | `build_call_probe_agent` | canlı `GetCurrentProcessId`=KO pid, `GetModuleHandleA`=0x400000 |
| KO içi PE manual-map | `build_self_manual_map_agent` (+`MANUAL_MAP_STUB`) | canlı taban 0x20f0000, DllMain=1, verify=0xDEADBEEF |
| KO içi kod örnekleme | `build_memory_sampler_agent` | canlı disassembly |
| HP/MP zinciri | `build_vitals_probe_agent` | sandbox |
| Kalıcı RPC köprüsü | `build_rpc_bridge` | sandbox (oku/yaz/EXEC) |
| Launcher keep-alive | `patch_remote_iat`, `build_hang_stub` | canlı (IAT 2 girdi) |

## 4. KALICI RPC KÖPRÜSÜ (en yeni altyapı)

`ko_bridge.build_rpc_bridge(api, cmd_yolu, res_yolu)`:
- Launcher içinde **kalıcı** thread; Python `cmd` dosyasını yazar, köprü
  50 ms'de bir okur, uygular, `res` dosyasına sonucu yazar.
- Komut (0x1000 B): `[magic][seq][op][pid][addr][size][fn][mode][nargs]
  [args8][+0x48 mask][+0x100 kod/veri]`.
- Sonuç (0x500 B): `[magic][seq][status][eax][edx][err][size][+0x100 veri]`.
- `op`: 0 READ, 1 WRITE, 3 **EXEC** (komuttaki ajanı KO'da
  `VirtualAllocEx+WPM+CreateRemoteThread` ile çalıştırır).
- `EXEC` sayesinde çağrı sondası / HP-MP / self-map ajanları **aynı oyun
  oturumunda tekrar tekrar** koşturulabilir; oyunu yeniden açmak gerekmez.
- `tools/live_rpc.py`: tek koşuluk canlı deney sürücüsü (maske merdiveni +
  profil değerleri + HP/MP zinciri + KO içi çağrı; `--replace` mevcut test
  örneğini kapatır, bitince testin açtığı oyunu kendisi kapatır).

## 5. TAM OLARAK NEREDE TAKILDIK (23 Aralık akşamı)

Canlı RPC koşusu **lisans sunucusunda** takıldı:

- `damon_session.establish_session` sürekli **durum 5** (genel hata)
  döndürüyor. Bilinen neden: **sunucu aynı hesap için TEK oturuma izin
  veriyor**; önceki oturum henüz düşmemiş.
- Oyun istemcisi (hesap oyun içinde, karakter QuickRaGeR) 22:57'de zorla
  kapatıldı; sunucu hesabı bir süre daha "çevrimiçi" sayıyor olabilir
  (oturum zaman aşımı). Sonraki denemeler 22:57–23:05 arasında hep durum 5.
- `farmex_bot.fetch_profile` bu durumda **12 dakika** yeniden deneyecek
  şekilde güncellendi (`attempts=6`, her deneme 120 sn, 10 sn aralık).
  Araç arka planda çalışırken bu belge yazıldı.
- **Çözüm:** oturum zaman aşımını beklemek (araç kendisi bekler) ya da
  oyun istemcisini düzgün (logout ile) kapatmak. Sonra tek komut:
  `python tools\live_rpc.py --replace` (yönetici, tek UAC onayı).

## 6. YOL HARİTASI

1. Lisans oturumu açıldığında: `tools\live_rpc.py --replace` çalıştır
   → maske merdiveni (koruma hangi hakları veriyor?), profil değerleri,
   HP/MP zinciri, KO içi çağrı doğrulaması aynı oturumda.
2. HP/MP alanlarını sabitle → `damon_profile` ile okuma.
3. Damon/Salvatore'un yaptığı uzak çağrı zincirini kendi kodumuzla
   yeniden üret (profil adreslerinden KO fonksiyonu çağırma; RPC `EXEC`
   mekanizması bu yeteneği zaten sağlıyor).
4. Arayüz (orijinal `TfrmMain` benzeri).

## 7. TUZAKLAR / DERSLER (yeniden yaparken kaçın)

- `Process32First/Next` **ANSI ≠ W**: isim karşılaştırması UTF-16LE ise W
  kullan. 32-bit `PROCESSENTRY32W` boyutu **0x22C**.
- stdcall: **son push = ilk parametre**. `CreateFileA(yol, erişim,
  paylaş, güvenlik, açma, bayrak, şablon)` için push sırası: şablon,
  bayrak, açma, güvenlik, paylaş, erişim, yol. (`OpenProcess(erişim,
  miras, pid)` → push pid, 0, erişim.)
- API çağrıları **eax/ecx/edx'i ezer**; kalıcı değerler `ebx/esi/edi/ebp`
  (callee-saved) veya bellekte. `push_addr_base` varsayılan olarak `eax`
  kullanır → saklanacak değeri önce başka kayda al.
- Koşul atlamaları `0F 8x rel32` (tek baytlık `85` rel8 değil).
- PIC taban: `call $+5; pop ebx` → `ebx = kod+5`; tüm disp'ler `ebx`'ye göre.
- Köprü/ajan **kod uzunluğu** veri alanlarına yaklaşmamalı (0x1000+ alanlara
  taşındı; kod ~0x3F0 olabiliyor).
- Ham `mov` ile okumak geçersiz adreste **hedefi çökertir**; hedef içinde
  `ReadProcessMemory(-1, ...)` kullan (güvenli).
- Oyun klasörüne yazma yok (önceki model dosyaları bozmuştu; oyun yeniden
  kuruldu). Her şey `C:\Temp\botrun` / repo içinde.
- PowerShell/cmd'de ASCII olmayan yol ("Masaüstü") sorun çıkarır →
  `C:\Temp\botrun` kopyası kullan veya PowerShell `Start-Process` ile
  Unicode argüman geçir.

## 8. DOSYA HARİTASI (23 Ara değişen/eklenen)

- `farmex_rebuild/ko_bridge.py` — köprü, RPC, tüm KO içi ajanlar, IAT.
- `farmex_rebuild/farmex_bot.py` — uçtan uca bot; `fetch_profile`,
  `--sample/--vitals/--trace`, `parse_*_dump`.
- `farmex_rebuild/x86_asm.py` — mini assembler (`call_mem_base`,
  `rep_movsb`, 32-bit imm maskesi).
- Testler: `test_ko_bridge.py`, `test_farmex_bot.py`, `test_live_rpc.py`,
  `test_x86_asm.py`.
- Araçlar: `tools/live_rpc.py`, `tools/live_bridge_test.py`,
  `tools/live_chain_measure.py`, `tools/bridge_scan_diag.py`.
- Belgeler: `analysis/arsiv/FarmexBot_kopru_cozum_20261223.md` (ayrıntılı),
  `analysis/arsiv/FarmexBot_KAPSAMLI_RAPOR_20261222.md` (önceki devir,
  §3.4/§8 çözüldü notuyla), `farmex_rebuild/CURRENT_STATUS.md`.
