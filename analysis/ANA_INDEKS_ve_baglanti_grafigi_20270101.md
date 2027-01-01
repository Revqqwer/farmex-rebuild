# FarmexBot — Ana İndeks ve Bağlantı Grafiği

Statik analiz (ikili hiç çalıştırılmadı). Dört bileşenin tümü çözüldü ve her yönüyle belgelendi.
Bu belge tüm analiz belgelerini ve aralarındaki kontrol/veri bağlantılarını tek yerde toplar.
Captcha algılama/çözme zinciri kalıcı olarak kapsam dışıdır.

## 1. Dosyalar ve bileşenler

| Dosya | Tür | Rol | Belge |
|---|---|---|---|
| `FarmexUS_ST_Loader.exe` | C++Builder EXE | login (tip 7) + Stephan'ı çöz + kendi içine map | [[FarmexBot_loader_cozumlemeler_20270101]] |
| `Data/Stephan.slv` | AES-GCM | → Stephan (Delphi): güncelleyici + Salvatore çöz (tip 8) | [[FarmexBot_slv_cozme_formati_20270101]] |
| `Data/Salvatore.slv` | AES-GCM | → Salvatore (C++Builder/BPL): injector (tip 9/10) | [[FarmexBot_salvatore_injector_20270101]] |
| `Data/Damon.slv` | AES-GCM | → Damon: oyun içine enjekte edilen **bot motoru** | [[damon_cekirdek_motor_20270101]] |
| `Data/Richard.slv` | AES-GCM | → Richard: Damon ile **birebir aynı** PE (yedek) | [[FarmexBot_salvatore_injector_20270101]] |
| `Settings.ini` | config | tüm modüllerin ayarları (şifreli alanlar dahil) | [[FarmexBot_dosya_baglanti_haritasi_20270101]] |
| `PathHistory.txt` | config | istemci yolları | [[FarmexBot_dosya_baglanti_haritasi_20270101]] |

## 2. Aşamalı başlatma + çözme zinciri

```
Loader.exe ──login tip7 (AAD FARMEX-LOADER-1)──► Stephan.slv çöz ──► Stephan'ı KENDİ içine map
   Stephan ──login tip8 (AAD FARMEX-SALVAT-1)──► Salvatore.slv çöz ; tüm .slv'leri günceller
      Salvatore ──login tip9/10 (AAD FARMEX-DAMON-1 / FARMEX-RICHARD-1)──► Damon/Richard.slv çöz
         Salvatore ──VirtualAllocEx+WriteProcessMemory+CreateRemoteThread──► Damon'ı OYUN sürecine map
            Damon ──kare-başı hook──► bot motoru çalışır
```

- **Ortak kripto:** tüm `.slv` = `FMX1`+nonce(12)+tag(16)+ct, AES-256-GCM; anahtar her aşamanın
  sunucu `session_key`'i (gömülü değil). Detay: [[FarmexBot_slv_cozme_formati_20270101]].
- **Ortak sunucu:** `185.106.209.68:19000` (loader, Stephan, Salvatore, Damon hepsinde).
- **Paylaşılan RSA:** Loader ve Damon aynı 2048-bit RSA açık anahtarını taşır (oturum anahtarı sarma).

## 3. Damon bot motoru — iç mimari

Kare-başı hook (`0x470118`) → koruma/bakım fazları → **5 moddan birine dağıtım**:

| Mod | Fonksiyon | Belge |
|---|---|---|
| Normal saldırı | `0x46fa0c` | [[damon_cekirdek_motor_20270101]] + [[damon_legal_paket_mekanigi_20270101]] |
| Maden | `0x47c36c` | [[damon_maden_modu_20270101]] |
| Upgrade / çanta doldurma | `0x4fee20` | [[damon_upgrade_modu_20270101]] |
| Pazar | `0x46fdb0` | [[damon_pazar_modu_20270101]] |
| Eşya kırma | `0x471e7c` | [[damon_esya_kirma_modu_20270101]] |

