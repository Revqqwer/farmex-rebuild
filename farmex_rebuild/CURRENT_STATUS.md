# Güncel durum — 27 Aralık 2026

**EN SON (1 Oca): "TAM ANİMASYONSUZ" KESİN ÇÖZÜLDÜ + FARMEX SALDIRI AKIŞI.**
- **Animasyonsuz skill mekanizması** (üç ajan + canlı doğrulama): animasyonsuz mod `0x896F80`'i
  (animasyonlu dispatch) ÇAĞIRMAZ; dört ham paketi (31 01/02/03/04) doğrudan `0x708700` send'e
  gönderir. Dark Pursuer = Rogue kolu (`0x4E4098`), skill ID = `class*1000+570 = 208570`.
  Eski `0x58C340`/`0x4655E8` "skill wrapper" yaklaşımı **ÇÜRÜTÜLDÜ** (adres +0xA00 kayması +
  "efekt motoru" yanlış yorumu). Doğru kod: `animationless_cast.py` (5 test OK).
- **Canlı test**: `send_animationless_cast` 4 paket `ok`; MP düştü (skill sunucu tarafından
  işlendi), animasyon oynamadı, karakter donmadı. Yürürken "casting failed"in sebebi: Farmex
  `0x4E3E78`'de paketlerden **önce karakteri durdurur** (`0x827F80(0,1)`) — reproduce'a eklendi.
- **Farmex "Bot Başlat" akışı** çözüldü: bayrak `0x56F454`/`0x56F460` set → tick `0x470118` →
  `0x46FA0C` → hedef `0x40D308`/`0x40BC20` → hareket `0x40E3AC` → cast `0x40D63C` (bayrak
  `0x56F48C` = bot+0x64; 0=paket/animasyonsuz, 1=legal/`0x896F80`) → cooldown `0x56F483/484/488`.
- **Oto Join FT** çözüldü: `chFTJoin` → `0x56F701`; event algılama yok, ~200ms periyodik deneme;
  NPC diyalog paketi (`0x4C8E8C`) + `55 00 0E "13015_Iris.lua"`. Captcha = 2Captcha (reproduce
  edilmiyor — anti-bot bypass).
- Ayrıntı: `DARK_PURSUER_ANIMASYONSUZ.md` (kesin bulgular), `UC_OZELLIK_CANLI_DURUM.md`.

**EN SON (31 Ara): ÜÇ ÖNCELİKLİ ÖZELLİK KOD OLARAK TAMAMLANDI.**
- Animasyonsuz skill mekanizması (Farmex `0x58C340` motoru vs normal `0x896F80`) kod seviyesinde
  çözüldü; `animationless_skill.py` (`use_skill_animationless`) eklendi.
- Oto join FT'nin gönderim zinciri (`0x708700` send, connection `0x1135af4`) çözüldü;
  `event_join_live.py` (`send_ft_join`, Farmex'siz) eklendi.
- Wall hack (`0x561f5c` mode DWORD) `wall_hack_live.py` (`set_wallhack`) eklendi.
- 8 yeni unit test geçti; `compileall` OK. Ayrıntılar `UC_OZELLIK_CANLI_DURUM.md`.
- Farmex'i ham enjekte etme denemesi KO'yu çökertti + XIGNCODE tespiti (`E019101A`) — bu yol
  güvenli değil; canlı reproduce için KO kendi Launcher'ımızla (XIGNCODE'siz) açık olmalı.
- Canlı test script'i: `default-workspace\test_live_features.py`.

**EN SON (27 Ara 14:05): OTOMATİK TEST/ÇİFTLİK DÖNGÜSÜ CANLI DOĞRULANDI.**
- Ev noktası kaydedildi: `495.574249/664.940125`
  (`C:\Temp\farmex_live_20261225\home_point.json`); her tur başında/sonunda
  `return_home` (`move_to`) ile buraya dönülür.
- `farm_runner.py` eklendi: `list_monsters` (aktör ağacı; canavar =
  `[actor+0x6CC]==0xFFFFFFFF`, ad `[actor+0x6A4]` Lycan/Loup-Garou/Gloomwing/
  Spoiler, `[actor+0x6DC]!=0xFA`; yeni spawn'larda HP alanı 0 olabildiği için
  HP filtresi yok), `nearest_monster`, `select_target` (`root+0x660` ve
  `ctx+0x50` yazıp okumayla doğrular), `save_home`/`load_home`, `return_home`,
  `farm_cycles` (eve dön → en yakın canavarı seç → `cast_loop` ile ölene kadar
  vur → eve dön).
- Canlı (KO 20832, root `0x328FC020`, ev `495.57/664.94`): 33 canavar
  listelendi; en yakın **Lycan `0x11FEE`** 6.1 birimden seçildi, **1 cast**
  ile öldü (`target_lost`), eve dönüş `home_ok=True`. Manuel 2 turluk testte
  `0x11FEF` (5.02 birim) ve `0xB774` (12.16 birim) birer cast ile öldü;
  MP 3027→2393, koordinat evde sabit. `0xB772` (3.44 birim) 1 cast, `0xB771`
  (11.07 birim) 2 cast (6.83 sn) ile öldü. 8 birim test.
- **5248 test OK** (37 yeni), `compileall` başarılı, manifest 1718/1718.

**EN SON (27 Ara 12:05): DARK PURSUER SKILL'I DOĞRUDAN TETİKLENDİ (CANLI).**
- Manuel `1` basışı örneklemesi (`sample_manual_cast.py`): hotkey anında
  `root+0x1170 = 208570 (0x32EBA)` yazılıyor; action ID = Archer prefix
  `208 × 1000 + 570`. `0x5066B0(208570)` → `0x32CA24C4` ("Dark pursuer",
  350 SP). Önceden kullanılan `108570 (0x1A81A)` → `0x3190B344` aynı adlı
  farklı kayıttı; sunucu onu "Casting failed" ile reddediyordu.
- `skill_runner.py` eklendi: `skill_action_id(prefix, skill)`,
  `lookup_skill` (`0x5066B0`), `read_context` (`[[0x1135ADC]+0x4A8]`),
  `read_target_id` (`root+0x660`), `use_skill` → `0x896F80(ECX=ctx,
  args=(hedef_ID, skill_kaydı))` tek çağrı (uzak çağrı ajanı).
- Canlı doğrulama (KO 35788, root `0x3234D028`, ctx `0x2A5F97C8`, hedef
  `0xD366`): `use_skill`/`0x896F80` `AL=1` (`EAX=0x3234D001`); MP 0,5 sn
  içinde 3027→2710 (350 SP + 33 SP regen), logda "Using Dark Pursuer",
  "350 SP Used", "[Arrow] [1]", "Shadow Seeker received 2568 damage".
- Menzil: `0x896F80 → 0x895FF0` mesafeyi kendi denetler; menzil dışında
  `AL=0` döner, paket gitmez ve `use_skill` karakteri hedefe yürütmez.
  Hedef menzile girince çağrı kabul edilir; yaklaşma çağrısı yoktur.
