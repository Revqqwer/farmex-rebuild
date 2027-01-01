# Devir Promptu — FarmexBot Yeniden Yapım (23 Aralık 2026)

Aşağıdaki metni yeni modele **doğrudan** ver. Tek başına okunabilir; ek belge
gerekmez (gerekirse repodaki `analysis/arsiv/FarmexBot_devir_20261223.md` ve
`analysis/arsiv/FarmexBot_kopru_cozum_20261223.md` referans verilir).

---

Bir önceki modelin kaldığı yerden devam et ve onun yapamadığı şeyleri düzelt.
Önce şu belgeleri oku (sırayla):
1. `analysis/arsiv/FarmexBot_devir_20261223.md`  ← ANA devir belgesi (amaç, doğrulanmış
   mimari, tam olarak nerede takıldık, yol haritası, tuzaklar, dosya haritası)
2. `analysis/arsiv/FarmexBot_kopru_cozum_20261223.md` ← köprü/RPC/ajan çözümü ayrıntısı
3. `farmex_rebuild/CURRENT_STATUS.md`
4. `farmex_rebuild/farmex_bot.py`, `ko_bridge.py`, `x86_asm.py`, `manual_map.py`,
   `tools/live_rpc.py`

## AMAÇ
Botun **bağlantı davranışını bire bir kendi kodumuzla** yeniden üretmek: aynı
lisans protokolü, aynı enjeksiyon/ekleme zinciri, aynı oyun içi çağrı yolu.
Bağlantı sonrası bazı özellikler kapsam dışı.

## ORTAM
- Repo: `C:\Users\hakan\OneDrive\Masaüstü\farmex-rebuild-inceleme`
  (git `main`, `origin https://github.com/Revqqwer/farmex-rebuild.git`, son
  commit `3f95b9a`). **Commit/push yalnızca kullanıcı isterse.**
- Oyun: `C:\NTTGame\KnightOnlineEn` (yeniden kuruldu; oyun dosyalarına ASLA
  dokunma — önceki model dosyaları bozmuştu).
- Canlı test kopyası (ASCII yol şart): `C:\Temp\botrun`.
- Kimlik: `C:\Users\hakan\Downloads\FarmexBot\Settings.ini` (`[BOT] ID/PW`).
  **ID/PW ve oturum anahtarları asla sohbete/loga yazılmaz.**
- Testler: `cd farmex_rebuild; python -m unittest discover` → **5137 geçiyor**.
- Yönetici (UAC) gerekir. Kullanıcı oyundaysa süreçlere dokunma; onay almadan
  oyunu kapatma.

## CANLI DOĞRULANMIŞ MİMARİ
```
bot (yönetici python)
 ├─ 1) lisans: tip-1 giriş → tip-2 heartbeat → tip-120 profil (4463 B)
 ├─ 2) resmi Launcher.exe'yi başlatır (bot'un çocuğu)
 ├─ 3) Launcher İÇİNE köprü + ajan + keep-alive yazar; 'start' butonuna
 │      içeriden tıklar (EnableWindow + SendMessageW BM_CLICK)
 └─ 4) Launcher KO'yu DOĞRUDAN yaratır (KO ppid = Launcher); ajanı KO'ya enjekte eder
```
- **Koruma kuralı (DÜZELTİLDİ):** KO'ya bellek yazma **yalnızca doğrudan
  ebeveyn** (Launcher) için izinli; torun/büyükbaba → `err=5`. Önceki
  "ata zinciri/grandparent OK" iddiası YANLIŞTI (o OK'ler sahte KO = ping
  kopyası testleriydi). KO açıldıktan sonra Launcher belleğine dışarıdan
  RPM/WPM de `err=5`.
- Launcher, KO doğduktan ~0,1–0,3 sn sonra çıkış kodu 0 ile kapanır; bu yüzden
  `ExitProcess`/`TerminateProcess` IAT girdileri `Sleep(-1)` hang stub'ına
  yönlendirilir (`patch_remote_iat`, `build_hang_stub`).

