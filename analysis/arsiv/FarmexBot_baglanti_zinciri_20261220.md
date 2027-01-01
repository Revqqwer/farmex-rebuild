# Farmex → Knight Online bağlantı zinciri — 20 Aralık 2026

> **Sonraki bulgu:** bu rapor eski Damon sürümüne dayanır. Güncel dört `.slv` 21 Aralık'ta çözüldü. Stephan güncelleyici ve
> oyun başlatıcıdır, oyun modülünü Salvatore yükler. Güncel Damon oyunun içinde çalışır ve paketi doğrudan oyunun
> gönderme fonksiyonuna verir; §4.3'teki uzak çağrı yalnızca diğer oyun süreçleri için kullanılır. Bkz. [ana indeks](../ANA_INDEKS_ve_baglanti_grafigi_20270101.md).

Bu rapor, yerel ikili dosyalar üzerinde yapılan statik incelemeyi kaydeder.
Hiçbir oyun süreci açılmadı, oyun belleği okunmadı/yazılmadı ve hiçbir modül
çalıştırılmadı. Adresler dosya üzerindeki VA değerleridir.

## 1. İncelenen dosya kimlikleri

| Dosya | Boyut | SHA-256 |
| --- | ---: | --- |
| `FarmexUS_ST_Loader.exe` | 11.288.064 | `b13d1a0eec7b825005e3c62db1616e2277b1c7ec4667d9bc2a7967748a859d93` |
| Eski `Damon.slv` | 2.023.424 | `598b8fa63e93972497f21ad62799eabf5dba25138dfa0961ffa23f2476c144a4` |
| Eski çözülmüş `decoded.bin` | 2.023.424 | `79cf88f661dcfd6e797c6106cb2e91a4816f310cbcce2ae0b8832ce13dbba873` |
| Güncel `Damon.slv` | 2.064.928 | `cf30116d1e27bf0e65f3215d547454a2beb76ff3ce0a89345118caf79464d470` |
| Güncel `Richard.slv` | 2.064.928 | `b4ddfd23d9eb4d672cf60b932ba20a7974b0ce7cfe14c57e49cb1e1c3352712f` |
| Güncel `Salvatore.slv` | 123.936 | `22b5fded8262c6a9731a9dec6d6b0390716078945a1ddb962b0a0d2a1c3b6cdd` |
| Güncel `Stephan.slv` | 234.016 | `c8fb69149cf927b81208ad02ef7979f9fd2dd48d9297b6aa7755590f30df9b31` |
| 15 Kasım indirmesi `Damon-current.slv` | 2.067.488 | `32b0631812fbcd946077798d7b50565314123607db5de92678cdb9efa68ceb5a` |

`Farmex-Static\loader-current\decoded.bin` orijinal Loader ile bayt bayt aynıdır;
unpack edilmiş bir kopya değildir. Eski `Damon.slv` ise basit bayt dönüşümüyle
geçerli bir PE32 DLL'e çözülmüştür (taban `0x400000`, giriş RVA `0x2578`).

## 2. Loader'ın kendi sürecine modül yüklemesi

Loader, Knight Online sürecine doğrudan erişmez. Doğrulanan zincir:

1. `0x40a425` numaralı fonksiyon `0x768aec` bayrağını (oturum anahtarı hazır mı)
   kontrol eder.
2. `Data\Stephan.slv` yolunu kurar (`0x767c94`) ve dosyayı `0x4051b8` ile okur.
3. İlk 4 baytı `FMX1` (`0x767ca6`) ile karşılaştırır.
4. `buf+4` nonce (12 bayt), `buf+0x10` GCM etiketi (16 bayt), `buf+0x20` şifreli
   gövde ve `boyut-0x20` uzunluğu ile `0x40c274`'ü çağırır.
5. `0x40c274`, `0x778c9c` adresindeki 32 baytlık anahtarla AES-GCM çözme yapar.
6. Başarılıysa `0x40bb34` çağrılır; bu fonksiyon çözülmüş PE'yi **Loader'ın kendi
   sürecine** manuel olarak eşler.

`0x40bb34` içindeki kanıtlar:

