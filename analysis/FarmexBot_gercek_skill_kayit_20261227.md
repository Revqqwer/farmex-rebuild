# Farmex gerçek skill/cast yöntemi — çalışma kaydı (27 Aralık 2026)

Kapsam: Animasyon görünmeden / hareketi durdurmadan skill kullanımının
Farmex'te gerçekte nasıl yapıldığını bulmak. Bu dosya kronolojik kayıttır;
her yeni gözlem/deney buraya eklenir. Kimlik bilgisi, oturum anahtarı veya
ham süreç belleği repoya yazılmaz (yalnız adres/boyut/hash/status).

## Katılımcılar
- Kullanıcı (Farmex lisans girişi, oyun içi görsel gözlem)
- Ana ajan (canlı RPC/bellek araçları, Loader dump, uygulama)
- Yardımcı ajan (`deepseek-harness/default-workspace` — statik binary analizi)

## Bilinen sonuçlar (27 Aralık, bu oturum)
- Normal cast zinciri: `0x896F80 → 0x894BE0 → 0x89D0E0(0x31 01)`;
  tick: `0x8935B0 (F1)` → `0x31 02`; `0x8CB8E0` efekt güncellemesi →
  `0x31 03` (`0x8CC95D`) + `0x31 04` (`0x8CC7D8`).
- Doğrudan `0x89D0E0(arg1=1)` + `F1(0x8935B0)` yöntemi:
  - 5 Lycan öldü, MP her cast'te -350, `root+0x134=0`, `root+0x1170=-1`,
    konum değişmedi; cast + hemen `send_move_command` ile yürüme çalıştı.
  - Ancak kullanıcı görsel gözlemi: **animasyon göründü** (27 Ara ~16:0x).
    Yani bu yöntem Farmex'in animasyonsuz yöntemi değil. [KESİN — kullanıcı]
- Ters sıra (önce yürüme, sonra cast) sunucuda reddedildi (MP düşmedi).

## Dosya envanteri / hash durumu (27 Ara 16:18)
- `C:\Users\hakan\Downloads\FarmexBot\Data`:
  - `Damon.slv` 2.064.928 B, sha256 `f8dd315e6fcd2c251d9adf14b55a7d2a222491082491ee1ee78d6d148019da25` (24 Ara güncellemesi)
  - `Richard.slv` 2.064.928 B, sha256 `c3ae46c6dbe2d98202b7d6909f3025179890c8d18c916c5e21b1802666831a96` (24 Ara)
  - `Salvatore.slv` 123.936 B, sha256 `22b5fded8262c6a9731a9dec6d6b0390716078945a1ddb962b0a0d2a1c3b6cdd` (20 Ara)
  - `Stephan.slv` 234.016 B, sha256 `c8fb69149cf927b81208ad02ef7979f9fd2dd48d9297b6aa7755590f30df9b31` (20 Ara)
- `C:\Temp\farmex_decrypted` (21 Ara, eski Damon/Richard):
  - `Damon.bin` = `Richard.bin`, 2.064.896 B, sha256 `98ea19c1502efdea47025c170b3ebbbde51cee9dc77c82ac0a5baa73968d71fe`
  - `Salvatore.bin` 123.904 B `d6b0a429...`, `Stephan.bin` 233.984 B `ff3676d6...`
- Farmex Loader: `C:\Users\hakan\Downloads\FarmexBot\FarmexUS_ST_Loader.exe` (11.288.064 B).
- Güncel `Damon.slv`/`Richard.slv` düz metinleri henüz yok; Loader lisans
  girişi sonrası kendi belleğinde çözülecek (dump bekleniyor).

## Zaman çizelgesi
- 16:05 — F1 yönteminin görsel animasyon ürettiği kullanıcı tarafından bildirildi.
  Kullanıcı Farmex'in böyle çalışmadığını düşünüyor; Farmex'e giriş yapıp
  gerçek yöntemi gözlemleme önerisi.
