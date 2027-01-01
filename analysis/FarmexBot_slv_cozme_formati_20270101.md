# FarmexBot — `.slv` Çözme Formatı ve Stephan Modülü

Statik analiz. Stephan'ın çözülmüş kopyası (`Stephan_new.bin`, 253.952 B, entry RVA `0x258c`)
incelendi. Bu belge `.slv` çözme reçetesini ve anahtar kaynağını verir.

## `.slv` dosya formatı (kesin)

```
ofset  uzunluk  içerik
0      4        "FMX1" magic
4      12       AES-GCM nonce (IV)
0x10   16       AES-GCM doğrulama etiketi (tag)
0x20   …        ciphertext (şifreli PE)
```

Doğrulama: `Salvatore.slv` 123.936 B → çözülmüş 123.904 B, fark tam **32 = 4 + 12 + 16**. ✓
Aynı yapı dört modül için de geçerli (Stephan/Salvatore/Damon/Richard).

- **Algoritma:** AES-256-GCM (Windows `bcrypt.dll`, `BCryptGenerateSymmetricKey` + `BCryptDecrypt`,
  `ChainingModeGCM`). Hem loader hem Stephan bcrypt'i `GetProcAddress` ile isimle yükler.
- **AAD (ek doğrulanmış veri):** modül adına özel 16 baytlık etiket, sonda `\0` ile doldurulmuş:
  - Stephan.slv → `FARMEX-LOADER-1\0` (loader'da, `0x40A60D`)
  - Salvatore.slv → `FARMEX-SALVAT-1\0` (**Stephan'da string olarak doğrulandı**, `0x428bd8`)
  - Damon.slv → `FARMEX-DAMON-1\0\0`, Richard.slv → `FARMEX-RICHARD-1`
- **Nonce:** dosyanın `[4:16]` baytı. **Tag:** `[16:32]`. **Ciphertext:** `[32:]`.

## Anahtar kaynağı

Anahtar **loader/Stephan içinde gömülü bir sabit DEĞİLDİR**; her aşamanın **sunucu giriş
cevabından gelen 32 baytlık `session_key`'idir.**

Loader tarafında bu, kod düzeyinde kesin doğrulandı (loader temiz disassemble oluyor):
- `0x40DA70` giriş fonksiyonu sunucuya (tip 7) bağlanır, cevabı AES-GCM ile çözer ve cevabın
  ilk 32 baytını `0x778C9C`'ye **ham olarak kopyalar** (`memcpy`, `0x40E397` civarı).
- `0x40A424` bu 32 baytı (`0x778C9C`) doğrudan `0x40C274` çözme fonksiyonuna anahtar olarak verir;
  `0x40C274` onu `BCryptGenerateSymmetricKey`'e **hiçbir türetme (SHA vb.) olmadan** geçirir.

Yani loader, **Stephan.slv**'yi tip-7 oturum anahtarıyla çözer. Aynı mimari Stephan'da tekrarlanır:
Stephan `185.106.209.68`'e bağlanır (string doğrulandı), `FARMEX-SALVAT-1` AAD'siyle
**Salvatore.slv**'yi kendi oturum anahtarıyla (tip 8) çözer. Salvatore de sıradaki aşamada
Damon/Richard'ı çözer (tip 9/10, AAD `FARMEX-DAMON-1` / `FARMEX-RICHARD-1`).

Sonuç: **`.slv` dosyaları sunucudan bağımsız, offline olarak çözülemez.** Gereken tek girdi,
ilgili aşamanın 32 baytlık `session_key`'idir ve bu yalnızca canlı lisans oturumunda gelir.

## Salvatore.slv için eksiksiz çözme reçetesi

```python
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

data = open("Data/Salvatore.slv","rb").read()
assert data[:4] == b"FMX1"
nonce = data[4:16]          # 12 bayt
tag   = data[16:32]         # 16 bayt
ct    = data[32:]           # ciphertext
aad   = b"FARMEX-SALVAT-1\x00"   # 16 bayt

key   = <32 bayt session_key>    # Stephan aşaması (tip 8) sunucu giriş cevabından

# AESGCM tag'i ciphertext'in sonuna ekleyerek bekler:
pt = AESGCM(key).decrypt(nonce, ct + tag, aad)
open("Salvatore_new.bin","wb").write(pt)
```

`key` dışındaki her alan dosyadan/statik analizden kesin bellidir. `key`'i elde etmenin tek yolu,
Stephan aşamasının lisans girişini yapıp (`farmex_auth_client.py` buna uygun tip ile
oturum açabiliyorsa) dönen 32 baytlık `session_key`'i almaktır. O anahtarı elde edersen yukarıdaki
reçete Salvatore'yi birebir çözer; aynısı tip-9 anahtarıyla Damon, tip-10 ile Richard için geçerlidir.

## Stephan modülü (yeni çözülen) — ek bulgular

- **Derleyici:** C++Builder, **dinamik BPL** bağlı (`rtl260.bpl`, `vcl260.bpl`, `cc32260mt.dll`,
  `BORLNDMM.DLL`; `___CPPdebugHook` export'u, `Embarcadero RAD Studio` damgası). Yani Salvatore ile
  aynı derleme profili; Stephan **Delphi değil**. (Önceki "saf Delphi" notu, kopyayı yanlış taban
  adresiyle çözümlemekten kaynaklanan bir hataydı: dosyanın relocation tablosu vardır ve standart
  taban `0x400000`'dir; bu tabana yeniden konumlandırınca çağrılar ve `FARMEX-SALVAT-1` gibi dizeler
  doğru görünür.)
- **Asıl uygulama penceresi Stephan'dır.** Tüm ayar formu (`TformLoaderMain`): ayar/proxy/Steam/USKO
  panelleri, proxy testi, `KnightOnLine.exe` başlatma ve XIGNCODE kontrolleri Stephan'ın içindedir.
  `FarmexUS_ST_Loader.exe` yalnızca lisans giriş ekranıdır (`TfrmMain`: ID/PW/LOGIN). Loader giriş
  yapıp Stephan'ı kendi içine eşler; kullanıcının gördüğü ana arayüz Stephan'dır.
- **Görevleri (string kanıtı):**
  - Sunucu `185.106.209.68` + güncelleme URL'i `http://185.106.209.68/Loader/`.
  - `Updating Damon.slv / Richard.slv / Stephan.slv / Salvatore.slv` + "HATA: … kopyalanamadi !"
    → Stephan tüm modülleri sunucudan günceller ve `Data\` altına yazar.
  - `Data\Salvatore.slv`, `FMX1`, `FARMEX-SALVAT-1`, `\bcrypt.dll`, `RSA1` → Salvatore'yi çözen aşama.
  - `Settings.ini`, `FarmexBot Settings\` → yapılandırmayı okur.
- Yani aşamalı zincirdeki ikinci halka: loader → **Stephan** (güncelleyici + Salvatore çözücü + tip-8
  girişi) → Salvatore → Damon/Richard.