Mod-dışı omurga: koruma + yeniden bağlanma → [[damon_koruma_ve_yeniden_baglanma_20270101]];
gelen paketler (`0x4DDEA4`) ve sohbet → [[damon_gelen_paket_isleyici_20270101]].

### Çekirdek kavramlar (modlar arası ortak)
- **Legal vs paket yolu:** `rdUseLegalSkill` → oyun fonksiyonu mu, ham paket mi
  ([[damon_legal_paket_mekanigi_20270101]]).
- **Oyun bellek erişimi:** süreç içi doğrudan okuma (45eb30/45eac8/45eca4), cast fonksiyonunun
  işaretçiyle çağrılması ([[damon_oyun_bellek_haritasi_20270101]]). İstemci düzeni/sürümü çıkarılamadı.
- **SkillID:** `class×1000 + offset` ([[damon_skill_id_kodlamasi_20270101]]).
- **Opcode'lar:** `31 03` skill, `86 01/03` kazı, `68` market, `5B 02 01` upgrade, `64 07` kırma,
  `20 01` NPC, `21 01` alım, `12 01` respawn, `48 00` Town, `97` Genie ...
  ([[damon_paket_opcode_haritasi_20270101]]).
- **Gönderim:** tüm paketler gecikmeli kuyruk (`0xC7620`) + GetTickCount kapıları + rastgele
  gecikme havuzu (insan benzeri ritim).
- **Rota & formlar:** [[damon_rota_ve_formlar_20270101]]; tüm fonksiyon kataloğu:
  [[damon_fonksiyon_katalogu_20270101]] (3.373 fonksiyon).

## 4. Çapraz bağlantılar (kontrol/veri akışı)

- **Settings.ini → motor:** her mod ayarlarını arayüz/INI'den okur (maden `0x76E6C`, pazar
  SellMerchant formları, upgrade ListView, kırma `chAutoCrashItems`, koruma `0x59AD4`).
- **Kopma davranışı:** Damon bağlantı kopunca (`0x45a4ac`) alarm verir, ayara göre `shutdown -s`
  çalıştırır ve süreci sonlandırır. Loader'ı yeniden başlattığı **gösterilemedi** (düzeltme).
- **Çoklu-istemci:** Damon `46e52c/46e998` ile birden çok KO sürecini yönetir.
- **Sunucu:** login akışı (loader) → session_key → `.slv` çözme → bot motoru; hepsi tek sunucuya bağlı.
- **Anti-detection:** `0xD2D9B` NtPowerInformation hook (VM gizleme), `0xE851C` `xxd-0.xem` süreç
  denetimi, WH/skill-cooldown hack'leri, saatli kapatma ([[FarmexBot_REA_statik_20270101]]).

## 5. Statik sınırlar (dürüst)

- `.slv` içerikleri anahtarsız çözülemez; çözülmüş kopyalar sağlandığında analiz edildi.
- Oyun bellek taban/ofset globalleri (`0x55e5e4`, `0x55e79x`) BSS'te, enjeksiyon sonrası çözülür;
  tam sayısal ofset tablosu statik ikilide yok.
- **Captcha** algılama/çözme/cevap zinciri (`frmCaptcha`, `0x425F20`, ~54 fonksiyon) kalıcı kapsam
  dışı — analiz edilmedi, belgelenmedi.

## 6. Durum ve güven düzeyi

- **Komut düzeyinde doğrulandı (2027-01-01):** gelen paket belgesi ile maden, pazar, upgrade ve eşya
  kırma belgelerinin "doğrulanan" bölümleri.
- **Kısmen doğrulandı:** bellek haritası, legal/paket, çekirdek motor, koruma/yeniden bağlanma.
- **Yeniden sınanmadı:** diğer belgeler ve fonksiyon kataloğunun etiketleri. "68 27 pazar
  kapatma" etiketli yedi fonksiyonun altısı aslında başka paket gönderiyordu (`5F`, `B7`, `6A`, `2F`,
  `75`); düzeltildi. Başka yanlış etiketler de olabilir.
