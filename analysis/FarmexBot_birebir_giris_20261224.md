# Farmex birebir giriş gözlemi — 24 Aralık 2026

Kapsam: kullanıcının kendi Farmex hesabıyla orijinal botun lisans bağlantı
şemasını gözlemlemek ve yeniden yapımdaki kanıtlanmış farkları düzeltmek.
Kimlik bilgileri, oturum anahtarları ve ham bellek içeriği rapora yazılmadı.
Oyun eylemi gönderilmedi; yeniden yapım istemcisiyle canlı giriş yapılmadı.

## 1. Salt-okunur bellek gözlemi (K1)

Yeni araç: `farmex_rebuild/tools/orig_login_probe.py`. Yalnız
`ReadProcessMemory` kullanır; yazma, enjeksiyon, ağ bağlantısı veya yeniden
deneme döngüsü yapmaz. Ayrıştırıcıları sentetik bellekte dört birim testiyle
doğrulandı.

| Aşama | Hedef | Sonuç |
|---|---|---|
| Lisans girişi sonrası, oyun öncesi | `FarmexUS_ST_Loader.exe`, PID 16836 | 508 bölge, 124.887.040 bayt, 0 okuma hatası; tip-1/frame adayı yok |
| Karakter oyundayken | `KnightOnLine.exe`, PID 37952 | 3.877 okunabilir bölgenin tamamında okuma reddedildi; 0 bayt okundu |

Oyun öncesi taramada modül düz metninin bulunmaması, Damon/Salvatore/Richard
modüllerinin oyun başlatma akışında devreye girmesiyle uyumludur. Karakter
oyundayken ayrı loader süreci görünmedi ve lisans TCP bağlantısının sahibi KO
PID 37952 idi. Bu nedenle koruma altındaki KO belleği K1 ile okunamadı.

## 2. Pasif ağ gözlemi

`pktmon` yalnız `185.106.209.68:19000` TCP trafiğini dinledi; trafik
değiştirilmedi ve oturum yeniden başlatılmadı. Her kayıt sonunda yakalama ve
filtreler kaldırıldı.

- 20 saniyelik ilk kayıt: paket yok.
- 60 saniyelik ikinci kayıt: aynı paketin 10 bileşen kopyası. Zaman damgaları
  aynı mikrosaniye aralığında olduğundan bunlar tekrar iletimleri değildir.
- Özgün istemci→sunucu frame'i: **tip 2**, toplam **108 B**, `ctLen=71`.
  SHA-256: `5016c9a94190a8fe6137c4fe262bac0179dee37a4cc3a75ae315f4edd837ac4b`.
- Bu pencerede sunucu→istemci uygulama yükü yakalanmadı.
- Yakalama: `C:\Users\hakan\AppData\Local\Temp\opencode\farmex_license_60s.pcapng`
  (geçici kanıt; repoya eklenmedi).

Tarihsel orijinal pcap (`farmex_login2.pcapng`) yeniden ayrıştırıldı. IP total
length kullanılarak Ethernet dolgusu ayıklandığında:

- 8 × istemci tip-2 frame'i, her biri 112 B, `ctLen=75`;
- 7 × sunucu tip-201 (`0xC9`) frame'i, her biri 60 B, `ctLen=23`;
- her iki yönde TCP yeniden iletimi veya akış boşluğu yok.

Bu, orijinal istemcinin giriş sonrası aynı bağlantıda heartbeat akışını
sürdürdüğünün kanıtıdır. Güncel 108 B ile tarihsel 112 B heartbeat'in neden
farklı olduğu şifreli yük açılmadan bilinemez.

## 3. Yeniden yapımla karşılaştırma

Aynı `Settings.ini` kimlikleri ve mevcut alanlarla (`ID`, `PW`, iki
`"Undefined"`, yerel IP, boş alan) yeniden yapımın heartbeat'i:

- alan uzunlukları: 9, 8, 9, 9, 13, 0 (kimliklerin içeriği kaydedilmedi);
- `ctLen=56`, toplam frame **93 B**.

Güncel orijinal frame 108 B olduğundan toplamda **15 B fark** vardır. Hangi
alanın veya ek verinin farkı oluşturduğu doğrulanmadı; alanlar tahminle
değiştirilmedi.

## 4. Kanıtlanan farklara yapılan düzeltmeler

### Kalıcı oturum

`damon_session.establish_session(..., keep_alive=True)` başarıda soketi
`DamonSession` nesnesine devreder. `session.heartbeat()` aynı bağlantıda sonraki
heartbeat'i yapar; `session.close()` soketi kapatır. Varsayılan davranış
(`keep_alive=False`) geriye dönük korunur. Otomatik heartbeat veya giriş
döngüsü başlatılmaz.

Önceki davranışta kendi açılan soket ilk tip-2/tip-120 değişiminden sonra
kapanıyordu; döndürülen oturum orijinaldeki gibi bağlantıyı sürdüremiyordu.

### Tek giriş denemesi

`farmex_bot.fetch_profile` önceki 6 deneme × 120 saniye ve 30 saniyelik ara
beklemeler yerine **tek giriş denemesi** yapar. Başarıda kalıcı oturum ister;
başarısızlığı durum koduyla döndürür ve yeniden denemez. `farmex_bot.main`
çıkışta `session.close()` kaydı yapar.

Yeni regresyon testleri:

- kalıcı sokette ikinci heartbeat (tip 120 ardından tip 201) ve açık kapatma;
- `fetch_profile`'in tam bir çağrı yaptığı ve `keep_alive=True` istediği.

## 5. Hâlâ doğrulanmamış noktalar

1. Orijinal tip-1 düz metninin `b1/b2` değerleri ve alan sırası canlı
   bellekten çıkarılamadı; statik çözümleme geçerli referans olmaya devam
   ediyor.
2. Güncel 108 B heartbeat'in 15 B farkının içeriği ve periyodik heartbeat
   aralığı bilinmiyor.
3. Tip 104/105/106 ret payload'larının hata anlamları bu çalışmada
   çözülmedi; genel `status=5` ayrımı henüz iyileştirilmedi.
4. Orijinal kapanış/logout akışı gözlemlenmedi; oturumun sunucuda nasıl
   bırakıldığı kanıtlanmadı.
5. Yeni kalıcı oturum kodu yalnız sahte sunucuyla sınandı. Orijinal bot
   hesabı kullanırken ikinci canlı giriş yapılmadığı için yeni kodun canlı
   sonucu yoktur.

Bir sonraki doğal Farmex yeniden başlatmasında, kullanıcıdan ek tekrar
istenmeden, yakalama bot başlatılmadan önce açılarak tip-1 girişi ve
kapanış akışı gözlemlenmelidir. Heartbeat alan eşliği için şifreli yükü
açacak oturum anahtarı/AAD kanıtı veya daha kesin statik yazıcı analizi
gerekir.

## 6. Aynı gün statik devam: tip-2 binary şeması çözüldü

Yerel `C:\Temp\farmex_decrypted\Damon.bin` üzerinde `0x500CE0` kurucusu ve
çağrıcıları Capstone ile incelendi. Önceki “altı uzunluk-önekli dize” modeli
orijinal tip-2 kurucusu değildir. Yardımcılar:

- `0x4FFF43`: 1 bayt ekler;
- `0x4FFF86`: 2 bayt ekler;
- `0x4FFFA8`: 4 bayt ekler;
- `0x4FFFEC`: önceden ayrı yazılan uzunluktaki AnsiString verisini ekler.

Kanıtlanan yük sırası (`seq` hariç):

```
[u8 flag]
[u8 ID_len][ID]
[u8 mode]
[u8 getter_a][u8 getter_b][u8 getter_c][u8 getter_d]
[u32 dword_a]
[u16 word_a]
[u32 dword_b][u32 dword_c][u32 dword_d][u32 dword_e][u32 dword_f]
[u8 final_flag]
[u8 PW_len][PW]
[u8 third_len][third_text]
```

`seq` dahil sabit kısım 38 B'dir. Yerel kimlik uzunlukları 9 ve 8 iken
`ctLen=71` olması için üçüncü dize 16 B çıkar: `38+9+8+16=71`. Böylece
güncel 108 B orijinal frame'in uzunluğu statik şemayla tam açıklanır;
içeriklerin canlı değerleri ayrı konudur.

`third_text`, `0x464030` üzerinden kök nesne ve `0x55e750/0x55e754`
ofsetleriyle üretilir. Diğer bayt/DWORD alanları da KO profili/kök
nesnesinden gelir; tahmini sıfır veya `"Undefined"` değerleriyle
doldurulmamalıdır.

Zamanlama: `0x504680` çağrıcısı, profil haritası dolu ve `0x463474`
pozitifken **0x7530 = 30.000 ms** eşiğiyle `0x500CE0` heartbeat kurucusunu
çağırır. Alternatif yol `0x501384` üzerinden tip-6 zamanlayıcı frame'i
üretir. Bu koşulun tüm canlı dalları henüz ölçülmedi.

## 7. Yanıt tipi ayrımı ve yeni kod

`0x5016A0` alıcısında tip `120` profil ayrıştırması dışında:

| Yanıt tipi | Yazılan değer (`[0x5631f4]`) |
|---|---:|
| 102 | `0x0B23` |
| 103 | `0x0F0C` |
| 104 | `0x16D3` |
| 105 | `0x066C` |
| 106 | `0x1C07` |
| 107 | `0x23D8` |

Bunların kullanıcıya görünen anlamları bu turda çıkarılmadı; “hesap
meşgul/şifre hatalı” gibi etiketler tahminle verilmedi.

Yeni `HeartbeatObservation` ve `build_observed_heartbeat_payload` yukarıdaki
binary şemayı uygular. `DamonSession` ve `establish_session` isteğe bağlı
`heartbeat_observation` kabul eder. Gözlem verilmezse, daha önce canlıda
kabul edildiği belgelenen altı-dize akışı `legacy` olarak korunur; gözlemli
şema canlıda henüz sınanmamıştır.

