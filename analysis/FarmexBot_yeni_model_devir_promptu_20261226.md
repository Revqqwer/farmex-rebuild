# Farmex yeniden yapım — yeni model devir promptu (26 Aralık 2026)

## Ana amaç

Knight Online ile Farmex'in bağlantı davranışını birebir kendi kodumuzla
yeniden üretmek: aynı lisans protokolü, aynı launcher/enjeksiyon zinciri,
aynı oyun-içi okuma/çağrı yolu. Arayüz ve kalan tüm Farmex özellikleri ilk
aşamanın kapsamı dışındadır. Önce lisans + profil + kalıcı heartbeat +
bağımsız HP/MP doğrulaması hedeflenir; sonra koordinat ve oyun eylemleri.

## Çalışma kuralları (kullanıcıdan zorunlu)

- Kullanıcı değişikliklerini silme; önce `git status` çalıştır.
- Canlı login/ajan denemelerini yalnız kullanıcının açık onayıyla ve tek
  seferlik yap. Arka planda login/deneme döngüsü kurma.
- Kullanıcı karaktere girmeden canlı keşif başlatma. “girdim” bayrağını bekle;
  süre sınırı koyma. Oyunu kullanıcı istemeden kapatma; `--keep` kullan.
- Maliyeti artırmamak için önce statik analiz ve sahte testler. Aynı başarısız
  canlı denemeyi tekrarlama; önce kök nedeni çıkar.
- Kimlik bilgisi, parola, oturum anahtarı, ham bellek veya kişisel veri yazma.
  Loglarda yalnız durum, uzunluk, adres ve SHA-256 kullan.
- “Her şey tamam” deme. Sandbox/sahte KO sonucunu gerçek oyun kanıtı sayma.
  Doğrulanmamış canlı davranışı başarılı raporlama.
- Her kod değişikliğinde hedefli test, tam test, `compileall` ve manifest
  doğrulaması yap. Gereksiz tekrar test isteme.

## Okunacak ilk dosyalar

1. `analysis/FarmexBot_birebir_giris_20261224.md` — ayrıntılı kanıt geçmişi.
2. `farmex_rebuild/damon_session.py` — lisans oturumu, keep-alive,
   HeartbeatObservation, ret frame tipleri.
3. `farmex_rebuild/damon_profile.py` — profil, getter eşlemesi, oyun kimlikli
   profil önbelleği.
4. `farmex_rebuild/rpc_memory.py` — RPC DWORD/QWORD/float/metin okuyucu.
5. `farmex_rebuild/tools/live_rpc.py` — canlı sürücü, benzersiz RPC seq,
   keşif ve tarama yardımcıları.
6. `farmex_rebuild/ko_bridge.py` — RPC köprüsü ve KO içi ajanlar.
7. `farmex_rebuild/x86_asm.py` — mini x86 assembler.
8. `farmex_rebuild/farmex_bot.py` — ana akış ve profil önbellek geri dönüşü.
9. `farmex_rebuild/SNAPSHOT_MANIFEST_VALIDATION.json` — son doğrulama kaydı.

Ortam:

- Repo: `C:\Users\hakan\OneDrive\Belgeler\Varsayılan Proje\farmex-rebuild`
- ASCII canlı kopya: `C:\Temp\farmex_live_20261225`
- Çözülmüş PE'ler: `C:\Temp\farmex_decrypted\Damon.bin` vb.
- Oyun: `C:\NTTGame\KnightOnlineEn\KnightOnLine.exe`
- Kimlik: `C:\Users\hakan\Downloads\FarmexBot\Settings.ini` (içeriğini loglama)

## Kanıtlanmış ilerleme

- Lisans sunucusu `185.106.209.68:19000` ile çok sayıda kontrollü koşuda
  **durum 12** ve 4463 B tip-120 profil alındı. Süre bitimi/oturum kilidinde
  104, hızlı ardışık girişlerde 105 görüldü. Kullanıcı süre satın aldı.
- Profiller kısmi geliyor (ör. 60–201 canlı kayıt). Canlı oturum profili esastır;
  önbellek yalnız canlı profil boşsa aynı oyun kimliğiyle yedektir. Oturumlar
  arası anahtar birleştirmesi yanlış varsayımdı ve geri alındı.
- Orijinal Farmex karakterdeyken pasif pcap: üç farklı tip-2 heartbeat
  105 B/ctLen=68; bizim 9/8/10 B alanlarla ürettiğimiz frame 102 B/ctLen=65.
  Aradaki 3 bayt ve taze oturum profilinin doğru alanları açık.
- Normal Launcher'a RPC köprüsü kurulabiliyor; KO `MZ` başlığı ve
  `GetCurrentProcessId()` gerçek KO PID'siyle doğrulandı.
- `establish_session(..., keep_alive=True)` soketi `DamonSession`'a devreder;
  `session.heartbeat()`/`session.close()` var. `fetch_profile` tek giriş
  denemesi yapar; otomatik login döngüsü yok.
- RPC stale cevap sorunu çözüldü: sıra numaraları benzersiz/monoton.
  `Rpc.read` ve `RpcMemoryReader` sonuç tamponunu `0x400` ile sınırlar.
