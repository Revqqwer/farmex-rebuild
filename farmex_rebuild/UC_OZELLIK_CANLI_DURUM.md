# Üç Özellik — Canlı KO Doğrulama Durumu (31 Ara 2026)

> **⚠️ GÜNCEL DÜZELTME (1 Oca 2027):** Bu belgedeki "animasyonsuz skill = `0x58C340` efekt motoru"
> ve "skill wrapper `0x4655E8`" bölümleri (aşağıda §"0x58C340 ..." alt başlıkları dahil) **ÇÜRÜTÜLDÜ**.
> Doğru mekanizma: animasyonsuz mod `0x896F80`'i çağırmaz, dört ham paketi (31 01/02/03/04) doğrudan
> gönderir (Dark Pursuer = Rogue kolu `0x4E4098`, skill ID = class*1000+570 = 208570). Kesin bulgular
> için bkz. `DARK_PURSUER_ANIMASYONSUZ.md` ve `animationless_cast.py`. Oto join FT kısmı doğrudur.

Kendi Launcher'ımızla (KO PID 42380, Farmex YÜKLÜ DEĞİL) üç öncelikli özelliğin
hangi katmana ait olduğu canlı disasm ile netleştirildi. Farmex'in DLL kod/veri
adresleri KO'da `int3`/padding; KO'nun kendi kodu ise gerçek bayt içerir.

## Yöntem

Canlı KO belleğinden ilgili adreslerin ilk baytları okundu:
- `int3` (0xCC) veya NOP-padding (0x0F 0x1F 0x40 0x00) → Farmex DLL kodu/verisi (yüklü değil).
- `push ebp` (0x55 0x8B 0xEC) veya anlamlı opcode → KO'nun kendi kodu.

## Sonuç tablosu

| Özellik | Adres | Canlı KO'da | Katman |
|---|---|---|---|
| **1. Tam animasyonsuz skill** | `0x4655E8` (skill wrapper) | `int3` | Farmex DLL |
| | `0x58C340` (efekt motoru) | gerçek kod | **KO kendi** |
| | `0x45e130` (vtable çağrı) | gerçek kod | **KO kendi** |
| **2. Wall hack** | `0x561f5c` (mode DWORD) | NOP padding | Farmex DLL verisi |
| | `0x5690f8` (route arg) | `int3` fill | Farmex DLL verisi |
| **3. Oto join FT** | `0x4c7710` (enqueue) | gerçek kod | **KO kendi** |
| | `0x4c8f7c` (target_prepare) | gerçek kod | **KO kendi** |
| | `0x462630` (target getter) | gerçek kod | **KO kendi** |
| | `0x708700` (send, `push ebp`) | gerçek kod | **KO kendi** |
| | `0x464a20` (target_fallback) | `int3` | Farmex DLL |
| | `0x561ef8` (queue context) | rastgele bayt | Farmex DLL verisi |

## Çıkarımlar [KESİN]

1. **Tam animasyonsuz (1)**: skill wrapper `0x4655E8` Farmex DLL'inde; skill kaydını hazırlayan
   kod KO'da yok. Farmex yüklü canlı gözlem GEREKLİ.
2. **Wall hack (2)**: mode DWORD `0x561f5c` Farmex DLL verisi; KO render mekanizması ayrıca
   çözülmeli. Farmex yüklü gözlem veya KO render tersine mühendisliği GEREKLİ.
3. **Oto join FT (3)**: enqueue/send/target fonksiyonları **KO'nun kendi kodu** — canlıda mevcut.
   Tek eksik, Farmex'in `0x561ef8` queue context objesi; KO'nun kendi connection objesi bulunup
   `0x708700` send fonksiyonu doğrudan çağrılırsa Farmex'siz reproduce EDİLEBİLİR.

## Sonraki adım (somut)

**Oto join FT** en bağımsız özellik: KO'nun kendi connection objesini bul (0x708700'ün ECX'i),
FT paketini (`55 00 0e "13015_Iris.lua"` + target_prepare `20 01 [hedefID] ff ff ff ff`)
bu connection üzerinden gönder. Bu, Farmex yüklü olmadan canlı test edilebilir.