- `combat_runner.py` eklendi: `actor_position` (`0x5057C0` ile hedef
  aktör), `target_distance` (oyuncu/aktör X/Y Öklid), `combat_tick`
  (no_target / out_of_range / cast_accepted / cast_rejected),
  `wait_and_cast` (hedef menzile girince tek skill çağrısı; hiçbir
  hareket çağrısı yapmaz, karakteri yürütmez). Canlı (hedef `0xD368`,
  19.9 birim): `cast_accepted`, `EAX=0x3234D001`, MP 3027→2677,
  koordinat `1503.75/561.78` sabit kaldı. 10 yeni birim test.
- `cast_loop` eklendi (varsayılan `max_casts=None`): seçili hedef menzilde
  oldukça `cast_gap` (1.8 sn) aralığıyla tekrar atar; hedef ölünce/kaybolunca
  `target_lost`, değişince `target_changed`, süre dolunca `timeout` döner;
  hareket çağrısı yok. `session_driver` `wait_and_cast`/`cast_loop` metodları.
  Canlı: hedef `0xD365` (2.7 birim) iki cast kabul (`max_casts=2`, 3.59 sn),
  MP 3027→2327 (700 SP), koordinat sabit; ardından hedef `0xD368` tek cast
  (14.8 birim) sonrası `target_lost` (öldü), MP 3027→2710, koordinat sabit.
- `cast_loop` `resume_move=True, resume_delay=1.0` destekler: cast öncesi
  yürüyorsa (`moving=1` veya `state=2`) cast sonrası 1.0 sn beklenip aynı
  hedefe hareket komutu yeniden gönderilir. Anında hareket (gecikme 0)
  cast'i iptal etti (AL=1, MP 3027 kaldı, hareket hedefe ulaştı); 1.0 sn
  gecikmeyle MP 3027→2677 düştü ve hareket hedefe (1551.27/536.64, kalan
  0.49) tamamlandı. Yani yürürken cast + hareketi sürdürme canlı çalışıyor.
- Farmex "animasyonsuz / yürürken" araştırması: 0x89D0E0'i doğrudan çağırmak
  bağlantı durumunu değiştiriyor (paket gidiyor) ama istemci MP/log
  güncellemedi, hedef etkilenmedi; `0x894BE0`'in ön çağrıları (0x916090,
  0x8CE980, 0x827F80, durum yazımları) gerekli görünüyor. Normal cast
  yürürken kabul ediliyor ancak hareketi durduruyor; kullanıcı gözlemi:
  yürürken animasyon deneniyor ama oynamıyor. Doğrudan 0x89D0E0 paketi
  hedef `0xD364`'e 5 kez gönderildi (0.6 sn arayla): MP 3027 ve hedef
  değişmedi, yaratık ölmedi → tek başına yeterli değil. Aynı hedefte
  normal `cast_loop`: 2 cast kabul (31.39 ve 27.49 birim), 6.84 sn'de
  `target_lost` (öldü), MP 3027→2393, koordinat `1539.14/554.58` sabit.
- `root+0x1170` (action/animation id) cast sırasında `0x32EBA` iken hemen
  `0xFFFFFFFF` yapılınca cast tamamlanmadı (MP 3027 kaldı, hareket durdu):
  `0x1170/0x1178` timer'ı cast tamamlanması için gerekli. `resume_delay=0.5`
  ile yürürken cast: MP 3027→2677, hareket aynı hedefe (1526.87/545.59)
  tamamlandı.
- **5240 test OK** (28 yeni), `compileall` başarılı, manifest 1715/1715.

**EN SON (27 Ara 09:15): UYGULAMA İÇİ HAREKET CANLI DOĞRULANDI.**
- Yeni oyun: KO PID 35788, root `0x3234D028`; HP 4603/4603, MP 3246/3246,
  ekran koordinatı El Morad 576,557; bellek `root+0x3CC=576.705139`,
  `root+0x3D4=557.329468` ile eşleşti.
- `ko_bridge.build_move_to_agent` eklendi: Damon 0x4646B4 sırasını
  (moving=1, dest_x, dest_y, state!=2 ise `0x827F80` çağrısı) tek uzak
  threadde atomik uygular. Ayrı RPC yazımları arasında oyun moving
  bayrağını sıfırladığı için atomik ajan gerekliydi.
- Canlı hareket: hedef `(579.705139, 557.329468)`; çağrı status 0, KO
  ayakta; koordinatlar 0,7 sn sonra **579.214172 / 557.329834** oldu ve
  4,2 sn sabit kaldı (ΔX +2.509033, ΔY +0.000366). Hareket ilk kez
  gerçek koordinat değişimiyle doğrulandı.
- Uzun hareket: +10 birim X hedefi `589.214172/557.329834`; 2,1 sn'de
  `588.761902/557.329712` noktasına ulaştı (ΔX +9.547729, ΔY -0.000122;
  hedefe 0.452 birim kala durdu; moving=1/state=2 → moving=0/state=0).
  Durma eşiği ~0.45–0.49 birim, hız ~4.5 birim/sn.
- Çapraz hareket: hedef +4 X, +3 Y = `592.761902/560.329712`; 1,4 sn'de
  `592.387634/560.041809` (ΔX +3.625732, ΔY +2.712097; kalan ~0.472
  birim). Çapraz hareket doğrulandı.
- Otomatik root: `build_root_signature_agent` + `find_root_signature`
  eklendi; kullanıcı HP/MP değeri olmadan canlı KO 35788'de tek aday
  `0x3234D028` buldu. HP/MP isteme bağımlılığı kalktı.
- Otomatik root sağlamlaştırıldı: `find_root_auto` önce dar tarar, adayları
  `validate_root_candidate` ile doğrular; yoksa HP/MP=0 ve negatif/düşük
  koordinatları kabul eden gevşek yedek taramayı çalıştırır (1024 sonuç).
  Canlı KO 35788'de yine tek aday `0x3234D028` (HP 2731/2731, MP 3027/3027).
  Native fixture ölü karakter + negatif koordinat testini de geçti.
- **5195 test OK**, `compileall` başarılı, manifest 1705/1705.
- Hareket yüksek seviye: `movement_runner.py` eklendi (`move_to`, `move_route`;
  `reached/stopped_short/timeout/stuck/error`, tolerans 0.75, otomatik tekrar yok).
  Canlı iki noktalı rota: `1439.746/587.308` → `+4,+2` hedefte kalan 0.499
  (1.74 sn), geri dönüşte kalan 0.469 (1.57 sn), `ROUTE_OK True`.
  **5201 test OK**, manifest 1707/1707.
- Hedef okuma başlangıcı: `observed_session.read_target_id` (+0x208 ofseti;
  0/0xFFFFFFFF -> None). Canlıda eski `0x660` ofsetiyle `root+0x660 =
  0xFFFFFFFF` (hedef yok). Saldırı çağrısı için hedef hazırlığı ve canlı
  hedefli deneme yapılmadı. **5202 test OK**.
- Tek oturum sürücüsü: `session_driver.py` eklendi (`connect`, `run_heartbeats`,
  `move_to`, `move_route`, `close`; otomatik relogin yok). Canlı tek oturum:
  durum 12, 4463 B, 202 kayıt, otomatik root `0x3234D028`, koordinat
  1440.166/587.519, HP 2481/2481, MP 3027/3027; 2/2 tip-201 ACK (seq 23818–23819);
  +3 X hareket `reached` (kalan 0.487, 1.17 sn); `closed=True`.
  `apply_live_third_fallback` tek eksik ofsette de devreye giriyor.
  **5207 test OK**, manifest 1709/1709. Bir kez geçici `find_root_auto` 0 aday
  gözlendi; tekrar okumada root bulundu, izlenmeli.
