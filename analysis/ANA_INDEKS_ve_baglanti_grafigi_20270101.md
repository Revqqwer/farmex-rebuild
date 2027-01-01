# FarmexBot — Ana indeks ve bağlantı grafiği

Statik analiz belgelerinin girişi. İkili dosyalar bu analizlerde çalıştırılmadı. Captcha zinciri incelenmedi; eksik.

## 1. Bileşenler

| Dosya | Tür | Rol | Belge |
|---|---|---|---|
| `FarmexUS_ST_Loader.exe` | C++Builder EXE | lisans girişi (tip 7), Stephan'ı çözüp kendi sürecine yükleme | [loader](FarmexBot_loader_cozumlemeler_20270101.md) |
| `Data/Stephan.slv` | C++Builder, BPL | asıl uygulama penceresi + güncelleyici, Salvatore'yi çözme (tip 8) | [.slv formatı ve Stephan](FarmexBot_slv_cozme_formati_20270101.md) |
| `Data/Salvatore.slv` | C++Builder, BPL | Damon/Richard'ı çözüp oyun sürecine yükleme (tip 9/10) | [Salvatore](FarmexBot_salvatore_injector_20270101.md) |
| `Data/Damon.slv` | C++Builder DLL | oyun içindeki bot motoru | [çekirdek motor](damon_cekirdek_motor_20270101.md) |
| `Data/Richard.slv` | aynı PE | Damon ile aynı içerik | [REA analizi](FarmexBot_REA_statik_20270101.md) |
| `Settings.ini`, `PathHistory.txt` | yapılandırma | ayarlar ve istemci yolları | [dosya haritası](FarmexBot_dosya_baglanti_haritasi_20270101.md) |

## 2. Başlatma zinciri

```
Loader ──tip 7, AAD FARMEX-LOADER-1──► Stephan.slv çöz ──► kendi sürecine yükle
  Stephan ──tip 8, AAD FARMEX-SALVAT-1──► modülleri güncelle, Salvatore.slv çöz
    Salvatore ──tip 9/10, AAD FARMEX-DAMON-1 / FARMEX-RICHARD-1──► Damon/Richard.slv çöz
      Salvatore ──VirtualAllocEx + WriteProcessMemory + CreateRemoteThread──► oyun süreci
        Damon ──vtable kancaları──► bot motoru
```

- `.slv` = `FMX1` + nonce (12) + GCM etiketi (16) + AES-256-GCM içerik. Anahtar, o aşamanın sunucudan gelen `session_key`'idir.
- Kontrol sunucusu `185.106.209.68:19000`. Loader ve Damon aynı RSA açık anahtarını taşır.

## 3. Damon