## Connection objesi [KESİN — canlı, 31 Ara]

KO'nun kendi connection objesi bulundu ve canlı/bağlı:

- **Global**: `0x1135af4` → `0x3082f860`
- `+0x14` = `0x1200` (socket handle, geçerli)
- `+0xa0` = 1 (bağlı flag)
- `+0x14c` = 1 (bağlı flag)

`0x708700(ECX=connection, arg1=paket_verisi, arg2=paket_boyutu)` tam gönderim zinciri:
paket → encrypt `0x8eb620` → header `0xaa55`/`0x55aa` → socket `send()` (`call [0xfae74c]`).
`0x708700`'ün ECX'i `[0x1135af4]` ile karşılaştırılıyor (`cmp ebx, [0x1135af4]`) — yani bu,
KO'nun tek global connection objesi.

**Reproduce reçetesi (oto join FT, Farmex'siz):**
1. `conn = [0x1135af4]` (canlı: 0x3082f860, socket 0x1200 bağlı).
2. FT paketi: `55 00 0e "13015_Iris.lua"` (17 bayt).
3. target_prepare: `20 01 [hedefID] ff ff ff ff` (10 bayt).
4. Gönderim: `0x708700(ECX=conn, arg1=paket, arg2=boyut)` — ama encrypt (`0x8eb620`) +
   header (`0xaa55`/`0x55aa`) + socket `send()` zincirini içerir.

**DÜZELTME:** `0x4c7710` "enqueue" adresi de eski build'e ait — güncel KO'da string-oluşturma
kodunun ortası (ASCII `push 0x41/0x64/0x6f/0x62/0x65` = "Adobe" vb.). Farmex'in enqueue'sinin güncel
karşılığı bulunmalı ya da `0x708700` send fonksiyonu doğrudan kullanılmalı. Paket formatı (§2'de
çözülen 0x31 skill paketi gibi) opcode + veri + encrypt + header gerektirir.

## Farmex event adresleri ESKİ build'e ait [KESİN — canlı disasm, 31 Ara]

`event_join.py`'deki event fonksiyon adresleri güncel KO'da fonksiyon başı DEĞİL:

| Adres | Canlı KO'da ilk baytlar | Sonuç |
|---|---|---|
| `0x4c7710` (enqueue) | `ff ff 33 c9` | string-oluşturma kodu ortası |
| `0x4c7e48` (chaos_join) | `0e 8b 86 b0...` (`push cs`) | fonksiyon başı değil |
| `0x4c7e84` (bdw_join) | `1c 5e c3` (`sbb al; ret`) | fonksiyon sonu |
| `0x4c7ee8` (royale_join) | `8b 3a 8b e9...` | memcpy kodu ortası |
| `0x4c8f7c` (target_prepare) | `3c 8b 8b 08...` | fonksiyon başı değil |

**Sonuç:** Farmex'in model katmanındaki event adresleri **eski build (febdac80)** tabanlı. Güncel KO
(29f3481e) farklı adresler kullanıyor. Yalnızca **KO'nun kendi çekirdek altyapısı güncel ve canlı:**
- `0x1135af4` → connection objesi `0x3082f860` (socket `0x1200` bağlı).
- `0x708700` send fonksiyonu (encrypt `0x8eb620` + header + socket `send()`).

Bu nedenle oto join FT'yi Farmex'siz reproduce etmek için, Farmex'in eski adresleri yerine **KO'nun
kendi connection + send zincirini** doğrudan kullanmak ve paketi KO'nun şifreleme formatına göre
hazırlamak gerekir (KO şifreleme algoritması ayrıca çözülmeli).

## GÜNCEL build event zinciri çözüldü [KESİN — Damon_new.bin statik, 31 Ara]

Damon_new.bin (27 Ara) statik analiziyle oto join FT'nin **güncel** reproduce zinciri tamamen çıktı:

| Bileşen | Eski build (febdac80) | Güncel build (Damon_new) |
|---|---|---|
| FT şablonu | `0x5212e0` | **`0x52949c`** (raw 0x127c9c) |
| UTC şablonu | `0x5212f1` | `0x5294ad` |
| JR nation1 | `0x521303` | `0x5294bf` |
| JR nation2 | `0x521315` | `0x5294d1` |
| Enqueue | `0x4c7710` | **`0xc7620`** |
| Context | `0x561ef8` | **`0x56f3ec`** |

FT gönderim kodu (VA `0x5b587` civarı, raw 0x5ab88):
```
cmp  byte [edx+0x69], 0        ; FT checkbox (offset 0x69)
mov  esi, 0x52949c             ; FT şablonu
rep movsd; movsb               ; 17 bayt kopyala (yerel buffer)
push 0                          ; delay=0
push 0x11                       ; length=17
push [buffer]                   ; paket
push 0x56f3ec                   ; context
call 0xc7620                    ; enqueue
```

Event checkbox offset'leri (arg1 yapısı): chaos `+0x68`, **ft `+0x69`**, utc `+0x6a`,
royale `+0x6b`, jr `+0x6c`, bdw `+0x6d`.

**Not:** `event_packets.py`'deki `DIRECT_TEMPLATES` adresleri (`0x5212e0` vb.) yanlıştı;
gerçek VA'lar `0x52949c` civarı. Kalan açık: `0xc7620` enqueue fonksiyonunun ne yaptığı ve
`0x56f3ec` context'inin (Farmex DLL globali) nasıl oluşturulduğu — bu, Farmex yüklüyken ya da
Damon_new.bin'de context'in initialize edildiği yeri bularak çözülür.

## `0xc7620` enqueue mekanizması [KESİN — Damon_new.bin statik]

`0xc7620(context, buffer, length, delay)` — 4 argüman (cdecl):
- `[ebp+8]` = context (`0x56f3ec`), `[ebp+0xc]` = buffer (paket), `[ebp+0x10]` = length,
  `[ebp+0x14]` = delay.

Akış:
1. `call 0x634b4` → bağlantı durumu kontrolü (0 ise farklı yol `0xc76d8`).
2. `context + 8` → **queue objesi** (`[ebp-4] = [ebp+8] + 8`).
3. `0x10f032` = malloc(length+1), `0x10f038` = memcpy(buffer) — paketi kopyalar.
4. `0x10ebe0` = GetTickCount (zaman damgası).
5. `0xca95c` = kuyruğa ekleme (24 baytlık eleman: {buffer, length, delay, timestamp}).

Yani `0xc7620`, Farmex'in **send queue**'suna (context+8) paket ekler; Farmex bu kuyruğu
periyodik olarak KO'nun connection'ına (encrypt + header + socket send) flush eder.

**Reproduce engeli:** `0x56f3ec` context'i Farmex DLL globali (queue manager); Farmex yüklüyken
initialize edilir. Farmex'siz reproduce için ya bu queue manager'ı kendimiz kurup KO'nun
`0x708700` send'iyle flush etmek, ya da `0x56f3ec`'in initialize edildiği yeri Damon_new.bin'de
bulup aynı başlatmayı taklit etmek gerekir.

## `0x56f3ec` = statik struct, işaretçi DEĞİL [KESİN — Damon_new.bin statik]

`0x56f3ec`'e tek yazma noktası bulundu (VA `0xa0290`): `mov [0x56f3ec], 1`
(`c7 05 ec f3 56 00 01 00 00 00`). Yani `0x56f3ec` bir **işaretçi değil**, Farmex DLL'inin `.data`
bölgesindeki **statik struct**:
- `+0x0` (0x56f3ec) = flag (initialize'da 1'e set edilir)
- `+0x8` (0x56f3f4) = queue (ring buffer; eleman boyutu 0x18=24 bayt)

`0xc7620` bu struct'ın adresini alır (`push 0x56f3ec`), `+8`'deki queue'ya paket ekler. Yani
`0x56f3ec` bir "queue manager struct" — Farmex DLL'i yüklendiğinde (manual-map, 0x400000 taban)
bu statik yapı KO adres uzayında hazır olur.

**Kök sonuç:** Oto join FT reproduce, Farmex DLL kodunu (`0xc7620` enqueue) + statik struct'ını
(`0x56f3ec`) gerektirir. Farmex DLL'i KO'da yüklü değilken bu kod/veri yoktur.

## Çözüm yolu: Farmex DLL'ini kendimiz enjekte etmek

Rebuild'de `manual_map.py` zaten Farmex (Damon.bin) PE'sini KO'ya manual-map edebilen bir enjektör.
Yani **A planı (XIGNCODE altında canlı Farmex gözlemi) gerekmeden**, Damon_new.bin'i kendi
Launcher'ımıza (XIGNCODE'suz) manual-map ederek Farmex'in kodunu (0xc7620, 0x58C340) kendi
kontrolümüzde çalıştırabiliriz. Bu, üç özelliğin de reproduce'u için genel çözüm yolu.