- Arka plan heartbeat + eşzamanlı hareket: `start_background_heartbeats`
  (ayrı thread, stop_event ile uyanır, ret/hata durur), root taraması boşsa
  `root_attempts=2` tekrar. Canlı: 194 kayıt, root `0x3234D028`, 30 bacaklık
  +6 X / geri rota 62,069 sn, 0 hata; bu sırada **tip-201 ACK seq 21125,
  ack_ms 749271500**; thread rotadan sonra çalışıyordu, temiz durdu,
  `closed=True`, `BG_LIVE_OK True`. **5210 test OK**, manifest 1709/1709.
- Karakter `1473.797/644.040` → hedef **1450.0/620.0**: reached
  `1450.345/620.349`, kalan 0.490, 7.742 sn; hedef `0xD331` seçili.
- `game_state.py` / `read_game_state`: ad, HP/MP, X/Y, hedef ID, moving/state,
  dest X/Y tek salt-okunur özet. Canlı özet: QuicKsRevq, 2481/2481,
  3027/3027, 1450.345/620.349, target 54065, moving0 state0.
  **5212 test OK**, manifest 1711/1711.
- **5191 test OK**, `compileall` başarılı, manifest 1705/1705.
- 08:20 uzun oturum: root `0x3252CA60`, tip-6-önce ilk profil 134 kayıt
  (eksik `0x190/0x198/0x1A4/0x1B4`, canlı `0x6A4/0x6B4` fallback'i),
  payload 64 B, `ctLen=66`, frame **103 B**.
- **6/6** observed tip-2 yanıtı **tip-201, 21 B payload** (seq 23083–23088);
  gecikmeler ~20–22 sn, gönderim aralığı 30 sn.
- `time_ms` her 30 sn'de ~30000 artıyor. `counter_value` QWORD'ünün alt
  32 biti sabit `1`, üst 32 bit değişken; anlamı açık.
- `classify_heartbeat_response`, `DamonSession.keepalive_cycle`,
  `build_maxima_root_agent` / `find_maxima_root` eklendi.
- `counter_value`: alt 32 bit sabit `1`, üst 32 bit ~60 sn'de 0x3C00
  azalıyor; üst/256 ~18 sa kalan lisans süresiyle uyumlu. `counter_low`,
  `counter_high`, `remaining_seconds_estimate` eklendi (canlı tahmin).
- `observed_session.py`: `apply_live_third_fallback`, `build_observed_observation`,
  `run_observed_heartbeats` (120/201 başarı, ret/açılamayan durur, tekrar yok),
  `read_current_coordinates` (X: profil +0x1CC ofseti; Y alanı yoksa
  `x_offset+8` fallback; NaN/sonsuz reddi).
- 08:40 canlı koordinat okuması (`log19`): durum 12 / 4463 B, 136 kayıt;
  `root+0x3CC = 834.1648559570312`, `root+0x3D4 = 480.7931213378906`.
- 08:47 RPC doğrulaması: yeni KO PID 37928, root
  `0x3215B020`; `root+0x3CC = 837.9259643554688`, `root+0x3D4 =
  491.2377319335938`; kullanıcı ekranı **El Morad 837,491**, HP 2481/2481,
  MP 3027/3027. X/Y koordinat okuma bağımsız ekranla doğrulandı.
- 08:55 hareket ön incelemesi (`log20`): 138 kayıt; `+0x44=0x1135ADC`,
  `+0x1CC=0x3CC`, `+0x1D8=0x1184`, `+0x1DC=0x1190`; `+0x114/+0x1D4/+0x1E0/
  +0x1E4` eksik. Eski önbellek değerleri canlı bellekte doğrulandı
  (`root+0x1190=838.2165`, `root+0x1198=491.4764`, moving=0, state=0,
  hedef `0x827F80`, `ctx=0x327E3AB0`).
- `build_remote_call_agent` eklendi; `GetCurrentProcessId`→37928 ve
  `GetTickCount` güvenli testleri geçti. Aynı-nokta hareket çağrısı bir
  kez yapıldı; KO ayakta kaldı, koordinatlar sonradan değişti ama
  kullanıcı hareketiyle karıştığı için hareket kanıtı sayılmadı.
- **5190 test OK**, `compileall` başarılı, manifest 1705/1705.
- Logout / sunucu oturum serbest bırakma, daha uzun kalıcılık ve QWORD
  anlamı henüz doğrulanmadı.
- Ayrıntı: `analysis/FarmexBot_birebir_giris_20261224.md` ve
  `analysis/FarmexBot_yeni_model_devir_promptu_20261226.md`.

Aşağıdaki 26 Aralık ve öncesi kayıtlar tarihsel aşamalardır.

**26 Aralık sonu: lisans + kök + canlı HP/MP + RPC doğrulandı; observed heartbeat açıktı.**
- Lisans girişi çok sayıda kontrollü denemede durum 12; 4463 B profil.
  Profiller kısmi geliyor; canlı oturum profili esas, önbellek yalnız canlı
  profil boşsa yedek. Oturumlar arası önbellek birleştirmesi geri alındı.
- Orijinal güncel pasif pcap: tip-2 heartbeat 105 B/ctLen=68; normal
  9/8 B ID/PW ve 10 B `third_text` ile statik kurucu 103 B/ctLen=66 üretir.
- IAT/yardımcı çözümlemesi ID/PW NUL terminator hipotezini eledi:
  `0x4038FC` `strlen` kullanır, ara yapının `+0x20` uzunluğu NUL'u saymaz.
- `DamonSession` isteğe bağlı `heartbeat_interval` (varsayılan 30 sn)
  zamanlaması eklendi: erken `heartbeat()` reddedilir, `wait=True` kalan
  süreyi uyur; ilk heartbeat zamanı `establish_session` sonunda kaydedilir.
- Son iki observed denemesi (log3/log4) ilk heartbeat'ten hemen sonra
  gönderildiği ve eski önbellekle birleştirilmiş profil kullandığı için
  içerik ile zamanlamayı ayıramadı. NUL'lu 105 B adayı statik kurucuyla
  çeliştiği için elendi.
- Sıradaki tek temiz deney: yalnız aynı oturumun canlı profili, normal
  ID/PW, ilk heartbeat'ten ~30,5 sn sonra `mode_code=1, submode_byte=0x35,
  final_flag=0` observed adayı; kabulde +30,5 sn sonra bir doğrulama.
- 14:53 temiz denemesinde oturum-önbellek birleştirme kapalıyken ilk
  taze profil yalnız 56 kayıt geldi ve zorunlu dokuz ofsetin tamamı
  eksikti; root HP 2481/MP 3027 doğrulandı, observed gönderilmedi
  (sunucu reddi değil).
- 23:47 statik/canlı devamında `0x504680` akışı çözüldü: profil hazır
  değilken (veya getter_d <= 0) orijinal tip-2 observed değil, **tip-6
  zamanlayıcı** frame'i (`u64 elapsed_ms`, ilk çağrıda 0) gönderiyor.
  Eski akışla legacy tip-2 sonrası tip-6 denenince sunucu kapattı; temiz
  akış tip-1 girişinden sonra ilk keep-alive olarak tip-6 ile başlamalı.
  `establish_session(..., first_frame="type6")` ve `DamonSession.type6()`
  eklendi; aralık/yanıt testleri geçti.
- 00:02 canlı denemesinde tip-6-önce akışıyla ilk yanıt **205 kayıt**
  getirdi; eksik yalnız `0x1A4/0x1B4` idi. İkinci tip-6'ya 5 sn içinde
  yanıt gelmedi (`TimeoutError`, sunucu kapanışı değil); orijinal akış
  tip-6 yanıtını bloklamadan çalışır.
- 00:18 denemesinde tek lisans girişi **durum 104** ile reddedildi;
  oturum açılmadı, heartbeat gönderilmedi. Lisans süresi/oturum sınırı
  olabilir; kullanıcı orijinal Farmex'te süreyi kontrol edip erişim
  yenilenene kadar login denenmemeli. Erişim dönünce ilk deneme
  `send_type6_observed_probe.py`: tip-6-önce ilk profil + 30,5 sn sonra
  tek observed tip-2.
- 02:25 süre ekleme sonrası tek deneme de **durum 104** döndürdü;
  heartbeat gönderilmedi. Yerel `Settings.ini` (mtime 00:27) `ENDDATE`
  alanı `27 Aralık 2026 00:11` görünüyor; süre hesaba/dosyaya yansımamış
  olabilir. Orijinal Farmex'te kalan süre doğrulanmalı; 104 dönerken
  ardışık login denenmemeli.
- 02:30'da süre doğrulanıp orijinal Farmex kapatıldıktan sonra
  tip-6-önce deneme **durum 12** ile açıldı; ilk profil 134 kayıt,
  kurucuyu engelleyen eksikler `0x190/0x1B0` (ayrıca `0x198/0x1A4/0x1B4`)
  olduğundan observed gönderilmedi. `DamonSession.send_type6()` eklendi;
  aynı oturumda 30 sn'de tip-6 yayını ve gelen tip-120 güncellemelerini
  bloklamadan toplayan `send_type6_collect_probe.py` hazırlandı. 02:30
  girişine göre 15 dakikalık bekleme dolmadan login açma.
- 02:47 toplama denemesinde tip-6-önce giriş **durum 12 / 184 kayıt**
  getirdi (eksik `0x190/0x1A4/0x1B4`). Dört tip-6'ya sunucu **tip-201,
  21 B payload** ile ACK verdi; ek tip-120 gelmedi. Tip-6 profil
  doldurmuyor. Eksik anahtar "değer 0" değil "**ofset 0**" demek:
  `root+0` okunur (`QWORD 0x0000000101039A0C`, sıfır değil). Bu yüzden
  eksik `0x190/0x1A4/0x1B4` kurucuyu engellemeyebilir; önceki ofset
  bloğu fazla muhafazakârdı. Sıradaki deneme kurucuyu doğrudan denemeli,
  yalnız gerçek istisnada göndermemeli. 03:02:27'ye kadar login açma.
- 03:10 denemesinde yeni KO root'u **`0x3252CA60`** bulundu (maxHP=2481,
  maxMP=3027; gerçek HP 2311/2481, MP 2062/3027). Eşit-çift taraması
  current=max olmadığı için boş döndü; `maxHP+0x688=maxMP` taraması
  kullanılmalı. Tip-6-önce giriş **durum 12 / 201 kayıt** (eksik
  `0x1A4/0x1B4`), observation kuruldu (payload 64 B, frame 103 B);
  29,79 sn sonra observed gönderildi, 5 sn içinde yanıt/kapanış yok
  (`TimeoutError`). Sonuç kabul/ret kanıtı değil. Yanıt timeout'u 40 sn'ye
  çıkarıldı; 120/201 kabul/ACK sayılıyor. 03:25:56'ya kadar login açma.
- 03:25 denemesinde ilk profil yalnız **62 kayıt** geldi, dokuz zorunlu
  ofset de eksikti; third_text uzunluğu okunamadığı için observed
  gönderilmedi (sunucu reddi değil). Canlı root'ta `0x6A4/0x6B4`
  doğrulandı; deneme betiğine bu ofsetler eksikse bilinen canlı değere
  düşen fallback eklendi. 03:40:59'a kadar login açma.
- **5178 test OK**, `compileall` başarılı; manifest doğrulaması bu
  değişikliklerle birlikte yapıldı.
- Ayrıntı: `analysis/FarmexBot_birebir_giris_20261224.md` ve
  `analysis/FarmexBot_yeni_model_devir_promptu_20261226.md`.

Aşağıdaki 25 Aralık ve öncesi kayıtlar tarihsel aşamalardır.

**25/26 Aralık önceki aşama: lisans + kök + canlı HP/MP + RPC doğrulandı;
observed heartbeat açık.**
- Normal Launcher'a RPC köprüsü bağlanıyor; KO MZ başlığı, PID ve çağrı sondası
  doğrulandı. Çözümsüz bağlantı/stale RPC sıra numarası sorunları düzeltildi.
- Gerçek kök nesne `0x31A14020`: maxHP/HP `root+0x6D4/0x6D8`, maxMP/MP
  `root+0xD5C/0xD60`. Kullanıcı ekranıyla eşleşti; MP canlı olarak değişti.
- `third_text`: `root+0x6A4` inline karakter adı (`QuicKsRevq`, 10 B); kısa
  dize alternatif dalı koda ve teste eklendi.
- KO içi dosyasız değer/çift tarayıcı ajanı; RPC ile uzak sonuç alanı okunuyor.
- Önceki observed heartbeat denemeleri (`1/0, 2/0, 1/1, 2/1`) farklı,
  eksik/ birleştirilmiş profillerle ve çoğunlukla ilk heartbeat'ten hemen
  sonra yapıldı; bağlantı kapandı. Sonuçlar tek başına alan anlamı kanıtı
  değildir.

Aşağıdaki 23 Aralık ve öncesi kayıtlar tarihsel aşamalardır.

**23 Aralık aşaması: köprü engeli çözüldü ve uçtan uca canlı doğrulandı.**
Ayrıntı: `analysis/FarmexBot_kopru_cozum_20261223.md`. Özet:
- Köprü 3 hatası düzeltildi: ANSI→`Process32FirstW/NextW`, tarama pid'inin
  `got_pid`'de ezilmesi (`have_pid`), tarama turunun `wait_pid`'e dönmemesi;
  ayrıca başarısız enjeksiyonda yeniden deneme eklendi.
- Ajan düzeltildi: `ecx` tampon ezilmesi, ham okuma yerine
  `ReadProcessMemory(-1,...)` (KO çökmez), `push_addr_base`/`eax` ezilmesi,
  `base_off-5`, 300 ms periyodik döngü + `SetFilePointer(0)`.
- Koruma kuralı **düzeltildi**: gerçek KO'ya yazma yalnızca **doğrudan
  ebeveyn** (Launcher) için; torun (bot) `err=5`. Eski "grandparent OK"
  ölçümleri sahte KO (ping kopyası) idi.
- Launcher'ı yaşatmak için `ExitProcess`/`TerminateProcess` IAT girdileri
  `Sleep(-1)` hang stub'ına yönlendirildi (`patch_remote_iat`).
- `farmex_bot.main`: ajana `list(addrs.values())` (ofset değil adres),
  `launch_ko_via_helper` yerine resmi launcher + köprü + dump çözümü.
- Canlı: lisans durum=12 → Launcher + köprü + keep-alive → KO → ajan
  36 kayıt × 12 B = 432 B, 34/36 değerli (KO imajı, profil değerleri).
- Test: **5123 geçiyor** (5108 → +15; `test_ko_bridge.py`, `test_farmex_bot.py`).
- **KO içi çağrı ve manual-map (CANLI doğrulandı, 23 Ara):**
  `ko_bridge.build_call_probe_agent` (KO içinden stdcall/register çağrı,
  eax/edx kaydı) ve `ko_bridge.build_self_manual_map_agent` (KO içinde PE
  eşleme: `MANUAL_MAP_STUB` ile import/reloc çözümü + DllMain).
  Canlı (`tools/live_inko_test.py`): `GetCurrentProcessId()`=KO pid,
  `GetModuleHandleA(0)`=0x400000; self-map taban=0x20f0000, DllMain=1,
  verify=0xDEADBEEF → BAŞARILI. Sandbox testleri de eklendi.

**ÖNEMLİ: bu oturumun tüm bulguları `analysis/FarmexBot_devir_20261222.md`
devir belgesinde toplandı (mimari, protokol, statik bulgular, ölçüm
sonuçları, kalan işler, araç listesi, sık yapılan hatalar). Bilgisayar
yeniden başlatılacaksa önce o belgeyi oku.**

MİMARİ DOĞRULANDI. Canlı ölçümlerle tam zincir kuruldu:
1. **Resmi launcher'ın gizli "start" butonu** bulundu: launcher
   `#32770` / `" AUTO UPGRADE"` penceresi açıyor; `start` düğmesi
   sürüm kontrolü tamamlanmadığı için **devre dışı** kalıyor (tek
   başına oyunu başlatmıyor). Launcher **dışarıdan yazılabilir**;
   içine 47 baytlık shellcode enjekte edip
   `EnableWindow(btn,TRUE)+SendMessageW(btn,BM_CLICK)` çağrıları
   yapılınca **KO doğdu** (ölçüldü).
2. **Koruma kuralı ölçüldü**: XIGNCODE koruması hedefin **ata
   zincirindeki** süreçlere bellek yazmaya izin veriyor. Yabancı
   süreç → ACCESS_DENIED; KO'nun atası → ✅; KO'nun **büyükbabası**
   → ✅. Orijinal bot da KO'nun büyükbabası (Loader → Launcher →
   xldr → KO) — bu yüzden çalışıyor.