- 16:18 — Kullanıcı: oyundan çıkıp Farmex'e giriyor; yardımcı ajan sürece
  dahil edilecek; kayıt tutulmaya başlandı.
  - Hazırlananlar: `dump_farmex_loader.py` (Loader salt-okunur PE tarama/dump),
    yardımcı ajan görev notu `Farmex_Gercek_Skill_Arastirma_Gorevi.md`.
- 16:20 — Kayıt dosyası ve yardımcı ajan görev notu yazıldı; Loader dump betiği
  test edildi (henüz Farmex/Loader süreci yok). KO kapanmış; bizim başlattığımız
  eski Launcher (PID 15076, RPC köprüsü taşıyıcısı) hâlâ görünüyor; taskkill
  erişim engeli nedeniyle kapatılamadı (yükseltilmiş süreç).
- 16:22 — Eski Launcher (PID 15076) kapatıldı: kendi içindeki RPC köprüsü
  üzerinden `TerminateProcess(-1, 0)` çalıştırıldı; süreç sonlandı, artık
  Launcher/Knight/Farmex süreci yok. Farmex girişi için ortam temiz.
- 16:26 — Kullanıcı karaktere girdi; Farmex bot arayüzü açık (pencere başlığı
  `QuicKsRevq`, HWND 21302020). Süreç ağacı: KnightOnLine.exe PID 41872
  (ebeveyn 35108, artık yok) + alt süreç `xxd-0.xem` PID 46108.
  Python OpenProcess(0x410) her iki süreçte de `err=5` (erişim engelli) →
  doğrudan bellek okuma/yazma yok; görsel kayıt + pencere/CPU gözlemiyle
  başlanıyor. Kullanıcı botta Dark Pursuer attack başlatıp yürüyecek.
  - `C:\Temp\farmex_observe_20261227\observe_bot_capture.py` ile
    `QuicKsRevq` penceresi 45 sn, ~8 fps JPEG kareleri + KO CPU süresi
    kaydediliyor (çıktı: `frames\`, `capture_<saat>.csv`).
- 16:35 — **Güncel kod çözüldü:** lisans istemcisiyle tip 9 ve tip 10
  girişleri `status=12` döndü; `Damon.slv` ve `Richard.slv` (24 Ara) AES-GCM
  ile açıldı → `C:\Temp\farmex_decrypted2\Damon_new.bin` / `Richard_new.bin`
  (ikisi aynı PE, 2.064.896 B, sha256 `e6f783da36da86295bc219c44ac507a28894bef3d6f949b859d1dd30a63982ee`).
  Eski `C:\Temp\farmex_decrypted\Damon.bin` ile diff: **.text bölümü birebir
  aynı** (farklar yalnızca .rsrc/.data kaynak/veri bölgelerinde) → kod
  adresleri eski kopyayla aynı, statik analiz geçerli.
- 16:37 — Profil önbelleği (`farmex_profile_cache.json`) alan→KO adresi
  eşlemesi çıkarıldı: `+0x44=0x1135ADC` (root_obj slotu), `+0x48=0x1135AF4`
  (bağlantı slotu), `+0x50=0x1135A28` (aktör ağacı), `+0x54=0x708700`
  (paket gönder), `+0x64=0x7A5560` (saldırı izni), `+0x80=0x5066B0`
  (skill lookup), `+0xA8=0x896F80` (dispatch), `+0xB4=0x8269A0`,
  `+0x114=0x827F80` (hareket).
- 16:38 — Damon içinde skill çağrı yolu bulundu:
  - `0x46632c(skill_no, target_id)`: `0x4632e8()` sınıf prefixi *1000 +
    skill_no = action_id; `0x46570c` → `[0x55e624]=0x5066B0` ile kayıt;
    ctx = `[[0x55e5e8]] + [0x55e808]` (root_obj+0x4A8); `[0x55e64c]=0x896F80`
    çağrısı (ECX=ctx, args=(target_id, record)). 81 çağrı yeri.
  - `0x466384(record, target_id)` doğrudan 0x896F80 çağrısı (5 yer).
  - `0x466c3c(id, flag)` → `0x8269a0` (55 çağrı); `0x466c74(arg)` →
    `0x827F80` hareket sarmalayıcısı (18 çağrı).
  - `[0x55e5f8]=0x708700` ham paket gönderen stub yalnız `0x4655b0`
    üzerinden ve yalnız 2 yerde (0x46e7f3, 0x46eae7 — bağlantı kurulumu)
    kullanılıyor; skill paketi kendi kurulmuyor.
  - Attack/skill döngüsü adayı `0x4d53e0..0x4d56e6`: skill listesi
    `[0x576ab0]` (word), hedef `0x4633ac/0x4633cc`, `0x46632c` çağrısı,
    busy `[0x56f483]`, cooldown `[0x56f484]=0x7d0/0x5dc` (2000/1500 ms).
  - Yani Farmex skill'i **normal oyun dispatch'i 0x896F80 üzerinden**
    çağırıyor; animasyonu ayrı bir paket hilesiyle atlamıyor. "Animasyonsuz"
    görünüm muhtemelen hareket/cast sıralaması veya yürürken cast ile
    ilgili (0x896F80 yürürken kabul ediliyor ve animasyon oynamıyor).
- 16:45 — Yardımcı ajanın `Farmex_Gercek_Skill_Analizi.md` raporu incelendi.
  Fonksiyon eşlemeleri (0x4632e8 sınıf prefixi, 0x46570c lookup, 0x46632c
  generic skill, 0x466384 dispatch, 0x465534/0x4655b0 remote stub) bizim
  bulgularla uyumlu. **DÜZELTME:** rapordaki "dispatch = 0x88eb50 (eski
  0x886b30)" ve "root slot = 0x1128a7c" değerleri repodaki eski
  `native_profile_versions.py` kaydından; canlı KO belleğiyle eşleşen
  26 Ara tarihli `farmex_profile_cache.json` (240 kayıt) şunu veriyor:
  +0x44=0x1135ADC, +0x48=0x1135AF4, +0x50=0x1135A28, +0x54=0x708700,
  +0x64=0x7A5560, +0x80=0x5066B0, +0xA8=0x896F80, +0xB4=0x8269A0,
  +0x114=0x827F80. Yani güncel dispatch **0x896F80**'dir (normal oyun
  dispatch'i); "0x88eb50 farklı dispatch → animasyon yok" hipotezi mevcut
  sürüm için geçersiz. Farmex sarmalayıcısı animasyon kurmuyor ama çağırdığı
  0x896F80 kuruyor; animasyonun görünmemesi cast/hareket zamanlaması veya
  başka bir durum yazımıyla ilgili olmalı.
- 16:55 — Yardımcı ajan `Farmex_Gercek_Skill_Analizi.md` §6 ve
  `Animasyonsuz_Skill_Deep_Analiz.md` v9 raporlarını tamamladı. İki teknik
  düzeltme gerekli:
  1) §6.4'te "root+0x1E4" denmiş; aslında `0x465490` içindeki `[0x55e788]`
     profil alanı +0x1E4'tür ve değeri **0x140**'tır → kontrol
     `root+0x140 != 0` (state/moving) üzerinedir, root+0x1E4 diye bir alan yok.
  2) `0x827F80(0,1)` "hareket başlat" olarak yorumlanmış; oysa KO disasm'ında
     0x827F80 arg1=0 dalı (0x828616) `[action+0x1130]=0`, sanal `+0x1c(0)`,
     `0x858e10(root,0,0)` çağırıyor; canlıda doğrulanan hareket komutu
     `0x827F80(1,1)` (dest yazıldıktan sonra). Yani (0,1) muhtemelen
     durdurma/temizleme; "cast öncesi hareketi başlatır" iddiası [HİPOTEZ]
     olmalı ve v9.3/v9.4 [KESİN] etiketi şimdilik fazla iddialı.
  - Canlı doğrulama planı (Farmex kapanınca kendi RPC köprümüzle):
    (a) yürürken 0x896F80 + root+0x134/0x140/0x1184/0x57C örnekle;
    (b) 0x827F80(0,1) çağrısının hareketi durdurup durdurmadığını ölç;
    (c) Farmex sırası (0,1)→0x896F80 ile animasyon/hareket/MP-hasarı izle.
- 17:25 — Kendi Launcher+RPC köprüsü (Launcher PID 37988, KO PID 47692,
  root 0x32231040, root_obj 0x31D23BD8, oyuncu 0x364, sınıf 0xd0) ile
  canlı doğrulama testleri yapıldı:
  1) `0x827F80(ECX=root_obj, 0, 1)` yürüyen karakteri **durduruyor**:
     `mv 1→0`, `s140 2→0`, koordinat sabit (1500.09/540.71), `root+0x134`
     0 kaldı. Yani (0,1) hareket başlatma değil, durdurma/temizleme.
     (Hareket başlatma `0x827F80(1,1)`.)
  2) Yürürken `0x896F80` (Dark Pursuer): `AL=1/accepted`, MP 3027→2677
     (-350), hedef Shadow Seeker 0xD365 HP 4351→977 (2 cast), hareket
     durdu (1494.39/540.71), `root+0x134=6` (~0.4-0.6 sn), `root+0x140=0`,
     `a580 0x2→0x1A→0x5C`, `p57c 0x77B325A8→0x77B32C08→0x77B33D90`.
     Yani animasyon durumu (state 6 + denetleyici) yine kuruluyor.
  3) Farmex sırası (`0x827F80(0,1)` durdur → `0x896F80`): aynı state/anim
     alanları ve MP -350/hasar; cast öncesi durdurma yapılıyor.
  → v9.3/v9.4'teki "Farmex yürürken cast eder, animasyon çizilmez"
    açıklaması düzeltilmeli: kod, `root+0x140 != 0` iken cast öncesi
    `0x827F80(0,1)` ile durduruyor; ardından normal cast state 6 kuruyor.
    Görsel animasyon görünüp görünmediği kullanıcı gözlemiyle teyit
    edilecek.
- 17:35 — Kontrol yardımcı ajana devredildi: `agent_control.py` hazır
  (`C:\Temp\farmex_live_20261225\agent_control.py`, kopyası ajan workspace'inde
  `farmex_agent_control.py`); devir notu `AJAN_KONTROL_NOTU.md` (workspace ve
  temp kopyası). RPC köprüsü Launcher PID 37988 / KO PID 47692 üzerinde açık.
  Ana ajan bundan sonra ajan bırakana kadar RPC kullanmayacak.
- 17:40 — Kullanıcı oyunu kapattı; kalan Launcher (PID 37988) RPC köprüsü
  üzerinden `TerminateProcess(-1,0)` ile kapatıldı. Knight/Launcher/Farmex
  süreci kalmadı; kontrol devri sona erdi (ajan RPC oturumu kapandı).
- Beklenen: Kullanıcı Farmex'e giriş yapınca Loader süreci belleğinden
  çözülmüş güncel PE görüntüleri alınıp (`C:\Temp\farmex_decrypted2\`)
  hash'lenir; Damon/Richard güncel skill/cast fonksiyonları incelenir.

## Açık sorular
1. Farmex güncel sürümde skill'i hangi mekanizmayla tetikliyor:
   KO içi oyun fonksiyonu çağrısı mı, kendi ürettiği paket mi, bellek yazımı mı?
2. 0x31 paket zinciri (1/2/3/4) Farmex'te görülüyor mu; animasyonu neden
   tetiklemiyor?
3. Loader sürecinde güncel Damon/Richard çözülünce eski `0x462630/0x464990/
   0x4655e8/0x465640/0x465ec4/0x4655b0` adresleri güncel sürümde nerede?