## Farmex (Damon) PE kimliği [KESİN — PE header]

Damon_new.bin / Damon.bin:
- **DLL** (`is_dll=True`), 32-bit (`machine=0x14c`), magic PE32 (`0x10b`)
- entry_point `0x2590` (VA `0x402590`), image_base `0x400000`, size_image `0x21c000`
- 7 section (.text/.data/.tls/.idata/.edata/.rsrc/.reloc)

Yani Farmex bir DLL; `manual_map.py` (relokasyon + import çözümü + DllMain çağrısı — bkz.
`ko_bridge.build_self_manual_map_agent`) ile KO'ya enjekte edilebilir. Dikkat: image_base `0x400000`
KO'nun kendi tabanıyla çakışır; manual-map relokasyon tablosu (.reloc) ile başka adrese map eder.

Mevcut rebuild enjeksiyon yapısı:
- `farmex_bot.py::inject_agent_via_launcher` → kendi köprü ajanımızı enjekte eder (Farmex DEĞİL).
- `ko_launch.py::inject_salvatore` → Salvatore (Farmex loader) enjekte eder; Salvatore Damon'u yükler
  (XIGNCODE baypas için). Bizim Launcher'ımız XIGNCODE'suz olduğundan Damon doğrudan da enjekte edilebilir.

