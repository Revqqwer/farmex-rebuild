# Farmex rebuild

Knight Online için FarmexBot davranışlarının REA yaklaşımıyla incelenmesi ve
bağımsız bir yerel uygulamada yeniden modellenmesi. Geliştirme sürümüdür.

## Güncel durum

20 Aralık yerel profil, rota ve maden kataloğu incelemesinde tekrarlanan
JSON alanlarının sessizce kabul edilmesi engellendi; rota sayı doğrulaması,
katalog kimlikleri ve Windows dosya yolu dönüşümleri güçlendirildi.
5051 Python testi geçti. Dosya yolu aşamasındaki tam arayüz kontrolü
(1037 kontrol, 11 form, 18 sekme) kendi kapsamıyla korunur. Ayrıntı:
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
