# Farmex canlı lisans doğrulaması — 21 Aralık 2026

> **Sonraki bulgu:** "henüz incelenmedi" denen oyun içi bölüm sonradan incelendi. Bkz. [ana indeks](../ANA_INDEKS_ve_baglanti_grafigi_20270101.md).

Kapsam: Kullanıcının kendi lisans hesabıyla lisans sunucusunun canlı
doğrulaması. Kimlik bilgileri, oturum anahtarları ve düz metin içerik
kaydedilmedi; yalnız durum kodları, boyutlar, hash'ler ve PE başlık
bilgileri yer alır. Çözülmüş PE çıktıları repoya girmedi
(`C:\Temp\farmex_decrypted\` altında yerel kaldılar).

## 1. RSA dolgusu düzeltmesi (kök neden)

- Loader `BCryptEncrypt` çağrısında `dwFlags=4` kullanır. Bu değer
  `BCRYPT_PAD_PKCS1` değildir: `BCRYPT_PAD_PKCS1=2`, `BCRYPT_PAD_OAEP=4`.
- Dolgu yapısı `pszAlgId=L"SHA1"` olduğundan doğru şema
  **RSA-2048 OAEP, MGF1-SHA1, boş label** sonucunu verir.
- Yerel doğrulama: Üretilen bir anahtar çiftinde BCrypt ile şifrelenen
  blok, Python OAEP-SHA1 çözümüyle düz metni birebir verir; modulus
  blob düzeni big-endian'dır (Microsoft `BCRYPT_RSAKEY_BLOB` kaydı).
- Önceki istemci PKCS#1 v1.5 kullandığı için sunucu kapanan bağlantıyla
  durum 5 üretiyordu (yanıt frame'i yok).

## 2. Canlı giriş sonuçları

| Deneme | Tip | Sonuç |
|---|---:|---|
| Loader girişi | `0x07` | durum `12` (başarılı), yanıt frame'i 78B, tip `7` |
| Stephan girişi | `0x08` | aynı hesapla durum `12` (başarılı) |

Yanıt düz metninde oturum anahtarı (32B) ve iki alan alanı döndü; alan
birimleri (`0x40cb1c` biçimlendirme işlevi) henüz yorumlanmadı.
Hesap canlıda durum 12 döndüğü için bu aşamada süre satın almaya
gerek kalmadı.

## 3. SLV çözme doğrulaması

Biçim (önceki statik bulgularla uyumlu): `FMX1` + nonce(+4,12B) +
tag(+0x10,16B) + ciphertext(+0x20). AAD 16 bayttır ve dize sonundaki
NUL baytını da içerir.

| Dosya | Anahtar kaynağı | AAD | Düz boyut | SHA-256 |
|---|---:|---|---:|---|
| `Stephan.slv` | loader giriş oturumu (tip 7) | `FARMEX-LOADER-1\0` (16B) | 233.984 | `ff3676d6b0e37473c73b31fdb58e71f63fcf94f1511894f0b158eee971b224b4` |
| `Salvatore.slv` | Stephan giriş oturumu (tip 8) | `FARMEX-SALVAT-1\0` (16B) | 123.904 | `d6b0a42991d5eefa071ae2ac23e2660435f6ebdb765e553641f86e944e000950` |
| `Damon.slv` | Salvatore giriş oturumu (tip 9) | `FARMEX-DAMON-1\0\0` (17B) | 2.064.896 | `98ea19c1502efdea47025c170b3ebbbde51cee9dc77c82ac0a5baa73968d71fe` |
| `Richard.slv` | Salvatore giriş oturumu (tip 10) | `FARMEX-RICHARD-1` (15B) | 2.064.896 | `98ea19c1502efdea47025c170b3ebbbde51cee9dc77c82ac0a5baa73968d71fe` |

Giriş tipleri 7/8/9/10 aynı hesapla durum 12 verdi; her tip kendi
oturum anahtarını döndürür (tipler arası anahtarlar farklıdır).
`Damon.slv` ve `Richard.slv` düz metinleri birebir aynı PE'dir.
Yerel `Settings.ini` alanları loader giriş alanlarıyla uyumludur:
BOT kimliği loader kimliğiyle aynıdır; `TOTALHOUR=24` ve Dec20
kaydındaki `REMAINTIME` biçimi, DWORD alanının saniye olduğu
yorumunu destekler (canlı yanıtta 7816; yaklaşık 2,17 saat).

Çözülmüş PE başlık özetleri:

- `Stephan.bin`: PE32 (`0x014c`), 7 bölüm, giriş RVA `0x258c`,
  imagebase `0x400000`; importlar: `rtl260.bpl`, `vcl260.bpl`,
  `IndySystem260.bpl`, `IndyProtocols260.bpl`, `IndyCore260.bpl`,
  `BORLNDMM.DLL`, `ADVAPI32.DLL`, `KERNEL32.DLL`, `SHELL32.DLL`,
  `USER32.DLL`, `WS2_32.DLL`, `CC32260MT.DLL`.
- `Salvatore.bin`: PE32 (`0x014c`), 7 bölüm, giriş RVA `0x20c4`,
  imagebase `0x400000`; importlar: `rtl260.bpl`, `vcl260.bpl`,
  `BORLNDMM.DLL`, `KERNEL32.DLL`, `SHELL32.DLL`, `USER32.DLL`,
  `WS2_32.DLL`, `CC32260MT.DLL`.

- `Damon.bin` / `Richard.bin` (aynı PE): PE32 (`0x014c`), 7 bölüm,
  giriş RVA `0x2590`, imagebase `0x400000`; 17 import DLL'si
  (Delphi/VCL + `KERNEL32`, `USER32`, `WS2_32`, `ADVAPI32` vb.).

## 4. Açık kalanlar

- Salvatore'un oyun içindeki giriş (tipler 9/10) + Damon/Richard
  çözme ve manuel eşleme zinciri ile Damon/Richard içi oyun
  bellek/offset zinciri henüz incelenmedi; çözülmüş PE'ler artık
  yerel statik analize hazır.
- Pcap'taki 112B tip `0x02` / 60B tip `0xc9` fazının anlamı (oturum
  sonrası dönemsel akış olasılığı) netleşmedi.