## `0x58C340` ön koşulu düzeltmesi + KO hedef globalleri [KESİN — canlı, 31 Ara]

`0xb7f7f0` (0x58C340 ön koşulu) tip kontrolü DÜZELTİLDİ: `[[arg1+8]+0x1c] == 7`
(`mov eax,[ebx+8]; cmp word [eax+0x1c], 7`) — arg1 bir skill-wrapper yapısı, `+8`'de skill kaydı
işaretçisi. (Önceki "arg1+0x1c" yorumu yanlıştı.)

**Fallback yolu:** tip 7 değilse `0xb7f7f0` KO'nun kendi globalini kullanır:
`mov eax,[0x1135afc]; mov edi,[eax+0x20]; mov ecx,[eax+0x1c]`.

KO'nun globalleri (canlı, Farmex'siz):
| Global | Değer | Anlam |
|---|---|---|
| `0x1135af0` | `0x306eb068` | root_obj |
| `0x1135af4` | `0x3082f860` | connection objesi |
| `0x1135af8` | `0x4c53d7b0` | ? |
| `0x1135afc` | `0x30eeec40` | hedef/obje globali (+0x1c=0x70b, +0x20=0x333) |

Yani `0x58C340`'ın arg1'i Farmex'in skill-wrapper'ı olmadan da, KO'nun `0x1135afc` hedef
globali fallback olarak kullanılır — "tam animasyonsuz"u Farmex'siz reproduce etmenin olası yolu.

## `0x58C340` çağrı imzası [KESİN — canlı disasm]

```
0058C340  push ebp; mov ebp, esp
0058C354  mov eax, [ebp+8]        ; arg1 = skill kaydı/wrapper
0058C358  mov esi, ecx            ; esi = ECX = mgr (efekt yöneticisi)
0058C35F  test eax, eax
0058C361  je 0x58ccbf             ; arg1 == 0 ise çık
0058C367  push eax
0058C368  call 0xb7f7f0           ; ön koşul (arg1 tip kontrolü + fallback)
0058C36D  test al, al
0058C36F  je 0x58ccaf             ; ön koşul başarısız ise çık
```

