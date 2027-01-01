# Farmex yeniden yapım — kapsamlı yol haritası (21 Aralık 2026)

Hedef: Botun **bire bir bağlantı davranışını** kendi kodumuzla yeniden
üretmek (aynı lisans sunucusu protokolü, aynı enjeksiyon/ekleme zinciri,
aynı oyun içi çağrı yolu). Seçilmeyen özellikler kapsam dışı bırakılabilir;
bağlantı sonrası özellik bağlama göreceli olarak kolaydır çünkü çevrimdışı
davranış modelleri büyük ölçüde hazırdır.

## 1. Mevcut durum (kanıtlara dayalı)

| Bileşen | Durum | Kanıt |
|---|---|---|
| Lisans girişi tipleri 7/8/9/10 | Canlı doğrulandı (durum 12) | `FarmexBot_canli_dogrulama_20261221.md`; RSA OAEP-SHA1 düzeltmesiyle |
| Dört SLV'nin AES-GCM çözümü | Canlı doğrulandı | Aynı rapor; Damon=Richard düz metni birebir aynı PE |
| Loader→Stephan manuel-map | Statik çözümlendi | `FarmexBot_baglanti_zinciri_20261220.md` §2 (kendi sürecine) |
| Stephan→Salvatore başlatma + oyun başlatma | Statik çözümlendi | `farmex_analiz_ozet.md` §3 (CreateProcess, XIGNCODE kontrolleri) |
| Salvatore→Damon çözme (tipler 9/10) | Statik + canlı çözme doğrulandı | Damon statik raporu §7 öncesi bulgular |
| Damon süreç bulma + RPM sarmalayıcıları | Statik çözümlendi | Damon statik raporu §2–3 (`0x45ca20`, `0x45ea88`) |
| Damon uzak çağrı kurucusu | Statik çözümlendi | Damon statik raporu §5 (`0x4655b0`, 26B stub) |
| Damon lisans akışı (tip 1 giriş, tip 2/6/0x10 mühür, `0xc9` yanıt) | Statik çözümlendi; tip-1 canlıda mühürlü yanıt alındı ancak alan doğrulaması (tip 105/106) henüz geçilemedi | Damon statik raporu §7; `damon_session.py` |
| Manual-map enjektör + uzak çağrı | Çalışıyor (dummy + askıdaki KO'ya Salvatore ve Damon eşlemesi; süreçler ayakta kaldı) | `manual_map.py`; dummy ExitProcess ve sistem DLL testleri |
| KO süreç koruması | Harici VM işlemleri reddediliyor (yöneticiyle bile); enjeksiyon askıda başlatılan sürece yapılmalı; resume sonrası harici okuma da kapalı | Canlı prob: VAEx/NtAlloc tümü erişim reddi; askıda eşleme başarılı |
| Kök/bağlam/işlev globallerinin yazıcıları | Çözüldü (22 Ara): profil yapısı `0x55e5a4`, doldurucular `0x504744`/`0x4ea91c` | Damon statik raporu §10; `damon_profile.py` |
| Güncel KO istemci profili (hash→offset) | Sunucudan tip-120 ile teslim; anahtar tabloları çıkarıldı, canlı bellek doğrulaması kaldı | Damon statik raporu §10.2–10.3 |
| Canlı oyun verisi/eylem | Doğrulanmadı | Aynı rapor (salt-okuma/HP-MP/eylem kabul kanıtları yok) |
| Özellik modelleri (çevrimdışı) | Geniş kapsamda hazır | 5066 Python testi; GUI 1037 kontrol/11 form/18 sekme |
| GUI lisans girişi | Bağlandı | `connection_ui.py` (offline testli) |

Yaklaşık mesafe (kanıt ağırlıklı tahmin, 22 Aralık güncellemesi):
- **Bağlantı protokolü bilgisi: ~%97** (tip-1/heartbeat canlı
  doğrulandı; tip-120 profil biçimi, anahtar tabloları, mod
  anlambilimi ve global yazıcıları çözüldü. Kalan: tip-1 ikinci
  baytının ve ID/PW globallerinin yazıcısı — dış yama çıkarımı var,
  canlı parametreler çalışıyor).
- **Canlı bağlantı uygulaması: ~%65** (lisans tipleri 1 ve 7–10,
  enjektör ve uzak çağrı canlı çalışıyor; profil ayrıştırma/
  doldurma kodu eklendi. Oyun içi zincir canlıda henüz
  doğrulanmadı; güncel KO profil değerlerinin canlı bellekle
  karşılaştırması ve Salvatore tam akışı kaldı).
- **Genel bot yeniden yapımı: ~%40** (özellikler çevrimdışı modellenmiş,
  canlı sağlayıcıya bağlı değil).

## 2. Fazlar ve tahminler

Süreler odaklı çalışma günü mertebesindedir (günde ~2–3 saat varsayımıyla
takvim süresi 2–3 katı). Canlı adımlar kullanıcının kendi KO istemcisi ve
lisans süresiyle, kendi makinesinde yapılır.

### Faz 0 — Baz dondurma ve istemci kimliği (~0,5 gün)
- Mevcut kanıt envanterini ve test paketini dondur (tamamlandı sayılır).
- Kurulu KO istemcisinin hash'ini mevcut kimlik kontrol aracıyla eşleştir;
  profil yoksa yeni profil tablosu için taban kaydı aç.

### Faz 1 — Lisans istemcisini tamamlama (~2–4 gün)
- `farmex_auth_client`a tip 1 (Damon) girişini ve tip 2/6/0x10 mühürleme
  ile `0xc9` yanıt ayrıştırmasını ekle (Damon statik raporu §7 şeması).
- Önce sahte sunucu testleriyle, sonra kısa canlı denemeyle doğrula
  (direkt etki küçük; oturum başına bir giriş).
- Kabul: tip 1 ile durum 12 + döngüsel tip 2 frame üretimi ve `0xc9`
  yanıt çözümü.

### Faz 2 — Enjektör (~2–5 gün)
- Salvatore manuel-map işlevi (`0x40a818`) mantığını kendi enjektörümüze
  taşı: başlık/bölüm yazımları, 24B bağlam, 432B stub, uzak iş parçacığı.
- Önce kendi deneme sürecinde (zararsız hedef), sonra KO sürecinde
  kullanıcı gözetiminde sınama.
- Kabul: Damon görüntüsünün oyun sürecinde eşlendiğinin kanıtı
  (bellek taraması / Damon'un kendi günlükleri).

### Faz 3 — Ekleme ve bellek zinciri (~3–7 gün, en belirsiz faz)
- Damon ekleme akışını bire bir çalıştır: snapshot tarama, kök okuma,
  offset zincirleri; kök/bağlam/işlev globallerinin yazıcılarını canlıda
  izleyerek kapat.
- Güncel istemci hash'i için offset profilini çıkar ve bağımsız
  alanlarla doğrula (HP/MP görünen değerlerle zaman uyumlu karşılaştırma).
- Kabul: canlı HP/MP/koordinat okumaları ekrandaki değerlerle eşleşir.

### Faz 4 — Oyun içi çağrılar ve paket yolu (~3–6 gün)
- Uzak çağrı stub kurucusunu (`0x4655b0`) bire bir uygula; önce zararsız
  tek baytlık çağrılarla (bağlanma kümelerindeki denetimler), sonra
  paket gönderim işlevi türetimiyle (`PacketSystem` yolu).
- Kabul: seçilen zararsız bir oyun işlevinin oyun sürecinde koştuğu ve
  paket yolunun uçtan uca gözlendiği kanıt.

### Faz 5 — Özellik bağlama (artan adımlarla)
- HP/MP canlı sağlayıcıyı mevcut `ReadOnlyGameProvider` arayüzüne bağla;
  sonra hareket/savaş/merchant modellerini aynı sağlayıcıya tek tek bağla.
- Her özellik: kaynak kanıtı + çevrimdışı model (hazır) + canlı kabul
  gözlemi üçlüsüyle ilerler.
- Kabul ölçütü özellik başına ayrıdır; tam eşlik aylar sürebilir,
  çekirdek kullanım günler–haftalar içinde mümkün olur.

## 3. Riskler ve bağımlılıklar

- KO güncellemeleri hash/offset'leri değiştirir; profil tablosu her
  güncellemede yenilenmelidir.
- XIGNCODE/Steam-US farkları başlatma adımını etkiler (Stephan
  dalları statik olarak biliniyor, canlıda sınanmadı).
- Yönetici hakları ve süreç koruma düzeyleri ekleme/okuma denemelerini
  etkileyebilir.
- Lisans süresi: her tam akış denemesi kısa süreli oturumlar kullanır;
  toplu denemeler süre planlaması gerektirir.

## 4. Özet tahmin

- **Bire bir bağlantı (Faz 0–4):** odaklı ~10–22 iş günü;
  günde 2–3 saatle takvimde ~3–7 hafta.
- **Çekirdek özelliklerin canlı çalışması (Faz 5'in ilk kısmı):**
  ek ~1–3 hafta.
- Tam özellik eşliği kapsam dışı bırakılanlara göre değişir ve
  Faz 5'in hızına bağlıdır; bu planda taahhüt edilmez.