3. **Profil sunucudan gelen KO adreslerini içerir** (0x00400000 –
   0x01200000) → offset'leri elle çözmeye gerek yok; mod 1'de 211
   anahtardan 111'i canlı profille eşleşti.
4. `farmex_bot.py` uçtan uca bot iskeleti hazır: kimlik (Settings.ini)
   → lisans oturumu (durum 12, 4463 B profil) → launcher + tıklama →
   KO bekleme → KO belleği okuma. Son koşuda tıklama yapıldı ama KO
   doğmadı (buton etkinleşmesi beklenmeli).

Repo'ya eklenenler: `ko_bridge.py`, `x86_asm.py`, `ko_launch.py`,
`farmex_bot.py`, `damon_profile.py`/`damon_profile_keys.py`,
`tools/` altında 21 ölçüm/deney betiği (Temp'ten kopyalandı).
5100+ test geçiyor.
1. **Resmi launcher'ın gizli "start" butonu** bulundu: launcher
   `#32770` / `" AUTO UPGRADE"` penceresi açıyor; `start` düğmesi
   sürüm kontrolü tamamlanmadığı için **devre dışı** kalıyor (tek
   başına oyunu başlatmıyor). Launcher **dışarıdan yazılabilir**;
   içine 47 baytlık shellcode enjekte edip
   `EnableWindow(btn,TRUE)+SendMessageW(btn,BM_CLICK)` çağrıları
   yapılınca **KO doğdu** (ölçüldü).
2. **Koruma kuralı ölçüldü**: XIGNCODE koruması hedefin **ata
   zincirindeki** süreçlere bellek yazmaya izin veriyor. Yabancı
   süreç → ACCESS_DENIED; KO'nun atası → ✅; KO'nun **büyükbabası**
   → ✅. Orijinal bot da KO'nun büyükbabası (Loader → Launcher →
   xldr → KO) — bu yüzden çalışıyor.
