# Yerel ajan incelemeleri — 20 Aralık 2026

Kaynak revizyonu: `df4f7c7`. Heretic ve Qwen3 ile yapılan yerel incelemelerin doğrulanmış sonuçları aşağıdadır. Önceki geliştirici incelemesi: [FarmexBot_yerel_inceleme_20261220.md](FarmexBot_yerel_inceleme_20261220.md).

## Heretic testleri

| Test modülü | Geçen test |
| --- | ---: |
| `test_snapshot_manifest` | 5 |
| `test_route_profile_choices` | 14 |
| `test_routes` | 12 |
| `test_name_codec` | 10 |
| `test_storage_profiles` | 10 |
| `test_configuration` | 3 |
| Toplam | 54 |

Bu sonuçlar hedefli test çalıştırmalarından alınmıştır. Ek, yeniden üretilebilir bir yerel doğrulama kusuru bulunmadı. Uygulamanın kaynak dosyaları değiştirilmedi. Rota biçimi incelemesinde ajan tur sınırına ulaştı, fakat test sonucu ve ilerleme kaydı saklandı.

## Qwen3 güncel paket dosya kimlikleri

20 Aralık 2026 saat 11:23:10 tarihli dosyaların SHA-256 değerleri doğrudan hesaplandı ve sonuç raporu ikinci bir dosya hash kontrolüyle doğrulandı.

| Dosya | Bayt | SHA-256 | Geçmiş kayıt durumu |
| --- | ---: | --- | --- |
| `Damon.slv` | 2064928 | `cf30116d1e27bf0e65f3215d547454a2beb76ff3ce0a89345118caf79464d470` | Farklı |
| `Richard.slv` | 2064928 | `b4ddfd23d9eb4d672cf60b932ba20a7974b0ce7cfe14c57e49cb1e1c3352712f` | Farklı |
| `Salvatore.slv` | 123936 | `22b5fded8262c6a9731a9dec6d6b0390716078945a1ddb962b0a0d2a1c3b6cdd` | Eski kayıt bulunamadı |
| `Stephan.slv` | 234016 | `c8fb69149cf927b81208ad02ef7979f9fd2dd48d9297b6aa7755590f30df9b31` | Farklı |

Karşılaştırma kaynağı [CURRENT_SOURCE_IDENTITY.md](../../farmex_rebuild/CURRENT_SOURCE_IDENTITY.md). Eski kimlik kayıtları korunmuştur. Dosya kimliği farkları güncel çalışma zamanı uyumluluğunu kanıtlamaz. İkili dosyalar ve eski oturumların doğrulanmamış ara raporları bu kayda alınmamıştır.
