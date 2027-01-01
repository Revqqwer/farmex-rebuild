# Damon/Richard statik analizi — 21 Aralık 2026

> **Sonraki bulgu (1 Ocak 2027):**
> - `0x4e9394` paket dağıtıcısı değil, oyunun **giden** paketlerini inceleyen kancadır; gelen paketleri `0x4DDEA4` işler.
> - Kök ve işlev adreslerinin yazıcısı bulunamadı diyen bölümler belgenin sonundaki profil yapısı bölümüyle geçersizdir: yazan `0x504744` / `0x4ea91c`.
> - 26 baytlık uzak çağrı (`0x4655b0`) botun kendi oyununa paket göndermez; yalnızca diğer oyun süreçlerinde çıkış kodu
>   çalıştırır (`0x46e52c`, `0x46e998`). Kendi oyununa gönderim aynı süreç içinde `0x465694` üzerinden yapılır.
> - `0x408bf8`, `0x40856c`, `0x40a155` gibi Salvatore adresleri Damon'daki aynı sayılı adreslerle ilgisizdir.

Kapsam: Çözülmüş `Damon.bin` (düz metni `Richard.bin` ile birebir aynı,
SHA-256 `98ea19c1…d71fe`) üzerinde çevrimdışı statik analiz. PE32,
imagebase `0x400000`, giriş RVA `0x2590`, 7 bölüm. Adresler VA'dır
(tercih edilen taban). Eski Damon çözümlemesiyle (20 Aralık bağlantı
raporu) karşılaştırma kullanım kalıplarına göredir.

## 1. İlgili importlar (özet)

- KERNEL32: `OpenProcess`, `ReadProcessMemory`, `WriteProcessMemory`,
  `VirtualAllocEx`, `VirtualFreeEx`, `VirtualProtect`,
  `FlushInstructionCache`, `CreateRemoteThread`,
  `CreateToolhelp32Snapshot`, `Process32First`, `Process32Next`,
  `GetProcAddress`, `LoadLibraryA`, `FindWindow` ailesi USER32'de.
- WS2_32 tam soket kümesi, ADVAPI32 servis API'leri, IPHLPAPI
  `GetAdaptersInfo`.
- Exportlar arasında Delphi form sembolleri var (`_frmMain`,
  `_frmBlackList`, `_frmCaptcha`, `_frmCoordList`, `_frmDCWindow`,
  `_frmMiningRoutes`, `_frmNoticeNickList`, `_frmPMList`,
  `_frmReturnRoutes`, `_frmSupplyRoutes`).

## 2. Süreç bulma / açma

- İşlev `0x45ca20`: `CreateToolhelp32Snapshot(2, 0)` (`TH32CS_SNAPPROCESS`)
  çağrısı `0x45cadd`; `PROCESSENTRY32.dwSize=0x128` (`0x45cb27`),
  `Process32First` çağrısı `0x45cb3e`.
- Eşleşmede `OpenProcess(0x1FFFFF, FALSE, pid)` — `PROCESS_ALL_ACCESS`,
  çağrı `0x45cbd8`. İkinci bir bağlanma kümesi de var
  (`0x46e34c` snapshot, `0x46e925` OpenProcess, pencere yoluyla
  `FindWindowA`/`GetWindowThreadProcessId` çağrıları `0x46e8fb` civarı).

## 3. Bellek okuma sarmalayıcıları

- `0x45ea88`: DWORD `ReadProcessMemory` sarmalayıcısı
  (`RPM(handle, addr, &out, 4, NULL)`); 16 çağrı noktası var
  (bağlanma zincirleri `0x45cd11…` ve `0x46e74b…`).
- `0x45eaa8`: BYTE `ReadProcessMemory` sarmalayıcısı (1 bayt).
- `0x461274`: değişken uzunluklu okuma sarmalayıcısı; `len+2` bayt
  arabellek ayırır, `ReadProcessMemory(handle, addr, buf, len+1, NULL)`
  çağırır ve C dizesi döndürür (bağlanma kümelerinde `[0x55e974]`
  adresinden 255 baytlık okuma için kullanılır).
- Yerel (aynı süreç) okuma yardımcıları da var: önce
  `VirtualProtect(addr, size, 0x40, &old)` sonra doğrudan bellek
  okuması yapan işlevler `0x45eac8` (bayt) ve `0x45eb30` (DWORD).
  Damon oyun süreci içinde çalıştığı için oyun verisinin çoğu bu
  yolla okunur.
- Kök/offset zinciri örneği (`0x4073f4`): `[0x55e5e4]` kökünden
  DWORD okunur, Sonuca `[0x55e740]`/`[0x55e744]` offsetleri eklenerek
  zincir sürdürülür.

## 4. Global eşlemesi (eski → yeni)

Kullanım kalıplarıyla doğrulanan karşılıklar (.data kayması +0xA768):

| Eski Damon | Yeni Damon | Kanıt |
|---:|---:|---|
| `0x553e7c` kök | `0x55e5e4` | RPM çağrısına ilk argüman olarak itiliyor (`0x45cd05`) |
| `0x553e84` oyun bağlamı | `0x55e5ec` | uzak çağrı stub'ında ve yerel yardımcıda bağlam tabanı |
| `0x553e90` oyun işlevi | `0x55e5f8` | stub'da çağrılan işlev işaretçisi kaynağı |
| `0x553fec` offset | `0x55e754` | kök okuması sonucuna ekleniyor (`0x45cd2b`) |
| `0x553fe8` offset | `0x55e750` | bitişik global (aynı kalıp) |

Bağlam/işlev globallerinin **yazıcıları** (atama zinciri) bu turda
izole edilemedi; görülen erişimler okuma yönlüdür.

## 5. Uzak çağrı (remote call) yolu

- Ham çalıştırıcı `0x465534`: `VirtualAllocEx(h, NULL, size, 0x1000, 0x40)`
  → `WriteProcessMemory` → `CreateRemoteThread` → `WaitForSingleObject(-1)`
  → `CloseHandle` → `VirtualFreeEx(..., 0x8000)`.
- Kurucu `0x4655b0`: 26 baytlık stub şablonunu `0x52b69c` adresinden
  yığın kopyasına alır, veri tamponunu önce uzaktan ayırılmış belleğe
  yazar, sonra şablonu yamalar ve ham çalıştırıcıyı çağırır.
  Yama ofsetleri: `+3` bağlam değeri (`[0x55e5ec]` içeriği),
  `+8` uzunluk, `+13` uzak tampon adresi, `+18` işlev değeri
  (`[0x55e5f8]` içeriği). Şablon düzeni eskiyle aynıdır:
  `pushal; mov ecx,[ctx]; push len; push buf; mov edi,fn; call edi; popal; ret`.
  Aynı şablonun ikinci bir kopyası `0x52b6b6` adresinde de var.