| İşlem | Adres |
| --- | --- |
| `GetCurrentProcess` | `0x40bb4c` (thunk `0x764960`) |
| `VirtualAllocEx` (görüntü) | `0x40bb66` |
| `WriteProcessMemory` (başlık) | `0x40bb7f` |
| `WriteProcessMemory` (bölümler) | `0x40bbcb` |
| `VirtualAllocEx` (worker sayfası) | `0x40bbf0` |
| `WriteProcessMemory` (24 bayt bağlam) | `0x40bc72` |
| `WriteProcessMemory` (worker) | `0x40bc94` |
| `CreateRemoteThread` | `0x40bcae` |

- 24 baytlık bağlam: uzak görüntü tabanı, NT başlığı, import dizini, reloc dizini
  ve `kernel32.dll` üzerinden çözülen `LoadLibraryA`/`GetProcAddress`.
- Worker kodu `0x40b97c–0x40bb2c` (432 bayt) aralığından `remote+0x18`'e kopyalanır.
- `CreateRemoteThread(hProcess, NULL, 0, remote+0x18, remoteContext, 0, NULL)`.

Hata yollarında `GetCurrentProcess` + `TerminateProcess` kullanılır
(`0x40a43f/0x40a444` gibi).

## 3. Lisans/güncelleme ağ akışı ve anahtar

- Hedef sunucu: `185.106.209.68` (`0x768b67`).
- `0x40c3b0`: `WSAStartup(0x202)`.
- `0x40c528`: `gethostbyname`, `htons`, `connect`, non-blocking `select`,
  `send`/`recv` (WSAEWOULDBLOCK `0x2733` yeniden denemesi).
- `0x40c738` gönderme, `0x40c834` alma yardımcıları.
- `bcrypt.dll` (`0x768956`) üzerinden çözülen API'ler (`0x76888d–0x768946`):
  `BCryptOpenAlgorithmProvider`, `BCryptCloseAlgorithmProvider`,
  `BCryptSetProperty`, `BCryptGetProperty`, `BCryptImportKeyPair`,
  `BCryptGenerateSymmetricKey`, `BCryptEncrypt`, `BCryptDecrypt`,
  `BCryptDestroyKey`, `BCryptGenRandom`.
- Sunucu yanıtı `[ebp-0x6cc]` tamponuna gelir. İlk bayt `1` ve uzunluk `>= 0x27`
  ise (`0x40e337–0x40e3a5`):
  - `memcpy(0x778c9c, buf+1, 0x20)` → 32 baytlık anahtar,
  - `[0x768aec] = 1`,
  - `buf+0x21` (4 bayt) → `0x768af0`,
  - `buf+0x25` (2 bayt) → `0x768af4`,
  - `0x40cb1c` çağrısı.
- Diğer dallarda `buf+1` değeri `0x66/0x67/0x68` → `6/7/8`, aksi `5` olarak
  sınıflandırılır (lisans/oturum durum kodları).
- Loader formunda `tabUyelik`, `PageBilgiler`, `LoginText1/2`, `txtBotID`,
  `txtBotPW`, `btnLogin`, `FreeHourText`, `imgClock`, `TfrmMain` alanları ve
  `Settings.ini` (`BOT/ENDDATE/REMAINTIME/TOTALHOUR`) bulunur.

## 4. Eski çözülmüş Damon modülünün oyuna bağlanma yolu

Eski `Damon` DLL'i Loader sürecinde çalışan bot arayüzüdür ve oyuna şu yollarla
bağlanır:

### 4.1 Süreç/pencere bulma

- `CreateToolhelp32Snapshot` (`0x45e36e`), `Process32First` (`0x45e3ac`),
  `Process32Next` (`0x45e476`) ile süreç numaralandırma.
- `FindWindowA` (`0x45b8af`), `GetWindowThreadProcessId` (`0x45b8ce`).
- `OpenProcess` (`0x45b8dd`) — istenen erişim `0x1fffff` (`PROCESS_ALL_ACCESS`).
- Loader süreç adı `FarmexUS_ST_Loader.exe` (`0x536505`) süreç ayrımında
  kullanılıyor (`0x49f343`).

### 4.2 Bellek okuma/yazma

- `ReadProcessMemory` sarmalayıcıları: `0x45db9c`, `0x45dbbc`, `0x45dbdc`,
  `0x45dc44`; yazma tarafında `0x45dca8` ve `VirtualProtect` çağrıları
  (`0x45dbf6–0x45de87`).
- Kök adres/offset globalleri: `0x553e7c` (kök), `0x553fec`, `0x553fe8` ve
  modül içinde çok sayıda ek offset. Bunlar HP/MP ve oyun durumu okumalarında
  kullanılıyor.
