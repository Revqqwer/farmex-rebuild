# FarmexBot — Salvatore Modülü (Injector) Statik Analizi

Statik analiz. `Salvatore_new.bin` (123.904 B, sha256 `d6b0a429…`) `.slv` çözme reçetesiyle
(tip-8 session_key) üretildi ve doğrulandı; eski (21 Ara) `Salvatore.bin` ile birebir aynı —
yani Salvatore kodu 21 Ara'dan beri değişmemiş (Damon gibi). Bu, aşamalı zincirin **son halkası**
ve dört bileşenin sonuncusu.

## Genel

| Alan | Değer |
|---|---|
| Tür | DLL, 32-bit, base `0x400000`, entry `0x20c4`, SizeOfImage `0x23000` |
| Derleyici | **C++Builder** (dinamik BPL: `rtl260.bpl`, `vcl260.bpl`, `cc32260mt.dll`, `BORLNDMM.DLL`) |
| Export | `___CPPdebugHook`, `__stkchk`, `dbkFCallWrapperAddr` (sadece RTL hook'ları) |
| Rol | Damon/Richard'ı çözüp hedef oyun istemcisine **enjekte eden** modül |

Not: Damon C++Builder ama **statik linkli**; Salvatore **dinamik BPL** kullanıyor — aynı ürün,
farklı derleme profili. Stephan da Salvatore gibi dinamik BPL C++Builder'dır (önceki "Delphi" notu yanlıştı). Yani: Damon statik linkli, Stephan ve Salvatore dinamik BPL — aynı ürünün iki derleme profili.

## Kritik import'lar

- **Enjeksiyon:** `OpenProcess`, `VirtualAllocEx`, `VirtualProtect`, `WriteProcessMemory`,
  `CreateRemoteThread`, `CreateProcessA`, `TerminateProcess`, `FlushInstructionCache`,
  `LoadLibraryA`/`GetProcAddress`.
- **Ağ (WS2_32):** `socket`, `connect`, `send`, `recv`, `select`, `ioctlsocket`, `gethostbyname`,
  `setsockopt`/`getsockopt`, `htons` — kendi sunucu oturumunu (tip 9/10) açar.
- **Kripto:** `\bcrypt.dll` + `RSA1` + `FMX1` string'leri (AES-256-GCM çözme).
- **Pencere:** `FindWindowA`, `FindWindowExA`, `SendMessageA`; `ShellExecuteExA`.

## Çözme orkestrasyonu — `0x40dd60`

Bir bayrak (`[ebp-0x85]`) Damon/Richard seçer:

```
mov cl, 9   (Damon)  /  mov cl, 0xa (Richard)   →  [0x4167d8]   # login tipi 9 / 10
eax = "FARMEX-DAMON-1" / "FARMEX-RICHARD-1"      →  [0x4167dc]   # modül AAD'si
"Data\Damon.slv" / "Data\Richard.slv" oku        →  çöz (0x40cd34 → 0x40cc20)
```

Bu, daha önce loader'dan türettiğimiz **tip-9 = Damon, tip-10 = Richard** eşlemesini kod düzeyinde
kesinleştirir.

## FMX1 çözme — `0x40cc20`

- `_memcmp` ile ilk 4 bayt `FMX1` kontrolü; eşleşmezse iptal.
- Eşleşince ofsetler: `buf+4` (nonce), `buf+0x10` (tag), `buf+0x20` (ciphertext), boyut `size-0x20`.
  → **`.slv` formatı (FMX1 + nonce12 + tag16 + ct) kod düzeyinde tekrar doğrulandı.**
- Çıktı tamponu `@$bnwa` (operator new[]) ile ayrılır; AES-256-GCM (bcrypt) ile çözülür.

## Uzak süreç yükleyicisi — `0x40a820` (manuel PE map)

Parametreler: `[ebp+8]` = çözülmüş Damon PE'sinin yerel tampon adresi, `[ebp+0xc]` = hedef PID.

```
ecx = [PE+0x3c]              # e_lfanew → NT başlıkları
OpenProcess(0x1FFFFF, 0, PID)                    # PROCESS_ALL_ACCESS
base = VirtualAllocEx(hProc, NULL, OptHdr.SizeOfImage[+0x50], MEM_COMMIT|RESERVE, PAGE_EXECUTE_READWRITE)  # 0x3000 / 0x40
WriteProcessMemory(hProc, base, localPE, SizeOfHeaders[+0x54])     # başlıkları yaz
for i in 0..NumberOfSections[NT+6]:                                # section tablosu NT+0xf8
    WriteProcessMemory(hProc, base+section.VirtualAddress[+0xc],
                       local+section.PointerToRawData[+0x14], section.SizeOfRawData[+0x10])
stub = VirtualAllocEx(hProc, NULL, 0x1000, MEM_COMMIT|RESERVE, PAGE_EXECUTE_READWRITE)
WriteProcessMemory(hProc, stub, {base, NT, reloc dizini, import dizini, LoadLibraryA, GetProcAddress}, 0x18)
WriteProcessMemory(hProc, stub+0x18, 0x40a660, 0x1b0)              # relocation/import kodu
CreateRemoteThread(hProc, stub+0x18, stub)                         # 0x40a99c
WaitForSingleObject(..., INFINITE); VirtualFreeEx(stub)
```

Yani: hedef süreçte RWX bellek ayır, başlıkları ve her bölümü sanal adresine kopyala, sonra
`CreateRemoteThread` ile yükleyici/reloc stub'ını çalıştır. Bu, loader'ın Stephan için yaptığı
**kendi-içine** enjeksiyonun (0x40B970) **çapraz-süreç** karşılığı.

## Hedef süreç — `CreateProcessA` @ `0x408733`

- `0x413674`'ten 0x44 baytlık `STARTUPINFO` şablonu kopyalanır (`rep movsd`).
- Uygulama adı `[0x413588]`, komut satırı `[ebp-8]`, çalışma dizini `[0x41358c]` — hepsi çalışma
  zamanında (config/yol değişkenlerinden) doldurulur; boşsa varsayılan boş string (`0x4137b2/b3/b4`).
- Yani hedef oyun istemcisi yolu sabit değil; ayardan/`PathHistory`'den gelir. İstemci başlatılıp
  Damon bot motoru içine enjekte edilir. `Launcher.dll` string'i de burada rol oynar.

## Zincirin tamamlanmış hali (dört bileşen, kod düzeyinde kanıtlı)

```
Loader.exe   tip 7  AAD FARMEX-LOADER-1   → Stephan.slv çöz + KENDİ içine map (self-inject)
Stephan      tip 8  AAD FARMEX-SALVAT-1   → güncelleyici; Salvatore.slv çöz           (Delphi)
Salvatore    tip 9/10 AAD FARMEX-DAMON-1 / FARMEX-RICHARD-1
                                          → Damon/Richard.slv çöz + oyun istemcisine
                                            ÇAPRAZ-SÜREÇ enjeksiyon                    (C++Builder/BPL)
  (Stephan da C++Builder/BPL'dir; Delphi değildir.)
Damon (==Richard) = oyun sürecine enjekte edilen bot motoru DLL'i                      (C++Builder statik)
```

Her aşamanın AES anahtarı o aşamanın sunucu `session_key`'idir (gömülü değil).

## Kod düzeyinde yeniden denetim (üç modül)

Loader, Stephan ve Salvatore'nin çözülmüş PE'leri baştan okunup belgelerdeki iddialarla karşılaştırıldı.
Düzeltilen gerçek hatalar:

- **Loader'da AES-GCM yönü belgede tersti.** İstek `0x40C1F0` (`BCryptEncrypt`, `[0x768728]`) ile
  **şifrelenir**, sunucu cevabı `0x40C274` (`BCryptGenerateSymmetricKey` + `BCryptDecrypt`, `[0x76872c]`)
  ile **çözülür**. `.slv` çözme de `0x40C274`'ü kullanır (doğruydu).
- **Stephan "Delphi" değil.** Import tablosu `rtl260.bpl`/`vcl260.bpl`/`cc32260mt.dll`/`BORLNDMM.DLL`,
  export'u `___CPPdebugHook`: Salvatore ile aynı dinamik-BPL C++Builder profili. Önceki not yanlış taban
  adresiyle çözümlemekten kaynaklanıyordu.
- **Asıl arayüz Stephan'da.** `TformLoaderMain` (ayar/proxy/Steam/USKO panelleri, proxy testi, oyun
  başlatma, XIGNCODE kontrolleri) Stephan içindedir; `FarmexUS_ST_Loader.exe` yalnızca lisans giriş
  ekranıdır (`TfrmMain`).

Doğrulanan iddialar: `.slv` biçimi (`FMX1`+nonce12+tag16+ct) ve AAD'ler; `185.106.209.68:19000` (tip 7)
ve güncelleme URL'i `http://185.106.209.68/Loader/`; tip 9/10 = Damon/Richard seçimi (`0x40dd90` `cl=9/0xa`);
Salvatore'nin `OpenProcess`+`VirtualAllocEx`+`WriteProcessMemory`+`CreateRemoteThread` ile çapraz-süreç
manuel PE eşlemesi. Sunucu oturum anahtarı olmadan `.slv` dosyaları çözülemez (anahtar gömülü değil).

## Sonuç: analiz durumu

Dört bileşenin (Loader, Stephan, Salvatore, Damon/Richard) ana akışları statik olarak incelendi.
Captcha alt sistemi incelenmedi; eksik. Açık işler: [ana indeks](ANA_INDEKS_ve_baglanti_grafigi_20270101.md).