- Kurucu yalnızca iki noktadan çağrılıyor: `0x46e7f3` ve `0x46eae7`
  (ikinci bağlanma/paket kümesi). `PacketSystem::SendPacketInfo`
  RTTI dizeleri de mevcuttur; uzak çağrı yolu paket gönderimiyle
  ilişkili görünmektedir (doğrudan kanıt sonraki turda).

## 6. Paket/bağlanma kümeleri ve global yazıcı araması

- Uzak çağrı kurucusunun iki çağrı noktası da bağlanma işlevlerinin
  içinde: `0x46e52c` (süreç tarama yolu) ve `0x46e998` (pencere listesi
  yolu). İkisinde de önce bağlam globali üzerinden RPM ile bayt
  denetimi (`[0x55e5ec]` RPM adresi olarak okunur, `+0x55e960` offsetli
  bayt `1` olmalı) ve iki alanı sıfır denetimi yapılır; koşul sağlanırsa
  kurucu `0x4655b0`, 1 baytlık yerel arabellek (bir ayar baytı kopyası)
  ile çağrılır. Yani kurucunun bu kullanımları paket gönderimi değil,
  bayt yazdıran tek baytlık uzak çağrılardır.
- İşlev globalinin kullanımı `0x4e91fb` çevresinde de doğrulandı:
  DWORD okumasıyla karşılaştırılan değer `[0x55e5f8]+0x3D` adresidir.
- Yazıcı araması (negatif sonuç): `0x55e5ec`/`0x55e5f8` için Damon ve
  Salvatore içinde doğrudan store opcode kalıpları, global bölgeye
  anlık yükleme/`lea` kalıpları ve Damon global RVA sabitleri
  (`0x15e5e4`, `0x15e5ec`, `0x15e5f8`, `0x15e754`) bulunamadı.
  Globaller .data BSS bölgesindedir (dosyada ilk değerleri sıfırdır).
  Atama, hesaplanmış adresleme ya da enjektör tarafından toplu yazma
  yoluyla yapılıyor olmalı; kesin zincir açık kaldı.
- Salvatore manuel-map işlevi `0x40a818` çözümlendi: argümanlar
  (çözülmüş PE arabelleği, hedef PID); `OpenProcess(0x1FFFFF)` →
  `VirtualAllocEx(SizeOfImage, 0x3000, 0x40)` → başlık ve bölüm
  yazmaları → 24 baytlık bağlam (görüntü tabanı, NT başlığı, import
  dizini, reloc dizini, çözümlenmiş `LoadLibraryA`/`GetProcAddress`)
  ve 432 baytlık stub (`0x40a660` kaynağı) yazımı →
  `CreateRemoteThread` → `WaitForSingleObject(-1)`. Salvatore'un
  dört `WriteProcessMemory` noktası yalnızca bu akıştadır; Damon
  globallerine Salvatore tarafından ek yazma yoktur.
- Damon içinde taban+offset store kalıpları (`[reg+0x5e4/0x5ec/0x5f8]`)
  tarandı: bulunan 11 aday, `0x4f1a6d` ve `0x4f93de` örneklerinde
  görüldüğü gibi uzak nesne alanlarına yazmalardır, bu globallerle
  ilgili değildir. Düşük adresli disp örnekleri (`0x40a652`,
  `0x42dceb`) de VCL sanal çağrı yüklemeleridir.
- `add [addr], reg/imm` ve `xchg [addr], reg` store kalıpları ile
  global bölgeye `lea` kalıpları da tarandı: sonuç yok.
- Damon giriş noktası (`0x402590`) standart C++Builder DLL girişidir;
  süreç ekleme dalı başlatma yardımcılarını (`0x50c18c`, `0x50b358`,
  `0x50ef42`, `0x50b444`) çağırır. Bunlar CRT başlatma yapıştırıcısıdır
  (küçük `mov [reg], değer` atamaları ve kayıt yardımcıları).
  Damon'un kendi işlev işaretçi tabloları `.data` içinde
  `0x52f010`/`0x52f058` (16'şar kayıt, `0x46axxx`–`0x46cxxx`
  kümesi) adreslerinde bulundu.
