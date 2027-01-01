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

1. `analysis/arsiv/FarmexBot_birebir_giris_20261224.md` — ayrıntılı kanıt geçmişi.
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
  105 B/ctLen=68. Statik kurucu 9/8 B ID/PW ve 10 B `third_text` ile
  payload 64 B, `ctLen=66`, frame 103 B üretir; 2 bayt farkı açıktır.
  NUL terminator hipotezi IAT/yardımcı kanıtıyla elendi.
- `DamonSession` isteğe bağlı 30 sn `heartbeat_interval` koruması eklendi;
  erken `heartbeat()`/`type6()` reddedilir, `wait=True` kalan süreyi uyur.
  İlk frame zamanı `establish_session` sonunda kaydedilir. `type6()` ve
  `establish_session(..., first_frame="type6")` eklendi (0x504680 ara yolu:
  profil hazır değilken tip-6 zamanlayıcı, hazırken observed tip-2).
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
- Son tam regresyon: **5190 test OK**, `compileall` başarılı, manifest
  **1705/1705** doğrulandı; 30 sn `heartbeat_interval` koruması, tip-6
  zamanlayıcı/`first_frame`/fire-and-forget `send_type6`, tip-201
  `HeartbeatAck` ayrıştırıcısı, `classify_heartbeat_response`,
  `keepalive_cycle`, `build_maxima_root_agent` / `find_maxima_root`,
  `observed_session` akış yardımcıları ve sahte saatli testler dahil.

## Açık kalan kritik sorunlar