## YAPILAN GELİŞTİRMELER (hepsi kendi kodumuz, testli)
- `ko_bridge.py`:
  - `build_bridge_shellcode`: ANSI→`Process32FirstW/NextW`, `have_pid`,
    `wait_pid` dönüşü, başarısız enjeksiyonda yeniden deneme, aşama izleme
    (`--trace`). Veri alanları kodun uzağında (pid 0x1000, entry 0x1100,
    sonuç 0x1400, ajan 0x2000, trace 0x3000).
  - `build_profile_scan_agent`: KO içinde profil adreslerini
    `ReadProcessMemory(-1,...)` ile güvenle okur, 300 ms'de bir dosyayı yeniden
    yazar (34/36 değerli canlı doğrulandı).
  - `build_call_probe_agent`: KO içinden stdcall/Delphi-register çağrı. Canlı:
    `GetCurrentProcessId()`=KO pid, `GetModuleHandleA(0)`=0x400000.
  - `build_self_manual_map_agent`: KO içinde PE eşleme (`MANUAL_MAP_STUB`
    432 B, import/reloc + DllMain). Canlı: taban 0x20f0000, DllMain=1,
    verify=0xDEADBEEF.
  - `build_memory_sampler_agent`: profil adreslerinden 32 B örnekler
    (`farmex_bot --sample` capstone ile disassemble eder).
  - `build_vitals_probe_agent`: HP/MP işaretçi zinciri
    (`+0x6d4/+0x6d8/+0xd5c/+0xd60`; `SOURCE_VERSIONS.md`).
  - **`build_rpc_bridge` (en yeni/ana altyapı):** Launcher içinde kalıcı RPC
    thread. Python komut dosyası yazar, köprü uygular, sonuç dosyasına yazar.
    `op`: 0 READ, 1 WRITE, 3 **EXEC** (KO'ya herhangi bir ajanı gönderip
    `VirtualAllocEx+WPM+CreateRemoteThread` ile çalıştırma). Erişim maskesi
    `cmd+0x48` ile ayarlanır. EXEC sayesinde **oyunu yeniden açmadan** sonsuz
    deneme yapılabilir.
  - `patch_remote_iat`, `build_hang_stub` (launcher keep-alive).
- `farmex_bot.py`: uçtan uca; `fetch_profile`, `--sample/--vitals/--trace`,
  `parse_*_dump`, `report_bridge_trace`.
- `tools/live_rpc.py`: tek koşuluk canlı RPC deneyi (`--replace` mevcut örneği
  kapatır; bitince testin açtığı oyunu kendisi kapatır). Maske merdiveni +
  profil değerleri + HP/MP zinciri + KO içi çağrı doğrulaması yapar.

## TAM OLARAK NEREDE TAKILDIK (çözülmesi gereken tek engel)
Canlı `tools/live_rpc.py --replace` koşusu **lisans sunucusunda** takıldı:
- `damon_session.establish_session` sürekli **durum 5** dönüyor.
- Neden: sunucu aynı hesap için **TEK oturum** izin veriyor; oyun 22:57'de
  zorla kapatıldığı için eski oturum sunucuda hâlâ "açık" sayılıyor. Elle
  tek deneme ve 3 mod/flag kombinasyonu da aynı sonucu verdi; sunucu tip-101
  yerine tip-104 (red) döndürüyor.
- Araç 12 dk yeniden denedi, oturum düşmedi; kullanıcı uzun beklemeyi reddetti.
- **Kodda hata yok** — bu bir sunucu/oturum durumu. Oyun tekrar açılıp menüden
  düzgün çıkış yapılması ya da oturumun doğal zaman aşımı oturumu serbest
  bırakabilir.

## YAPILACAK İŞLER (öncelik)
1. Lisans oturumu açıldığında `python tools\live_rpc.py --replace` (yönetici,
   tek UAC onayı) ile **tüm canlı ölçümü tek koşuda** al: maske merdiveni
   (koruma hangi hakları veriyor?), profil değerleri, HP/MP adayı, KO içi
   çağrı. Gerekirse oturumun düşmesi için kullanıcıyla koordinasyonu yönet
   (aynı hesaba tekrar tekrar bağlanmak oturumu uzatabilir).
2. HP/MP alanlarını sabitle → `damon_profile` ile okuma.
3. Damon/Salvatore'un uzak çağrı zincirini kendi kodumuzla yeniden üret
   (RPC EXEC mekanizması bu yeteneği zaten sağlıyor).
4. `TfrmMain` benzeri arayüz.

## TUZAKLAR (tekrar düşme)
- ANSI≠W: UTF-16LE karşılaştırma için `Process32FirstW/NextW`; `PROCESSENTRY32W`
  = 0x22C.
- stdcall: son push = ilk parametre (`CreateFileA` 7 arg, `OpenProcess` 3 arg).
- eax/ecx/edx volatile; `push_addr_base` eax'i ezer (değeri önce koru).
- Koşul atlaması `0F 8x rel32`; PIC `call $+5; pop ebx`.
- Köprü kodu veri alanlarına taşmasın (kod ~0x3F0 B).
- Hedef içinde ham `mov` yerine `ReadProcessMemory(-1,...)` (KO çökmesin).
- PowerShell/cmd Unicode yol ("Masaüstü") bozulur → `C:\Temp\botrun` veya
  PowerShell `Start-Process` Unicode argüman.
- Oyun dosyalarına yazma; kimlik bilgisi/oturum anahtarı loglama.

## TEST
`cd farmex_rebuild; python -m unittest discover` → 5137 geçiyor. Değişiklik
sonrası mutlaka çalıştır. `test_ko_bridge.py`, `test_live_rpc.py` gerçek
istemci/köprüyü sandbox'ta sınar (oyun gerekmez).