- Orijinal tip-2 heartbeat binary alan düzeni çıkarıldı:
  flag, ID, mode, 4 bayt, DWORD/WORD/5-DWORD, final bayt, PW ve third_text.
- Gerçek kök nesne `0x31A14020` doğrulandı:
  `maxHP/HP = root+0x6D4/0x6D8 = 2731/2731`, sonra `2481/2310`;
  `maxMP/MP = root+0xD5C/0xD60 = 3027/3027`, sonra `1674`, `823`.
  Kullanıcı ekran değerleriyle eşleşti ve MP canlı değişti.
- `third_text` kısa dize dalı çözüldü: `root+0x6A4` inline karakter adı
  `QuicKsRevq` (10 B), uzunluk `root+0x6B4=10`. <16 dalı ve doğrudan
  `root_object_override` koda/teste eklendi.
- KO içi dosyasız değer/çift tarayıcı ajanı çalışıyor:
  `build_value_scan_agent`, `build_pair_scan_agent`; bulgular kendi uzak veri
  alanına yazılıp RPC ile okunuyor. Dosya API'si güvenilir değil.
- Son tam regresyon: **5174 test OK**, `compileall` başarılı, manifest
  **1703/1703** doğrulandı.

## Açık kalan kritik sorunlar

1. **Observed heartbeat sunucu kabulü:** Aynı doğrulanmış alanlarla dört
   temel kombinasyonun tamamı gönderilip reddedildi: `mode/final`
   `1/0`, `2/0`, `1/1`, `2/1` → sunucu bağlantıyı kapattı. Başka varyasyon
   denemesi yapma. Hızlı girişler 105/oturum kilidi oluşturabiliyor.
2. **`mode_code` / `final_flag` kaynağı:** Damon, Salvatore, Stephan,
   Richard içinde `0x56F44C` için yalnız okuma karşılaştırmaları var; doğrudan
   yazıcı yok. Davranış runtime/dış yama olabilir. Değerleri tahminle
   çoğaltma; orijinal client selector durumunu güvenli gözlemle veya ilgili
   hesaplanmış yazım yolunu statik çöz.
3. **Profil ofset istikrarı:** Bazı anahtarlar (ör. `0x190/0x1A4/0x1B4`)
   bazı yanıtlarda yok. Oturumlar arası birleştirme yapma. Tek oturum içinde
   30 sn aralıklı tip-120 güncellemelerini birleştirip orijinal 105 B frame
   ile aynı alan uzunluklarını/ değerlerini doğrula.
4. **30 saniye keep-alive:** İkinci hemen heartbeat bağlantıyı sıfırladı;
   orijinal 30.000 ms aralığına uyulmalı. Uçtan uca keepalive/logout kanıtı yok.
5. **Kapanış:** Normal logout ve sunucu oturumunun serbest bırakılması
   doğrulanmadı.
6. Koordinat okuma ve oyun eylemi gönderimi başlamadı; bağlantı kabulü
   kanıtlanmadan bunlara geçme.

## Önerilen sıradaki işler (maliyet kontrollü)

1. Daha fazla observed heartbeat varyasyonu deneme. `0x56F44C` ve
   `final_flag` kaynağını ve gönderilen diğer alanların semantiğini statik
   çöz veya orijinal Farmex'in selector durumunu güvenli/tek oturumda
   gözlemle.
2. Dört temel kombinasyonun reddi, sorunun yalnız `mode_code/final_flag`
   olmayabileceğini de gösterir; heartbeat alan değerlerinin orijinal
   kaynaklarla eşliğini ayrıca doğrula.
3. Profil yanıtlarını aynı oturumda 30 sn aralıkla birleştirmenin kalan
   anahtarları tamamlayıp tamamlamadığını ölç; hemen ardışık heartbeat atma.
4. Başarılı observed heartbeat ve 30 sn keep-alive/logout kanıtından sonra
   koordinat okumaya geç.

## Doğrulama komutları

```powershell
python -m unittest discover -s farmex_rebuild -p "test_*.py"
python -m compileall -q farmex_rebuild
python farmex_rebuild/verify_snapshot_manifest.py --root . --check-git
```

Manifeste yeni dosya eklenirse önce kayıtların boyut/SHA-256 değerlerini
güncelle; `--check-git` yeni izlenen dosyaları da kapsamalıdır.

## Maliyet notu

Kullanıcı yüksek maliyetten şikâyetçi. Yeni model canlı denemeleri sınırlamalı;
aynı hatayı tekrarlamak yerine önce statik analiz ve sahte test yapmalı. Ucuz
model önerisi: `opencode-go/deepseek-v4.1-flash` (girdi $0.15/M, çıktı $0.60/M
token). Daha güçlü gerekiyorsa `opencode-go/deepseek-v4-pro` (girdi $0.66/M,
çıktı $1.98/M). Bunlar mevcut Pro Fast ($4/$20) ile karşılaştırıldığında çok
daha ucuzdur; kalite değişimi ayrıca değerlendirilmelidir.
