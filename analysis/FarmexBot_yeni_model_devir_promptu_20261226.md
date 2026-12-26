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

- Lisans sunucusu `185.106.209.68:19000` ile birçok kontrollü koşuda **durum
  12** ve 4463 B tip-120 profil alındı. Süre bitimi/oturum kilidinde 104 de
  görüldü; kullanıcı süre satın alıp orijinal Farmex ile girişi doğruladı.
- Profil değişken: 61 kayıt/0 KO adresi ile 200 kayıt/57 KO adresi arasında.
  İyi profil artık oyun boyut+SHA-256 kimliğiyle önbelleğe alınıyor ve ana
  akış boş profilde aynı kimlikteki iyi önbelleği kullanıyor.
- Normal Launcher'a RPC köprüsü kurulabiliyor; KO `MZ` başlığı ve
  `GetCurrentProcessId()` gerçek KO PID'siyle doğrulandı.
- `establish_session(..., keep_alive=True)` soketi `DamonSession`'a devreder;
  `session.heartbeat()` ve `session.close()` var. Otomatik heartbeat/login
  döngüsü yok. `fetch_profile` artık tek giriş denemesi yapar.
- Statik olarak orijinal tip-2 heartbeat'in binary alan düzeni çıkarıldı:
  flag, ID, mode, 4 bayt, DWORD/WORD/5-DWORD, final bayt, PW ve third_text.
  108 B / `ctLen=71` güncel pcap bu şemayla açıklanabiliyor.
- `HeartbeatObservation`, RPC adapter'ları ve `heartbeat_observation_from_rpc`
  eklendi. `getter_d` iki QWORD alanından `signed A/(signed B*100)` ile
  hesaplanıyor. `final_flag` hâlâ runtime olay gözlemidir.
- `Rpc.read` ve `RpcMemoryReader` sonuç tamponu `0x400` ile sınırlı; aşan
  istekler ValueError olur. RPC sıra numaraları artık benzersiz ve monoton;
  eski `res` dosyasındaki stale cevapların kabulü engellendi.
- `build_value_scan_agent` sahte KO'da ekilen `2481/3027` değerlerini gerçek
  KO-içi taramayla buldu. `start_address/end_address` desteklenir.
- Son tam regresyon: **5171 test OK**. `compileall` ve **1697/1697** önceki
  manifest doğrulaması geçti; bu devirde yeni dosyalar manifeste eklenir.

## Açık kalan kritik sorunlar

1. **Observed heartbeat root problemi:** Güncel profillerde `filled[0x40]=0`.
   Root anahtarı yok. HP/MP'ye uyan nesnede `third_pointer=0x8E`,
   `third_length=162`; geçersiz. Diğer root adaylarında geçerli üçüncü dize
   çifti bulunamadı. Mod 1 doğru, mod 2 boş. Salvatore'un root globalini nasıl
   yamadığı veya orijinal `FF FF FF` yedek dize dalı kanıtlanmalı.
2. **HP/MP gerçek değer eşleşmesi yok:** Önceki `165/165` ve `380/380`
   adayları kullanıcı tarafından yanlışlandı; gerçek değerler **2481 HP /
   3027 MP**. Bu adaylar artık geçerli root kanıtı değildir.
3. **Canlı değer tarayıcı çıktısı yok:** Sahte KO'da çalışan ajan gerçek KO'da
   `EXEC status=0` üretiyor fakat `record_count=0` ve çıktı dosyası oluşmuyor.
   Bu, değerlerin yokluğunu kanıtlamaz. CreateFileA sonucu, thread durumu,
   dosya yolu/izinleri ve ajanın erken çökmesi ayrıca ayıklanmalı. Canlı ajanı
   tekrar çalıştırmadan önce debug/stage kaydı ekle.
4. `third_text < 16` alternatif dalı modellenmedi. `0x45EB94` hata yolunda
   `0x52B7AD` içindeki `FF FF FF` bulundu; canlı doğrulama yok.
5. `mode_code` ve `final_flag` için canlı değer kaynağı bağlı değil.
6. Orijinal kapanış/logout akışı ve 30 sn keep-alive'in uçtan uca canlı kanıtı
   yok. Observed heartbeat gönderilmedi; sunucu kabulü bilinmiyor.
7. Koordinat okuma ve oyun eylemi gönderme başlamadı; bunlara geçmek için önce
   bağlantı ve bağımsız HP/MP kanıtı gerekli.

## Önerilen sıradaki işler (maliyet kontrollü)

1. **Canlı ajanın dosya üretememesini ayıkla:**
   - Ajana CreateFileA dönüşünü ve aşama kodlarını ayrı dosyaya/loga ekle.
   - Sandbox'taki başarılı yolu kullan; çıktıyı `C:\Temp\farmex_bridge_test`
     altında üret. Gerçek KO'da yalnız kullanıcı onaylı tek EXEC yap.
   - `EXEC status=0`in yalnız thread oluşturma anlamı olduğunu unutma; ajan
     sonucu değildir. Thread'in çöküp çökmediğini ayır.
2. **HP/MP'yi bağımsız doğrula:**
   - Kullanıcının güncel HP/MP değerlerini aynı anda al.
   - KO içi tarayıcıyla gerçek değerleri bul; root/ofsetleri kullanıcının
     ekran değeriyle karşılaştır. 165/380'i kullanma; 2481/3027 son bilinen
     değerdir fakat değişmiş olabilir.
3. **Root/third_text kanıtı:**
   - Salvatore'un `0x55E5E4` yamasını statik olarak izle.
   - `FF FF FF` yedek dalın ne zaman kullanıldığını çöz; tahmini değer yazma.
4. **Heartbeat tamamlama:**
   - Geçerli observation olmadan observed heartbeat gönderme.
   - `mode_code` ve `final_flag` kaynaklarını bağla, third_text kısa dalı çöz.
   - Sonra tek canlı observed heartbeat ve 30 sn keep-alive doğrulaması.
5. **Kapanış:** soketin normal kapanışını ve sunucu oturumunun bırakılmasını
   doğrula; hesabı kilitleyen tekrarlı girişlerden kaçın.
6. Ancak bunlardan sonra koordinat ve eylem gönderimine geç.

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