1. **Observed heartbeat kabulü (27 Ara 08:20):** Altı heartbeat'lik uzun
   oturumda aynı root `0x3252CA60`, tip-6-önce 134 kayıtlık ilk profil
   (eksik 0x190/0x198/0x1A4/0x1B4, bilinen canlı 0x6A4/0x6B4 fallback'i),
   payload 64 B / frame 103 B ile **6/6 observed tip-2** gönderildi; hepsi
   tip-201 (21 B payload, seq 23083-23088, ~20-22 sn gecikme) aldı. Tip-201
   ilk DWORD'ü ~30000/30sn artan milisaniye sayacıdır (`time_ms`); QWORD
   `counter_value` alt 32 biti sabit 1, üst 32 bit değişken, anlamı açık.
   `HeartbeatAck`, `classify_heartbeat_response`, `keepalive_cycle`,
   `find_maxima_root` eklendi. Logout/sunucu oturum serbest bırakma ve
   QWORD anlamı henüz doğrulanmadı; "her şey tamam" değildir.
2. **NUL/terminatör adayı elendi:** `0x4038FC` ID/PW uzunluğunu `strlen`
   ile alır; `0x403878` ara yapının `+0x20` uzunluğuna NUL'u dahil etmez;
   `0x4FFFEC` yalnız o kadar bayt kopyalar. NUL eklemek string içeriği ve
   uzunluk baytını değiştirir. Statik kurucu 9/8 B ID/PW ve 10 B
   `third_text` ile payload 64 B, `ctLen=66`, frame 103 B üretir. Orijinal
   pasif pcap'teki 105 B/`ctLen=68` farkı açıktır; NUL'la açıklanmaz.
3. **`mode_code` / `final_flag` ve `submode` kaynağı:** `mode_code`
   `[0x56F44C]` seçicisinden, `final_flag` `[0x56F463]` olay bayrağından,
   `submode` `0x4634B4` probe sonucu ve `0x56F5A0/0x56F454/0x56F460`
   globallerinden gelir. Bu değerlerin orijinal oturumdaki canlı karşılığı
   hâlâ doğrudan okunmadı; tahminle varyasyon çoğaltma.
4. **Profil ofset istikrarı:** Bazı anahtarlar bazı yanıtlarda yok. Orijinal
   Damon haritası aynı süreç/oturum içinde birikir; oturumlar arası
   birleştirme yapılmamalı. Temiz deney yalnız aynı oturumun canlı profiliyle
   yapılmalı; eksik zorunlu ofset varsa observed gönderilmemeli.
5. **30 saniye keep-alive:** Orijinal 30.000 ms aralığı pasif kayıttan
   kanıtlı. Yeni `DamonSession(heartbeat_interval=30.0)` erken heartbeat'i
   reddeder, `wait=True` kalan süreyi uyur; ilk heartbeat zamanı
   `establish_session` sonunda kaydedilir. Canlı uçtan uca keep-alive ve
   logout kanıtı yok.
6. **Kapanış:** Açık bir logout frame'i bulunamadı; soket kapatıldıktan ~2 dk
   sonra yapılan tek giriş (log18) durum 12 / 4463 B verdi, yani soket
   kapatma sunucu oturumunu kilitli bırakmıyor. Özel logout paketi ve anlık
   serbest bırakma süresi doğrulanmadı.
7. Koordinat okuma **ekranla doğrulandı**: yeni root 0x3215B020'de
   `root+0x3CC=837.9259643554688`, `root+0x3D4=491.2377319335938`;
   kullanıcı ekranı El Morad 837,491 (HP 2481/2481, MP 3027/3027).
   `read_current_coordinates` ve `find_maxima_root` canlı doğrulandı.
8. Hareket yolu (`log20`, 08:55): kısmi profilde `+0x44=0x1135ADC`,
   `+0x1CC=0x3CC`, `+0x1D8=0x1184`, `+0x1DC=0x1190`; eksikler
   `+0x114/+0x1D4/+0x1E0/+0x1E4`. Eski önbellek değerleri canlı bellekte
   doğrulandı: `root+0x1190=838.2165`, `root+0x1198=491.4764`,
   moving=0, state=0; hedef işlev `0x827F80`, `ctx=0x327E3AB0`.
   `ko_bridge.build_remote_call_agent` eklendi; `GetCurrentProcessId`
   güvenli testi KO PID 37928 döndürdü. Aynı-nokta hareket çağrısı bir
   kez yapıldı, KO ayakta kaldı; koordinat değişimi kullanıcı hareketiyle
   karıştığı için hareket başarısı o aşamada **kanıtlanmadı**.
9. Atomik hareket (27 Ara 09:15): `ko_bridge.build_move_to_agent` eklendi;
   yazma+state+koşullu çağrı tek uzak threadde yapıldı. Yeni oyun KO 35788,
   root `0x3234D028`, ekran 576,557. Hedef `(579.705139, 557.329468)`;
   çağrı `0x827F80`, `ECX=0x31F2CE38`, args `(1,1)` status 0 döndü; KO
   ayakta kaldı. Koordinatlar **579.214172 / 557.329834** oldu ve 4,2 sn
   sabit kaldı: ΔX **+2.509033**, ΔY +0.000366. **Hareket canlı doğrulandı.**
   Uzun hareket: +10 birim X hedefi `589.214172/557.329834`, 2,1 sn'de
   `588.761902/557.329712` sonu (ΔX +9.547729, ΔY -0.000122); hedefe
   0.452 birim kala durdu, moving=1/state=2 → 0/0. Durma eşiği ~0.45–0.49
   birim, hız ~4.5 birim/sn. Çapraz hareket (+4 X, +3 Y) da doğrulandı:
   `588.761902/557.329712` → `592.387634/560.041809` (ΔX +3.625732,
   ΔY +2.712097; kalan ~0.472 birim; 1,4 sn'de durdu).
10. Otomatik root (kullanıcı HP/MP değeri olmadan): `ko_bridge.build_root_signature_agent`
    + `tools/live_rpc.find_root_signature` eklendi. HP/MP çiftleri,
    `maxHP+0x688=maxMP`, inline ad uzunluğu/ilk harf ve koordinat
    float'ları 10..10000 kontrol edilir. Canlı KO 35788'de tek aday
    `0x3234D028` döndü. Kullanıcıdan HP/MP isteme bağımlılığı kalktı.
    **5193 test OK**. Sıradaki iş: saldırı/loot gibi diğer eylemler ve
    tek oturum sürücüsü.
11. Otomatik root sağlamlaştırma (27 Ara): `find_root_auto` + `validate_root_candidate`
    eklendi; dar tarama (HP/MP>0, |koord| 10..10000) → doğrulama → gerekirse
    gevşek yedek tarama (HP/MP=0, |koord| 0..100000, 1024 sonuç). Canlı KO
    35788'de kullanıcı değeri olmadan tek aday `0x3234D028` (HP 2731/2731,
    MP 3027/3027). Native fixture ölü+negatif koordinat testini geçti.
    **5195 test OK**. Kullanıcıdan HP/MP isteme bağımlılığı kalktı.
12. Hareket yüksek seviye: `movement_runner.py` (`move_to`, `move_route`).
    Durumlar: reached (kalan<=0.75), stopped_short, timeout, stuck, error;
    otomatik tekrar yok, rota ilk hatada durur. Canlı iki noktalı rota
    (root 0x3234D028): `1439.746/587.308` → `+4,+2` hedefte kalan 0.499
    (1.74 sn), geri dönüşte kalan 0.469 (1.57 sn); ROUTE_OK True.
    **5201 test OK**, manifest 1707/1707. Sıradaki iş: diğer eylemler
    (saldırı/loot) ve tek oturum sürücüsü.
13. Hedef okuma başlangıcı: `observed_session.read_target_id` eklendi
    (profil +0x208; 0/0xFFFFFFFF -> None). Canlı root 0x3234D028'de eski
    0x660 ofsetiyle değer 0xFFFFFFFF (hedef yok). Hedef hazırlığı
    (`0x462630` vb.) ve saldırı canlı denemesi henüz yapılmadı.
    **5202 test OK**.
14. Tek oturum sürücüsü: `session_driver.py` (`ObservedSessionDriver`:
    connect, run_heartbeats, move_to/move_route, close). Canlı: durum 12,
    202 kayıt, otomatik root `0x3234D028`, koordinat 1440.166/587.519,
    HP 2481/2481, MP 3027/3027; 2/2 tip-201 ACK; +3 X hareket reached
    (kalan 0.487, 1.17 sn); closed=True. `apply_live_third_fallback` tek
    eksik ofsette de çalışır. **5207 test OK**, manifest 1709/1709.
    Bir kez geçici root 0-aday gözlendi; tekrar okumada bulundu.
15. Arka plan heartbeat + eşzamanlı hareket: `start_background_heartbeats`,
    `stop_background_heartbeats`, `root_attempts=2`. Canlı: 194 kayıt, root
    `0x3234D028`, 30 bacaklık +6 X/geri rota 62,069 sn 0 hata; bu sırada
    tip-201 ACK seq 21125 ack_ms 749271500; `BG_LIVE_OK True`, temiz kapanış.
    **5210 test OK**, manifest 1709/1709. Sıradaki iş: saldırı/loot (hedef
    gerektirir) ve veri okuyucuları.
16. Karakter `1473.797/644.040` → `1450.0/620.0` hedefine götürüldü
    (reached `1450.345/620.349`, kalan 0.490, 7.742 sn). `game_state.py`
    `read_game_state` salt-okunur özeti eklendi (ad, HP/MP, X/Y, hedef ID,
    moving/state, dest X/Y); canlı doğrulandı: QuicKsRevq, HP 2481/2481,
    MP 3027/3027, X 1450.345, Y 620.349, hedef 54065. **5212 test OK**,
    manifest 1711/1711.
17. Dark Pursuer skill'i doğrudan tetiklendi: manuel `1` basışı
    `root+0x1170=208570 (0x32EBA = Archer prefix 208*1000+570)` yazar;
    `0x5066B0(208570)` → `0x32CA24C4` ("Dark pursuer", 350 SP).
    `skill_runner.py` (`skill_action_id`, `lookup_skill`, `read_context`,
    `read_target_id`, `use_skill` → `0x896F80(ctx, hedef_ID, kayıt)`) eklendi.
    Canlı: `use_skill(...,208570)` `AL=1`, MP 3027→2710 (350 SP), log
    "Using Dark Pursuer / 350 SP Used / Shadow Seeker received 2568 damage".
    108570 kaydı aynı adlı ama farklı prefix'li; "Casting failed" veriyordu.
    Menzil içi denetim `0x896F80→0x895FF0` içindedir; menzil dışında AL=0,
    paket yok, karakter yürümez. **5221 test OK**, manifest 1713/1713.
18. `combat_runner.py`: `actor_position` (`0x5057C0`), `target_distance`
    (Öklid), `combat_tick`, `wait_and_cast` (menzile girince tek çağrı,
    hareket çağrısı yok), `cast_loop` (varsayılan `max_casts=None`, hedef
    ölene kadar `cast_gap` ile tekrar; `target_lost/target_changed/timeout`).
    Canlı hedef `0xD368` 19.9 birim: `cast_accepted`, MP 3027→2677,
    koordinat `1503.75/561.78` sabit. `0xD365` 2 cast (MP 3027→2327);
    `0xD368` tek cast sonrası `target_lost` (öldü), MP 3027→2710.
    `resume_move=True, resume_delay=1.0`: yürürken cast kabul edildi, MP
    3027→2677, hareket aynı hedefe tamamlandı; gecikme 0 iken cast iptal
    oldu (MP değişmedi). Doğrudan `0x89D0E0` paketi gitti (conn değişti)
    ama istemci MP/log güncellemedi; ön çağrılar gerekli. **5240 test OK**,
    manifest 1715/1715.
19. `farm_runner.py`: ev noktası (`495.574/664.940`) kaydı; `list_monsters`
    (aktör ağacı, ad +0x6A4, sınıf +0x6CC==0xFFFFFFFF, durum != 0xFA; HP
    filtresi yok), `nearest_monster`, `select_target` (root+0x660 +
    ctx+0x50), `save_home`/`load_home`/`return_home`, `farm_cycles` (eve dön,
    en yakın canavarı seç, ölene kadar vur). Canlı: 33 canavar; Lycan
    0x11FEE 6.1 birimden 1 cast ile öldü, home_ok True. **5248 test OK**,
    manifest 1718/1718.

## Önerilen sıradaki işler (maliyet kontrollü)

1. Tek temiz canlı deney: yalnız aynı oturumun canlı profili (önbellek
   birleştirme yok), normal ID/PW, root nesnesini doğrula. Statik
   `0x504680` akışı: profil haritası hazır değilken veya `getter_d <= 0`
   iken gönderilen frame **tip-6 zamanlayıcıdır** (`[u64 elapsed_ms]`,
   ilk çağrıda taban 0); harita hazır ve `getter_d > 0` olunca observed
   tip-2 gönderilir. Bu yüzden type-1 girişten sonra ilk keep-alive
   `establish_session(..., first_frame="type6", first_elapsed_ms=0)` ile
   tip-6 olmalı ve 30 saniyelik aralarla tip-120 güncellemeleri aynı
   oturumda biriktirilmelidir; zorunlu ofsetler tamamlanınca bir sonraki
   30 sn sınırında `mode_code=1, submode_byte=0x35, final_flag=0`
   observed adayı tek kez gönderilir. Tip-120 dönerse 30,5 saniye sonra
   aynı frame bir kez daha denenir; bağlantı kapanırsa durulur.
   - 14:53 denemesi: taze delta 56 kayıt, zorunlu dokuz ofsetin tamamı
     eksik; observed gönderilmedi.
   - 23:47 denemesi: eski akışla önce legacy tip-2 gönderildi (179 kayıt,
     eksik 0x190/0x1A4/0x1B4); 30,29 sn sonra tip-6 gönderilince sunucu
     bağlantıyı kapattı. Karışık akış geçersiz.
   - 00:02 denemesi: tip-6-önce akışıyla ilk yanıt 205 kayıt getirdi;
     eksik yalnız 0x1A4/0x1B4. İkinci tip-6'ya 5 sn içinde yanıt gelmedi
     (TimeoutError, kapanış değil). Orijinal döngü tip-6 yanıtını bloklamaz.
     Sıradaki deneme: ilk tip-120 haritasıyla (0x1A4/0x1B4 = 0) 30,5 sn
     sonra doğrudan tek observed tip-2 gönderimi. 15 dakikalık giriş
     beklemesi (00:17:54'e kadar) dolmadan login açma.
   - 00:18 denemesi: tek lisans girişi **durum 104** ile reddedildi;
     oturum açılmadı, heartbeat gönderilmedi. Bu aday sonucu değildir.
     Lisans süresi/oturum sınırı olabilir; kullanıcı orijinal Farmex'te
     süreyi kontrol etmeli, erişim yenilenene kadar login denenmemeli.
     Erişim dönünce `send_type6_observed_probe.py` (tip-6-önce ilk profil +
     30,5 sn sonra tek observed tip-2) çalıştırılmalı.
   - 02:25 süre ekleme sonrası tek deneme de **durum 104** döndürdü;
     heartbeat gönderilmedi. Yerel Settings.ini (mtime 00:27) ENDDATE
     alanı 27 Aralık 2026 00:11 gösteriyor; eklenen süre hesaba/dosyaya
     yansımamış olabilir. Orijinal Farmex'te kalan süre doğrulanmalı.
   - 02:30'da tip-6-önce giriş **durum 12** ve 134 kayıtla açıldı. Eksik
     `0x190/0x198/0x1A4/0x1B4/0x1B0` nedeniyle (engelleyenler
     `0x190/0x1B0`) observed gönderilmedi. Aynı oturumda tip-6'yı
     bloklamadan gönderip gelen tip-120 frame'lerini 30 sn'lik sınırlarda
     toplayan `DamonSession.send_type6()` + `send_type6_collect_probe.py`
     hazır.
   - 02:47 toplama denemesi: durum 12 / 184 kayıt, eksik
     `0x190/0x1A4/0x1B4`. Dört tip-6'ya sunucu tip-201 (21 B payload)
     ACK verdi; ek tip-120 yok. Tip-6 profil doldurmuyor. Eksik anahtar
     değer 0 değil **ofset 0** demek; `root+0` QWORD'u
     `0x0000000101039A0C` (sıfır değil), bu yüzden kurucu eksik
     `0x190/0x1A4/0x1B4` ile de çalışabilir. Önceki ofset bloğu fazla
     muhafazakârdı; kurucuyu doğrudan dene, yalnız gerçek istisnada
     gönderme. 03:02:27'ye kadar login açma.
   - 03:10 denemesi: yeni KO root'u `maxHP+0x688=maxMP` taramasıyla
     `0x3252CA60` bulundu; eşit-çift taraması HP current 2311/2481, MP
     2062/3027 olduğu için boş döndü. Tip-6-önce oturum durum 12 /
     201 kayıt (eksik `0x1A4/0x1B4`) verdi; observation kuruldu,
     payload 64 B / frame 103 B; 29,79 sn sonra observed gönderildi,
     5 sn içinde yanıt veya kapanış gelmedi (TimeoutError). Sonuç
     kabul/ret kanıtı değil. Yanıt timeout'u 40 sn'ye çıkarıldı; 120/201
     kabul/ACK sayılıyor. 03:25:56'ya kadar login açma.
   - 03:25 denemesi: durum 12, ilk profil yalnız 62 kayıt, dokuz zorunlu
     ofset de eksik; third_text uzunluğu kurucuda hata verdi, observed
     gitmedi (sunucu reddi değil). Canlı root'ta 0x6A4/0x6B4 doğrulandı;
     deneme betiğine bu iki ofset eksikse bilinen canlı değere fallback
     eklendi. 03:40:59'a kadar login açma.
2. Zamanlı aday da reddedilirse kör varyasyon üretme: orijinal Farmex
   oturumunun çalışma zamanı değerlerini ve tip-2 frame düz metnini
   (oturum anahtarı/AAD ve pasif yakalama ile) gözlemle; hangi alanın
   farklı olduğunu doğrudan kanıtla.
3. Orijinal plaintext ile `build_observed_heartbeat_payload` çıktısını
   karşılaştır; farkı statik kanıtla düzelt ve bir onay oturumuyla doğrula.
4. Başarılı observed heartbeat, 30 sn keep-alive ve normal logout
   kanıtından sonra koordinat okuma ve oyun eylemlerine geç.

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