Login veya heartbeat yanıtı beklenen tip değilse artık gerçek frame tipi
`status` olarak döner (örneğin 104 genel 5'e çevrilmez). Yeni testler:

- 16 B üçüncü dizeyle 69 B yük ve 108 B/`ctLen=71` frame;
- tip-104 login reddinde `session=None`, `status=104`.

Orijinal kapanış/logout akışı hâlâ doğrulanmamıştır. Gözlemli heartbeat'in
canlı alan değerleri ve sunucu kabulü de henüz kanıtlanmamıştır.

## 8. Getter–profil eşlemesi ve sağlayıcı

`0x55E5A4` profil tabanına göre mod-1 eşlemeleri:

| Alan | Ofset | Mod-1 anahtarı | Okuma |
|---|---:|---|---|
| `getter_b` | `0x198` | `68e0d7a002da1de8` | kök nesne + ofsetten DWORD, yalnız `AL` |
| `getter_c` | `0x1A4` | `04cdab380153b596` | kök nesne + ofsetten DWORD, yalnız `AL` |
| `getter_a` | `0x1B8` | `de0fa5dd5f114b16` | kök nesne + ofsetten DWORD, yalnız `AL` |
| `dword_a` | `0x1B4` | `0392e87cc97f66ff` | kök nesne + ofsetten DWORD |
| `dword_e` | `0x1CC` | `b22f6749bd7b409f` | kök nesne + ofsetten float32, `ftol` |
| `dword_f` | `0x1D4` | **mod-1 anahtar tablosunda yok** | eksikse ofset 0; float32, `ftol` |
| `third_text` pointer | `0x1AC` | `bee5d4fa3d4aff3e` | kök nesne + ofsetten DWORD pointer |
| `third_text` uzunluk | `0x1B0` | `7f994259ad5999a0` | kök nesne + ofsetten DWORD uzunluk |
| `getter_d` pay | `0x18C` | `b5e782d741648ff1` | kök nesne + ofsetten QWORD |
| `getter_d` payda | `0x190` | `218eed6389a010fa` | kök nesne + ofsetten QWORD |

`0x45EB30` DWORD, `0x45ECA4` float32 okur. `getter_a/b/c` DWORD dönüşünün
yalnız düşük baytını saklar; tek baytlık okuma varsayılmamıştır. Kök slot
`filled[0x40]` önce DWORD okunarak nesne tabanına çözülür.

Yeni `damon_profile.heartbeat_observation_from_profile`:

- bu adres ve tür dönüşümlerini uygular;
- `word_a` ve `dword_b/c/d` için kurucuda kanıtlı sıfırları kullanır;
- `flag_byte`, `mode_code`, `final_flag` değerlerini ayrıca
  çalışma-zamanı gözlemi olarak ister (tahmin etmez);
- `getter_d` için iki QWORD alanından `signed A / (signed B * 100)` işlemini
  uygular; `_llmul` düşük 64 biti korur, `_lldiv` sıfıra doğru keser ve AL
  alınır. Sıfır bölen veya 64-bit taşma değer uydurulmadan reddedilir;
- üçüncü dize 16 bayttan kısaysa alternatif dal modellenmediği için,
  255 bayttan uzunsa u8 alanına sığmadığı için hata verir;
- sonlu olmayan veya işaretli 32-bit aralığını aşan float dönüşümünü
  reddeder; ham 4 bayta yazarken ikinin tümleyenini korur.

`heartbeat_mode_code`, `[0x56f44c]` için `0→1, 1→2, 2→3, 3→4`,
diğerleri `0xFF` eşlemesini uygular.

Yeni testler sahte kök bellek üzerinde DWORD/AL/float/pointer okuma adreslerini,
12,75 → 12 ve 15,9 → 15 dönüşümlerini, 69 B yük üretimini, kısa dize ve NaN
retlerini doğrular. Canlı KO belleği bu aşamada okunmadı; sağlayıcı yalnız
yerel sahte okuyucularla sınanmıştır.

## 9. RPC bellek adapter'ı (25 Aralık 2026)

Yeni `farmex_rebuild/rpc_memory.py`, `tools/live_rpc.Rpc` benzeri
`read(pid, adres, boyut)` API'sini Damon okuma türlerine bağlar:

- `read_dword`: NULL için 0, aksi halde `<I`;
- `read_qword`: NULL için 0, aksi halde `<Q`;
- `read_float`: NULL için 0.0, aksi halde `<f`;
- `read_text`: 0..255 bayt, tam istenen uzunlukta ham veri; NUL veya diğer
  içerik sonradan silinmez.

RPC sessizliği (`None`), `status != 0` ve raporlanan/gerçek uzunluğu istenen
boyuttan farklı yanıtlar `RpcMemoryError` üretir. Hatalı okuma sıfır veya
başarılı değer gibi heartbeat'e girmez. NULL olmayan metin pointer'ı için
sıfır adres ayrıca reddedilir.

`damon_profile.heartbeat_observation_from_rpc(filled, rpc, pid, ...)`, bu
reader ile profil sağlayıcısını tek çağrıda birleştirir. `flag_byte`,
`mode_code`, `final_flag` yine ayrı çalışma-zamanı gözlemi olarak istenir;
`getter_d` ise RPC'den okunan iki QWORD ile hesaplanır. Sağlayıcı ayrıca `read_text`
sonucunun bildirilen `third_length` ile aynı bayt sayısında olduğunu denetler.

`test_rpc_memory.py` içindeki uçtan uca sahte-RPC zinciri şudur:

```
profil ofsetleri -> RPC DWORD/float/metin okuma -> HeartbeatObservation
-> 9 B ID + 8 B PW + 16 B third_text ile 69 B yük
```

Ayrıca NULL varsayılanları, erisim reddi, sessiz RPC, kısa veri ve metin
uzunluk uyuşmazlığı test edilir. Bu test gerçek oyun veya lisans bağlantısı
açmaz; canlı RPC sonucu hâlâ doğrulanmamıştır.

`final_flag` sabit bir profil değeri değildir: `0x4DE0C9` noktasında oyun
içi `0x11` olayı ve `0x4633CC` getter'ıyla eşleşen değer sonrası 1,
`0x4DE10A` noktasında `0x12` olayı sonrası 0 yazılır. Bu nedenle canlı olay
durumu olarak dışarıdan verilmeye devam eder; tahmini 0/1 atanmaz.

## 10. Kontrollü canlı keşif ve root sorunu (26 Aralık 2026)

Kullanıcı kontrollü akış artık `--wait-for-user` ve `--attach-launcher` ile
çalışıyor: kullanıcı normal Launcher'ı açıyor, RPC ona bağlanıyor, Start'a
kullanıcı basıyor ve keşif yalnız kullanıcının “girdim” bayrağından sonra
yapılıyor. Oyun `--keep` ile açık bırakılıyor; heartbeat gönderilmiyor.

Canlı kanıtlar:

- Lisans girişi birçok koşuda **durum 12**; profil yükü 4463 B.
- Profil değişken: örneklerde 61 kayıt/0 KO adresi, 133/36, 159/44, 179/51,
  181/51, 200/57. Bu nedenle `fetch_profile` iyi profili oyun dosyasının
  boyut+SHA-256 kimliğiyle `farmex_profile_cache.json` içine atomik kaydeder;
  boş profil iyi önbelleği ezmez. Önbellek yalnız aynı oyun kimliğiyle okunur
  ve anahtarlar protokoldeki ASCII dışı baytları da kabul eder.
- RPC üzerinden KO `MZ` başlığı ve `GetCurrentProcessId()` doğrulandı.
- Kullanıcı karakterdeyken yapılan taramada bir root adayı HP **165/165** ve
  MP **380/380** verdi. Kullanıcı daha sonra gerçek oyun değerlerinin
  **2481 HP / 3027 MP** olduğunu bildirdi; dolayısıyla bu aday ve kök
  doğrulaması **geçersiz/yanıtlanmamış** kabul edilir. Gerçek değerlerle
  sınırlı `scan_roots_for_values` taraması eklendi; sonucu ayrıca raporlanır.

Root ve `third_text` sorunu:

- Güncel profillerde `root` anahtarı (`filled[0x40]`) **0**. `0x45EB30`
  tabanlı okumaya devam etmek `0xD70` gibi ofsetleri adres sanmaya yol
  açıyordu; sağlayıcı artık sıfır root'u erken ve açık hatayla reddediyor.
- HP+MP root adayı (`object_base=0x1BF7BCE0`) üzerinden ham değerler:
  `off_750=0x6A4`, `off_754=0x6B4`, `third_pointer=0x8E`,
  `third_length=162`. Bunlar geçerli pointer/uzunluk değil.
- `find_third_text_root`, tüm profil adreslerinde geçerli pointer ve 16–255
  uzunluk aradı; **aday bulunamadı**. Aynı nesnenin `+0x400..+0x800`
  aralığındaki pointer/uzunluk taraması da 0 aday verdi.
- Mod 2 profili 0 dolu alan verirken mod 1 184 dolu alan ve 57 KO adresi
  veriyor; yanlış mod değil, mod 1 kullanılıyor.
- `0x45EB94` uzak dize okuyucusunun okuma başarısızlığında `0x52B7AD`
  içindeki `FF FF FF` yedek baytlarını döndürdüğü statik olarak bulundu;
  bu yedek davranış canlıda henüz doğrulanmadı ve koda eklenmedi.

Sonuç: lisans+RPC kanıtı güçlü, ancak gözlemli heartbeat için gerekli
`third_text` modeli canlı veriyle uyuşmuyor. **Yeni gözlemli heartbeat
gönderilmedi ve başarılı olarak raporlanmadı.** Sonraki iş, Salvatore'un
root globalini nasıl yamadığını veya orijinal yedek dize dalını kesin
kanıtla çözmek; aralıksız yeni login denemeleri yapılmadı.

## 11. HP/MP taramasında RPC tampon hatası

Gerçek değerleri kullanıcının bildirdiği 2481/3027 ile arayan ilk sınırlı
tarama 0 sonuç verdi. Kod incelemesi RPC sonucunun `0x500` bayt, veri
kapasitesinin `0x400` bayt olduğunu; tarayıcının ise `0x1000` bloklar
istediğini gösterdi. Bu durum her bloğun yalnızca ilk `0x400` baytının
taranmasına ve geniş boşluklara yol açıyordu; büyük istekler ayrıca sonuç
alanını taşırabiliyordu.

Düzeltmeler:

- `Rpc.read` artık `0x400` üzeri istekleri **ValueError** ile reddeder;
  taşma oluşmadan önce durur.
- `RpcMemoryReader._read` de aynı sınırı uygular.
- `scan_roots_for_values` blokları `0x400` bayta böler ve 32-bit yanında
  16-bit değerleri de arar.
- Yeni birim testleri taşma reddini ve iki genişlikte bulmayı doğrular.

Yeni tarama sonucu bu rapora ayrıca eklenmelidir; önceki 0 sonucu tek başına
“gerçek değerler bellekte yok” kanıtı değildir.

## 12. RPC stale-response ve KO içi tarayıcı

Yeni Python süreçlerinin `seq=0` ile başlaması, kalıcı `res` dosyasındaki eski
cevapların yeni komut sanılmasına yol açıyordu. Bir `EXEC` bu yüzden ajan
çalışmadan önceki okumanın sonucunu döndürdü. `Rpc` artık kilitli, monoton ve
süreçler arasında benzersiz sıra üretir; hedefli test bunu kilitler. Bu değişiklik
önceki stale-result kanıtlarının güvenilirliğini azaltır; önceki 0-hit sonuçları
geçerli köprüyle yeniden ölçülmelidir.

`ko_bridge.build_value_scan_agent` artık KO içinde sayfaları doğrudan
`ReadProcessMemory(-1)` ile tarar; her bulgu `[deger][adres]` biçimindedir ve
128 ile sınırlıdır. Sahte KO'da ekilen `2481/3027` DWORD değerleri gerçekten
bulundu. `start_address`/`end_address` ile hedefli aralık desteklenir.

Ayrıca `fetch_profile`, canlı profil boş olduğunda aynı oyun boyut+SHA-256
kimliğindeki iyi önbelleği ana akışta kullanır; boş profil iyi önbelleği ezmez.
Böylece 61 kayıt/0 KO adresi dönüşlerinde yeni login açmak yerine aynı kimlikteki
geçerli profil kullanılabilir. Bu geri dönüşün testi de eklendi.

## 13. Dosyasız değer tarayıcı ve ilk canlı bulgular (26 Aralık 2026)

Canlı KO'da ajan `EXEC status=0` döndürmesine rağmen çıktı dosyası yoktu.
Ajana 16 baytlık tanı alanı eklendi: CreateFileA sonucu, aşama, RPM çağrı
sayısı/hata sayısı. İki hata bulundu:

1. Ajan yalnız `eax != 0` kontrol ediyordu; `CreateFileA = 0xFFFFFFFF`
   geçerli handle sanıldı ve 204.189 RPM çağrısı yapıldı.
2. Gerçek KO içinde CreateFileA `INVALID_HANDLE_VALUE`, GetLastError=3
   (`ERROR_PATH_NOT_FOUND`) veriyordu. Dosya API'si bu ortamda güvenilir
   değil.

Çözüm: `build_value_scan_agent` artık dosya açmıyor. Bulguları kendi uzak
kod bloğunun içindeki 128×8 B sonuç alanına yazıyor (`[deger][adres]`).
Tani alanı `[asama][RPM cagrisi][RPM hatasi][yazma ofseti]` tutuyor.
Python sonuçları `EXEC` yanıtındaki sayfa (`eax`) + `result_off` üzerinden RPC
ile okuyor. Sahte KO testi 2481/3027'yi buldu; aşama `0xAA`, iki bulgu ve
hata 0 doğrulandı.

Canlı KO'da aynı ajan başarıyla tamamlandı: 194.239 RPM çağrısı, 134.821
hata, `0xAA` ve **128 bulgu sınırı**. Hem 2481 hem 3027 bulundu. Fakat ilk
128 arasında pek çok rastlantısal eşleşme var. Örneğin
`0x15F029B8` çevresi incelendiğinde bunun HP değil, artan sayaç dizisi
(`0xBCC, 0xBCD, ..., 0xBD3=3027`) olduğu görüldü. Bu nedenle **hiçbir
adres gerçek HP/MP alanı olarak kabul edilmedi.** Sonraki canlı tarama için
kullanıcıdan aynı anda max HP/MP değerleri alınmalı; adaylar
maxHP/HP ve maxMP/MP komşulukları (bilinen adaylarda HP/MP arası 0x688)
veya kullanıcı hasar aldıkça değişen değerlerle ayıklanmalı.
Rastgele 128 değer eşleşmesi HP/MP alan kanıtı değildir.

## 14. Gerçek kök, HP/MP ve inline third_text çözümü; tek sunucu reddi

Kullanıcı karakterdeyken HP/maxHP=2731/2731, MP/maxMP=3027/3027 bildirdi.
Yeni `build_pair_scan_agent` ardışık DWORD çiftlerini dosya açmadan taradı.
13 aday içinde yalnız bir çift `mp_adresi - hp_adresi = 0x688` ilişkisini
sağladı:

```
root nesne tabani = 0x31A14020
maxHP/HP           = root+0x6D4 / root+0x6D8 = 2731 / 2731
maxMP/MP           = root+0xD5C / root+0xD60 = 3027 / 3027
```

Ardışık okumalarda MP alanı 2494 ve 2553 olarak değişti; HP 2731 kaldı.
Bu, alanların gerçek canlı HP/MP olduğunu gösterir. Root slot profilde gelmiyor;
canlı çift taramasından doğrudan `root_object_override` ile kullanılabilir.

`third_text` gizemi çözüldü:

- `off_750=0x6A4`, `off_754=0x6B4`.
- `third_length = 10 < 16`; dolayısıyla orijinal `0x464030` alternatif dalı
  çalışır ve `root + off_750` adresinden doğrudan NUL sonlandırmalı dize okur.
- `root+0x6A4` inline baytları karakter adı `QuicKsRevq` (10 B).
  Daha önce bunu pointer sanmak yanlıştı.
- Uygulama artık third_length<16 için `read_text(root+off_750, 0xFF)` ve ilk
  NUL'da kesme yapıyor; root_object_override doğrudan nesne tabanı kabul ediyor.

Önceki 199 profille canlı okunan observation alanları:

```
getter_a=22, getter_b=70, getter_c=12, getter_d=0
dword_a=17013260, dword_e=825, dword_f=0
third_text=QuicKsRevq (10 B)
```

Sonraki 119 profilde getter ofsetleri 0 geldi. Bu nedenle `mode_code=1,
final_flag=0` ve yukarıdaki doğrulanmış alanlarla mevcut sokette **bir kez**
observed heartbeat gönderildi. Legacy login/heartbeat başarılıydı (durum 12,
profil 4463 B); observed heartbeat yanıtında sunucu bağlantıyı kapattı.
Sonuç: bu değerlerle sunucu observed frame'i kabul etmedi. Yeniden deneme
yapılmadı. mode_code/final_flag ve eksik profil ofsetleri açık konudur.

Profil önbelleği doğrulaması boş anahtarlı (`key_len=0`) sunucu kaydını da
kabul edecek şekilde düzeltildi; path u8 sınırı 0..255.

## 15. Kısmi profil birleştirme ve observed deneme sınırı

Server tip-120 paketleri anahtar haritasını temizlemeden kısmi güncelleme
gönderiyor. `fetch_profile` artık aynı oyun kimliğindeki önbellekle canlı
profili birleştiriyor; canlı anahtar önceki aynı anahtarı günceller, eksik
anahtarlar önceki değerini korur. Örnek: 163 ve 222 kayıtlı birleşimlerde
45/162 eski anahtar korundu. Bu, orijinal Damon'un haritayı silmeden
güncelleme davranışına yaklaşır.

Canlı observation parçaları tekrarlandı; HP 2310/2481, MP 1674/3027 gibi
değişen değerlerle birlikte getter alanları da değişti. Eksik ofsetlerin
orijinal gibi 0 kabul edildiği durumda `third_text` için bilinen canlı
ofsetler (0x6A4/0x6B4) kullanıldı.

Sunucu denemeleri:

- `mode_code=1, final_flag=0`: sunucu observed heartbeat yanıtında kapattı.
- `mode_code=2, final_flag=0`: aynı şekilde kapattı.
- `mode_code=2, final_flag=1`: lisans girişi daha heartbeat'e gelmeden
  **durum 105** ile reddedildi; giriş yapılmadı, tekrar denenmedi.

Hızlı art arda girişlerin 105/oturum sınırlamasına yol açabildiği görüldü.
Bu nedenle canlı varyasyon denemeleri durduruldu. Sıradaki iş, `mode_code` ve
`final_flag` kaynaklarını statik kanıtla çözmek veya orijinal Farmex'in aynı
hesap/oturumdaki selector durumunu güvenli biçimde gözlemlemektir.

## 16. Son temel kombinasyon da reddedildi

15 dakikalık beklemeden sonra `mode_code=2, final_flag=1` tek sefer
gönderildi. Lisans durum 12, birleşen profil 350 kayıt (canlı 157), KO
adresi 58; canlı HP 4481/4481, MP 3027/3027 idi. Observed heartbeat yanıtında
sunucu bağlantıyı kapattı. Böylece dört temel kombinasyonun tamamı
(`1/0, 2/0, 1/1, 2/1`) gönderilip reddedildi. Daha fazla varyasyon denemesi
yapılmayacak; alan değerleri/semantiği statik veya orijinal selector
gözlemiyle açıklanmalı.

## 17. Dört reddin yorumu ve güncel profil durumu

Dört observed deneme farklı zamanlarda, farklı birleşmiş profillerle yapıldı.
İlk denemelerde getter ofsetlerinin bir kısmı eksikti; sonraki 350 kayıtlı
birleşimde yalnız `0x1A4` ve `0x1B4` eksik, diğer gerekli ofsetler mevcut.
Bu nedenle dört red yalnızca `mode_code/final_flag` kombinasyonunun değil,
aynı zamanda eksik/yanlış alan değerlerinin de sonucu olabilir. Kesin bir
kombinasyon sonucu çıkarmadan önce tam ve kararlı bir profille alan değerleri
yeniden okunmalıdır.

`tools/live_rpc.py` lisans soketini süreç çıkışında kapatacak `atexit`
kaydıyla güncellendi; eski canlı Python sürecinin `CloseWait` soketi tutması
temizlendi.

## 18. Orijinal canlı heartbeat pcap ve oturumluk profil düzeltmesi

Orijinal Farmex ile karakterdeyken 90 saniyelik pasif pktmon kaydı alındı.
İstemci→sunucu üç farklı tip-2 frame (her biri 105 B, ctLen=68) gönderdi;
sunucu→istemci yükü bu yakalamada görünmedi. Bizim son 9 B ID + 8 B PW +
10 B üçüncü dize ile hesapladığımız frame 102 B / ctLen=65'tir; 3 bayt
fark vardır.

Bunun önemli olası nedeni, farklı lisans oturumlarından gelen profil
anahtarlarını önbellekte birleştirmemizdir. Orijinal Damon haritası yalnız
aynı süreç/oturum içinde birikir; yeni oturumda sunucunun gönderdiği taze
ofsetler kullanılmalıdır. Bu nedenle `fetch_profile` canlı profili esas alacak,
önbelleği yalnız canlı profil tamamen boşsa kullanacak şekilde geri alındı.
Önceki "oturumlar arası birleştirme doğru" varsayımı düzeltildi.

Sonraki doğrulama: tek lisans oturumu içinde 30 saniyelik aralıklarla
sunucunun gönderdiği profil güncellemelerini biriktirip gözlemli heartbeat'i
aynı taze oturum profiliyle oluşturmak; oturumlar arası eski anahtarları
karıştırmamak.

## 19. Eksik submode baytı ve kalan 2 bayt

`0x500CE0-0x501311` kurucusundaki 21 append çağrısı yeniden sayıldı. ID’den
sonra 6 bayt vardır: `mode_code` (-ca), `submode_byte` (-cb), ardından dört
getter baytı. Önceki modelde `submode_byte` yoktu. Bu bayt 0x500E58-0x500EE1
içinde 0x56F5A0, 0x4634B4 dönüşü, 0x56F454 ve 0x56F460 koşullarına göre
0xFF/0x35/0x33/0x34/0x0A/0x09/0x02/0x01 değerlerinden birini alır.
`HeartbeatObservation` ve `build_observed_heartbeat_payload` artık bu alanı
içeriyor; birim testleri güncellendi. Sabit kısım 36 değil **37 bayttır**.
Böylece 9 B ID + 8 B PW + 10 B üçüncü dize için model 103 B/ctLen=66 üretir;
orijinal 105 B/ctLen=68 ile fark 2 bayttır. Bu 2 baytın ID/PW dize
kopyalarındaki birer terminatör baytı olması olasıdır ancak henüz
kanıtlanmadı; canlı doğrulama yeni oturumda yapılmalıdır.

Statik `submode_byte` dalları `heartbeat_submode_code(probe_is_one,
global_56f5a0, global_56f454, global_56f460)` olarak koda ve teste eklendi.
ID/PW yerel string kopyalarına birer NUL/terminatör baytı eklendiğinde
payload 66 B, ctLen 68 ve frame 105 B olur; bu yol da birim testte temsil
edildi. Canlı değerlerin hangi dal ve terminatör davranışını kullandığı
henüz doğrulanmadı.

Pasif kayıt zaman damgaları üç farklı heartbeat için 0.000, 30.000 ve
60.003 saniyedir; 30 saniyelik keep-alive periyodu böylece canlı olarak
doğrulanmıştır. Üç frame de 105 B/ctLen=68'dir; sunucudan uygulama yanıtı
bu yakalamada görünmemiştir. Son paket aynı seq/payload'ın pktmon bileşen
kopyasıdır.

Statik global yazıcı taraması: `[0x56F5A0]` yalnız `0x4DE5D1` noktasında 1
yapılır; `[0x56F454]` için doğrudan yazıcı yoktur (BSS 0); `[0x56F460]` olay
işleyicilerinde 0/1 yazılır. `0x4DE5D1` dalı `packet byte[0]=0x27`,
`byte[2] == getter(0x462E18)` ve 10 saniyelik zaman penceresi koşuluyla
çalışır; yani karakter/oturum paketiyle `g56f5a0=1` olması beklenir. Oyun içi probe sonucu 1, 0x56F5A0=1 ve
0x56F454=0 dalında `submode_byte=0x35` çıkar. Önceki 0x09 adayı yalnız
0x56F5A0=0 dalına aittir. Bu globallerin canlı değerleri henüz okunamadı.

Bununla birlikte istemci TCP ACK numarası ardışık heartbeat'ler
arasında 60 bayt artar (`383502966 -> 383503026 -> 383503086`): sunucu her
tip-2 heartbeat'e **60 B uygulama yanıtı** göndermiştir. Bu, tarihsel
60 B'lik tip-0xC9 yanıtıyla uyumludur; istemci bu yanıtları kabul etmiştir.
Birim regression `submode_byte=0x35`, normal ID/PW ve 10 B inline üçüncü
dizeyle payload 64 B, `ctLen=66`, toplam frame **103 B** üretimini doğrular.

IAT ve yardımcı çözümlemesi terminatör hipotezini çürüttü:
`0x50EDF8` thunk'ı `CC32260MT.DLL!@std@%char_traits$c%@length$qpxc` yani
`strlen`'dir. `0x4038FC`, ID/PW uzunluğunu `strlen` ile hesaplar.
`0x403878` ara string yapısının `+0x20` uzunluk alanına yalnızca verilen
uzunluğu yazar; buffer sonundaki NUL bu alana dahil değildir. `0x4FFFEC`
de `+0x20` kadar bayt kopyalar. Böylece ID/PW kopyalarına NUL eklenmesi
orijinal kurucu davranışı değildir; NUL'lu 105 B adayı elenmiştir.
Orijinal pasif kayıttaki 105 B/`ctLen=68` ile statik 103 B/`ctLen=66`
arasındaki 2 bayt farkı hâlâ açıktır; fark, orijinal oturumdaki string
uzunluklarının (ör. profil/ofsetlere bağlı `third_text`) farklı olmasından
gelebilir, ancak bu canlı kanıtlanmadı.

İkinci canlı denemede taze oturum profili 206 kayıt/59 KO adresiyle geldi;
yalnız `0x1A4` ve `0x1B4` eksikti. Aynı oturumda 30 saniye sonra ikinci
legacy heartbeat gönderildiğinde sunucu bağlantıyı kapattı; observed
heartbeat'e sıra gelmedi. Sonuç: profil biriktirmek için legacy heartbeat
kullanmak geçerli değildir.

15 dakikalık otomatik denemede lisans durum 12, taze delta 200 kayıt,
kalıcı haritayla birleşim 210 kayıt ve canlı HP 2731/2731, MP 3027/3027
idi. Observation başarıyla kuruldu; `mode_code=1, submode_byte=0x35,
final_flag=0`, normal ID/PW ve gerçek third_text ile tek observed heartbeat
gönderildi. Sunucu bağlantıyı kapattı. Bu deneme eski oturum önbelleğini
canlı profille birleştirmişti ve observed heartbeat ilk heartbeat'ten
hemen sonra gönderilmişti.

14:38 denemesinde (`farmex_candidate_log4.txt`) lisans durum 12, taze
delta 132 kayıt, kalıcı haritayla birleşim 240 kayıt, canlı HP 2481/2481,
MP 3027/3027 idi. ID/PW'ye NUL eklenmiş 105 B adayı gönderildi; sunucu
bağlantıyı kapattı. NUL biçimi statik kurucuyla çeliştiği için geçerli
aday değildir.

Son iki denemenin (log3/log4) ortak kusuru: `establish_session` tip-1
girişten sonra ilk legacy heartbeat'i yapıp tip-120 yanıtını alır almaz
döner; betik aynı sokette observed heartbeat'i **beklemeden** gönderir.
Orijinal pasif kayıtta heartbeat'ler 0/30/60 saniyelerde gider; daha önce
"hemen ardışık ikinci heartbeat bağlantıyı kapattı" da görülmüştü. Yapılan
15 dakikalık beklemeler giriş denemeleri arasındaydı, ilk ve ikinci
heartbeat arasında değildi. Aynı betikler canlı delta profilini eski
oturum önbelleğiyle de birleştirdi (210/240 kayıt). Bu nedenle bu
redler observed içeriğini 30 saniyelik aralıktan ve oturumlar arası
profil kirliliğinden ayıramaz.

Sıradaki temiz deney: yalnız aynı oturumun canlı profili (önbellekle
birleştirme yok), normal ID/PW (NUL yok), ilk heartbeat'ten itibaren
yaklaşık 30,5 saniye bekleme, `mode_code=1, submode_byte=0x35,
final_flag=0` observed adayı. Sunucu tip-120 dönerse 30,5 saniye sonra
aynı frame bir kez daha gönderilip kalıcılık doğrulanır; bağlantı
kapanırsa otomatik tekrar yapılmaz.

14:53 temiz denemede (`farmex_candidate_log5.txt`) oturumlar arası
önbellek birleştirme kapalıydı. Lisans durum 12 döndü; ilk taze profil
yalnız **56 kayıt** içerdi ve gerekli dokuz ofsetin tamamı eksikti
(`0x1B8, 0x18C, 0x190, 0x198, 0x1A4, 0x1B4, 0x1CC, 0x1AC, 0x1B0`).
Root `0x32080048` üzerinden HP 2481/2481, MP 3027/3027 doğrulandı.
Eksik zorunlu ofsetlerle observation kurulmadı ve observed heartbeat
gönderilmedi; yani bu bir sunucu reddi değildir. Temiz oturumda ilk
tip-120 yanıtının sık sık kısmi gelmesi, observed heartbeat'ten önce
aynı oturumda profil güncellemelerini nasıl alacağımız sorusunu açık
bırakıyor: eksik alanlarla/0 varsayılanıyla ikinci heartbeat mi
gönderilmeli, yoksa sunucunun aynı sokette ek tip-120 güncellemesi mi
beklenmeli? Sonraki statik/akış incelemesi bu noktaya odaklanmalı;
ardışık login denemesi yapılmamalı.

Statik devam (`0x504680` çağrıcısı): her turda `GetTickCount64 - [ctx+0x4770]`
farkı 0x7530 (30 sn) eşiğini aşınca önce `0x4cf2bc(&0x57d054)` harita-hazır
bayrağına, sonra `0x463474` (getter_d payı) pozitif mi koşuluna bakılır.
Koşul sağlanırsa `0x500ce0` observed tip-2 kurucusu, sağlanmazsa `0x501384`
tip-6 zamanlayıcı frame'i gönderilir; her iki yoldan sonra `[ctx+0x4770]`
şimdiki zamana yazılır. `[ctx+0x4770]` başlangıçta sıfır olduğundan ilk tur
30 saniye beklemeden bu dala girer. Tip-6 frame'i `[u64 elapsed_ms]` taşır;
`0x5013e4` ilk çağrıda tabanı kurar ve 0 döndürür, sonraki turlarda ~30000
artar. Yani orijinal akış profil eksikken tip-2 observed değil, tip-6
zamanlayıcı frame'i gönderip tip-120 profil güncellemelerini biriktirir.

23:47 canlı denemesinde (`farmex_candidate_log6.txt`) eski akışla önce
legacy tip-2 heartbeat gönderildi; ilk profil 179 kayıttı, yalnız
`0x190/0x1A4/0x1B4` eksikti. 30,29 saniye sonra tip-6 zamanlayıcı frame'i
gönderildiğinde sunucu bağlantıyı kapattı. Bu, legacy tip-2'den sonra tip-6
gönderilen karışık akışın kabul edilmediğini gösterir; temiz akış tip-1
girişinden sonra ilk keep-alive frame'i olarak tip-6 (`elapsed_ms=0`) ile
başlamalıdır. `establish_session(..., first_frame="type6")` ve
`DamonSession.type6()` eklendi; 30 saniyelik aralık ve seri/profil yanıtı
sahte sunucu testleriyle doğrulandı. Sıradaki canlı deneme bu tip-6-önce
akışıyla, yalnız aynı oturumun profili biriktirilerek yapılmalı; 15 dakikalık
giriş beklemesi dolmadan login denenmemelidir.

00:02 canlı denemesinde (`farmex_candidate_log7.txt`) tip-6-önce akışı
kullanıldı: tip-1 girişi sonrası ilk tip-6 (`elapsed_ms=0`) **durum 12** ve
tip-120 yanıtıyla **205 kayıt** getirdi; eksik yalnız `0x1A4` ve
`0x1B4` idi. Root HP 2731/2731, MP 3027/3027 doğrulandı. 30,29 saniye
sonra ikinci tip-6 gönderildi; 5 saniyelik soket zaman aşımı içinde yanıt
gelmedi (`TimeoutError`). Bu bir sunucu kapanışı değildir: orijinal
`0x504680` döngüsü tip-6 yanıtını bloklayarak beklemez, gelen frame'leri
ayrı işler. İkinci tip-6 yerine ilk yanıttaki haritayla (eksik
`0x1A4/0x1B4` Damon semantiğiyle 0 kalır) 30,5 saniye sonra doğrudan
observed tip-2 adayı gönderilmesi denenmelidir; gözlem kurucuyu engelleyen
zorunlu ofsetler bu profilde mevcuttu.

00:18 denemesinde (`farmex_candidate_log8.txt`) aynı deney için yapılan
tek lisans girişi **durum 104** ile reddedildi; oturum açılmadı ve hiçbir
heartbeat gönderilmedi. Bu bir observed adayı sonucu değildir. Durum 104
lisans süresi/oturum sınırıyla ilişkili olabilir; kullanıcı orijinal
Farmex'te kalan süreyi kontrol edip lisans erişimi yenilenene kadar
ardışık login denenmemelidir. Erişim döndüğünde ilk deneme
`send_type6_observed_probe.py` ile tip-6-önce ilk profil + 30,5 sn sonra
tek observed tip-2 adayı olmalıdır.

02:25'te kullanıcı süre ekledikten sonra yapılan tek deneme de
(`farmex_candidate_log9.txt`) **durum 104** döndürdü; oturum açılmadı ve
heartbeat gönderilmedi. Yerel `C:\Users\hakan\Downloads\FarmexBot\Settings.ini`
dosyasının 00:27'de güncellendiği ve `ENDDATE` alanında
`27 Aralık 2026 00:11` yazdığı görüldü; eklenen süre bu dosyaya/hesaba
henüz yansımamış olabilir. Kullanıcının orijinal Farmex'te kalan süreyi
doğrulaması gerekiyor; 104 dönerken ardışık login denenmemelidir.

02:30'da kullanıcı süreyi doğrulayıp orijinal Farmex'i kapattıktan sonra
tip-6-önce tek deneme (`farmex_candidate_log10.txt`) **durum 12** ile
açıldı. İlk tip-120 profili **134 kayıt** geldi; eksikler
`0x190, 0x198, 0x1A4, 0x1B4, 0x1B0`, observation kurucuyu engelleyenler
`0x190` (getter_d paydası) ve `0x1B0` (third_text uzunluğu) idi. Bu
yüzden observed heartbeat gönderilmedi (sunucu reddi değil). İlk yanıtın
her zaman yeterli olmadığı kesinleşti. Orijinal döngüye uygun sonraki adım:
aynı oturumu açık tut, tip-6 frame'ini gönder ve yanıtı bloklamadan bekle
(`DamonSession.send_type6`), 30 saniyelik sınırlarda tip-6 göndermeye
devam ederken aynı sokete gelen tip-120 güncellemelerini zaman uyumsuz
topla (`send_type6_collect_probe.py`); zorunlu ofsetler tamamlanınca
sonraki 30 saniyelik sınırda tek observed tip-2 gönder. 02:30 girişinden
sonra 15 dakikalık bekleme dolmadan login denenmemelidir.

02:47 toplama denemesinde (`farmex_candidate_log11.txt`) tip-6-önce
durum 12 ve **184 kayıt** geldi; eksikler `0x190, 0x1A4, 0x1B4` idi.
30 saniyelik sınırlarda dört tip-6 gönderildi; sunucu her birine
**tip-201, 21 B payload (toplam 60 B frame)** ile yanıt verdi, ek tip-120
profil güncellemesi göndermedi. Yani tip-6 yalnız keep-alive/ACK işlevi
görüyor; eksik profil alanlarını sonraki tip-6'larla doldurmuyor.
Önemli düzeltme: eksik anahtarın değeri sıfır değil, **ofset alanı 0**
olarak uygulanır ve okuma `root+0` adresine gider. Canlı `root+0` QWORD
değeri `0x0000000101039A0C` olduğundan `getter_d` paydası sıfır değildir;
kurucu `0x190/0x1A4/0x1B4` eksikken de hata vermeden çalışabilir. Önceki
betikteki "eksik zorunlu ofset varsa gönderme" öncesi denetimi fazla
muhafazakârdı ve orijinal davranıştan sapıyordu. Sıradaki deneyde
observation doğrudan `heartbeat_parts_from_rpc` ile kurulmalı; gerçekten
kurulum istisna verirse gönderilmemeli, eksik anahtar listesi tek başına
engel sayılmamalıdır.

03:10 denemesinde (`farmex_candidate_log13.txt`) yeni KO sürecinde root
eşit-çift taramasıyla bulunamadı; çünkü ekranda 2481/3027 görünmesine
rağmen bellekte o anda HP 2311/2481, MP 2062/3027 idi. `maxHP=2481` ve
`maxHP+0x688=maxMP=3027` koşuluyla hedefli tarama root'u
**`0x3252CA60`** olarak buldu (getter ofsetleri/Yapı aynı). Temiz
tip-6-önce oturum **durum 12**, ilk profil **201 kayıt**, eksik yalnız
`0x1A4/0x1B4` ile açıldı. Observation başarıyla kuruldu:
`getter_a=71, getter_b=70, getter_c=12, getter_d=0, dword_a=17013260,
dword_e=607, dword_f=0, third_text=10 B`; payload 64 B, `ctLen=66`,
frame **103 B**. 29,79 saniye sonra tek observed tip-2 gönderildi;
5 saniyelik soket zaman aşımı içinde yanıt gelmedi (`TimeoutError`),
bağlantı kapanışı da görülmedi. Bu sonuç kabul veya ret kanıtı değildir;
sunucu yanıtı 5 saniyeden geç gelebilir ya da hiç gelmeyebilir. Sıradaki
denemede yanıt bekleme süresi 40 saniyeye çıkarıldı ve tip-120/201
yanıtları kabul/ACK olarak sınıflandırılıyor; 03:25:56'ya kadar yeni login
açılmamalıdır.

03:25 denemesinde (`farmex_candidate_log14.txt`) aynı root
`0x3252CA60` ile tip-6-önce oturum **durum 12** döndü ancak ilk profil
yalnız **62 kayıt** geldi ve zorunlu dokuz ofsetin tamamı eksikti
(`0x1B8, 0x18C, 0x190, 0x198, 0x1A4, 0x1B4, 0x1CC, 0x1AC, 0x1B0`).
`third_text` uzunluğu `root+0` üzerinden okununca kurucu
`ValueError: third_text u8 uzunluk alanina sigmiyor` verdi; observed
gönderilmedi (return 4). Bu bir sunucu reddi değildir. Canlı root'ta
`root+0x6A4` hâlâ `QuicKsRevq`, `root+0x6B4=10` doğrulandı. Araçtaki
observed deneme betiğine, profil `0x1AC/0x1B0` alanlarını atlarsa
yalnızca doğrulandığı oturumda bilinen canlı üçüncü-dize ofsetlerine
düşen bir geri dönüş eklendi; varsayılan uygulama kodu değişmedi.
03:40:59'a kadar yeni login açılmamalıdır.

03:41 temiz denemesinde (`farmex_candidate_log15.txt`) aynı root
`0x3252CA60` ile tip-6-önce oturum **durum 12**, ilk profil **134 kayıt**
(eksik `0x190/0x198/0x1A4/0x1B4`; `0x1AC/0x1B0` için canlı doğrulanmış
`0x6A4/0x6B4` fallback'i kullanıldı) ile açıldı. Observation başarıyla
kuruldu: `getter_a=7, getter_b=12, getter_c=12, getter_d=0,
dword_a=17013260, dword_e=1604, dword_f=0, third_text=10 B`; payload
64 B, `ctLen=66`, frame **103 B**. İlk heartbeat'ten 29,80 sn sonra tek
observed tip-2 gönderildi; sunucu **7,45 sn sonra tip-201, 21 B payload
(seq 23574)** ile yanıt verdi, bağlantı kapanmadı. Sonraki 30 sn
sınırında (23,05 sn sonra) aynı frame tekrar gönderildi; sunucu tekrar
**tip-201, 21 B payload (seq 23575)** ile yanıt verdi. Bu, observed
tip-2 frame'inin sunucu tarafından reddedilmediğini ve iki ardışık
30 saniyelik ACK aldığını gösterir. Tip-201 (0xC9) yanıt yükünün tam
anlamı ve daha uzun oturum/logout henüz doğrulanmadı; "her şey tamam"
değildir. Sıradaki iş: tip-201 semantiğini netleştirmek, aynı oturumda
daha uzun (ör. 3–4 heartbeat) kalıcılık ve normal kapanışı gözlemlemek.

08:04 uzun oturum denemesinde (`farmex_candidate_log16.txt`) aynı root
`0x3252CA60` ile **4 observed heartbeat** gönderildi. Oturum durum 12,
ilk profil 160 kayıt (eksik `0x190/0x1A4/0x1B4`, bilinen canlı
`0x6A4/0x6B4` fallback'i), observation değerleri `getter_a=7, getter_b=70,
getter_c=12, getter_d=0, dword_a=17013260, dword_e=1604, dword_f=0,
third_text=10 B`; payload 64 B, `ctLen=66`, frame 103 B. Dört gönderimin
tamamı **tip-201, 21 B payload** ile yanıtlandı (seq 23077–23080);
yanıt gecikmeleri 21,77 / 21,30 / 20,82 / 20,36 sn, gönderim aralığı
30 sn korundu. İlk 4 bayt `742606235 → 742636266 → 742666282 →
742696329` değerleriyle her 30 sn'de ~30000 arttı. Bu, ilk alanın artan
bir **milisaniye sayacı** olduğunu gösterir; önceki "remaining_seconds"
adlandırması yanlıştı ve `time_ms` olarak düzeltildi. Statik `0x501BB7`
dali ilk DWORD'ü `0x5631EC`'e yazar, 60 ve 3600'e bölerek türetilmiş
alanları günceller; QWORD alanını `0x501DD0` ile denetler; yükün kalan
9 baytını okumaz. QWORD'ün canlı anlamı henüz çözülmedi. Dört ACK'ten
sonra soket kapatıldı; normal logout/oturum serbest bırakma henüz
doğrulanmadı.

Repo tarafında bu aşamanın kalıcı parçaları eklendi:
`classify_heartbeat_response` (profile/ack/ret), `DamonSession.keepalive_cycle`
(geçici yanıt zaman aşımı ve geri yükleme), `ko_bridge.build_maxima_root_agent`
ve `tools/live_rpc.find_maxima_root` (current HP/MP max'tan farklıyken de
`maxHP` + `0x688` = `maxMP` ile root bulur; sayfa sınırı aşımı ikinci RPM
ile güvenli). Sahte RPC ve gerçek 32-bit native fixture testleri geçti.

08:20 altı-heartbeat oturumunda (`farmex_candidate_log17.txt`) aynı root
`0x3252CA60` (HP 2731/2731, MP 3027/3027), tip-6-önce ilk profil 134
kayıt (eksik `0x190/0x198/0x1A4/0x1B4`, canlı `0x6A4/0x6B4` fallback'i),
observation `getter_a=71, getter_b=12, getter_c=12, getter_d=0,
dword_a=17013260, dword_e=639, dword_f=0, third_text=10 B`, payload 64 B,
`ctLen=66`, frame 103 B ile **6/6 observed tip-2** gönderildi ve
tamamı **tip-201, 21 B payload** aldı (seq 23083–23088). Gecikmeler
22,12 / 21,66 / 21,20 / 20,72 / 20,22 / 19,75 sn; `time_ms` değerleri
`743657125 → 743687172 → 743717204 → 743747235 → 743777235 → 743807266`
(~30000 artış). `counter_value` QWORD'ü `00fe58c900000001`,
`00fe1cc900000001`, `00fe1cc900000001`, `00fde0c900000001`,
`00fde0c900000001`, `00fda4c900000001` biçiminde: alt 32 bit sabit `1`,
üst 32 bit değişken; anlamı henüz çözülmedi. Altı ACK'ten sonra soket
kapatıldı; normal logout/oturumun sunucuda serbest bırakılması hâlâ
doğrulanmadı.

Tip-201 `counter_value` QWORD'ü için güçlü bir açıklama bulundu:
log17 değerlerinde alt 32 bit sabit `1`, üst 32 bit `0x00FE58C9 →
0x00FE1CC9 → 0x00FDE0C9 → 0x00FDA4C9` sırasıyla her ~60 saniyede
`0x3C00 = 15360 = 60×256` azalıyor. Üst 32 bitin 256'ya bölümü ilk
yanıtta ~65112,8 saniye (~18 saat 5 dakika) olup `Settings.ini`
`ENDDATE` (28 Aralık 02:25) kalan süresiyle örtüşüyor. Yani üst 32 bit
Q8.8 sabit noktalı **kalan lisans süresi** olabilir; alt 32 bit `1`
büyük olasılıkla bayrak/sabit. Statik `0x501DD0` QWORD'ü işaretli
pozitiflik/artış yönünden denetler, kesin alan adını vermez. Kodda
`HeartbeatAck.counter_low`, `counter_high` ve `remaining_seconds_estimate`
eklendi; bu bir canlı tahmin olarak etiketlendi.

08:40 koordinat okuma denemesinde (`farmex_candidate_log19.txt`) lisans
durum 12 / 4463 B, canlı profil 136 kayıt geldi. `FIELD_1CC=0x3CC`,
`FIELD_1D4=0x0` (eksik) idi. Root `0x3252CA60` üzerinde:
`root+0x3CC = 834.1648559570312`, `root+0x3D4 = 480.7931213378906`;
`root+0x408/0x410` aynı çifti, `root+x_field` ve `root+(x_field+8)` de
aynı değerleri verdi. Yani X koordinatı profil +0x1CC ofsetinden
(`0x3CC`) float okunuyor; +0x1D4 eksikken Y `x_offset+8` (`0x3D4`)
adresinden okunuyor. Daha önceki RPC okumasında aynı adreslerde
725.36 / 477.89 görülmüştü; değerler canlı değişiyor. `observed_session.py`
içine `read_current_coordinates(filled, read_float, root)` eklendi;
profil Y alanı varsa onu kullanıyor, yoksa +8 fallback'ini uyguluyor,
sonlu olmayan float'ı reddediyor. Oyun ekranıyla bağımsız koordinat
doğrulaması o anda henüz yapılmamıştı.

08:47'de yeni KO sürecinde (PID 37928) kullanıcı ekranı El Morad
**837,491**, HP 2481/2481, MP 3027/3027 bildirdi. `maxHP+0x688=maxMP`
taraması root **`0x3215B020`** buldu (maxHP adresi 0x3215B6F4). RPC
okuması: HP 2481/2481, MP 3027/3027, `root+0x3CC = 837.9259643554688`,
`root+0x3D4 = 491.2377319335938`; `root+0x408/0x410` aynı çift. Bellek
değerleri ekrandaki 837,491 ile yuvarlama/zaman farkı içinde eşleşti;
böylece X/Y koordinat okuma bağımsız ekran değeriyle doğrulandı. Root
bulma ve koordinat okuma artık canlı doğrulanmıştır; hareket/eylem
gönderimi henüz başlamadı.

08:55 hareket alanları ön incelemesi (`farmex_candidate_log20.txt`):
lisans durum 12 / 4463 B, 138 profil kaydı. Profil alanları:
`+0x44=0x1135ADC`, `+0x1CC=0x3CC`, `+0x1D8=0x1184`, `+0x1DC=0x1190`;
`+0x114`, `+0x1D4`, `+0x1E0`, `+0x1E4` bu kısmi profilde yoktu. Canlı
root `0x3215B020` üzerinde eski oturum önbelleğindeki değerlerin aynı
olduğu görüldü: `root+0x1184` byte 0 (moving), `root+0x1190` float
838.2164916992188 (dest_x), `root+0x1198` float 491.4764404296875
(dest_y), `root+0x140` byte 0 (state). `[root_slot 0x1135ADC]` ilk DWORD
`0x327E3AB0` (bağlam); hedef işlev adresi `0x827F80` canlı KO belleğinde
geçerli prologue (`53 8b dc 83 ec 08 ...`) verdi.

KO içi uzak çağrı aracı `ko_bridge.build_remote_call_agent` eklendi ve
önce güvenli sistem çağrılarıyla sınandı: `GetCurrentProcessId` KO PID
37928, `GetTickCount` 119336343 döndürdü. Ardından aynı-nokta hareket
denemesi yapıldı: `root+0x1184/1190/1198` alanlarına moving=1 ve mevcut
koordinatlar yazıldı; yazma sonrası okumada moving=0/state=0 görüldü
(oyun bayrağı hemen sıfırlamış olabilir). `state != 2` olduğu için hedef
işlev `ECX=0x327E3AB0`, argümanlar `(1,1)` ile bir kez çağrıldı; çağrı
status 0 döndürdü ve KO süreci ayakta kaldı. 2 saniye sonra koordinatlar
836.423/488.838 okundu; sonraki okumalarda koordinatlar ve
moving/state alanları değişmeye devam etti. Bu değişimin çağrıdan mı
yoksa kullanıcının o anki hareketinden mi kaynaklandığı izole
edilemedi; bu yüzden hareket başarısı kanıtlanmış sayılmaz. Ek yazma/çağrı
yapılmadı; karakter hareket ederken test tekrarlanmamalıdır.

Yeni oyunda (KO PID 35788) kullanıcı ekranı HP 4603/4603, MP 3141/3246,
El Morad 576,557 bildirdi. `maxHP+0x688=maxMP` taraması root
**`0x3234D028`** buldu. RPC: HP 4603/4603, MP 3246/3246 (anlık),
`root+0x3CC=576.7051391601562`, `root+0x3D4=557.3294677734375`; ekranla
uyumlu. Dört okumada (4,5 sn) koordinatlar, moving=0, state=0, dest
577.1480712890625/557.34375 sabit kaldı.

Atıl (atomik) hareket yardımcısı `ko_bridge.build_move_to_agent` eklendi:
önceki başarısız denemede ayrı RPC yazımları arasında oyunun moving
bayrağını sıfırladığı görüldü; yeni ajan yazma+state okuma+koşullu çağrıyı
tek uzak threadde yapar. Canlı testte hedef `x=576.705139+3.0=579.705139`,
`y=557.329468` seçildi; ajan `root+0x1184` byte moving=1, `root+0x1190`
ve `root+0x1198` hedef bitlerini yazdı, state=0 olduğu için `0x827F80`
işlevini `ECX=0x31F2CE38`, argümanlar `(1,1)` ile çağırdı. Çağrı status 0
döndü, KO ayakta kaldı. 0,7 sn sonra koordinatlar
**579.2141723632812 / 557.329833984375** okundu ve sonraki 4,2 sn boyunca
sabit kaldı: X farkı **+2.509033**, Y farkı **+0.000366**. İlk kez
uygulama içi hareket yardımcısıyla gerçek koordinat değişimi gözlendi;
hedefe ~0.49 birim kala durdu (oyunun kendi eşiği olabilir). Hareket
başarısı canlı koordinat kanıtıyla doğrulandı.

Uzun mesafe hareketi (`farmex_move_long_log.txt`): karakter
579.214172/557.329834 noktasından hedef **589.214172/557.329834**
(+10 birim X) noktasına yürütüldü. 0,7 sn sonra 583.213196/557.329712
(moving=1, state=2), 1,4 sn sonra 587.612122/557.329712 (moving=1,
state=2), 2,1 sn sonra **588.761902/557.329712** (moving=0, state=0)
okundu; sonraki 2,1 sn boyunca sabit kaldı. Toplam ΔX **+9.547729**,
ΔY -0.000122; hedefe 0.452270 birim kala durdu. Böylece hareketin
yaklaşık 0.45–0.49 birim durma eşiğiyle çalıştığı ve 10 birimlik
yürüyüşün ~2,1 saniyede tamamlandığı görüldü.

Çapraz hareket (`farmex_move_diag_log.txt`): karakter
588.761902/557.329712 noktasından **+4 X, +3 Y** hedefi
592.761902/560.329712 noktasına yürütüldü. 0,7 sn sonra
591.753845/559.676147 (moving=1, state=2), 1,4 sn sonra
**592.387634/560.041809** (moving=0, state=0) okundu ve sonraki 4,2 sn
sabit kaldı. Toplam ΔX **+3.625732**, ΔY **+2.712097**; hedefe kalan
vektör (0.374268, 0.287903), Öklid uzaklığı **~0.472 birim**; bu da
0.45–0.49 birim durma eşiğiyle tutarlıdır. Çapraz hareket de doğrulandı.

Repo akış yardımcıları `observed_session.py` modülüne taşındı:
`apply_live_third_fallback` (iki üçüncü-dize ofseti de eksikse canlı
doğrulanmış `0x6A4/0x6B4`), `build_observed_observation` (okuyucu
türleriyle observation kurar) ve `run_observed_heartbeats` (aralık
korumalı döngü; 120/201 başarı, ret veya açılamayan yanıtta durur, tekrar
denemez). Sahte oturum/okuyucu testleri eklendi.

08:25:26'da (log17 soketi kapandıktan ~2 dakika sonra) tek tip-6-önce
giriş denemesi (`farmex_candidate_log18.txt`) **durum 12** ve **4463 B**
profil yanıtı verdi. Bu, soket kapatıldıktan sonra sunucu oturumunun
kilitli kalmadığını gösterir; özel bir logout frame'i gözlenmedi.

Otomatik root keşfi (kullanıcıdan HP/MP istemeden):
`ko_bridge.build_root_signature_agent` ve
`tools/live_rpc.find_root_signature` eklendi. Ajan tüm bellekte
`maxHP`/`HP` çifti (100..1.000.000), `maxHP+0x688=maxMP`/`MP` çifti,
inline ad uzunluğu 1..16 + ilk harf A-Z/a-z ve X/Y float'ları
10..10000 birim koşullarını arar; sonuç `[0][root=A-0x6D4]` kaydıdır.
Canlı KO PID 35788 üzerinde kullanıcı değeri verilmeden çalıştırıldı ve
tek aday olarak **`0x3234D028`** döndü; root üzerinden HP 2877/2877
(o an), MP 3246/3246 ve X 592.387634 doğrulandı. Bu, kullanıcıdan HP/MP
isteme bağımlılığını ortadan kaldıran otomatik yoldur; eski
`find_maxima_root` kullanıcı değeri verildiğinde yedek/karşılaştırma
olarak kalır.

Otomatik root sağlamlaştırması: `build_root_signature_agent` artık
`allow_zero_current`, `result_capacity` (varsayılan 512, en çok 1024) ve
işaret bitini atan mutlak koordinat aralığı parametrelerini alıyor;
negatif koordinatlar ve HP/MP=0 (ölü) gevşek taramada eşleşir.
`tools/live_rpc.find_root_auto` önce dar taramayı (HP/MP>0, |koord|
10..10000) çalıştırır; adayları `validate_root_candidate` ile gerçek RPC
okumalarıyla (HP/MP aralığı, 1..16 ad uzunluğu, harf başlangıç,
yazdırılabilir ad, sonlu koordinat) doğrular. Geçerli aday yoksa gevşek
yedek taramayı (HP/MP=0 kabul, |koord| 0..100000, 1024 sonuç) çalıştırır.
Canlı KO 35788 üzerinde kullanıcı değeri olmadan `find_root_auto` tek aday
`0x3234D028` döndürdü; HP/MP okuması 2731/2731, 3027/3027 geldi. Sahte
bellege karşı doğrulama/red testleri ve 32-bit native fixture'da ölü
karakter + negatif koordinat gevşek tarama testi geçti.

Hareket akışı yüksek seviyeye taşındı: `movement_runner.py` içinde
`move_to(rpc, ko_pid, root, x, y)` ve `move_route(points)` eklendi.
`move_to`, atomik ajanı çalıştırıp koordinat/moving/state alanlarını
yoklar; durumlar: `reached` (kalan <= 0.75), `stopped_short`, `timeout`,
`stuck`, `error`. Otomatik tekrar yapmaz. `move_route` noktaları sırayla
dener ve ilk başarısızlıkta durur. Sahte RPC/zaman testleri altı senaryoyu
kapsar. Canlı iki noktalı rota (KO 35788, root 0x3234D028):
`1439.746338/587.308044` → hedef `1443.746338/589.308044` sonu
`1443.295166/589.094482` (kalan 0.499164, 1.74 sn, reached); geri hedef
`1439.746338/587.308044` sonu `1440.165771/587.518555` (kalan 0.469296,
1.57 sn, reached). `ROUTE_OK True`.

Diğer eylemler — hedef okuma başlangıcı: `observed_session.read_target_id`
eklendi. Eski `0x462630` hedef getter zinciri, profil +0x208 ofseti
üzerinden `root + ofset` DWORD okur; `0` veya `0xFFFFFFFF` "hedef yok"
olarak `None` döner. Canlı root `0x3234D028` üzerinde eski önbellekteki
`0x660` ofsetiyle `root+0x660 = 0xFFFFFFFF` okundu; o anda seçili hedef
yok. Saldırı çağrısı için hedef hazırlığı (`0x462630` vb.) ve canlı
hedefli deneme henüz yapılmadı; uydurma hedef/argümanla saldırı
gönderilmedi.

Tek oturum sürücüsü (`session_driver.py`) eklendi:
`ObservedSessionDriver.connect` tip-1 + tip-6 ilk profili alır, otomatik
root'u bulur, HP/MP/koordinatları okur, observation kurup
`session.heartbeat_observation` yapar; `run_heartbeats` 120/201 başarı,
ret/açılamayan durur, otomatik tekrar/relogin yapmaz; `move_to` /
`move_route` hareket sürücüsüne devreder; `close` soketi kapatır. Hata
olursa açık oturum kapatılır. `apply_live_third_fallback` artık üçüncü
dize ofsetlerinden biri bile eksikse canlı doğrulanmış `0x6A4/0x6B4`
çiftini kullanır.

Canlı tek oturum denemesi (`farmex_session_driver_live3.txt`):
durum 12, payload 4463 B, 202 kayıt, `third_fallback=False`; otomatik root
kullanıcı değeri olmadan **`0x3234D028`** (842321960); koordinat
1440.165771/587.518555; HP 2481/2481, MP 3027/3027. İki heartbeat
**tip-201, 21 B payload** (seq 23818–23819, ack_ms 748821110 / 748851157)
aldı. `move_to(start_x+3, start_y)` sonucu `reached`, son koordinat
1442.678955/587.511719, kalan 0.486864, süre 1.168 sn. Sürücü
`closed=True`. Not: önceki iki denemede biri eksik üçüncü-dize ofseti
(fallback düzeltildi) ve bir kez geçici `find_root_auto` 0 aday (hemen
sonraki okumada root bulundu) görüldü; bu geçici 0-aday durumu ayrıca
izlenmeli.

Arka plan heartbeat ve eşzamanlı hareket (`farmex_session_bg_live.txt`):
`ObservedSessionDriver.connect` artık boş root taramasını en fazla iki kez
dener (`root_attempts=2`, `root_retry_delay=0.5`). `start_background_heartbeats`
ayrı bir thread'de 30 sn aralıklı observed heartbeat çalıştırır; hareket/rota
bu thread'den bağımsız ilerler. Ret/acılamayan yanıt veya istisnada thread
durur, otomatik tekrar yoktur; `stop_background_heartbeats` bekleme sırasında
olayla uyanır, `close` önce thread'i durdurur sonra soketi kapatır.

Canlı test: durum 12, 194 kayıt, 4463 B, otomatik root `0x3234D028`,
koordinat 1442.678955/587.511719, HP 2481/2481, MP 3027/3027. Arka plan
heartbeat başlatıldıktan sonra +6 X ile başlangıç arasında 30 bacaklık
rota 62,069 saniyede hatasız tamamlandı (her bacak `reached`, kalan
0.462–0.495). Bu sırada arka plan thread'i **tip-201, 21 B payload,
seq 21125, ack_ms 749271500** yanıtını aldı. Rota sonunda thread hâlâ
çalışıyordu (`BG_RUNNING True`, `STOP_REASON None`, `BG_ERROR None`);
`stop_background_heartbeats` True, `close` sonrası `closed=True`,
`BG_LIVE_OK True`.

Karakter `1473.797241/644.040344` noktasından **1450.0/620.0** hedefine
`move_to` ile götürüldü: `reached`, son koordinat
1450.344971/620.348511, kalan 0.490372, süre 7.742 sn; hedef `0xD331`
seçili kaldı. Yeni `game_state.py` (`read_game_state`) eklendi: ad,
HP/maxHP, MP/maxMP, X/Y, hedef ID, moving/state ve dest X/Y alanlarını
salt-okunur RPC ile tek özet olarak döndürür. Canlı özet:
`GameState(name='QuicKsRevq', hp=2481, maxhp=2481, mp=3027, maxmp=3027,
x=1450.344970703125, y=620.3485107421875, target_id=54065, moving=0,
state=0, dest_x=1450.0, dest_y=620.0)`. İki birim testi eklendi.

**Dark Pursuer skill'i doğrudan tetiklendi (canlı, 27 Ara ~12:00).**
Kullanıcı hedef seçiliyken `1` tuşuna bastığında yapılan bellek örneklemesi
(`sample_manual_cast.py`) hotkey anında `root+0x1170 = 208570 (0x32EBA)`
yazıldığını gösterdi: action ID = Archer prefix `208 × 1000 + 570`.
`0x5066B0(208570)` → `0x32CA24C4` ("Dark pursuer", 350 SP, tip 7, +0x94=0xD).
Önceden kullanılan `108570 (0x1A81A)` → `0x3190B344` kaydı da "Dark pursuer"
adlıydı ama farklı prefix'li action ID'si yüzünden sunucu tarafından
"Casting failed" ile reddediliyordu (mesaj 0xFA2). Manuel akış: hotkey →
`0x929E00` tick'i → `0x5066B0(208570)` → `0x896F80(ctx, hedef_ID, kayıt)` →
`0x894BE0` → `0x89D0E0` 48 byte paket → `0x708980`/`0x708700`.
Yeni `skill_runner.py`: `skill_action_id(prefix, skill)`, `lookup_skill`
(0x5066B0), `read_context` (`[[0x1135ADC]+0x4A8]`), `read_target_id`
(`root+0x660`), `use_skill` (0x896F80 tek çağrı; `AL!=0` → accepted).
Canlı test (KO 35788, root `0x3234D028`, ctx `0x2A5F97C8`, hedef `0xD366`):
`use_skill(..., 208570)` → `AL=1`, `EAX=0x3234D001`; 0,5 sn içinde MP
3027→2710 (350 SP + 33 SP regen); log: "Using Dark Pursuer", "350 SP Used",
"You have lost the [Arrow] item(s), [1]", "Shadow Seeker received 2568
damage". Menzil denetimi `0x896F80 → 0x895FF0` içindedir; menzil dışında
`AL=0` döner, paket gitmez ve çağrı karakteri hedefe yürütmez (yaklaşma
çağrısı yoktur; hedef menzile girince kabul edilir). Aynı çağrı 108570
kaydıyla "Casting failed" üretiyordu. Dokuz birim testi eklendi;
**5221 test OK**, manifest 1713/1713.

**Menzil bekleyen savaş döngüsü (`combat_runner.py`, canlı 27 Ara ~12:15).**
`actor_position` hedef aktörü `0x5057C0([0x1135A28], hedef_id, 1)` ile
bulup `+0x3CC/+0x3D4` koordinatlarını okur; `target_distance` oyuncu
`root+0x3CC/+0x3D4` ile Öklid mesafesini hesaplar; `combat_tick` hedef
yoksa `no_target`, mesafe `max_range` üstündeyse `out_of_range` döner ve
skill çağırmaz; `wait_and_cast` `poll` aralığıyla menzile girmeyi bekler
ve tek `use_skill` çağrısı yapar. Modül hiçbir hareket fonksiyonu
çağırmaz (0x827F80 yok). Canlı test (KO 35788, root `0x3234D028`, hedef
`0xD368`, oyuncu `1503.75/561.78`): `wait_and_cast(208570, max_range=40)`
→ `cast_accepted`, `OK`, mesafe 19.9, `EAX=0x3234D001`, MP 3027→2677
(350 SP), koordinatlar `1503.75/561.78` sabit, hedef `0xD368` korundu.
`cast_loop` (varsayılan `max_casts=None`) hedef ölene/kaybolana kadar
`cast_gap` aralığıyla tekrar atar; `session_driver` `wait_and_cast` ve
`cast_loop` metodları eklendi. Canlı: hedef `0xD365` (2.7 birim) iki cast
kabul (`max_casts=2`, 3.59 sn), MP 3027→2327 (700 SP), koordinat
`1496.39/554.73` sabit; hedef `0xD368` (14.8 birim) tek cast sonrası
`target_lost` (öldü), MP 3027→2710, koordinat `1488.01/552.09` sabit.
On birim testi eklendi; **5238 test OK**, manifest 1715/1715.

**Otomatik test/çiftlik döngüsü (`farm_runner.py`, canlı 27 Ara ~14:05).**
Ev noktası `495.574249/664.940125` `home_point.json`'a kaydedildi.
`farm_runner.list_monsters` aktör ağacını gezer: canavar `[actor+0x6CC]==
0xFFFFFFFF`, ad `[actor+0x6A4]` (Lycan/Loup-Garou/Gloomwing/Spoiler),
`[actor+0x6DC]!=0xFA`; yeni spawn'larda `+0x6D4/+0x6D8` HP alanı 0
olabildiği için HP filtresi kullanılmaz. `nearest_monster` en yakını seçer;
`select_target` `root+0x660` ve `ctx+0x50` alanlarına hedef ID yazıp okumayla
doğrular; `save_home`/`load_home`/`return_home` (`move_to`) ev noktasını
yönetir; `farm_cycles` her turda eve döner, en yakın canavarı seçer,
`cast_loop` ile ölene kadar vurur, eve döner. Canlı test: 33 canavar
listelendi, en yakın Lycan `0x11FEE` 6.1 birimden seçildi, 1 cast ile öldü
(`target_lost`), `home_ok=True`. Manuel 2 turda `0x11FEF` (5.02) ve `0xB774`
(12.16) birer cast ile öldü, MP 3027→2393, ev koordinatı sabit. `0xB772`
(3.44 birim) 1 cast, `0xB771` (11.07 birim) 2 cast (6.83 sn) ile öldü.
8 birim test; **5248 test OK**, manifest 1718/1718.

**Yürürken cast / animasyonsuz saldırı araştırması (27 Ara ~12:30-12:45).**
`cast_loop`'a `resume_move=True, resume_delay=1.0` eklendi: cast öncesi
karakter yürüyorsa (`moving=1` veya `state=2`) cast sonrası `resume_delay`
kadar beklenip aynı hedefe `0x827F80` hareket komutu yeniden gönderilir.
Canlı: hedef `0xD364` 31.76 birim; yürürken cast kabul edildi (`AL=1`),
gecikme 0 ile hemen hareket edince cast iptal oldu (MP 3027 kaldı, hedef
ölmedi); `resume_delay=1.0` ile MP 3027→2677 düştü, hareket aynı hedefe
(1550.81/536.45 → 1551.27/536.64, kalan 0.49) tamamlandı. Kullanıcı
gözlemi: yürürken animasyon deneniyor fakat oynamıyor. Doğrudan paket yolu:
`0x89D0E0` aynı 9 argümanla çağrıldı; bağlantı nesnesi `+0x140/+0x141`
normal cast'teki gibi değişti (paket gitti) fakat istemci MP/log
güncellemedi; `0x894BE0` içindeki ön çağrılar (0x7A5E80, 0x8CE980,
0x827F80, 0x916090, durum yazımları) olmadan sunucu yanıtı işlenmedi.
`0x827F80(1,0)` tek başına yürüyen karakteri durdurmadı. Doğrudan paket
yolunun sunucuda işlenip işlenmediği hedef `0xD364`'e 5 doğrudan çağrıyla
(0.6 sn arayla) sınandı: MP 3027 kaldı, hedef seçili kaldı (ölmedi) →
0x89D0E0 tek başına yeterli değil. Aynı hedef normal `cast_loop` ile 2
cast (31.39, 27.49 birim) sonucu 6.84 sn'de `target_lost` (öldü), MP
3027→2393, koordinat `1539.14/554.58` sabit. `root+0x1170` cast sırasında
`0x32EBA` iken hemen `0xFFFFFFFF` yapılınca cast tamamlanmadı (MP 3027
kaldı, hareket durdu); `0x1170/0x1178` action timer'ı tamamlanma için
gerekli. `resume_delay=0.5` yürürken cast: MP 3027→2677, hareket
`1526.87/545.59` noktasına tamamlandı. İki birim test eklendi;
**5240 test OK**, manifest 1715/1715.