3. Sonuç: **biz** launcher'ı başlatıp butonu tıklıyoruz → KO onun
   çocuğu → **biz büyükbaba olarak KO'ya tam erişimimiz var** (RPM/WPM/
   CreateRemoteThread serbest) → lisans protokolü, enjeksiyon ve
   oyun içi çağrı yolu tamamen kendi kodumuzda olur.

Repo'ya eklenenler: `ko_bridge.py` (forwarder çözümlü 32-bit API
adresleri, PIC shellcode, launcher tıklama enjeksiyonu, worker),
`x86_asm.py` (mini x86 assembler), `ko_launch.py` (yüksek seviye
akış), `damon_profile.py`/`damon_profile_keys.py` (tip-120 profil).
5095→5100 test geçiyor.

Son statik aşama (22 Ara): Damon kök/bağlam/işlev globallerinin
yardımcıları eklendi — `remote_write`/`remote_alloc`,
`patch_remote_globals`, `salvatore_context_patches` (pid
`[0x417844]`, RVA `0x17844`; Stephan'ın dış yamasının karşılığı),
`build_ansi_string_blob` + `damon_credential_patch` (Damon tip-1
ID/PW AnsiString globalleri `[0x562d14]`/`[0x562d18]` ve ikinci
bayt `[0x562d1c]` için uzak bellek ayırma + yazma). AnsiString
düzeni Damon yardımcılarıyla doğrulandı (uzunluk `[taban-4]`,
getter `0x414138`). Canlı `ko_salv_flow.py` (resume_first)
eşleme sonrası pid yamasını uygular; canlı doğrulama oyunun
kapatılmasını bekler. 5100 test geçiyor.

Son statik aşama (22 Ara): Damon kök/bağlam/işlev globallerinin
yazıcıları bulundu. Globaller `0x55e5a4` tabanlı profil yapısının
alanlarıdır (`+0x40` kök, `+0x48` bağlam, `+0x54` işlev); yazıcılar
tip-120 profil haritasını dolduran `0x504744` (mod 1, 211 alan) ve
`0x4ea91c` (mod 2, 197 alan) işlevleridir. Tip-120 yük biçimi
kesinleşti: `[u16le sayı]` + n×`[u8 uzunluk][anahtar][u32le değer]`
(ayrıştırıcı `0x4cd9e4`); anahtar tabloları
`damon_profile_keys.py`ye, ayrıştırıcı/doldurma
`damon_profile.py`ye işlendi (9 yeni test). Mod baytı: `1` =
Steam dışı, `2` = Steam (`steam_api.dll` denetimi `0x4a237c`).
Tip-1 ikinci baytı ve ID/PW globallerinin yazıcıları Damon'da
yoktur (dış yama çıkarımı; Salvatore pid/handle globallerinde aynı
desen). Salvatore diyaloğu VCL özel formudur; başlık yolu
`GetExeName` yardımcı zincirinden türetilir. Ayrıntı
`analysis/FarmexBot_damon_statik_20261221.md` §10'dadır.

Son canlı aşama: `damon_session.py` (tip-1 + mühür/aç) ve
`manual_map.py` (enjektör + uzak çağrı) eklendi. Enjektör dummy WOW64
hedeflerde, sistem DLL'lerinde ve askıda başlatılan KO sürecinde
Salvatore ve Damon görüntüleriyle canlı doğrulandı; çalışan KO'ya
harici VM işlemleri koruma nedeniyle reddediliyor (enjeksiyon askıda
başlatılan sürece yapılmalı). Tip-1 girişte sunucu mühürlü yanıt
(tip 105/106) veriyor; alan doğrulaması henüz geçilemedi. Ayrıntı yol
haritası raporundadır.

Son statik aşama: çözülmüş Damon/Richard PE'si incelendi. Süreç bulma
(`0x45ca20`, snapshot + `OpenProcess(0x1FFFFF)`), RPM DWORD/BYTE
sarmalayıcıları (`0x45ea88`/`0x45eaa8`), yerel bellek okuma yardımcıları
ve uzak çağrı kurucusu (`0x4655b0`, 26B stub şablonu `0x52b69c`) eski
Damon çözümlemesiyle aynı kalıplarda doğrulandı; .data globallerinin
yeni karşılıkları Eski→Yeni +0xA768 kaymasıyla eşlendi (kök
`0x55e5e4`, bağlam `0x55e5ec`, işlev `0x55e5f8`, offset `0x55e754`).
Ayrıntı `analysis/FarmexBot_damon_statik_20261221.md` raporundadır;
bağlam/işlev globallerinin atama zinciri açıktır (Damon/Salvatore
içinde doğrudan store ve RVA sabiti aramaları negatif sonuç verdi;
Salvatore manuel-map işlevi `0x40a818` Damon globallerine yazma
içermiyor). Bire bir bağlantı hedefi için kapsamlı yol haritası ve
süre tahminleri `analysis/FarmexBot_yol_haritasi_20261221.md`
raporundadır. Damon tarafı lisans akışı da çözümlendi: tip 1 RSA
girişi ve AES-GCM mühürleyici `0x5002e0` ile tip 2/6/0x10 frame'leri
(pcap tip `0x02` fazı bu akıştandır).

Son aşama: lisans girişi `ConnectionPage`e bağlandı. Kullanıcı adı ve
maskeli şifre alanları ayrı bekleyen iş olarak `farmex_auth_client.login`i
arka planda çağırır; başarıda oturum anahtarı yalnız bellekte saklanır,
ekranda gösterilmez, şifre alanı deneme sonunda temizlenir. `cryptography`
yoksa sayfa yine açılır ve deneme durum 5 döner. 5066 Python testi geçti
(5051 önceki + 10 auth istemcisi + 5 yeni GUI testi). İstek RSA dolgusu
PKCS#1'den OAEP-SHA1'e düzeltildi (BCrypt `dwFlags=4` değeri
`BCRYPT_PAD_OAEP`dur; `BCRYPT_PAD_PKCS1=2`dir) ve canlı lisans denemesi
durum 12 ile doğrulandı; kimlik bilgisi ve oturum anahtarı kaydedilmedi.
Aynı akışla dört SLV'nin FMX1 AES-GCM çözümleri de doğrulandı
(Stephan/Salvatore, Damon/Richard); Damon ve Richard düz metinleri
birebir aynı PE'dir. Ayrıntı
`analysis/FarmexBot_canli_dogrulama_20261221.md` raporundadır.
Önceki VALIDATION kayıtlarındaki
`connection_ui.py` hashleri bu aşamadan öncedir.