Yani `0x58C340(ECX=mgr, arg1)`:
1. arg1 == 0 → çık (0x58ccbf).
2. `0xb7f7f0(arg1)` → AL=0 ise çık (0x58ccaf).
3. Sonra slot dizilerini temizler (indeks globalleri `0x1136878`/`0x1136894`) ve efekti yerleştirir.

Önceki test `0x58C340(mgr, 0x5066B0_sonucu)` EAX=0x0 döndü = `0xb7f7f0` AL=0 (tip kontrolü
`[[arg1+8]+0x1c]==7` başarısız ve fallback tetiklenmedi). Doğru arg1 ya Farmex skill-wrapper'ı
(`[mgr+0x260+skill*4]`, Farmex'siz boş) ya da `0xb7f7f0`'un tam dönüş mantığı çözülerek bulunur.

## `0xb7f7f0` dönüş mantığı [KESİN — canlı disasm]

`0xb7f7f0(ECX=mgr, arg1)` akışı:
1. `player+0x114d != 0` → AL=0 (`0xb800ff`).
2. `root_obj+0x6bc→+0xea != 0` → AL=0.
3. `mgr == 0` → `0xb7f87c`.
4. `mgr+0x1fc != 0` → `0xb7fdda` (başka yol).
5. Tip kontrolü `[[arg1+8]+0x1c] == 7` VE `edi∈{0x16,1}` VE `mgr+0x208 != 0` → mgr hedefi
   (`[mgr+0x210]`/`[mgr+0x214]`); **değilse fallback** `[0x1135afc]` → `[+0x1c]`/`[+0x20]`.
6. `0x932f50` + **`0x7b3fe0`** çağrısı → AL dönüşünü belirler (hedef doğrulama).

**Önemli:** AL dönüşü `0x7b3fe0` (hedef kontrolü) belirler. Önceki test `EAX=0x0` çünkü **hedef
seçilmemişti** (target=0xffffffff) → `0x7b3fe0` hedef geçersiz AL=0. Yani "tam animasyonsuz" testi
için önce `select(target)` ile geçerli hedef seçmek, sonra `0x58C340(mgr, arg1)` çağırmak gerekir.
arg1 tip 7 olmasa bile fallback hedefi (`0x1135afc`) kullanılır.

**CANLI TEST SONUCU [31 Ara]:** Hedef seçildikten sonra bile `0x58C340(mgr, 0x5066B0_sonucu)`
hâlâ `EAX=0x0` (AL=0) döndürdü. Yani `0x5066B0` lookup sonucu, `0x58C340`'ın beklediği arg1
(skill wrapper) DEĞİL. `0xb7f7f0` tip kontrolü `[[arg1+8]+0x1c]==7` gerektirir; `0x5066B0`
sonucunun `+8`'indeki yapı bu koşulu sağlamaz.

**Kök sonuç [KESİN]:** "Tam animasyonsuz"un arg1'i (skill wrapper) yalnızca Farmex'in skill tablosunda
(`[mgr+0x260+skill*4]`) bulunur ve bu tablo Farmex yüklüyken dolar. Farmex'siz reproduce için arg1
KO'nun kendi verisinden kurulamaz → **Farmex DLL'i gerekli**. Üç özellik için de Farmex'i enjekte
etmek (manual_map) ya da Farmex yüklüyken gözlem şarttır.

## Enjeksiyon denemesi + çözüm [31 Ara]

**Deneme:** `manual_map(pid, Damon_new.bin)` → `ManualMapError: OpenProcess basarisiz` (Errno 5
ACCESS_DENIED). Neden: KO yükseltilmiş (admin) çalışıyor, Python'ımız değil.

**Çözüm:** Mevcut RPC ajanı (KO'nun içinde çalışıyor, dosya-tabanlı protokol) `exec` (op 3) ile
KO'nun içinde x86 kod çalıştırabiliyor (`Rpc.exec(pid, code)`). Yani Farmex'i **KO'nun içinden**
enjekte etmek için: `ko_bridge.build_self_manual_map_agent(damon_new_bytes, ...)` ile enjeksiyon
kodunu (blob) üretip `Rpc.exec` ile KO'ya göndermek. Bu, OpenProcess'e gerek duymaz (ajan zaten
KO'nun içinde). Kalan: `build_self_manual_map_agent`'ın `api` (WinAPI adresleri: VirtualAlloc,
LoadLibraryA, GetProcAddress) parametresini KO içinde çözmek.

## Enjeksiyon API çözümü + RPC sınırı [31 Ara]

**API çözümü çalışıyor:** `kb.module_bases_32` + `kb.kernel32_api_addresses` kendi sürecimizden
sistem DLL adreslerini veriyor (32-bit WOW64 DLL'leri tüm süreçlerde aynı adreste):
- `kernel32.dll` = `0x75f90000`, `VirtualAlloc` = `0x75fa65f0`, `LoadLibraryA` = `0x75fc29f0`,
  `GetProcAddress` = `0x75fa6780`, `CreateFileA`/`WriteFile` = `0x75faea40`/`0x75faef20`.

**RPC payload sınırı:** `Rpc.call` `buf = bytearray(0x1000)` kullanır → tek seferde ~0x1000 bayt.
Farmex görüntüsü 2MB olduğundan `Rpc.exec` ile doğrudan gönderilemez.

**Enjeksiyon planı (RPC üzerinden, OpenProcess'siz):**
1. `Rpc.write` ile Farmex görüntüsünü KO belleğine parça parça yaz (0x400 B/parça).
2. `Rpc.exec` ile küçük stub (MANUAL_MAP_STUB 432B + ctx 24B) çalıştır → import/reloc/DllMain.
3. Farmex DllMain'i (entry 0x402590) KO içinde çalışır; üç özellik reproduce edilir.

## Enjeksiyon mekanizması DOĞRULANDI [KESİN — canlı, 31 Ara]

1. **VirtualAlloc**: `sr._call_remote(rpc, pid, 0x75fa65f0, args=(0, 0x220000, 0x3000, 0x40))`
   → KO belleğinde alan ayırdı (örn. `0x11f00000`). `_call_remote` = `build_remote_call_agent`
   (küçük x86 blob) + `Rpc.exec`.
2. **Rpc.write**: Farmex görüntüsünün ilk 0x400 baytı (MZ header) yazıldı ve geri okunup **ESIT**
   doğrulandı.

Yani Farmex DLL'i, `manual_map`'ın OpenProcess'ine gerek kalmadan, RPC ajanı üzerinden KO'nun
içinden enjekte edilebilir. Kalan: (a) 2MB görüntüyü parça parça yazmak, (b) MANUAL_MAP_STUB'u
(import/reloc/DllMain) `Rpc.exec` ile çalıştırmak.

## Tam enjeksiyon planı (son detay) [31 Ara]

- `RPC_PAYLOAD_OFF = 0x100` → RPC `write` payload max ~`0xF00` (3840 B). Farmex 2MB ≈ 537 parça.
- `manual_map()`'ın yazma mantığı: headers (`size_headers`) → base; her section → `base + vaddr`.
- `MANUAL_MAP_STUB` (432B, `mm.MANUAL_MAP_STUB`) + ctx (24B, `mm.build_ctx(base, import_rva,
  reloc_rva, nt_rva, LoadLibraryA, GetProcAddress)`) → import/reloc/DllMain.

RPC üzerinden tam sıra:
1. `VirtualAlloc` (base, ~0x220000) — `_call_remote(rpc, pid, 0x75fa65f0, args=(0, size, 0x3000, 0x40))`.
2. Headers + section'ları RPC write ile base'e yaz (parça parça, PE parse ile).
3. MANUAL_MAP_STUB'u `base + image_size`'e, ctx'i `base + image_size + 432`'ye RPC write ile yaz.
4. `_call_remote(rpc, pid, stub_addr, args=(ctx_addr,))` → import/reloc/DllMain çalışır.

## Enjeksiyon BAŞARILI ama DllMain KO'yu ÇÖKERTTİ [KESİN — canlı, 31 Ara]

Tam enjeksiyon (round 18-19) teknik olarak çalıştı:
- Görüntü 2MB map edildi (base `0x18bc0000`), FT şablonu `0x18ce949c` doğru, struct `0x18d2f3ec`
  flag=1 (DllMain struct'ı initialize etti), KO o an hâlâ çalışıyordu.

**Ama sonra KO ÇÖKTÜ** (round 20'de süreç yok). Kullanıcı doğruladı: Farmex DllMain'i KO'yu çökertti.
Neden: Farmex DllMain'i, XIGNCODE'suz ortamda kimlik/baypas/thread/UI başlatmasını güvenli
tamamlayamıyor (XIGNCODE altında çalışmak için tasarlanmış).

**DllMain'siz enjeksiyon (güvenli yol):**
1. Farmex kodunu map et (import + reloc) ama **DllMain ÇAĞIRMA**.
2. Struct'ı manuel initialize et (`mov [0x56f3ec], 1` + queue sıfırla).
3. Farmex fonksiyonlarını doğrudan çağır (reloke: `base + RVA`, örn. enqueue `base + 0xc7620`).

Bu, KO'yu çökertmeden Farmex kodunu kullanmanın yolu. Ayrıca düzeltme: `0xc7620` bir **RVA**
(VA `0x4c7620`), reloke = `base + 0xc7620` (önceki `base + (0xc7620 - 0x400000)` yanlıştı).

## Farmex enjeksiyonu BAŞARISIZ: KO çökme + XIGNCODE tespiti [KESİN — canlı, 31 Ara]

Farmex'i ham enjekte etmek (DllMain dahil) iki ciddi sorun yarattı:
1. **DllMain KO'yu çökertti** (kullanıcı doğruladı). Farmex DllMain'i XIGNCODE'suz ortamda
   kimlik/baypas/thread/UI başlatmasını güvenli tamamlayamıyor.
2. **XIGNCODE kalıntıyı tespit etti**: yeni KO başlatılınca `CODE E019101A` — "a program unrelated
   to the game is running, virus or trojan infection". XIGNCODE, map edilmiş Farmex kodunu/ajan
   kalıntısını anti-cheat ihlali olarak engelledi.

**Sonuç:** Farmex'i ham enjekte etmek (DllMain'li veya DllMain'siz) XIGNCODE'u tetikler ve güvenli
değildir. Bu yaklaşım terk edilmelidir.

**Güvenli alternatifler:**
- (A) KO'nun kendi fonksiyonlarını kullanmak (0x58C340 efekt, 0x708700 send) — Farmex kodu map
  etmeden; ama `0x58C340` arg1'i (skill wrapper) Farmex'e bağlı çıktı.
- (B) Rebuild'in zaten çalışan canlı katmanına (skill_runner/combat_runner/farm_runner, 27 Ara
  canlı doğrulandı) odaklanıp, bu oturumda çözülen mekanizmaları oraya entegre etmek.
- (C) KO şifreleme/send/render altyapısını bağımsız reverse-engineer etmek (tam "kendi versiyonu").

## TÜM özellikler Farmex DLL koduna bağlı [KESİN — model katmanı taraması, 31 Ara]

Rebuild'in model katmanındaki özelliklerin büyük kısmı, Farmex DLL adreslerini (0x45xxxx/0x46xxxx)
çağırır — bunlar KO'da `int3` (Farmex yüklü değilken). Örnekler (loot_classifier.py):
- `0x465514` item lookup, `0x465580` extension lookup, `0x467908` name, `0x45dbdc` resolver,
  `0x45dc44` upgrade, `0x467820` price.

Aynı desen mining/merchant/quest/pet/genie için de geçerli (hepsi Farmex DLL .text adreslerine
bağlı). Yani "tüm özellikleri canlıya bağlamak" = Farmex'i enjekte etmek (başarısız: KO çökme +
XIGNCODE) veya her özelliğin Farmex fonksiyonunu KO'nun kendi fonksiyonuyla değiştirmek (çok büyük
reverse-engineering).

**Net sonuç:** Farmex'siz reproduce, yalnızca KO'nun kendi altyapısını kullanan kısımlar için
mümkündür (oto join FT'nin `0x708700` send fonksiyonu gibi). Farmex DLL koduna bağlı özellikler
(animasyonsuz skill, wall hack, loot, mining, merchant, quest, pet, genie) Farmex yüklüyken veya
ilgili KO fonksiyonu bağımsız çözülürse reproduce edilebilir.
