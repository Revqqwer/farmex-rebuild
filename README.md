# Farmex rebuild

Knight Online için FarmexBot'un davranışlarını inceleyen ve bağımsız bir Python uygulamasında yeniden modelleyen
proje. Geliştirme sürümüdür.

## Güncel durum (1 Ocak 2027)

| Alan | Durum |
|---|---|
| Statik analiz | Loader, Stephan, Salvatore ve Damon/Richard'ın ana akışları belgelendi |
| Lisans girişi, profil, heartbeat | canlı doğrulandı |
| Oyun süreci köprüsü (RPC), HP/MP, koordinat, hedef okuma | canlı doğrulandı |
| Hareket, rota, skill kullanma, savaş döngüsü | canlı doğrulandı |
| Animasyonsuz skill (dört paket) | canlı denendi: paketler gönderildi, MP düştü, animasyon oynamadı |
| Oto join FT, Wall Hack | kod ve birim testleri var |
| Loot, NPC, maden, pazar, upgrade, eşya kırma | yerel modeller ve statik analiz var; canlı bağlantı eksik |
| Captcha | yapılmadı; eksik |

Python testleri: 5258, hepsi geçiyor. Test sayısı orijinal botla eşlik oranını göstermez.

## Belgeler

- [Analiz indeksi](analysis/ANA_INDEKS_ve_baglanti_grafigi_20270101.md): bileşenler, bağlantılar, Damon belgeleri, eksikler.
- [Yeniden yapımın ayrıntılı durumu](farmex_rebuild/CURRENT_STATUS.md)
- [Animasyonsuz skill ve saldırı akışı](farmex_rebuild/DARK_PURSUER_ANIMASYONSUZ.md)
- [Giriş, profil ve heartbeat kayıtları](analysis/arsiv/FarmexBot_birebir_giris_20261224.md)
- [Arşiv](analysis/arsiv/README.md)

## Çalıştırma

Windows ve Python 3.9 veya üzeri; Tkinter gereklidir.

```powershell
cd farmex_rebuild
python app.py
python -m unittest discover -p "test_*.py"
python -u smoke_ui.py
```

`smoke_ui.py` yalnız uygulamanın kendi penceresini açar; oyuna bağlanmaz. Bazı native deneyler ayrıca Windows
derleyicisi veya dış fixture ister; kapsamları kendi belgelerindedir.

## Klasörler

| Yol | İçerik |
|---|---|
| `farmex_rebuild/` | uygulama, testler, yerel modeller, aşama belgeleri (`*.md`) ve doğrulama kayıtları (`*_VALIDATION.json`) |
| `farmex_rebuild/tools/`, `farmex_rebuild/native/` | ölçüm betikleri ve native fixture'lar |
| `analysis/` | güncel statik analiz |
| `analysis/arsiv/` | tarihli çalışma kayıtları ve devir belgeleri |
| `analysis/kanit/` | JSON kanıt dosyaları |
| `verification/` | önceki aşamaların test ve arayüz kayıtları |
| `SNAPSHOT_MANIFEST.json` | depodaki dosyaların boyut ve SHA-256 değerleri |

Manifesti Git'teki dosyalarla karşılaştırmak için:

```powershell
python farmex_rebuild/verify_snapshot_manifest.py --check-git
```

Orijinal EXE/DLL/SLV dosyaları, oyun dosyaları, `Settings.ini`, giriş bilgileri ve ham disassembly dökümleri depoda
yoktur.