Son kanıt envanteri aşaması: `verify_snapshot_manifest.py --check-git`
yayınlanan dosya boyutlarını, SHA-256 değerlerini ve Git izleme kapsamını
denetler. Yinelenen, geçersiz, eksik veya değiştirilmiş kayıtlar raporlanır.
5051 Python testi geçti. Yeni komut GUI import zincirine eklenmedi;
5046 tam yerel GUI kaydı kendi kapsamıyla korunur.
SNAPSHOT_MANIFEST_VALIDATION.json güncel envanter doğrulamasıdır.

Son yerel dosya yolu aşaması: rota okuma/yazma öncesinde mutlak Windows
yolu ve kayıpsız host ANSI dönüşümü denetlenir. Kayıplı ad başka dosyaya
yönlendirilmez; yerel CFG ve rota klasörü kontrolleri aynı mutlak yol
kuralını kullanır. 5046 Python testi ve tam yerel GUI1037 kontrol/11form/18sekme
geçti. LOCAL_PATH_IDENTITY_VALIDATION.json güncel doğrulama kaydıdır.

Son yerel rota/katalog aşaması: profil, rota ve maden kataloğu benzersiz
JSON alanı denetimini ortak kullanır. Aşırı büyük rota sayıları doğrulama
hatası üretir; maden kayıt adları benzersizdir ve şema sürümü exact int
olarak denetlenir. 5043 Python testi ve tam yerel GUI1037 kontrol/11form/18sekme
geçti. LOCAL_ROUTE_JSON_VALIDATION.json güncel doğrulama kaydıdır.
İndirilen 20 Aralık paketinin Loader ve Stephan kimlikleri tarihsel Ekim
kanıtından farklıdır; kimlik özeti yerel inceleme raporunda kaydedilmiştir.

Son yerel profil aşaması: profil JSON nesnelerindeki tekrar eden alanlar
ayrıştırma sırasında reddedilir. v1/v2/v3 yükleme ve kayıt biçimleri, geçerli
belgeler için korunur. Hatalı belge, mevcut profil metadatasını değiştirmez.
5040 Python testi ve tam yerel GUI1037 kontrol/11form/18sekme geçti.
PROFILE_JSON_UNIQUE_FIELDS_VALIDATION.json güncel profil doğrulamasıdır.
25 Ekim davranış ve panel kanıtları aşağıda kendi tarihsel kapsamlarıyla korunur.

Son panel aşaması: Koordinata Git düğmesi gerçek X/Y Text alanlarına ve
açık helper/float gözlemlerine bağlandı.5039 Python testi ve yeni tam
GUI1037 kontrol/11form/18sekme geçti. X cleanup beklerken kabul edilen X
korunur, Y ulaşıldığında fresh okunur. Eski capture reddi, disabled tekrar
tıklama, Tk timer, yeniden çizim ve gerçek profil yükleme yolu sınandı.
İki PE'de136 kaynak komut kaydı yeniden doğrulandı.387 giriş ve136 dış yol
vardır; özellik tamamlanma sayıları değildir. Otomatik runtime edinimi,
exception/native davranış ve gerçek hareket açık.
MANUAL_COORDINATE_PANEL_VALIDATION.json ve MANUAL_COORDINATE_PANEL.md günceldir.