- Bölüm-ofseti sabitleriyle yazma da arandı: Damon ve Salvatore
  içinde `0x4e5e4`/`0x4e5ec`/`0x4e5f8` (bölüm içi ofsetler) ve
  `0x15e5e4`/`0x15e5ec`/`0x15e5f8` (RVA'lar) değerleri hiç geçmiyor.
  Tüm doğrudan/hesaplanmış yazıcı formları elendikten sonra atama
  zinciri, bulunan kanıtlarla hâlâ izole edilemedi.

## 7. Damon lisans protokolü ve pcap tip `0x02` fazı

- Genel mühürleyici `0x5002e0`: AES-GCM ile frame kurar
  (`AA55 | obfLen | tip(1) | seq(u16) | nonce(12) | ctLen(u16) |
  ciphertext | tag(16) | 55AA`, toplam `37+ctLen`); anahtar ve AAD
  argümanlardan gelir, nonce rastgele üretilir (`0x4c64f4`).
  Çağrı tipleri: `2` (`0x501311`), `6` (`0x5013d1`), `0x10` (`0x50166f`);
  ortak sıra sayacı globali `[0x5631e0]` her çağrıda artar.
- Damon'un kendi girişi tip `1` frame kullanır (RSA-OAEP, 265B):
  önce 32B anahtar ve 16B AAD rastgele arabellekleri
  (`0x5631ae`/`0x5631ce`) üretilir; düz metin bu arabelleklerin
  kopyalarıyla başlar, ardından bayt ve uzunluk-önekli dize alanları
  eklenir; şifreleme `0x4c6260` ile yapılır.
- Tip `1` kurucusu `0x500684` işlevidir. Düz metin düzeni (kanıtlı):
  `[32B anahtar][16B AAD][bayt @0x55e5ae][bayt @0x562d1c]`, ardından
  `[u8 uzunluk + dize]` alanları: global dize değişkenleri
  `[0x562d14]` ve `[0x562d18]`, sonra yerel dizeler
  `[ebp-4]`, `[ebp-8]`, `[ebp-0xc]`, `[ebp-0x10]`. Yerel dizelerden
  ikisi başlıkta havuzlanmış `"Undefined"` sabitleriyle ilklenir;
  dize havuzunda ayrıca `"Default"`, `"PC"`, `"127.0.0.1"` değerleri
  bulunur.
- Alan kaynakları (bu tur): `[ebp-0xc]` yerel dizesi `0x500751`
  çağrısıyla doldurulur; bu yardımcı (`0x50002d`) yerelin IP adresini
  üretir: `gethostname` (256B arabellek) → `gethostbyname` →
  `inet_ntoa`; başarısızlıkta havuz sabiti `"127.0.0.1"` kullanılır.
  `[0x562d14]`/`[0x562d18]` yalnızca tip `1` kurucusu ve bir yazıcı
  temizleme işlevi (`0x4a18xx`) tarafından okunur; doğrudan yazımları
  (`A3` moffs) yoktur, yazıcıları dolaylı atama olmalıdır.
  `[0x55e5ae]` baytı 40 kez okunur (özellik bayrağı); yazıcısı
  `0x49ffeb` adresindeki `mov [0x55e5ae], al` akışıdır
  (`0x4a237c(0x55e5a4)` dönüşü), ardından değer `2` ise
  `[0x55e5b0]=0x10097f`, değer `1` ise `[0x55e5b0]=0x1009d4`
  seçim sabitleri yazılır.
- Referans sınıflandırması: kök global `0x55e5e4` 240 kez
  (232 `push [addr]`, 8 `mov reg,[addr]`) okunur; yazma kalıbı yoktur.
  Blok tabanı `0x55e5c0`'a doğrudan yüklemeler ve yakınında taban+offset
  yazımları da bulunamadı.
- Seçim sabiti `[0x55e5b0]` yalnızca yazılır (2 durum,
  `0x49fffd`/`0x4a0011`); dosya içinde okuması bulunamadı. Mod
  belirleyici `0x4a237c(0x55e5a4)` işlevi grafikten ve dosya
  yardımcılarından dize işleme ile bayrak üretir; tam anlambilimi
  (US/Steam ya da sürüm seçimi) bu turda kesinleşmedi.
- `0x55e5c0` blok tabanı 38 kez doğrudan yüklenir (çoğu okuma);
  blok içi alanlara taban+offset yazımları bulunamadı.
- Pcap'taki 112B tip `0x02` istemci frame'leri bu mühürleyicinin
  ürünüdür (düz metin 75B); 60B tip `0xc9` sunucu yanıtlarının
  ayrıştırması `0x50051c` açıcısı ve `0x5016a0` alıcısı üzerinden
  yapılır. Yani pcap, giriş sonrası Damon tarafı dönemsel akışı
  yakalamıştır; giriş frame'i (tip 1, 265B) yakalama dışında kalmıştır.
- Canlı tip-1 oturumu (21 Aralık gecesi): bayt alanları (mod=1,
  bayrak=1) ile giriş, frame tipi 101 ve 21 bayt yük ile yanıtlanır;
  aynı bağlantıda tip-2 heartbeat (alan yüklü) gönderildiğinde sunucu
  tip 120 ile 4463 bayt yük döndürür. Yük başlığı: `[u16 değişken]
  [u16 4167 sabit][u16 1 sabit]...`. Oturum kurulumu
  `damon_session.establish_session` ile doğrulanmıştır; bayrak 0 ve
  11+ değerlerinde bağlantı kapanır, 2+ değerlerinde tip 106 döner.
- Heartbeat yanıt yükü yapısı: 4463 bayt, entropi ~4,8 bit/bayt;
  212 adet ≥6 karakterli ASCII dizge (16 hex karakterli kayıtlar,
  önek baytlarıyla) ve 117 adet 19 baytlık NUL-ayrılmış parça.
  Başlık: `[u16 değişken][u16 ~4167][u16 1][u16 0]...`. Bütünlük
  verisi (istemci dosya hash'leri) olduğu tahmin ediliyor; içerik
  repoya alınmadı. Kayıt düzeni: `[0x10][16 hex][u16le değer][0x00]`
  (çoğunlukla); bazı kayıtlarda ek bayt bulunur.
- Tip `6` yükü zamanlayıcı değeridir: kurucu `0x5013e4`, ilk çağrıdaki
  FILETIME benzeri çifti taban alır ve geçen süreyi (1000'e bölünmüş)
  döndürür. Tip `0x10` yükü alan yazıcılarıyla kurulur (`0x5014d0`
  işlevi, bayt yazıcısı `0x4fff43` ile birden çok alan).
- Tip `0x10` düzeni: `[bayt @0x5132e0][bayt @0x5132e4][bayt @0x5132e8]
  [u8 uzunluk][dize @0x5132dc]`; ardından mühürlenir (çıkış arabelleği
  `0x56321b`, üst sınır 0x100). Bayt alanları global yapı alanlarıdır.
  Yazıcıları bulundu: `0x413d47` dalında `[0x5132e0]=2`,
  `[0x5132e4]=6`, `[0x5132e8]=0` yazılır. Dize `[0x5132dc]` aynı
  bölgede `0x45ffc8` ayar okuyucusuyla doldurulur (`0x413cc3` ataması);
  komşu bayt `[0x5132d8]` de `0x4602a8` ile ayarlanır.
- Salvatore pencere bekleme işlevi (`0x408bf8` gövdesi): 20 sn / 30 sn
  zaman aşımılı döngülerle KO penceresi ve alt kontrolleri arar;
  UI dizgeleri `Static`/`Button`/`start`/`Update Completed`/
  `Downloading` (0x77 ön ekli saklama) launcher durumunu doğrular.
  Akış sonunda dört pencere metni çıkarımı ve kendini yineleme
  dalı vardır. Alternatif dal (`0x40856c`) bir işlev işaretçisi
  hücresini VirtualProtect ile yamalar. Damon paket dağıtıcısı
  (`0x4e9394`) ilk bayta göre çok sayıda dala ayrılır; bir dal
  `Test` imzasını denetler. Salvatore'un KO kanca hedefi
  (`0x6bc410`) güncel istemci dosyasında sıkıştırılmış bölgededir. Bekleme iş parçacığı
  `0x408c34` girişinden başlatılır; başlatıcı iş parçacığı
  `0x40a24c` üzerinden dolaylı kurulur. İş parçacığı kontrol
  işlevi (`0x40a27c`) CRT tablosunda kayıtlıdır ve süreç ekleme
  dalında başlatmayı yapar. Damon giriş/init bölgesinde
  (`0x401000-0x40258a`) da global referansı yoktur; giriş standart
  CRT Boot/AppInit zinciridir. Salvatore'da UTF-16 form/sınıf adı
  yoktur; `[0x55e47c]` başvuruları salt okumadır. Form oluşturma
  çağrısına adres `lea`/`push` ile geçiliyor değildir. Damon formları
  birim başlatmasında (`0x4a1a00`) 11 kez `CreateForm` ile kurulur;
  form globalleri `0x55e150` çevresindedir ve başvuruları salt
  okumadır (yazma VCL içindedir). Salvatore'un dinamik yüklemeleri
  BCrypt içindir; MessageBox çözümü bulunamadı. Damon sınıf adı
  dizgesine işaretçi yoktur. `TfrmMain` yayın tablosundaki
  `FormShow` girdisi küçük bir saplama işlevine işaret eder;
  `FormCreate` girdileri özellik erişimcileridir.   Blok tabanı
  (`lea [0x55e5c0]` vb.) üzerinden alan yazımı da yoktur; .data ham
  alanında KO adres aralığında tablo değeri bulunamadı. CRT init
  aralığı (`0x401000-0x401ac2`) kod değil veridir; işlev tablolarındaki
  gövdelerde de yazıcı yoktur. Damon paket dağıtıcısı (`0x4e9394`)
  ilk bayta göre dallanır; hook trampolini (`0x4e92ec`) mod işlevine
  yönlendirir. Salvatore KO işlevini (`0x6bc410`) kendi kancasına
  yamalar (`0x40a155`). Paket `0x20` dalı durum değerine
  (`[0x55e5e4]+[0x55e75c]` zinciri, 0x20/0x21) göre iki dize alanını
  okur. Kanca kurucusu yalnızca pencere bekleme işlevinden çağrılır.
  Dağıtıcı dalları ilk bayta göre `0x33/0x48/0x4b/0x55/0x5b/0x72/
  0x68/0x31/0x86/0x97` tiplerini işler; kalanlar geçirilir.
  Salvatore bekleme iş parçacığı `0x408c34` girişinden
  `CreateThread` ile başlatılır (`0x40a26a`). Salvatore LoadLibraryA çağrıları genel
  RTL yardımcılarıdır; dinamik MessageBox çözümlemesi bulunamadı.
- Salvatore Damon eşleyicisi (`0x407d10`): tip 9/10 girişi ve SLV
  çözümü sonrası manuel eşlemeyi yapar; eşleme sonrası Damon
  globallerine yazma yoktur. Damon RVA formundaki sabitler
  (`0x15e5e4` vb.) Salvatore'da yoktur. Salvatore globalleri:
  `[0x4167d4]` AAD dizesi, `[0x4167d8]` tip baytı (9/10),
  `[0x4167dc]` AAD işaretçisi; pid/handle Stephan bağlamından gelir.
- Salvatore diyalog başlığındaki yol (`...\FarmexBot\Loader.exe`)
  ikilide dizge olarak yoktur ve Salvatore'da MessageBox importu
  bulunmaz; diyalog Delphi formu ya da dinamik çözümlemedir. Beklenen
  yola FarmexUS_ST_Loader.exe kopyası `Loader.exe` adıyla konuldu;
  canlı akışta etkisi sınanacak.
- Ayar bayrak yapısı `0x55e5a4` çevresindedir: mod seçimi (`0x49ffeb`)
  sonrası `0x4a20b0` yardımcısıyla Settings.ini `[SETTINGS]` anahtarları
  okunur (`MULTICLIENT`→`[0x55e5ac]`, `ONLYGAME`→`[0x55e5ad]`,
  `SAVECPU`→`[0x55e5a4]`); `[0x55e5c4]` ini yolu değişkenidir.
- Attach devamı (`0x45cd2b` sonrası): kök zincirinden iki dize RPM ile
  okunur ve sabit dize (`0x52a558`) ile karşılaştırılır; eşleşmede
  ilgili nesnenin sanal yöntemi çağrılır.
- Global yazıcıları için ek negatif aramalar: blok değeri
  (`[0x55e5c0]`) yüklemesi sonrası taban+offset yazımları yok; .data
  işlev tablolarındaki 41 işlevin ilk 0x400 baytında global
  referansı yok. Eski offset yuvalarının kaydırılmış karşılıklarındaki
  değerler dizge sabitleridir, offset değildir. Global adreslerinin
  anlık yükleme (`mov reg,imm`) ve `lea` kalıpları da yok; tek
  bulunan store kalıpları mod sabitleridir (`0x49fffd`/`0x4a0011`).
  Yapı işaretçisi üzerinden yazım adayları da Damon'un VCL nesne
  alanları çıktı; Salvatore'da Damon RVA sabitleri yoktur.
  Attach çağrıcıları yalnızca sanal yöntem sarmalayıcılarıdır
  (`0x45cf02`/`0x45cf14`); kök ataması içlerinde yoktur.
  Sarmalayıcılar aslında `TfrmDCWindow` form olay işleyicileridir
  (`FormShow`/`Button1Click` RTTI tablosu `0x52aa06` çevresi).
- Sürüm yardımcısı `0x45ed64`: exe dosya sürümünü `a.b.c.d` dizgesi
  olarak döndürür; çağrı noktaları (`0x473a07`/`0x473a2d`) iki dosyanın
  sürümlerini karşılaştırıp dal seçer. Dalların devamı dize işleme
  yapar; bu bölgede kök global referansı yoktur. Karşılaştırılan iki
  yol global dizelerden kurulur; sonek `\FarmexUS_ST_Loader.exe`
  sabitidir. Damon ana girişi (`0x4a1b90`) sürüm karşılaştırması
  başarısızsa `Please restart the game!` iletisi gösterir; ayar
  anahtarları arasında `SETTINGS/LOADERPATH` da vardır. Sürüm
  eşleşmezse başlatma iş parçacığı (`0x425064`) karakter zincirini
  yoklayıp kayıt yapar; ileti `MessageBoxA` ile gösterilir. Hazırlık
  denetimi kendi `Knight OnLine Client` penceresini arar. Salvatore
  pencere bekleme işlevine dışarıdan işaretçi başvurusu yoktur.
  Mod-2 dalı MAC adresi toplar (`Iphlpapi.dll!GetAdaptersInfo`,
  sonuç `[0x55e500]` içinde saklanır); devamında 6 baytlık MAC küçük
  bir yapıya yazılır (`0x475144`); yapı arabelleği `[0x55e508]`
  yığınından ayrılır ve geri yazımı yoktur. Profil RVA sabitleri
  Damon ikilisinde yoktur; kök çalışma zamanında türetilir.
  Başlatma iş parçacığı geri çağrıları ve `GetForegroundWindow`
  çözümlemesi dışında kök yazıcısı içermez. Mod seçimi işlev
  işaretçileri de belirler (`0x4e9318`: mod 1/2 için farklı
  girişler ve `[0x55e5fc]`/`[0x55e600]` değerleri). Mod işlevleri
  (`0x4e91e0`/`0x4e9264`) sihirli dword karşılaştırmalı paket
  işleyicileridir; trampolin (`0x4e92ec`) orijinal işleve döner.
  Ayar okuyucu `0x4d956c` PROXY bölümünü okur.   CRT aralıkları çoğunlukla
  IAT atlama tablolarıdır; Damon birim başlatması (`0x473e89`)
  dize globallerini sabitlerden atar. CRT tablosundaki uygulama
  işlevlerinde de global yazıcısı yoktur.
- Salvatore Damon eşleyicisinin üç çağrı noktası vardır; tip/seçim
  bir ayar bayrağından gelir (9=Damon, 10=Richard), hedef pid ve
  handle Stephan bağlamından ya da Salvatore globallerinden geçer.
  Başlatma iş parçacığı dalları ayar bayraklarını okur
  (`MAC/ENABLED` anahtarı dahil); yardımcıların bir kısmı modül ve
  API dinamik yüklemesi yapar.
- Salvatore diyalog yolu ikilide ASCII/UTF-16 olarak yoktur; Salvatore
  yol türetmeyi `GetModuleFileNameA(NULL)` ve komut satırı üzerinden
  yapar (`0x4099e4`, `0x40d7df` çevresi). Tam kurulum çözümlenmedi.
- Kök/bağlam/işlev ve dize globalleri .data BSS bölgesindedir (dosya
  ham alanında karşılıkları yoktur); ilk değerleri sıfırdır.
- Karşılaştırılan iki yol global dizelerden (`[0x55e5c8]`,
  `[0x55e5b8]`) kurulur. Salvatore bekleme akışı sonunda dört pencere
  metni çıkarımı ve kendini yineleme dalı vardır. Damon başlatma
  tablosundaki 41 işlevin tam gövdeleri STL/dize yardımcılarıdır;
  yazıcı bulunamadı. Salvatore'da TForm kurucusu doğrudan çağrılmaz;
  diyalog formu içsel ya da dinamik çözümlemeyle oluşur.
- Stephan KO'yu komut satırsız açar: `CreateProcessA` çağrısı
  (`0x40f43d`, sarmalayıcı `0x40f3a4`) lpApplicationName=ctx+0x24
  (exe yolu), lpCommandLine=NULL, dwCreationFlags=0 kullanır.
  Doğrudan açışta NullParam diyalogu normal davranıştır.

## 8. Canlı enjeksiyon bulguları (21 Aralık akşamı)

- Kendi `manual_map.py` enjektörümüz (Salvatore stub'ı yeniden
  kullanıldı) iki sistem DLL'sini ve askıda başlatılan KO sürecine
  Salvatore ile Damon görüntülerini sorunsuz eşledi; süreçler ayakta
  kaldı, ana KO oturumuna dokunulmadı.
- Çalışan KO'ya harici bellek işlemleri (tahsis dahil) yöneticiyle
  bile reddediliyor; askıda başlatılan örneğe resume sonrası da
  harici okuma yapılamıyor (koruma devreye giriyor). Bu, orijinal
  tasarımın neden süreç içi okumaya dayandığını doğrular.
- Damon tek başına eşlendiğinde ilk saniyelerde görünür pencere
  oluşmadı; tam akış Salvatore üzerinden (tip 9/10 oturumu + Damon
  çözme/eşleme) sürmelidir.
- Salvatore askıdaki ikinci KO örneğine eşlenip resume edildiğinde
  süreç 30 saniye ayakta kaldı ancak pencere oluşmadı ve lisans
  sunucusuna TCP bağlantısı görülmedi; ikinci örnek muhtemelen tekil
  örnek kilidine takılıyor (ana KO çalışırken). Tam akış gözlemi için
  ana oyun kapatılmış tek örnek gerekir.
- Orijinal akış gözlemi (21 Aralık gecesi, salt gözlem): loader
  açıldı, KO ~12 sn sonra doğdu; Damon formları (`TfrmMain`,
  `TfrmCoordList`, `TfrmMiningRoutes`, `TfrmReturnRoutes`,
  `TfrmSupplyRoutes`, `TfrmDCWindow`, `TfrmNoticeNickList`,
  `TfrmPMList`, `TfrmBlackList`, `TfrmCaptcha`) KO süreci içinde
  ~63 sn sonra hazırdı. KO, loader'ın doğrudan çocuğu olmayan bir
  ara sürecin altında doğdu.
- Son canlı test (tek örnek, kapanış sonrası): resume-sonrası
  enjeksiyonda KO pencereleri oluştu, NullParam diyalogu kapatıldıktan
  sonra pencereler kayboldu ve lisans bağlantısı oluşmadı; Salvatore
  diyalogu bu koşuda görülmedi. Lisans süresi dolduğu için tam akış
  doğrulaması süre yenilemesi sonrasına bırakıldı.
- Zamanlama bulguları (tek örnek, canlı): askıda eşleme KO pencere
  oluşumunu engelliyor; resume sonrası 2. saniyede eşleme sağlıklı
  (pencereler oluşuyor, Salvatore Loader.exe yolu başlıklı diyalog
  gösteriyor, Damon sessiz kalıyor). Doğum anında normal açış +
  anında eşleme tahsisi geçti ancak pencereler yine oluşmadı.
  Salvatore diyalog başlığındaki Loader.exe yolu ikilide dizge olarak
  yok; çalışma zamanında Stephan bağlamından geliyor olmalıdır.
- Launcher çocuğuna erken enjeksiyon denemeleri: launcher GUI
  etkileşimi (başlat düğmesi) olmadan KO çocuğu doğmadı; izleyici
  betiği arka planda başlatılamadı (UAC onayı beklenirken zaman aşımı).
  Koordinasyon gereken adım: kullanıcı ekran başında hazır olduğunda
  izleyici yükseltilerek başlatılır, kullanıcı aynı anda launcher'dan
  oyunu başlatır.
- İzleyici koşusunda KO çocuğu 0,3s içinde yakalandı ancak
  VirtualAllocEx yine erişim reddi verdi (koruma doğumda devrede).
  Stephan'ın gerçek dizisi çözümlendi: `CreateProcessA` çağrısı
  (`0x40f43d`) dwCreationFlags=0 ile normal açar; ardından manuel
  eşleme (`0x412a46` OpenProcess, `0x412a60` VirtualAllocEx) yapılır.
  Askıda açma Stephan'da yok; bizim askıdaki başarımız ve normal
  açıştaki yarış penceresi farklı yollardır.
- Tek örnekte resume-sonrası (2s) enjeksiyonunda KO pencereleri normal
  oluştu ve Salvatore, başlığı beklenen Loader.exe yolu olan bir
  diyalog gösterdi; diyalog kapatıldıktan sonra da lisans bağlantısı
  oluşmadı. KO'nun kendisi launcher bileti olmadan
  `Please execute Knight Online via the Launcher!-(NullParam)`
  diyalogunda bekliyor. Enjeksiyon zamanlaması: askıda eşleme,
  thread başlangıç kilidi nedeniyle KO pencere oluşumunu engelliyor;
  resume sonrası 2s enjeksiyonu sağlıklı akış veriyor.
- Canlı koşu (22 Ara, resume_first + pid yaması): pid yaması
  (`[0x417844]`) başarıyla yazıldı; KO pencereleri oluştu ve
  NullParam diyaloğu göründü, ancak ~10 sn'de KO penceresiz ölüme
  gitti; Salvatore diyaloğu ve TCP oluşmadı. 2 sn gecikme,
  Salvatore'un bilet/kanca yaması için geç kalıyor olabilir.
- Canlı koşu (22 Ara, **birth modu**): normal açılışta anında
  eşleme tahsisi geçti ancak KO pencereleri hiç oluşmadı
  (tüm gözlemlerde 0 pencere / 0 bölge) — doğum anında eşleme
  KO açılışını kilitliyor (loader-lock ölü kilidiyle uyumlu;
  belgelenmiş önceki bulguyla aynı). Sonraki deneme: 0,5 sn
  gecikmeli resume_first ("tatlı nokta") + çıkış kodu kaydı.
  Aynı oturumda orijinal FarmexBot akışı ile açılan KO'da tüm
  Damon formlarının (`TfrmMain` karakter adıyla) hazır olduğu
  pencere sayımıyla doğrulandı.
- Salvatore kimliğini `Settings.ini` dosyasından okur:
  dizge havuzunda `Settings.ini` + `BOT`/`ID` ve `BOT`/`PW` çiftleri
  vardır; okuma `GetPrivateProfileStringA` çağrısı (`0x403f60`)
  içeren profil sarmalayıcısı üzerinden yapılır. Canlı akış
  denemesinde Settings.ini'nin bulunabilir olması gerekir
  (çalısma dizini ya da KO dizinine geçici kopya).
- Stephan tarafında paylaşılan bellek API'si (Create/OpenFileMapping,
  MapViewOfFile) kullanılmaz; manuel eşleme `0x412a00` işleviyle aynı
  24 bayt bağlam düzenindedir. Salvatore'un Loader.exe başlıklı
  diyalogu ikilide dizge olarak yoktur; çalışma zamanında üretilir.
  Salvatore ayrıca KO penceresini `FindWindow` ile bekler
  (`0x408ce4` çevresi, 20 sn zaman aşımı).

## 9. Açık kalanlar

- Bağlam/işlev globallerinin (`0x55e5ec`/`0x55e5f8`) atama zinciri
  (yukarıdaki negatif arama sonuçlarıyla daraltıldı).
- Tip `1` giriş düz metnindeki dize alanlarının tam anlambilimi.

## 10. KO başlatma / "launcher" bileti mekanizması (22 Ara 2026)

Canlı gözlemler (orijinal akışta çalışan KO):

- Launcher'ın açtığı KO'nun **komut satırı boştur** (bilet argümanla
  gelmez): `Win32_Process.CommandLine = ""`. Yani KO, "launcher'dan
  başlatıldım" kontrolünü argümandan değil, başka bir kanaldan
  alıyor.
- Oyun klasöründe **resmi launcher** vardır: `C:\NTTGame\
  KnightOnlineEn\Launcher.exe` (5.323.832 bayt). Bu dosya, bellek
  imajından carve edilen `pe_0x7b3ebc1_base0x400000_5357568.bin`
  ile aynı programdır: PDB yolu
  `D:\Work\Launcher\Launcher_vc2022\Release_USA\Launcher2_USA.pdb`,
  5 bölüm (`.text/.rdata/.data/.fptable/.rsrc`), giriş RVA
  `0x20b9d1`.
- Loader (Farmex) kendi `.rsrc` bölümünde (7 MB) bu resmi
  launcher'ı gömülü taşır; loader bellek imajındaki carve
  Launcher2_USA'yı gösterir. Yani **bot, resmi launcher'ı kullanarak
  oyunu başlatır** (botun işi lisans/enjeksiyon, oyunu başlatma
  launcher'ın işidir).
- Launcher'da bulunan ana dizgeler: `launcher.exe`, `launcher2.exe`,
  `PackingManager.exe`, `knightonline.exe`, `\Server.Ini`,
  `\TServer.Ini`, **`"%s AUTO UPGRADE"`** (format dizesi).
- "AUTO UPGRADE" başlığı kurulumu: launcher `sprintf(buf,
  "%s AUTO UPGRADE", <nesne alanı +0xbbc>)` çağrısıyla pencere
  başlığı üretir (`0x41c688` civarı, format dizesi VA `0x6beb50`).
  KO bu pencereyi arar; yoksa "Please execute Knight Online via the
  Launcher!-(NullParam)" diyaloğunu gösterir. Salvatore de aynı
  pencereyi bekler (obfuscated " Auto UPGRADE", `0x413215`).
- **Enjeksiyon penceresi çözüldü:** launcher KO'yu
  `CreateProcess(..., dwCreationFlags = 0x40 = CREATE_SUSPENDED, ...)`
  ile başlatır (`0x41a0f3` civarı: `push 0; push 0x40; push
  <cmdline>`). Yani koruma devreye girmeden önce askıda bekletilen
  KO'ya enjeksiyon yapılabilir — botun tasarımı budur. Kendi
  doğrudan açılışımızda (biz `CREATE_SUSPENDED` kullanmadan
  açtığımızda) koruma erken devreye girdiği için
  "harici bellek işlemleri reddediliyor" bulgusu beklenen sonuçtur.

Bu, canlı testte gözlenen üç koşunun açıklamasıdır:
`resume_first` (2 sn) ve `resume_first` (0,5 sn) koşularında KO
kendi kendine başlatıldığı için "AUTO UPGRADE" penceresi yoktu ve
KO NullParam ile kapandı; `birth` koşusunda ise doğum anında
eşleme yapıldığı için KO hiç pencere açamadı.

## 11. Canlı gözlem: lisans oturumu KO süreci içindedir

Orijinal akışta çalışan KO sürecinin (pid 40904) TCP bağlantıları:

```
192.168.1.2:64134  185.106.209.68:19000   ESTABLISHED   (lisans sunucusu)
192.168.1.2:63786  185.157.40.39:15001   ESTABLISHED   (oyun sunucusu)
```

Lisans sunucusu bağlantısı **KO sürecine aittir** → Damon, KO
içinde çalışırken lisans oturumunu kendisi açıyor. Kendi
`damon_session.py` ile dışarıdan kurulan oturum da (durum 12,
tip-101/120) sunucu tarafından aynı şekilde kabul edildiğinden,
lisans zincirini KO içine taşımak protokol açısından zorunlu
değildir; yeniden yapımda oturum kendi sürecimizde açılabilir.

## 13. Koruma kuralı ve "atas" yaklaşımı (22 Ara 2026)

### 13.1 Ölçülen koruma davranışı

KO süreci (XIGNCODE korumalı) dışarıdan **bellek yazmaya kapalıdır**:

| Denenen çağıran | Sonuç |
|---|---|
| 64-bit Python, geçici klasör | `VirtualAllocEx` → ERROR_ACCESS_DENIED |
| 32-bit Go aracı, geçici klasör | ERROR_ACCESS_DENIED |
| 32-bit Go aracı, **oyun klasörü** (`Launcher2.exe`, `farmexbot.exe`) | ERROR_ACCESS_DENIED |
| 32-bit Go aracı, **KO'nun atası** (KO'yu kendisi başlattı) | **BAŞARILI** |

→ Koruma yola değil, **çağıranın hedefin ata zincirinde olmasına**
bağlıdır (XIGNCODE sürücüsü imza/iliski denetimi). `OpenProcess`
başarılıdır; yalnızca bellek yazma/okuma engellenir (daha önce
görülen "askıda bile reddediliyor" bulgusu bu kuralın sonucudur).

### 13.2 Orijinal akışın yapısı

Canlı zincir (200 ms pencre izleyiciyle ölçüldü):

```
FarmexUS_ST_Loader.exe            (bot arayüzü, lisans girişi)
  └─ Launcher.exe                 (resmi launcher, oyun klasöründe)
       └─ xldr_KnightOnline_NA_loader_win32.exe   (XIGNCODE)
            └─ xldr_KnightOnline_NA.exe
                 └─ KnightOnLine.exe   ← KO (asıl atayı xldr)
                      └─ xxd-0.xem
```

KO'nun atası `xldr_KnightOnline_NA.exe`'dir; bot ise **büyükbaba**
düzeyindedir. Bot'un KO'ya yazabilmesi, korumanın ata zincirinin
tamamına izin verdiğini gösterir.

### 13.3 Yeniden yapım için sonuç

Kendi enjektörümüz **KO'yu kendisi başlatırsa** (atas = biz) koruma
sorunu ortadan kalkar; kalan tek engel KO'nun "launcher'dan başlatıldım"
kontrolüdür ("Please execute Knight Online via the Launcher!-(NullParam)").
Resmi launcher KO'yu başlatırken bu kontrolü da sağlar. İki yol:

1. **Resmi launcher'ı kendimiz başlatmak** → KO onun çocuğu olur →
   lisans bileti/resmi başlatma akışı aynen korunur, biz de KO'nun
   atası zincirinde (büyükbaba) olduğumuz için yazma iznimiz olur.
2. **Bilet protokolünü kopyalamak** (" AUTO UPGRADE" penceresi ve
   onun yanıtı) — statik olarak pencerenin başlığı bulundu
   (`%s AUTO UPGRADE`, sınıf `#32770`, tam başlık `" AUTO UPGRADE"`)
   ama sahte pencere KO'yu tatmin etmedi; KO'nun pencereden bir
   yanıt beklediği (protokol) çözülmedi.

### 13.4 Şimdiye kadar çözülen statik bulgular (özet)

- KO başlatma: `CREATE_SUSPENDED` (0x40) kullanılıyor → enjeksiyon
  koruma başlamadan yapılabilir.
- Botun `Stephan → Salvatore → Damon` zinciri ve `Damon` profil
  yapısı (§12) çözüldü.
- Damon'un global yazıcıları = `0x504744` (mod 1) / `0x4ea91c`
  (mod 2) doldurucuları; anahtar tabloları çıkarıldı.

Önceki negatif sonuçların nedeni bulundu: kök/bağlam/işlev
globalleri **ayrı ayrı yazılmıyor**; `0x55e5a4` tabanlı tek bir
profil yapısının alanlarıdır ve yazıcılar, yapının adresini argüman
alan doldurucu işlevlerdir. Tüm doğrudan/hesaplanmış store, `lea`,
anlık adres ve RVA sabiti aramalarının boş çıkması bu yüzden
tutarlıdır (bu turda bayt taramasıyla yeniden doğrulandı: kök VA'sı
Damon dosyasında yalnızca 232 `push [addr]` + 8 `mov reg,[addr]`
olarak geçer).

### 15. TAM MİMARİ DOĞRULANDI (22 Aralık 2026)

### 15.1 Resmi launcher'ın gizli "start" butonu

Resmi launcher (`Launcher.exe`, PDB `Launcher2_USA`) aslında bir GUI'dir.
Açılışta sınıf `#32770`, başlık **`" AUTO UPGRADE"`** olan bir pencere
açılır; içinde düğmeler: `start` (id=1000), `link`, `Option`, `Exit`,
`HanGameLink`, `MgameLink` ve statik metin
*"Checking version and preparing to launch game."*.

- **Sürüm kontrolü bu ortamda hiç tamamlanmıyor** → `start` düğmesi
  **devre dışı** kalıyor → launcher tek başına oyunu başlatmıyor.
- Bot, bu akışı kendi içinden sürüyor. Bizim ölçümümüz: launcher'a
  **dışarıdan yazılabilir** (dışarıdan `EnableWindow` çağrısı
  reddediliyor, ama launcher'ın *içine* enjekte edilen kod
  `EnableWindow(btn, TRUE)` + `SendMessageW(btn, BM_CLICK)` çağrılarını
  başarıyla yapıyor) → launcher oyunu başlatıyor.

Ölçülen sonuç: butona tıklama sonrası **KO doğdu** (pid 44424).

### 15.2 Koruma kuralı: ata zinciri

| Çağıran | İlişki | Yazma |
|---|---|---|
| Yabancı süreç | — | ❌ ACCESS_DENIED |
| KO'nun **atası** (KO'yu kendimiz başlattık) | çocuk | ✅ |
| KO'nun **büyükbabası** (atası bizim başlattığımız launcher) | torun | ✅ |
| KO (atası bizim başlatmadığımız launcher) | uzak | ❌ |

→ Koruma, **hedefin ata zincirindeki süreçlere** izin veriyor. Orijinal
bot bu yüzden çalışıyor: Loader → Launcher → xldr → KO zincirinde
bot, KO'nun büyükbabasıdır.

### 15.3 Yeniden yapımın mimarisi (bire bir davranış)

```
bizim bot surecimiz (yonetici)
  ├─ 1) lisans oturumu (type 1 + tip-2 heartbeat) → tip-120 profil haritasi
  ├─ 2) resmi Launcher.exe'yi BASLATIR (bizim cocugumuz)
  ├─ 3) launcher'in icine 47 baytlik shellcode enjekte eder:
  │        EnableWindow(start_btn, TRUE); SendMessageW(start_btn, BM_CLICK)
  │      → launcher KO'yu dogru biletle baslatir (KO, launcher'in cocugu)
  ├─ 4) KO dogunca: biz buyukbaba olarak KO'ya tam erisimimiz var
  │        (OpenProcess/RPM/WPM/CreateRemoteThread → hepsi serbest)
  │      → kendi bot kodumuzu KO'ya eklersek (ya da disaridan calisirsak)
  └─ 5) profil offset'leri ile HP/MP/koordinat okuma + oyun ici cagri
```

Bu, botun "bağlantı davranışını bire bir kendi kodumuzla" amacına
ulaşır: lisans protokolü, enjeksiyon zinciri ve oyun içi çağrı yolu
tamamen bizim kodumuzda olur; resmi launcher yalnızca **oyunu
doğru şekilde başlatmak** için kullanılır (bot da onu kullanıyor).

### 15.4 Uygulanan yardımcılar (repo)

- `ko_bridge.py`: forwarder çözümüyle 32-bit API adresleri, PIC
  shellcode üretimi, launcher'a tıklama enjeksiyonu, worker üretimi.
- `x86_asm.py`: ihtiyaç duyulan komut kümesiyle mini x86 assembler.
- `ko_launch.py`: launcher başlatma / KO bekleme / enjeksiyon yüksek
  seviye API'si.
- `damon_profile.py` + `damon_profile_keys.py`: tip-120 profil ayrıştırma
  ve alan doldurma.

### 16.1 Doldurucular ve yapı

- Yapı tabanı: `0x55e5a4` (BSS). Alanlar (tabana göre):
  `+0x40` kök (`0x55e5e4`), `+0x44` (`0x55e5e8`, 120 okuma),
  `+0x48` bağlam (`0x55e5ec`), `+0x54` işlev (`0x55e5f8`),
  `+0x1AC` (`0x55e750`), `+0x1B0` (`0x55e754`) vb.
  `+0x00..0x3F` aralığı ayar baytları/dizgeleridir (`SAVECPU`,
  `MULTICLIENT`, `ONLYGAME`, mod baytı, ini yolu dizgeleri).
- Mod 1 doldurucu `0x504744` (211 alan), mod 2 doldurucu
  `0x4ea91c` (197 alan). İkisi de `[ebp+8]` yapı işaretçisini alır;
  her alan `mov [reg+ofset], eax` ile yazılır. Değerler
  `0x4cf2e8(anahtar)` getter'ından (0x57d054 profil haritasında
  arama; eksik anahtarda 0) gelir. Mod 1'de `+0x118` alanı açıkça
  sıfırlanır (`0x504b42`).
