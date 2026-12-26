# Farmex rebuild

Knight Online için FarmexBot davranışlarının REA yaklaşımıyla incelenmesi ve
bağımsız bir yerel uygulamada yeniden modellenmesi. Geliştirme sürümüdür.

## Güncel durum

26 Aralık 2026: Lisans girişi (durum 12), 4463 B profil, kalıcı oturum ve
RPC köprüsü canlı doğrulandı. Gerçek karakter kökü `0x31A14020` üzerinden
HP/maxHP ve MP/maxMP alanları canlı okundu; iki değerli çift taramasıyla
`0x6D4/0x6D8` ve `0xD5C/0xD60` ofsetleri kullanıcı ekran değerleriyle
eşleştirildi. `third_text` için kısa inline dize dalı (`root+0x6A4`) çözüldü.
Profil önbelleği yalnız canlı profil boşsa aynı oyun boyut+SHA-256 kimliğiyle
yedek olarak kullanılıyor; oturumlar arası profil anahtarları birleştirilmiyor.
Orijinal güncel heartbeat pasif kayıtta 105 B/ctLen=68 ölçüldü; bizim 9/8/10 B
alanlarla ürettiğimiz frame 102 B/ctLen=65. Dört temel `mode/final` adayı
reddedildi; daha fazla varyasyon denenmeyecek. 5174 Python testi geçti. Ayrıntı:
[birebir giriş gözlemi](analysis/FarmexBot_birebir_giris_20261224.md) ve
[yeni model devir promptu](analysis/FarmexBot_yeni_model_devir_promptu_20261226.md).

20 Aralık yerel profil, rota ve maden kataloğu incelemesi kapsamı tarihseldir:
tekrarlanan JSON alanları engellendi; 5051 test ve dosya yolu arayüz kaydı
(1037 kontrol, 11 form, 18 sekme) kendi aşamasına aittir.
[Yerel uygulama incelemesi](analysis/FarmexBot_yerel_inceleme_20261220.md).

25 Ekim aşamasında Koordinata Git düğmesi gerçek X/Y metinlerine ve açık yardımcı/float gözlemlerine bağlandı. Önceki Pet ve görev bağları korunur.387 giriş yolu ve136 dış düzenlenebilir yol, özellik tamamlanma sayısı değildir. Oyun hareketi yürütülmedi; otomatik gözlem ve canlı uyumluluk açık. Ayrıntı: farmex_rebuild/MANUAL_COORDINATE_PANEL.md.
Al/Ver düğmeleri açık gözlemlerle ortak yerel kuyruğa bağlıdır. Gerçek oyun veri
edinimi, gönderim ve uçtan uca uyumluluk doğrulanmadı. Test sayısı tamamlanma
yüzdesi veya orijinal botla tam eşlik kanıtı değildir.

## Çalıştırma

Windows ve Python 3.9 veya üzeri; Tkinter gereklidir.

```powershell
cd farmex_rebuild
python app.py
python -m unittest discover -p "test_*.py"
python -u smoke_ui.py
```

GUI doğrulaması kendi uygulamasını açar; oyuna bağlanmaz. Bazı native referans
deneyleri ayrıca Windows derleyicisi veya dış fixture gerektirir; kapsamları
ilgili belgelerinde açıklanır.

Repo kökünde kaynak ve kanıt envanterinin SHA-256/size değerlerini
Git tarafından izlenen dosyalarla karşılaştırmak için:

```powershell
python farmex_rebuild/verify_snapshot_manifest.py --check-git
```

## İçerik

- `farmex_rebuild/`: uygulama, testler, yerel modeller ve aşama belgeleri.
- `analysis/`: seçilmiş analiz, kapsam ve ikili kanıt raporları.
- `verification/`: bu snapshot için tam test ve arayüz kayıtları.
- `SNAPSHOT_MANIFEST.json`: kopyalanmış kaynak ve kanıt dosyalarının SHA-256 değerleri.

Orijinal EXE/DLL/SLV dosyaları, oyun dosyaları, üyelik/giriş bilgileri, büyük
disassembler dökümleri, araç zincirleri ve geçici çalışma dosyaları dahil edilmez.
Eski doğrulama belgeleri tarihsel aşamalardır; son envanter doğrulaması
`farmex_rebuild/SNAPSHOT_MANIFEST_VALIDATION.json` içindedir. Dosya yolu
doğrulaması `farmex_rebuild/LOCAL_PATH_IDENTITY_VALIDATION.json` içindedir. Koordinata
Git aşamasının kapsamı `farmex_rebuild/MANUAL_COORDINATE_PANEL_VALIDATION.json` içindedir. Bazı analiz yolları
yerel çalışma ortamını gösterir; harici orijinal ikililer bu repoda yoktur.

Güncel canlı bağlantı kanıtları ve açık işler: [Canlı bağlantı durumu](analysis/FarmexBot_canli_baglanti_durumu.md).