| Konu | Belge |
|---|---|
| Ana döngü, hedef seçimi, mod dağıtımı | [çekirdek motor](damon_cekirdek_motor_20270101.md) |
| Legal kol ve paket kolu | [legal / paket](damon_legal_paket_mekanigi_20270101.md) |
| Maden, mod 2 (`0x47c36c`) | [maden](damon_maden_modu_20270101.md) |
| Ganimet, pot, satış, alış, onarım, banka, VIP depo, maden dönüşü, skill seçicileri, Priest desteği, görev listesi, denetim mesajları, ölü kod | [fonksiyon ayrıntıları](damon_fonksiyon_ayrintilari_20270101.md) |
| Upgrade, mod 3 (`0x4fee20`) | [upgrade](damon_upgrade_modu_20270101.md) |
| Pazar, mod 4 (`0x46fdb0`) | [pazar](damon_pazar_modu_20270101.md) |
| Eşya kırma, mod 5 (`0x471e7c`) | [eşya kırma](damon_esya_kirma_modu_20270101.md) |
| Koruma, bağlantı kopması, yeniden giriş | [koruma](damon_koruma_ve_yeniden_baglanma_20270101.md) |
| Gelen paketler (`0x4DDEA4`) ve sohbet | [gelen paketler](damon_gelen_paket_isleyici_20270101.md) |
| Giden paketler | [opcode haritası](damon_paket_opcode_haritasi_20270101.md) |
| Rotalar ve formlar | [rota ve formlar](damon_rota_ve_formlar_20270101.md) |
| Oyun belleğine erişim | [bellek](damon_oyun_bellek_haritasi_20270101.md) |
| Skill kimlikleri ve koşulları | [kodlama](damon_skill_id_kodlamasi_20270101.md), [skill tablosu](damon_skill_tablosu.md) |
| 593 ayar alanı | [ayar haritası](damon_ayar_haritasi.md) |
| Konu konu çözümlemeler (loot, NPC, depo, FT, hook'lar) | [çözümlemeler](FarmexBot_damon_cozumlemeler_20270101.md) |
| 3.373 fonksiyonun etiketi | [katalog](damon_fonksiyon_katalogu_20270101.md), [dizin (CSV)](damon_fonksiyon_dizini.csv) |

Adres kuralı: VA = RVA + `0x400000`. Katalog ve CSV RVA kullanır; diğer belgeler başlarında belirtir.

## 4. Bağlantılar

- **Ayarlar → motor:** arayüz toplayıcıları (`0xA3B4`, `0x58228`, maden `0x76E6C` …) ayarları globallere yazar; motor oradan okur.
- **Profil → oyun adresleri:** denetim sunucusundan gelen profil `0x55e5a4` yapısını doldurur; okuma ve cast bu adreslerle çalışır.
- **Gönderim:** `0xC7620` kuyruğu → ana döngüde `0xC78B0` → `0x65694` → oyunun gönderme fonksiyonu.
- **Kopma:** ayara göre alarm, bilgisayarı kapatma, oyunu kapatma ya da aynı süreçte yeniden giriş.
- **Denetim bağlantısı uzun süre sessizse** ana döngü kancası geçiş fonksiyonuyla değiştirilir ve bot durur.
- **Ortam:** `0xD2D9B` pil sorgusu kancası, `0xE851C` `xxd-0.xem` süreç denetimi.

## 5. Güven düzeyi

- **Komut düzeyinde okundu:** çekirdek motor, legal/paket, koruma, bellek, giden ve gelen paketler, maden, pazar,
  upgrade, eşya kırma (belgelerde ayrıca işaretlenen yerler hariç), rota adımları, Salvatore yükleyicisi.
- **Katalog denetimi:** bütün etiketler aynı gövde, eleman boyu, sonek ve okuma boyu kurallarıyla tarandı; botun 984 kendi
  fonksiyonunun etiketi dizeleri ve çağrılarıyla karşılaştırıldı, 66 etiket düzeltildi. Her gövde satır satır çözülmedi.
- **Ayar haritası denetimi:** 591 alanın okuyucuları komutlarla karşılaştırıldı; 4 satır düzeltildi.
- **Metin denetimi:** güncel Damon belgelerindeki 678 adres açıklaması katalogla, 76 çağrı zinciri komutlarla karşılaştırıldı.
- **Sayı denetimi:** yanında veya başlığında fonksiyon adresi bulunan 155 süre, mesafe, boy ve eşik değeri o fonksiyonlardaki
  sabitlerle arandı; hepsi bulundu. Değerin hangi koşulda kullanıldığı her satır için ayrıca okunmadı.
- **Tek tek yeniden doğrulanmadı:** form işlevleri, çözümlemeler
  belgesinin decompile çıktısına dayanan maddeleri.
- **Ölü kod taraması:** captcha zinciri dışındaki fonksiyonlarda ulaşılamayan kollar ve skill bekleme sayaçları tarandı;
  sonuçlar [fonksiyon ayrıntılarında](damon_fonksiyon_ayrintilari_20270101.md).
- Paketler canlı trafikle karşılaştırılmadı.

## 6. Eksikler

- Captcha zinciri (`frmCaptcha`, `0x425F20`, 47 fonksiyon) incelenmedi; eksik. Ayar kaydetme (`0x2ACA4`) ve yükleme
  (`0x38650`) fonksiyonlarının captcha bölümü de okunmadı.
- Profil alanlarının sayısal değerleri statik dosyada yok; her oturumda sunucudan gelir.
- İkinci kurulumdaki `Damon.slv` ve `Richard.slv` çözülmedi.
- Sunucunun paketlere uyguladığı kurallar statik analizle görülemez.

## 7. Diğer klasörler

- [arsiv/](arsiv/README.md): Ekim–Aralık 2026 çalışma kayıtları ve devir belgeleri.
- [kanit/](kanit/README.md): JSON kanıt dosyaları.