- Anahtar tabloları: mod 1'de `0x55c094`, mod 2'de `0x555374`
  başlangıçlı 17 baytlık kayıtlar (16 hex karakter + NUL).
  Anahtarların tamamı çıkarıldı: `farmex_rebuild/damon_profile_keys.py`
  (211 + 197 kayıt, alan ofseti ↔ anahtar).

### 16.2 Tip-120 profil yükü biçimi (heartbeat 4463B)

Alıcı `0x5016a0`, tip `0x78` dalında yükü global harita nesnesine
(`0x57d054`) ekler (`0x4cd9e4`) ve moda göre doldurucuyu çağırır.
Ayrıştırıcı `0x4cd9e4` zinciri kesindir:

```
[u16le kayıtSayısı]  ( n x [u8 anahtarUzunlugu][anahtar][u32le değer] )
```

Düğüm değeri `+0x28` ofsetinde u32 olarak saklanır. ~4463 baytlık
canlı yük ≈ 212 kayıt × (1+16+4) bayt + 2 bayt sayaç ile uyumludur;
eski rapordaki "u16 değer" okuması düzeltilir (değer u32le'dir).
Uygulama: `farmex_rebuild/damon_profile.py`
(`parse_profile_payload` / `apply_profile`).

### 16.3 Mod baytı anlambilimi

- Bayt `[0x55e5ae]` (tip-1 düz metninin ilk baytı; yazıcı
  `0x49ffeb`, kaynak `0x4a237c(&0x55e5a4)`).
- `0x4a237c`: exe yolu/dizini dizgesinde `steam_api.dll`
  varlığını denetler; varsa **2 (Steam)**, yoksa **1**.
  Seçim sabiti `[0x55e5b0]`: mod 2 → `0x10097f`, mod 1 → `0x1009d4`
  (mutlak okuması dosyada yok; yapı `+0xC` üzerinden okunuyor olmalı).
- Canlı doğrulanan değerimiz mod = 1'dir.

### 16.4 Açık kalan alt sorular

- Tip-1 ikinci baytı `[0x562d1c]` ve ID/PW dizge globalleri
  `[0x562d14]`/`[0x562d18]` Damon ikilisinde **hiçbir yazıcıyla**
  bulunamadı (mutlak store/`lea`/anlık adres yok; yalnızca
  okumalar ve temizleme). Salvatore'daki karşılığı desenle aynı:
  Salvatore pid/handle globalleri `[0x417844]`/`[0x417840]` da
  Salvatore.bin içinde hiç yazılmıyor (yalnız okuma). Bu, Stephan'ın
  (Salvatore için) ve Salvatore'un (Damon için) eşleme sonrası
  **dışarıdan yama** yaptığını gösterir; canlıda çalışan
  parametreler (byte2 = 1, ID/PW alanları) `damon_session.py`
  içindedir.
- Salvatore Loader.exe başlıklı diyaloğu: Salvatore, VCL tabanlı
  özel bir `TForm` (StaticText + Button içe aktarımları var;
  `ShowMessage`/`MessageBox` içe aktarımı yok) gösterir. Başlık
  yolu `Application.GetExeName` tabanlı yardımcıdan (`0x409878`
  çevresi, `"\FBTemp"` eki) türetilir. Bağlam (pid/handle)
  yokluğunda hata yolu olduğu çıkarımı güçlüdür; gösterim sitesi
  statik olarak tam izole edilemedi.
- Güncel KO profili: değerler sunucudan tip-120 ile geldiği için
  KO ikilisinden offset türetimi gerekmez; anahtar tabloları
  çıkarıldı. Canlıda kök/alan değerlerinin güncel KO belleğiyle
  doğrulanması kaldı.
