# Farmex köprüsü — çözüm raporu (23 Aralık 2026)

> Önceki devir belgesi (`FarmexBot_KAPSAMLI_RAPOR_20261222.md`) §8'deki
> açık engel ("köprü KO'yu bulamıyor") **çözüldü**. Bu belge düzeltmeleri,
> düzeltilmiş ölçüm kurallarını ve canlı doğrulamayı içerir.

## 1. Sonuç: çalışan uçtan uca akış

```
bot (yönetici python)
 └─ resmi Launcher.exe (bot'un çocuğu)          ← köprü + ajan + keep-alive buraya yazılır
     └─ KnightOnLine.exe (Launcher'ın DOĞRUDAN çocuğu)
          └─ ajan (KO içinde thread)            ← profil adreslerini RPM(-1,...) ile okur
                                                  ve 12B kayıtları dump dosyasına yazar
```

1. Bot lisans oturumu açar (tip-1 → durum 12, tip-120 profil 4463 B).
2. Resmi Launcher'ı başlatır; `start` butonu etkinleşince tıklar.
3. Launcher'a **köprü + profil-tarama ajanı** yazar; `ExitProcess`/
   `TerminateProcess` IAT girdilerini **hang stub'ına** yönlendirir
   (launcher KO'yu yarattıktan hemen sonra kapanmasın diye).
4. Köprü (launcher içinde) KO'yu isimle bulur (veya pid yuvasından alır),
   KO'nun **doğrudan ebeveyni** olduğu için `OpenProcess/VirtualAllocEx/
   WriteProcessMemory/CreateRemoteThread` izinlidir → ajanı KO'ya yazar.
5. Ajan KO içinde 300 ms'de bir profil adreslerini okur, dosyayı baştan
   yazar. Bot dosyayı çözümleyip değerleri raporlar.

## 2. Düzeltilmiş koruma kuralları (canlı ölçüm, 23 Aralık)

| Bulgu | Ölçüm |
|---|---|
| KO'ya yazma **yalnızca doğrudan ebeveyne** izinli | `python → Launcher → KO` zincirinde python (torun) `VirtualAllocEx err=5` |
| "Ata zinciri/grandparent izinli" iddiası **yanlış** | Eski `OK` satırları sahte KO (ping kopyası) testleriydi; gerçek KO satırları hep FAIL |
| KO'nun doğrudan ebeveyni **Launcher** | `ppid = Launcher.exe` (xldr ayrı süreç) |
| Launcher normal çıkış kodu **0** ile kapanıyor | Crash değil; çıkış `ExitProcess` üzerinden |
| KO açıldıktan sonra launcher belleğine dışarıdan erişim | `OpenProcess` OK; `RPM/WPM err=5` (keep-alive'dan sonra da böyle) → pid yuvası yazılamaz, köprü isim taramasıyla çalışır |

## 3. Bulunan ve düzeltilen hatalar

### Köprü (`ko_bridge.build_bridge_shellcode`)
1. **ANSI/W uyumsuzluğu**: `Process32First/Next` (ANSI) çağrılıp isim UTF-16LE
   DWORD'larıyla karşılaştırılıyordu → hiçbir süreç eşleşmiyordu.
   Entry tamponunda ANSI `"PING.EXE\0"` ve arkasında önceki turdan kalan
   `"ine.exe\0"` kalıntısı vardı; bu, Next'in aslında ilerlediğini de
   kanıtladı (önceki "Next ilerlemiyor" teşhisi yanlıştı).
   **Fix:** `Process32FirstW/NextW`.
2. **Pid ezilmesi**: Tarama eşleşince `got_pid` etiketi pid yuvasını (0)
   yeniden okuyup bulunan pid'i `edi`'den eziyordu.
   **Fix:** `have_pid` etiketi; tarama yolu doğrudan oraya atlar.
3. **Yuva gecikmesi**: Tarama başarısız turda `find_loop`'a dönüyor, pid
   yuvası bir daha okunmuyordu.
   **Fix:** `wait_pid`'e dön.
4. **Erken/geçici red**: `VirtualAllocEx`/`WriteProcessMemory`/
   `CreateRemoteThread` başarısız olunca `ret` edip bir daha denemiyordu;
   KO askıda/henüz hazır değilken enjeksiyon kaçıyordu.
   **Fix:** 30 ms bekle, baştan dene.

### Ajanlar
5. `build_dump_agent`: taban store'u `base_off - 5` düzeltmesi olmadan
   yazılıyordu → `FARMEXA1` magic'i bozuluyordu. **Fix:** `-5`.
6. `build_profile_scan_agent`:
   - İkinci seviye okumada `ecx` (tampon işaretçisi) değerle eziliyordu →
     yanlış adrese yazma + `WriteFile` yanlış tampon. **Fix:** değeri `edx`'te
     tut, `ecx`'i çağrı öncesi/sonrası yeniden hesapla.
   - Ham `mov` ile okuma geçersiz adreste KO'yu çökertiyordu.
     **Fix:** `ReadProcessMemory(-1, ...)` + alanları 0'a ön-temizle
     (okunamayan adres 0 döner, KO çökmez).
   - `push_addr_base` (tmp=`eax`) ikinci RPM çağrısında `lpBaseAddress`
     değerini eziyordu. **Fix:** değeri `edx`'te koru.
   - Tek seferlik okuma KO yeni doğarken globalleri 0 yakalıyordu.
     **Fix:** 300 ms döngü + `SetFilePointer(0)`; her turda kayıtları
     baştan yazar.
   - `kernel32_api_addresses`: `Process32FirstW/NextW`, `ReadProcessMemory`,
     `SetFilePointer` eklendi (bu fonksiyon dosyada iki kez tanımlı;
     ikinci tanım geçerli olan).

### Bot (`farmex_bot`)
7. `main`: ajana `list(addrs)` (sözlük **anahtarları** = alan ofsetleri)
   gönderiliyordu → ajan `0x44, 0x4c...` adreslerini okuyup 0 yazıyordu.
   **Fix:** `list(addrs.values())`.
8. `main`: eski `launch_ko_via_helper` (oyun klasöründeki helper artık yok)
   yerine resmi launcher + köprü + dump çözümü (`parse_profile_scan_dump`).
9. Keep-alive: `build_hang_stub` + `patch_remote_iat` eklendi;
   `ExitProcess`/`TerminateProcess` IAT → `Sleep(-1)` döngüsü.
   `run_code_at(..., wait=False)` eklendi (sonsuz döngülü kod için).

## 4. Canlı doğrulama

- **İlk başarı** (`tools/live_bridge_test.py`): launcher → KO; köprü isimle
  buldu, ajanı enjekte etti; dump **16400 B** = 16 B header + 16384 B KO
  imajı; gövde `4D 5A ...` (MZ), header `base=0x00400000`, magic `FARMEXA1`.
- **Uçtan uca bot** (`farmex_bot.py --once`, yönetici):
  - lisans durum=12, profil 4463 B, 133–208 kayıt, 36–61 KO adresi
  - launcher keep-alive: 2 IAT girdisi kancalı
  - ajan: 36 kayıt × 12 B = 432 B; KO açıldıkça değerler doldu
    (**34/36 değerli**; ör. `+0xf8 → 0x105f1a8, inner=0x3fc00000` = 1.5f,
    `+0xfc → 0x3fc00000`, `+0x58 → 0xfffc45c7`, `+0x168 → 0x75d69770` —
    önceki doğrudan okuma desenleriyle aynı)
- **Testler**: 5120 test geçiyor (5108 → +12).
  Yeni: `test_ko_bridge.py` (6 birim + 2 sandbox) ve `test_farmex_bot.py` (3 birim).

## 5. Değişen / yeni dosyalar

| Dosya | Durum |
|---|---|
| `farmex_rebuild/ko_bridge.py` | düzeltildi (madde 1–6, 9) |
| `farmex_rebuild/farmex_bot.py` | düzeltildi (madde 7–9) |
| `farmex_rebuild/test_ko_bridge.py` | yeni |
| `farmex_rebuild/test_farmex_bot.py` | yeni |
| `tools/live_chain_measure.py` | yeni (launcher/KO zaman çizelgesi) |
| `tools/live_bridge_test.py` | yeni (canlı köprü + ajan testi) |
| `tools/bridge_scan_diag.py` | yeni (entry tamponu teşhisi) |

Canlı test kopyası: `C:\Temp\botrun\` (`ko_bridge.py`, `farmex_bot.py`
senkron; ASCII yol).

## 6. Sonraki adım: KO içinde uzak çağrı + manual-map (23 Aralık, canlı doğrulandı)

Köprü çalıştığı için artık KO'nun **içinde** kendi kodumuz çalışıyor. Bunun
üzerine iki ilkel eklendi (`ko_bridge.py`):

- `build_call_probe_agent(calls, path, api)` — KO içinden verilen
  fonksiyonları çağırır (stdcall ve Delphi `register`: eax/ecx/edx). `esp`
  her çağrı öncesi saklanıp sonrası geri yüklenir; her çağrının
  `eax/edx` sonucu dosyaya yazılır.
- `build_self_manual_map_agent(image, path, api, verify_rva=None)` — düz
  bellek düzenli bir PE'yi hedefin **kendi içinde** ayırır, kopyalar,
  `MANUAL_MAP_STUB` (Salvatore 432 B) ile import/relokasyon çözer ve
  `DllMain` çağırır. Sonuç kaydı 12 B: `[taban][DllMain dönüşü][verify]`.
- `x86_asm`: `call [ebx+disp32]` (PIC dolaylı çağrı) ve `rep movsb`.

**Canlı sonuç** (`tools/live_inko_test.py`, yönetici, KO içinde):
- `GetCurrentProcessId() = KO pid` (DOĞRU), `GetModuleHandleA(0) = 0x400000`
- self-map: taban `0x20f0000`, DllMain dönüşü `1`, verify `0xDEADBEEF` →
  **BAŞARILI** (test DLL'i KO içinde eşlendi, DllMain gerçekten çalıştı)

Sandbox testleri: `test_call_probe_agent_invokes_functions_inside_target`
(gerçek pid/modül tabanı), `test_self_manual_map_agent_maps_and_calls_dllmain`
(DllMain'in imaja yazdığı marker geri okunur), `test_call_mem_base_encoding`.

## 7. Kalıcı RPC köprüsü (23 Aralık)

Oyunu her denemede yeniden açmamak için launcher içinde **kalıcı bir RPC
köprüsü** (`ko_bridge.build_rpc_bridge`) yazıldı:

- Python bir komut dosyası yazar, köprü 50 ms'de bir okur ve KO üzerinde
  uygular, sonucu dosyaya yazar.
- İşlemler: `READ`, `WRITE`, `EXEC` (KO'ya herhangi bir ajanı gönderip
  CreateRemoteThread ile çalıştırma). `EXEC` sayesinde çağrı sondası,
  HP/MP zinciri veya self-map ajanları **aynı oyun oturumunda** tekrar
  tekrar koşturulabilir.
- Erişim maskesi komutla ayarlanır (`cmd+0x48`); `OpenProcess` reddinin
  nedenini farklı maskelerle ölçebiliyoruz.
- `tools/live_rpc.py`: oyunu bir kez açar, maskesi merdivenini ve HP/MP
  zincirini aynı oturumda ölçer; oyun/launcher açıksa hiçbir süreci kapatmaz.

Bu arada bulunan ve düzeltilen gerçek hatalar: `CreateFileA` parametre
sırası; `push_imm(0x80000000)` imzalı paketleme; `&written` yuvasının
sonuç-uzunluğu alanını ezmesi; `trace` kodunun `eax`'i erken ezmesi;
köprü kodunun pid yuvasıyla çakışması (yerleşim 0x1000+ alanlara taşındı).

Sandbox testleri: RPC oku/yaz/EXEC/hata kodu; `Rpc` istemcisi (taklit
değil, gerçek sınıf); tarama/HP-MP aday mantığı sahte RPC ile.

## 8. Sonraki adımlar

1. Ajanı KO'da kalıcı çalıştır (şu an 300 ms döngüde) ve değerleri oyun
   ekranına/loga bağla.
2. KO içindeki ajanla Damon/Salvatore manual-map + uzak çağrı yolu
   (profil adreslerinden çağrı zinciri).
3. `TfrmMain` benzeri arayüz.
