# Farmex – yeni pencere için handoff / devam promptu

Bu dosyayı yeni opencode penceresinde ilk mesaj olarak yapıştır.

---

Aşağıdaki bağlamla devam et. Amaç: FarmexUS_ST_Loader → Stephan → oyun bağlantısı/enjeksiyon zincirini kendi lisanslı oturumda, statik+dump/pcap kanıtıyla çözmek (kimlik/ham lisans/pcap içeriği paylaşılmaz; yalnız yerel analiz).

## Önceki doğrulanmış bağlam (okundu)
- `C:\Users\hakan\OneDrive\Masaüstü\farmex-rebuild-inceleme\analysis\FarmexBot_yerel_ajan_sonuclari_20261220.md`: rev `df4f7c7`, hedefli yerel testler 54/54 geçti (Heretic: snapshot_manifest 5, route_profile_choices 14, routes 12, name_codec 10, storage_profiles 10, configuration 3). 20.12.2026 11:23:10 güncel 4 SLV SHA-256 doğrulandı; Damon/Richard/Stephan hash’leri geçmişten farklı, Salvatore için eski kayıt yok. Kimlik farkı runtime uyumu kanıtlamaz.

## Yerel artefaktlar
- Pcap: `C:\Users\hakan\OneDrive\Masaüstü\farmex_login2.pcapng` (185.106.209.68:19000). Özet: C->S 8×112B `aa55 3b6c 02 <seq> ... 55aa`, S->C 7×60B `aa55 3b38 c9 <seq> ... 55aa`, payload opak.
- Dump (login, “Oyunu başlat” yok): `C:\Users\hakan\AppData\Local\Temp\farmex_dump\farmex_live.dmp` (127,999,229B).
- Dump (“Oyunu başlat” sonrası): `C:\Temp\farmex\fx-1.dmp` (142,363,585B).
- Loader carve: `C:\Users\hakan\AppData\Local\Temp\farmex_dump\carved\farmex_loader_dump_0x400000.bin` (base 0x400000, 0xAEC000, EP 0x2244, SHA256 `7cdc8f6b...`).
- Manuel-map Stephan (fx-1 minidump VA bölgesi): `C:\Temp\farmex\carved\stephan_mapped_0x03c70000_raw.bin` (VA 0x03c70000, 0x3E000, fileoff 0x1bc8bc1). Stub ctx: `[0x3c70000,0x3c70200,0x3cab000,0x3c9b000,LoadLibraryA,GetProcAddress]`.

## Doğrulanan bulgular (loader, base 0x400000)
- `0x40a425`: `[0x768aec]` hazır; `Data\Stephan.slv` oku; `FMX1` kontrol; nonce(+4)/tag(+0x10)/ct(+0x20,len-0x20); `0x40c274` AES-GCM decrypt (key=`0x778c9c`, aad=`0x767bb4`,0x10) → `0x40bb34` manuel map (GetCurrentProcess, VirtualAllocEx RWX, WPM header+sections, 24B ctx + 432B stub 0x40b97c..0x40bb2c, CreateRemoteThread) → cleanup.
- Ağ: `0x40c3b0` WSAStartup; `0x40c408/0x40c468` soket/init; `0x40c528` connect (`0x768ae4/0x768ae8`, 185.106.209.68); `0x40c738` send; `0x40c834` recv. `0x40c997`=bağlantı/temizlik sarmalayıcısı; `0x40cb1c`=tarih/saat-durum formatlama.
- İstek `0x40da70`: ID/PW charset `0x768b76` (`0x40c9e0`), <=0x1E; RNG 32B+16B `0x40c37c` (BCryptGenRandom). Plaintext `[32R][16R][lenID][ID][lenPW][PW]`; AES-GCM encrypt `0x40c1f0` (key handle `0x768740`) → 0x100B ct.
- Çerçeve: `AA 55 | u16_le obfLen | type=0x07 | u16=0x0001 | 256B ct | 55 AA`. obfLen: çift `len+0x3AFC`, tek `len+0x1F40` (112=`0x3B6C`, 60=`0x3B38`). Deobf recv: çift `+0xFFFFC504`, tek `+0xFFFFE0C0`, kabul `4<len<=0x200`.
- Yanıt `0x40e120+`: AA55/len doğrula, `len-4` oku, `0x404d88`→AES-GCM `0x40c274`. `payload[0]==1 && decLen>=0x27` => `payload+1`(32B)→`0x778c9c`, `[0x768aec]=1`, `+0x21` DWORD→`0x768af0`, `+0x25` WORD→`0x768af4`; aksi hata(5).

## Doğrulanan bulgular (Stephan, VA 0x03c70000)
- `0x3c74460`: `steam_api.dll` varlığı → Steam/US dalı.
- `0x3c899c8`: Control.ini `LASTCONTROL/VALUE`; sırayla doğrula/güncelle: `FarmexUS_ST_Loader.exe`, `Stephan.slv`, `Damon.slv` (`0x3c97bb0`), `Richard.slv` (`0x3c97bc2`), `Salvatore.slv` (`0x3c97bd8`) (`0x3c89470`) — enjeksiyon seçimi değil.
- Başlatma `0x3c7f458`: hedef/xigncode kontrolleri → `CreateProcess` `0x3c7f3a4` (cmd=ctx+0x24,cwd=ctx+0x20,PID=ctx+0xd8/e0) → gate `0x3c871f0` (BOT/ID-PW charset/<=0x1E + hazır olma) → payload decrypt `0x3c87db4` → remote manuel-map `0x3c82a24` (OpenProcess 0x1FFFFF, VAEx RWX, WPM image+sections, 24B ctx+432B stub 0x3c8286c..0x3c82a1c, CreateRemoteThread, WaitForSingleObject, VirtualFreeEx). Hata: “KnightOnLine Not Opening ! Error Code : L001”.
- Seçim/enjeksiyon: `0x3c87db4` yalnız `Data\Salvatore.slv` (`0x3c97876`) okur, `FMX1` kontrol, AES-GCM decrypt (key=`0x3c99bb0`, aad=`0x3c977d8`, `0x3c83188`). Tek çağrıcı `0x3c804a9` (enjeksiyon `0x3c804c4`). Bu imajda Damon/Richard decrypt/enjekte edilmiyor.

## Açık boşluklar
- `0x40da70/0x40e120/0x40e2c0` üst durum makinesi ve opcode/type/seq anlamları tam etiketlenmedi.
- `0x3c871f0` alt kontrolleri (`0x3c830f8/0x3c82d2c`) ve `0x3c7f458` ctx alan haritası tam açılmadı.
- Salvatore PE’si çıkarılmadı; KnightOnLine içi RPM/WPM/remote-call/offset zinciri (eski Damon `0x553e84/0x553e90` modeli) güncel sürümde doğrulanmadı.
- Canlı çapraz doğrulama (güncel US/Steam KO hash) yok.

## İstenen devam
Önce açık boşluklardan birini seçip kanıtla ilerle (yeni dump gerekmeden mevcut carve/dump ile): 1) `0x40e2c0` durum makinesi+opcode etiketleme, 2) Stephan `ctx` alan haritası + `0x3c871f0` alt kontrolleri, 3) Salvatore PE çıkarma yolu (mevcut dump/anahtar ile mümkün mü değerlendir). Değişiklik yapma, sadece analiz/kanıt üret.

> **Sonraki bulgu:** Salvatore, Damon ve Richard 21 Aralık'ta çözüldü; aşağıdaki açık boşluklar o günün durumudur.
> Bkz. [ana indeks](../ANA_INDEKS_ve_baglanti_grafigi_20270101.md).