Önceki yerel API aşaması: Koordinata Git normal callback gövdesi açık getter
metinleri, ayrı StrToFloat/cleanup dönüşleri ve post-FSTP bitleriyle modellendi.
10 yeni hedefli test ve toplam5031 Python testi geçti. İki Richard PE'sinde136
komut kaydı, metot/alan kayıtları ve getter/parser import kimlikleri doğrulandı;
yedi yardımcı CALL yeni sürümde+1c kaymıştır. Önceki928 kod dosyası değişmedi.
Yeni GUI testi yok; bu API henüz Git düğmesine bağlanmadı. Exception yolları,
native yardımcı yürütme ve gerçek hareket açık. MANUAL_COORDINATE.md ve
MANUAL_COORDINATE_VALIDATION.json bu tarihsel aşamayı kaydeder.

Önceki arayüz aşaması: altı gerçek Pet kontrolü ayar üreticisine ve yakalanmış
çıkarma/mod/besleme karar motoruna bağlandı. 5021 Python testi ve yeni tam
GUI1037 kontrol/11form/18sekme geçti. Cleanup ve yazım önekleri korunur;
tamamlanan örnek tekrar uygulanmaz, aynı-değer farklı profil de eski örneği
geçersiz kılar.648 komut kaydı yeniden doğrulandı. Otomatik oyun verisi,
native çağrılar ve gerçek eylemler açık. PET_PANEL_VALIDATION.json ve
PET_PANEL.md güncel kapsamı açıklar.

Önceki API aşaması: Pet ayar üreticisi ve çıkarma/mod/besleme çalışma yordamı
ham gözlemlerle modelleniyor. 18 hedefli test ve toplam5008 Python testi
geçti; iki PE'de648 komut kaydı doğrulandı. Önceki921 kod dosyası değişmedi,
yeni GUI çalıştırılmadı. Altı Pet kontrolü henüz bu API'lere bağlanmadı;
otomatik oyun verisi ve native Pet eylemleri açık. PET_BEHAVIOR.md ve
PET_BEHAVIOR_VALIDATION.json güncel API kapsamını kaydeder.

Son native doğrulama: dört HP/MP getter'ı ve ortak DWORD yardımcısının
168 kaynak baytı kendi ayrılan belleğimizde çalıştırıldı; 12 senaryo geçti.
İki PE'de 140 komut ve VirtualProtect import kimliği doğrulandı. Python
regresyonu tekrar 4990 test geçti. Önceki 918 kod dosyası değişmedi; yeni üç
native fixture dosyası eklendi. Önceki tam GUI kaydı korunur, yeni GUI veya
canlı oyun testi yapılmadı. VITALS_GETTER_NATIVE_VALIDATION.json ve
VITALS_GETTER_NATIVE.md kapsamı açıklar. Güncel oyun profili hâlâ eksik.

Son birleşim: ad okuma child'ı görev araması, ANSI karşılaştırma ve gerçek
Al/Ver sağlayıcısına bağlandı. İç atama öneki korunur; cleanup, ayrı outer read
dönüşü ve name assignment bitmeden filtre/kuyruk ilerlemez. Açık owned-byte
köprüsü atanmış addan karşılaştırma girdisi üretir.4990 test ve yeni tam GUI1037
kontrol/11form/18sekme geçti; iki PE'de2034 komut doğrulandı. Otomatik oyun
gözlemleri, native/runtime ve gerçek gönderim açık. QUEST_READ_COMPOSITION_VALIDATION.json.

Proje tamamlanmadı. Oyun bağlantısını dışarıda bıraksak da davranış birleştirme, eksik özellik akışları ve panel bağlantılarında işler var. Test/kontrol/yordam sayıları tamamlanma yüzdesi değildir.

| Ölçüm | Son doğrulanan değer | Anlamı |
|---|---:|---|
| Python testleri | 5039 | Koordinata Git panel/runtime bağı ve önceki regresyonlar |
| Son tam yerel GUI | 1037 kontrol / 11 form / 18 sekme | 5039 Koordinata Git panel aşamasında yeniden çalıştırıldı |
| Keşfedilmiş Richard yordamları | 3226 | Keşfedilmemiş kod/veri bu envanter dışında |
| Sınırlı modele bağlanan yordamlar | 300 | Kısmi kapsam eşlemesi; bitmiş fonksiyon sayısı değil |
| Tam fonksiyon sertifikası | 0 | Tüm yollar/native eşlik kanıtlanmadı |
| Bağlı compiler girişleri | 387 | Yerel giriş envanteri |
| Dış envanterde kalan düzenlenebilir yollar | 136 | Eksik özellik sayısı değil |

136 yolun47'si kaynak tasarımda disabled,60'ı olay metadatası taşımıyor; bu kümeler örtüşebilir. Üç Merchant filtre yolu ve altı tarama yolu compiler envanteri dışında partial UI olarak ayrıca izlenir; bu kümeler de örtüşür.

Merchant Kaydet düğmesi artık mevcut filtrelenmiş/sıralanmış tabloyu kaynak başlık ve satır biçiminde kendi dosyasına yazar. Açık identity ANSI byte'ları,9DWORD localtime, çıktı klasörü ve iki kod sayfası gerekir. Eksik bağlamda dosya oluşmaz. Otomatik oyun bağlamı sağlayıcısı henüz bağlı değildir. Kendi codec/IO politikası source managed string/C++ stream/SEH eşliği sayılmaz. Eksik klasör oluşturulmaz; kendi çıktı klasörü sınırı uygulanır. Sonradan dönüşüm/yazma hatasında yazılmış önek korunur, kısa write ve close hatası incomplete bildirilir. Profil yüklemesi sağlayıcıyı geçersiz kılar.

Tarama başlat/durdur, checkbox ayarları ve rota Int32 okuması yerel yaşam döngüsüne bağlıdır. Başlatma bekleyen yanıt bayrağını sıfırlamaz; durdurma verileri/indeksi temizlemez. GİT, hedef dönüşümünden önce kendi tarama bayraklarını/düğmelerini değiştirir; PM taramayı korur. Yerel timer ve açık byte'larla tarama yanıtı bağlıdır; otomatik gerçek lookup/yanıt sağlayıcısı ve native kaynak etkileri hâlâ açık. Kendi saat okumaları yalnız ulaşılan pre/post saat boşluğunda yapılır; post saat hatası oluşmuş kuyruk önekini kaybettirmez veya tekrar yayımlatmaz. Yanıtların source çağrısı bitene kadar FIFO'da beklemesi kendi tek-thread politikasıdır; native hook yarışlarını modellemez.

Önceki sonlu native referanslar ayrı kapsamları kanıtlar:4110 kanonik koordinat float örneği,385 büyük harf dönüşümü,32 CRT dosya modu ve15 CRT localtime/biçim örneği. Hiçbiri orijinal botun tüm çalışma zamanını veya oyun uyumluluğunu kanıtlamaz. Kaynak zaman ifadesi ham sıfır tabanlı ayı kullanır; +1 eklenmez. Source kimlik yardımcısında kopya/Unicode/ANSI dönüşümleri ayrı gözlemlerdir; gerçek oyun kimliği yakalanmış değildir.