- Oyun bağlamı ve oyun fonksiyonu için `0x553e84` ve `0x553e90` globalleri
  kullanılıyor; bu iki alanın kesin atama noktası henüz izole edilmedi.

### 4.3 Oyun içine 26 baytlık uzak çağrı stub'ı

- `0x4647b8`: `VirtualAllocEx` + `WriteProcessMemory` + `CreateRemoteThread`.
- `0x464834`: 26 baytlık stub'ı kurar ve uzak sürece yazar.
- Stub şablonu `0x523360`:

```text
60                pushal
8B 0D <ctx>       mov ecx, [ctx]
68 <len>          push len
68 <remoteBuf>    push remoteBuf
BF <fn>           mov edi, fn
FF D7             call edi
61 C3             popal; ret
```

- Yamalar `0x46489b–0x4648e2`: `ctx` ← `[0x553e84]`, `len` ← çağrı argümanı,
  `remoteBuf` ← uzak tampon, `fn` ← `[0x553e90]`.
- Çağrı yeri `0x46dbcb`; burada oyun belleğinden okunan veri tamponu stub'a
  verilir. Yani bot, oyun fonksiyonunu **oyun sürecinin içinde** çağırır.

### 4.4 Steam/US dalı

- `0x4a199c` fonksiyonu seçilen oyun klasörüne `steam_api.dll` (`0x53664f`)
  ekleyip `FileExists` (`0x506360`) ile kontrol eder.
- Dosya varsa dönüş değeri `2` (Steam), yoksa `1` (US) olur.
- `Knight OnLine` (`0x5364d9`) bu modülde süreç bulma için değil,
  `Please restart the game!` (`0x5364c0`) ile birlikte `MessageBoxA` başlığı
  olarak kullanılıyor (`0x4a1160`).

## 5. Doğrulanan sonuç

- Farmex'in oyunla bağlantısı bir oyun sunucusuna açılan soket değildir.
  Bağlantı, **Knight Online sürecine erişim + bellek okuma/yazma + oyun içinde
  uzak thread ile oyun fonksiyonu çağırma** biçimindedir.
- Loader'ın kendi ağ bağlantısı yalnızca lisans/güncelleme sunucusu
  `185.106.209.68` iledir; sunucudan gelen 32 baytlık anahtar `Data\Stephan.slv`
  dosyasını AES-GCM ile çözmek için kullanılır.
- Loader, çözülen `Stephan.slv`'yi kendi sürecine manuel eşler. Oyun modülü
  (Damon/Richard) seçimi ve oyuna bağlanma, bu eski sürümde Damon içindeki
  kodda görülmektedir; güncel sürümde bu görev Stephan'a taşınmış olabilir.

## 6. Açık noktalar ve sınırlar

- Güncel dört SLV `FMX1` + AES-GCM'dir; oturum anahtarı olmadan içerikleri
  statik olarak açılamaz.
- Bu rapordaki oyun erişim kanıtı **eski** çözülmüş Damon sürümüne aittir
  (`598b8fa6…`); güncel modüllerin aynı davranışı gösterdiği kanıtlanmadı.
- `0x553e84` ve `0x553e90` alanlarının nasıl doldurulduğu kesinleşmedi;
  kullanım biçimi oyun bağlamı ve oyun fonksiyon işaretçisi olduğunu
  düşündürüyor, ancak canlı gözlemle doğrulanmadı.
- `0x40c997` ve `0x40cb1c` çevresindeki lisans protokolü tam olarak
  çözümlenmedi.
- Hiçbir oyun süreci açılmadı; canlı uyumluluk ve güncel adresler doğrulanmadı.

## 7. Sonraki adımlar

1. Lisanslı hesapla kontrollü bir VM'de Loader'ı çalıştırıp giriş sonrası Loader
   sürecindeki manuel eşlenmiş `Stephan` görüntüsünü incelemek (kimlik bilgileri
   paylaşılmadan, yalnız yerel artefaktlar).
2. `0x40c997`/`0x40cb1c` ağ akışını ve güncelleme indirme yolunu çözümlemek.
3. Güncel SLV'lerin FMX1 başlık/uzunluk yapısını dört dosya için kaydetmek.
4. Eski Damon'daki `0x553e84/0x553e90` atama zincirini ve oyun fonksiyonunu
   kesinleştirmek.