Son aşama: gerçek Tara düğmesi önce kendi kayıtlarını/listeyi temizler ve açık immutable snapshot sağlayıcısını çağırır. Tek tarama004bfc5c için1..5000 lookup, dört cached ID, iki ayrı buyer okuması/önceki byte'ın korunması ve farklı ad kuralları uygulanır. Eksik gözlemde raw önek saklanır; başarı0 kayıt/final tablo uydurulmaz. Tamamlanan veriler açık kod sayfasıyla çözülüp özgün ANSI adları/sıfır miktar-fiyat/X-Y ile ortak filtre/aramaya bağlanır. Tara normal taramada kapalıdır; profil sağlayıcıyı sıfırlar. Otomatik oyun veri edinimi ve native helper dönüşleri açık.4352 test ve tam GUI1037 kontrol/11form/18sekme geçti; kapsam MERCHANT_QUICK_TABLE_VALIDATION.json içindedir.

Son üretici aşaması: Tara sağlayıcısı lower-level QuickSourceSnapshot da kabul eder. Base/extension lookup planları, ayrı float-reader/ftol normal dönüşleri, quick-specific storage/data alanları ve exact copy byte aralıkları source sırasıyla actor/item üretimine bağlandı. Bitmiş isim metadata'sı verilmeden son ad üretilebilir. Dört ID metadata'dan önce okunur; carry bilinmiyorsa ilk slot metadata'sından sonra sonraki slot tüketilmez. Kaynak helper yan etkileri/native dönüşler yürütülmez; oyundan otomatik gözlem edinimi ayrı açıktır.4372 test ve tam GUI1037 kontrol/11form/18sekme geçti;4490 instruction kaydı referans/yardımcı kanıtıyla doğrulandı. Güncel kapsam MERCHANT_QUICK_SOURCE_VALIDATION.json içindedir.

Son düzeltme: normal scheduler004bf9dc, consume normal dönüşünden sonraki ikinci/fresh saati damgalar; route collect EAX0 sonrasında indeksi artırıp fresh boyut ister. Actor alanı554020 olarak düzeltildi. Movement/collect/consume/export/stop normal dönüşleri bağımsız; eksik dönüşler başarı sayılmaz.12 regression testiyle4384 test geçti. Yeni GUI çalıştırılmadı: değişen iki dosya app/smoke_ui300 modül import closure'ı dışında; tüm closure hash'leri önceki4372 tam GUI kaydıyla aynı. Kaynak404 instruction kaydı sabitlendi. Scheduler gerçek timer/child frame/data sağlayıcısına henüz bağlı değil; MERCHANT_SCAN_SCHEDULER_VALIDATION.json kapsamı açıklıyor.

Son frame aşaması: tek scheduler invocation'ında yalnız tüketilen değerler veTrue normal dönüşler cache'lenir; bekleyen normal-return gözlemi aynı token ile izlenir ve tekrar üretilmez. Post saat eksikliği consume isteğini yinelemez, indeks artışı polling ile birikmez. Henüz ulaşılmamış veriler fresh kalır; terminal waiting/bounds/abort yeni invocation başlatmaz. İstekler native komut veya ABI çağrı argümanı değildir.4396 test geçti; yeni GUI testi yok, aynı300 modül closure hash'leri4372 full GUI ile aynı. Gerçek child executor/timer/data bağlantısı hâlâ açık; MERCHANT_SCAN_FRAME_VALIDATION.json kapsamı açıklıyor.

## Açık işler

1. Export için otomatik kimlik/tm/kod sayfası sağlayıcısı; source string/stream facets, lifetime ve hata/istisna eşliği.
2. Merchant otomatik veri/yanıt ve lookup/read/copy/normal/EAX gözlemlerinin oyundan edinimi; diğer merchant dispatch dalları, source helper/SEH ve native hook yarışları. Kendi scheduler/toplama/tüketici, gerçek Tk timer/GUI lifecycle ve aktif tarama yanıtı alt seviye üretici/sonlandırma/FIFO birleşimi bağlıdır; native yürütücü değildir. Açık Windows kod sayfası kendi dönüşüm politikasıdır; oyunun CP/RTL eşliği kanıtlanmadı. Bu aşamada iki binary'de üretici/parser/helper rolleri için5114 instruction kaydı byte düzeyinde doğrulandı.
3. Diğer sekmelerin kalan callback/üretici/tüketici yolları: MS–Draki, Upgrade, Genel/Bot ve görev alanları. Item Kır manuel düğme ve otomatik checkbox polling kendi typed guard/NPC/saat/istek akışlarına bağlıdır; native ayar callback/mode5 dispatcher/BotSwitch ve NPC/string/notice/selection sağlayıcıları, diğer modlar, VCL/SEH ve oyun etkileri hâlâ açık. Kaynak stop dönüşünden fresh work byte0 veya checkbox kapatma etkisi uydurulmaz. Ayrıntılar PANEL_COVERAGE.md içindedir.
4. Kaynak nesne/global kimlikleri, initialization gate, gerçek form/DPI/cursor/CP/FPU ve native gönderim/hareket etkileri.
5. Bunlardan ayrı gerçek oyun bağlantısı, güncel istemci ve özelliklerin oyunda uçtan uca doğrulanması.

Güncel Python/GUI kaydı MANUAL_COORDINATE_PANEL_VALIDATION.json dosyasıdır:5039 test ve yeni tam GUI. Önceki PET_PANEL_VALIDATION.json5021 Pet panel aşamasıdır. PET_BEHAVIOR_VALIDATION.json önceki5008 API aşamasını; QUEST_READ_COMPOSITION_VALIDATION.json önceki4990 görev birleşimini kaydeder. QUEST_READ_STRING_VALIDATION.json ve QUEST_NAME_COMPOSITION_VALIDATION.json önceki aşamaların kayıtlarıdır. QUEST_NAME_COMPARE_VALIDATION.json ve QUEST_LOOKUP_COMPOSITION_VALIDATION.json önceki aşamaların kayıtlarıdır. Görev arama/Al-Ver kaynak bağı FarmexBot_gorev_arama_birlesimi_kaniti.json, önceki görev paketi denetimi FarmexBot_gorev_ad_okuma_birlesimi_paket_dogrulamasi.json içindedir; güncel paket FarmexBot_koordinata_git_panel_paket_dogrulamasi.json ile doğrulanır. QUEST_RECORD_VALIDATION.json ve4744 GUI closure/hash kaydı önceki kayıt üretimi aşamasına aittir. Yukarıdaki eski Merchant/kayıt ve diğer doğrulama notları tarihsel aşamalardır; eski source hashleri güncel kod eşliği iddiası değildir.

Fonksiyon/arayüz envanterleri: FarmexBot_fonksiyon_takibi.json, FarmexBot_guncel_ayar_motor_baglari.json ve FarmexBot_panel_bag_eksikleri.json. Bu aşamada yeni başarılı REA decompile çağrısı yoktur; mevcut Ghidra/PE kanıtları ve kendi standart-runtime fixture'ları kullanılmıştır.
