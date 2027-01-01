# FarmexBot skill tetikleme, savaş döngüsü ve yardımcı ajan analizleri (27 Aralık 2026)

> **Sonraki bulgu (1 Ocak 2027):** animasyonsuz skill hipotezleri sonuçlandı. Farmex oyunun skill fonksiyonunu çağırmıyor,
> `31 01`–`31 04` paketlerini doğrudan gönderiyor. Bkz.
> [DARK_PURSUER_ANIMASYONSUZ](../../farmex_rebuild/DARK_PURSUER_ANIMASYONSUZ.md).

Bu belge, 27 Aralık 2026 oturumunda skill (Dark Pursuer) tetikleme yolunun
çözülmesi, savaş döngüsü, animasyonsuz/yürürken saldırı araştırması ve bu süreçte
yardımcı ajanlara verilen analiz işlerinin özetini tek yerde toplar. Etiketler:
**[KESİN]** canlı/derleme kanıtıyla doğrulandı, **[HİPOTEZ]** ek doğrulama gerekir.

Canlı ortam: KO PID 35788 (sonra kullanıcı çıktı, Launcher da kapatıldı), root
`0x3234D028`, ctx `0x2A5F97C8`, runtime VA tabanı `0x400000`, exe sha256
`29f3481e...` (boyut 7.010.352 B). Ham runtime dump'ları:
`C:\Temp\farmex_live_20261225\handoff_darkpursuer\` (INDEX.txt + INDEX_extra.txt).

---

## 1. Kısa özet

- **Dark Pursuer doğrudan tetiklendi [KESİN]:** `0x896F80(ctx, hedef_ID, skill_kaydı)`
  çağrısı `AL=1` döndü; ~0,4–0,5 sn sonra MP 350 azaldı; logda "Using Dark Pursuer /
  350 SP Used / [Arrow] [1] / hedef hasar aldı" görüldü.
- **"Casting failed" kök nedeni [KESİN]:** yanlış action ID. Manuel `1` basışı
  `root+0x1170 = 208570 (0x32EBA)` yazıyor; `0x5066B0(208570)` → `0x32CA24C4`
  ("Dark pursuer"). Daha önce kullanılan `108570 (0x1A81A)` → `0x3190B344` aynı adlı
  başka bir kayıttı ve sunucu onu `Casting failed` (mesaj ID `0xFA2`) ile reddediyordu.
- **Menzil [KESİN]:** Menzil denetimi `0x896F80 → 0x895FF0` içindedir; menzil dışında
  `AL=0`, paket gitmez, karakter yürümez. `combat_runner` menzile girmeyi bekler,
  karakteri hedefe yürütmez; canlıda 31,76 birimden cast kabul edildi.
- **Savaş döngüsü [KESİN]:** `cast_loop` varsayılan `max_casts=None` ile hedef
  ölene/kaybolana kadar `cast_gap` (1,8 sn) aralığıyla atar; canlıda 2 cast sonrası
  `target_lost` (öldü), MP -700, koordinat sabit.
- **Yürürken cast [KESİN]:** normal cast yürürken kabul edilir ama hareketi durdurur.
  `resume_move=True` + `resume_delay` (0,5–1,0 sn) ile cast tamamlandıktan sonra aynı
  hedefe hareket komutu tekrar gönderilir; hareket devam eder.
- **Animasyonsuz saldırı [HİPOTEZ/ARAŞTIRMA]:** `0x89D0E0` paket kurucusunun doğrudan
  çağrılması (5 deneme) etkisiz kaldı; `root+0x1170` action timer'ı hemen sıfırlanınca
  cast iptal oluyor. Normal yolda animasyon görünüyor; Farmex'in nasıl gizlediği hâlâ
  açık ve yardımcı ajana derin analiz için verildi.

---

## 2. Skill zinciri (teknik)

### 2.1 Profil / kök / bağlam [KESİN]
- Root slotu `[0x1135ADC] = 0x31F2CE38` (kök nesne). Profil önbelleği aynı exe
  sha256'sına ait; `[0x1135ADC]` → kök nesne, `ctx = [[0x1135ADC]+0x4A8] = 0x2A5F97C8`.
- Bilinen profil slotları: `+0x44=0x1135ADC` (root slotu), `+0x50=0x1135A28` (aktör
  ağacı), `+0x54=0x708700` (paket gönder), `+0x64=0x7A5560` (saldırı izni kontrolü),
  `+0x80=0x5066B0` (skill lookup), `+0x90=0x4FA1D0`, `+0xA8=0x896F80` (dispatch),
  `+0xB4=0x8269A0`, `+0x114=0x827F80` (hareket/action güncelleme).
- `0x5066B0` aslında `[0x1135A08]+0x10`'daki kırmızı-siyah ağaçta `action_id` arar
  (düğüm `+0x10=key`, `+0x14=değer=skill kaydı`) [KESİN, ajan raporu + canlı].

### 2.2 Action ID ve kayıtlar [KESİN]
- Şema: `action_id = sınıf_kodu * 1000 + skill_no`. Archer için canlı karakterde
  prefix **208**; Dark Pursuer = `208*1000+570 = 208570 (0x32EBA)`.
- `0x5066B0(208570)` → `0x32CA24C4`: ad "Dark pursuer", `+0x74=7` (tip), `+0x80=0x15E`
  (350 SP), `+0x94=0xD`, `+0xAC=2`, `+0xB0=0`, `+0xC4=0x1A81A` (iç ID kopyası).
- `0x5066B0(108570)` → `0x3190B344`: ad yine "Dark pursuer", `[0]=0x1A81A`, `+0xAC=2`,
  `+0x94=0xD`; ancak sunucu bu kaydı reddediyor (`Casting failed`).
- Manuel `1` basışı bellek örneklemesi: `root+0x1170` 208570 (0x32EBA) oldu; ~0,42 sn
  sonra MP 3027→2677 düştü; hedef bir süre sonra `0xFFFFFFFF` oldu.

### 2.3 Dispatch ve tip-7 yolu [KESİN]
- `0x896F80`: `ECX=ctx`, `arg1=[ebx+8]=hedef ID` (int; self için -1), `arg2=[ebx+0xC]=skill
  kaydı`, `ret 8`, dönüş `AL` bool. `[ctx+0x1D0] > 0` ise 0xFA2 "Casting failed" + AL=0.
- Tip tablosu: `[skill+0x74]` → `0x899F9C` bayt tablosu → `0x899F60` dword tablosu; tip 7
  → `0x899959`.
- Tip 7: `0x5619C0(actor)` durum kontrolü, `0x7A5560(root, actor)` saldırı izni,
  `0x895FF0(ctx, skill, actor, xyz, 1)` menzil/LOS, sonra `0x894BE0(ctx, skill,
  [actor+0x6A0])`. `0x894BE0`'in dönüşü kontrol edilmez; `0x896F80` başarıda `AL=1` döner.
- `0x894BE0` tip-2 yolunda (`[skill+0x94]!=0` → `0x895717`): `root+0x1170=action_id`,
  `root+0x1178=0`, `ctx+0x50=hedefID`, `root+0x660=hedefID`; `0x7A5E80(hedefID,0)`;
  `0x8CE980(...)` çağrıları; `0x827F80(1,1)` (koşullu) ve `0x827F80(1,0)`;
  `0x916090(ECX=kök, actor, 0x1A/0x1C, skill)`; sonra `0x89D0E0` (9 arg, 48 bayt paket)
  → `0x708980(ptr,48)` + `0x708700(ECX=[0x1135AF4], ptr, 48)`.

### 2.4 48 baytlık skill paketi (düzeltilmiş) [KESİN, ajan disasm + canlı]
| Ofset | Değer |
|---|---|
| 0 | `0x31 + [0x1135670]` |
| 1 | `1` (arg1) |
| 2..5 | `action_id` (0x32EBA) |
| 6..9 | oyuncu ID (`[root+0x6A0]=0x4E1`) |
| 10..13 | hedef ID |
| 14..25 | koordinat int (0,0,0) — hedefli skill'de normal |
| 26..29 | arg6=0 |
| 30..33 | arg7=0 |
| 34..41 | sabit 0 |
| **42..43** | `0xD` (kısa word = `[skill+0x94]`) |
| 44..47 | sabit 0 |
- Frame: `0x708700` çerçeveye `0xAA55` başlangıç + `size(word)` + payload + `0xAA55`
  bitiş koyar (toplam size+6) [KESİN, ajan raporu]. `0x708980` ayrıca debug/log paketi
  (0x0872 başlıklı) üretir [HİPOTEZ/ajan].

### 2.5 Tick ve zamanlayıcılar [KESİN]
- Savaş tick'i `0x9292C0` civarındadır (`0x929E00` fonksiyon ortası etikettir; runtime
  dump `9292c0_combat_tick_head_*.bin` bu turda eklendi).
- `root+0x1170 != -1` iken ana döngü `0x92ADFE`'de `root+0x1178 += [0x111c1A0]` yapar
  (action/animasyon zamanlayıcısı).
- `root+0x1174` pending skill alanı: tick cooldown (`root+0xCF8` + `[skill+0x94]/1000` +
  `[0x105F070]`) sonrası `0x896F80` çağırır, ardından `root+0x1174=0`, `root+0xCF8=şimdi`.

---

## 3. Savaş döngüsü (combat_runner.py)

Modül: `farmex_rebuild/combat_runner.py`; test: `test_combat_runner.py`.

- `actor_position(rpc, pid, target_id)`: `0x5057C0(ECX=[0x1135A28], target_id, 1)` →
  aktör ptr; `+0x3CC/+0x3D4` float X/Y.
- `target_distance(rpc, pid, root)`: `root+0x660` hedef ID (0/0xFFFFFFFF→None);
  oyuncu `root+0x3CC/+0x3D4` ile Öklid mesafe.
- `combat_tick(...)`: `no_target` / `out_of_range` (max_range=40 ön filtre, skill
  çağrısı yok) / `cast_accepted` / `cast_rejected` / `error`.
- `wait_and_cast(...)`: hedef menzile girince tek `use_skill`, `poll` aralığı, timeout.
- `cast_loop(...)`: `max_casts=None` (varsayılan) → hedef ölene/kaybolana kadar
  `cast_gap=1,8 sn` aralığıyla tekrar; `target_lost`, `target_changed`, `max_casts`,
  `timeout`, `error` durumları. **Hareket çağırmaz** (varsayılan).
- `resume_move=True, resume_delay=1.0`: cast öncesi `moving=1` veya `state=2` ise cast
  sonrası `resume_delay` kadar beklenip aynı `dest`e `0x827F80` hareket komutu tekrar
  gönderilir (`read_move_state`, `send_move_command`).
- `session_driver.py`: `wait_and_cast` ve `cast_loop` delegasyon metodları eklendi.

### Canlı doğrulama kayıtları [KESİN]
| Hedef | Mesafe | Sonuç | MP | Koordinat / süre |
|---|---|---|---|---|
| 0xD366 | ~3,6 | `cast_accepted` (`0x3234D001`), log 350 SP + hasar | 3027→2710 | sabit |
| 0xD368 | 19,9 | `wait_and_cast` → accepted | 3027→2677 | 1503,75/561,78 sabit |
| 0xD365 | 2,7 | `cast_loop(max_casts=2)` 2 cast | 3027→2327 | 1496,39/554,73 sabit, 3,59 sn |
| 0xD368 | 14,8 | `cast_loop` 1 cast → `target_lost` (öldü) | 3027→2710 | 1488,01/552,09 sabit |
| 0xD368 | 29,98→25,6 | `cast_loop` 2 cast → `target_lost` | 2746→2112 | 1548,95/558,0 sabit, 6,85 sn |
| 0xD364 | 31,39→27,49 | `cast_loop` 2 cast → `target_lost` | 3027→2393 | 1539,14/554,58 sabit, 6,84 sn |
| 0xD364 | 31,76 | yürürken cast + `resume_delay=1.0` | 3027→2677 | hareket 1551,27/536,64'e tamamlandı |
| 0xD368 | 18,05→18,41 | yürürken cast + `resume_delay=0.5` | 3027→2677 | hareket 1526,87/545,59'a tamamlandı |
| 0xD368 | 5,86→8,96 | yürürken cast + `resume_delay=0.5` (tekrar) | 3027→2677 | hareket 1519,70/539,32'ye tamamlandı |

---

## 4. Animasyonsuz / yürürken saldırı araştırması

### 4.1 Deneyler
1. **Normal `0x896F80` [KESİN]:** cast çalışır; ayakta animasyon görünür, yürürken
   hareket durur (`moving=0,state=0`).
2. **Doğrudan `0x89D0E0` [KESİN]:** aynı 9 argümanla (arg1=1, arg2=0x32EBA, arg3=0x4E1,
   arg4=hedef, arg5=&(0,0,0), arg6=0, arg7=0, arg8=root, arg9=0xD) çağrıldı; `EAX=0`.
   Tek denemede ve hedef 0xD364'e 0.6 sn arayla 5 denemede MP/log/hedef değişmedi;
   hedef ölmedi. Bağlantı nesnesi `+0x140/+0x141` normal cast'teki gibi değişti; bu
   paket gönderildiğini tek başına kanıtlamaz (periyodik trafik olabilir).
3. **`root+0x1170` sıfırlama [KESİN]:** cast sırasında `0x1170=0x32EBA` iken hemen
   `0xFFFFFFFF` yazıldı → cast tamamlanmadı (MP 3027 kaldı), hareket durdu. Yani
   `0x1170/0x1178` action timer'ı cast tamamlanması için gerekli.
4. **Yürürken cast + hemen hareket [KESİN]:** `resume_delay=0` → cast iptal (AL=1 ama
   MP 3027 kaldı), hareket hedefe ulaştı.
5. **Yürürken cast + gecikmeli hareket [KESİN]:** `resume_delay=0.5/1.0` → MP -350,
   hareket tamamlandı; **ancak kullanıcı gözlemine göre animasyon yine görünüyor**.
6. **`0x827F80(1,0)` tek başına [KESİN]:** yürüyen karakteri durdurmadı; hareket normal
   tamamlandı (hareketin durması başka bir cast yan etkisi).

### 4.2 Açık sorular
- 0x894BE0 içindeki hangi yan etki animasyonu ve hareket durmasını tetikliyor:
  `0x8CE980` mi, `0x827F80(1,1)/(1,0)` mi, `0x916090` mı, `root+0x1170/0x1178` mi,
  yoksa sunucu yanıtını işleyen handler mı? Hangisi sunucu kabulü için zorunlu?
- `0x89D0E0` doğrudan çağrıldığında neden etkisiz (eksik ön paket/durum/argüman)?
- Farmex'in animasyonsuz yolu başka bir fonksiyon/bayrak/alan mı kullanıyor
  (profil `+0x60..+0x150` fonksiyonları: 0x886D80, 0xB8D260, 0xB8EB50, 0xB782B0,
  0xDD8570, 0x9577C0, 0x55ECB0, 0x9573B0, 0x511AC0, 0xBE80D0, 0x8737C0, 0x7DEA80,
  0xC1A440, 0x960F60, 0xB91290)?

### 4.3 Bu araştırma için verilen dump'lar
`handoff_darkpursuer/` içinde: `896f80_*`, `894be0_*`, `895ff0_*`, `89d0e0_*`,
`899fd0_*`, `929e00_*` (0x1700), `7a5560_*`, `8969c0_*`, `5066b0_*`, `916000_*`,
`708700_*`, `708980_*`, **yeni:** `8ce980_*` (0x2200), `827f80_*` (0x1400),
`8269a0_*` (0x1600), `9292c0_*` (0xB40), `7a5e80_*` (0xE0).
Not: `README_animasyon_derin_analiz.md` diğer ajana verilen görev notudur.

### 4.4 Yardımcı ajanın deep-dive raporu (`Animasyonsuz_Skill_Deep_Analiz.md`)
Rapor 27 Ara'da teslim edildi (`deepseek-harness\default-workspace\`; yanında
`disasm_dumps.py` ile dump'ları anotasyonlu disassemble eder). Öne çıkanlar:
- **Animasyon kaynağı [KESİN/disasm]:** `0x8CE980` (8 arg, `ret 0x20`) istemci görsel
  efekt yöneticisi nesnesi kurar (`[0x1135AC8]`, `0x8CA730`, `0x8CA330`, `0x4F43B0`
  liste append) → görünür animasyon buradan gelir; sunucu kabulüyle ilgisi yoktur.
- **Hareket durması adayı [HİPOTEZ]:** `0x827F80` action güncellemesi `0x385` (901)
  opcode'lu 2 baytlık paketi `0x708980`+`0x708700` ile gönderir ("aksiyon başladı");
  asıl hareket durması `0x827F80(1,1)` koşullu dalı veya `0x8CE980`'in `state` etkisi
  olabilir (kesin ayrım için ek dump).
- **Sunucu kabulü için zorunlu görünenler:** `root+0x1170=action_id` (canlı doğrulandı),
  `0x89D0E0` skill paketi (canlı doğrulandı) ve muhtemelen `0x827F80`'ın `0x385`
  el sıkışması. `0x8CE980` ve `0x916090` istemci yan etkisi olup atlanabilir.
- **Doğrudan 0x89D0E0 neden etkisiz [HİPOTEZ]:** `0x385` el sıkışması ve cast durumu
  (`root+0x1170`, `ctx+0x50`, `root+0x660`) atlanıyor; arg1=2/3 farklı bir log/lookup
  dalıdır, skill paketi yerine geçmez.
- **Farmex'in eski yolu [KESİN/repo]:** `0x553EE4` ayrı bir dispatch'tir (arg sırası
  `(lookup, actor_id)`); güncel aday profil `+0xBC = 0x886D80` (eski `0x88EB50`'ye en
  yakın adres). `rogue_special_execution.py` dispatch sonrası yalnız `0x561F7E/80/84`
  kilit alanlarını yazar; animasyon/efekt çağrısı yoktur.
- **Önerilen minimal sekans [HİPOTEZ]:** `0x5066B0(208570)` → `root+0x1170=action_id`
  → `0x827F80(root,1,0)` (0x385) → `0x89D0E0(9 arg)`; `0x8CE980` atlanır. Alternatif:
  `0x886D80` dispatch doğrudan `0x89D0E0`'i animasyonsuz çağırıyor olabilir.
- **İstenen ek dump'lar (oyun kapalı olduğu için sonraki oturumda alınacak):**
  `0x886D80` (0x1200), `0x8737C0` (0x800), `0xB8EB50` (0x1000), `0xB782B0` (0x1000),
  `0xDD8570` (0x1000), `0x9577C0` (0x800), `0x55ECB0` (0x800), `0x9573B0` (0x800),
  `0x511AC0` (0x800), `0xBE80D0` (0x800), `0x7DEA80` (0x800), `0xC1A440` (0x800),
  `0x960F60` (0x800), `0xB91290` (0x800), `0x8F6AF0` (0x600), `0x81A430` (0x400),
  `0x8CA730`/`0x8CA330` (0x800).
- **Hazırlanan canlı deney:** `C:\Temp\farmex_live_20261225\try_animless_minimal.py`
  (kök alan yazımları + `0x827F80(root,1,0)` + doğrudan `0x89D0E0`; MP/log/hedef ve
  kullanıcı animasyon gözlemi). Oyun yeniden açıldığında tek deneme yapılacak.

### 4.5 v3 raporu ve yeni canlı deneyler (27 Ara ~14:00–14:35, KO PID 20832)
Diğer ajanın v3 raporu (`Animasyonsuz_Skill_Deep_Analiz.md`, güncel):
- **Gerçek saldırı tetikleyicisi `0x916090` → `0x920C00` (arg1=6) → `0x8FF9E0`**;
  `0x89D0E0` bu yolda gereksizdir (canlı A: 0x916090 tek başına saldırıyı yaptı).
- `0x385` paketi yalnız `[root+0x134]==0xE` dalında; normal cast'te (state=6) gitmez.
- Animasyon `0x920C00` tail'inde `0x644BA0` çağrısından gelir (0x644A50 değil).
- `0x8FF9E0` içindeki vtable çağrıları: `+0x3C` = `0x926AA0` (aksiyon objesiyle),
  `+0x18` = `0x920C00` (recursive), `+0x78` = `0x91ECF0`; bunların dökümleri
  `handoff_darkpursuer\INDEX_extra4.txt` olarak alındı (0x926AA0, 0x91ECF0, 0x913DC0,
  0x8FE170).
- `0x8FFB20` ayrı pose/action yardımcısı: arg1 6→action 0x4E21, 0xE→0x4E22;
  `0x4FA1D0([0x11359F8], action)` → `vtable+0x3C(action,1)`; AL=1 ise `root+0x6E1=1`,
  `root+0x6E4=0x4E21`; sonra `0x8FE170`, `vtable+0x18(0,1,0,1,-1,-1)`, `0x913DC0`,
  `vtable+0x78`. Doğrudan paket gönderimi yok.

Canlı deneyler (hedefler `farm_runner` ile otomatik seçildi):
- **Kontrol (önceki):** yalnız `0x916090` atomik → MP 3027→2677, hedef öldü, animasyon+vuruş.
- **state:** `0x916090` sonrası hemen `root+0x134=0`, `root+0x13C=0` → MP 3027 sabit, hedef
  canlı; saldırı iptal.
- **animonly:** `0x916090` sonrası hemen `root+0x580/584/588/58C=0` (134/13C'ye dokunulmadı) →
  `s134=6` ~0.5 sn, `anim580=0` sonra `0x5C`'ye döndü; MP 3027 sabit, hedef canlı. Ekran:
  **“Using Dark Pursuer” + animasyon görüldü**, fakat SP düşmedi ve hasar gitmedi.
- **Doğrudan `0x8FFB20(ECX=root, 6, 0)` atomik** (durum yazımları + 134=6) → `root+0x6E1=1`,
  `root+0x6E4=0x4E21`, `anim580=0`, `s134` kısa sürede 0; MP 3027, hedef canlı; ekranda
  hiçbir şey görünmedi.
- Sonuç: `root+0x580..58C` ve `root+0x134=6` saldırının tamamlanması için gerekli; bunları
  çağrı sonrası sıfırlamak animasyonu değil saldırıyı iptal ediyor. “Using Dark Pursuer”
  mesajı ve animasyon, SP/hasardan önce istemci tarafında tetiklenebiliyor.

---

## 5. Yardımcı ajanlara verilen işler ve çıktıları

Çıktı klasörü: `C:\Users\hakan\OneDrive\Belgeler\deepseek-harness\default-workspace\`.

1. **`DarkPursuer_Casting_Failed_Analizi.md`** (27 Ara 12:03, 13,3 KB)
   - 0x896F80 ABI, tip tablosu, tip 7 → 0x899959, 0x899FD0'in 0x896F80 içinden
     çağrılan alt-dispatch olduğu, tick/pending skill akışı, 48 baytlık paket düzeltmesi
     (arg9 word [42..43]), "Casting failed" mesajının istemci 0xFA2 noktalarının hepsi
     AL=0 döndürdüğü için sunucu mesajı olduğu.
   - **Canlı bulguyla düzeltme:** rapordaki "sunucu state/zamanlama reddi" hipotezi
     yanlış çıktı; gerçek neden yanlış action ID (108570 yerine 208570) idi. Rapor yine
     de çağrı zinciri/paket düzeni için temel referans oldu.
2. **`Loot_ve_Aktor_On_Analiz.md`** (27 Ara 12:27, 15,3 KB) — loot/aktör/skill ön analizi.
3. **`Loot_Aktor_Skill_Detayli_Analiz.md`** (27 Ara 13:02, 17,7 KB)
   - Loot bundle kaydı (84 B), loot opcode'ları `0x23` (gelen kutu), `0x24` (kutu aç),
     `0x26` (item al; 10 B şablon), coin item ID `900000000`, loot yaşam döngüsü
     (mesafe 16/80, 1000 ms retry, 16999 ms expiry), item lookup/isim zinciri (eski
     adresler), sınıflandırıcı alanları.
   - Skill: 0x5066B0'in `0x1135A08` tablosunda RB-tree lookup olduğu; 0x8969C0 sınıf
     grubu kontrolü (`[slot+0x50]/10`, `[skill+0x8C]`); 0x7A5560 saldırı izni ve aktör
     alanları; 0x895FF0 menzil/LOS (0xFAE/0xFA9); 0x916090 attack helper; 0x708700
     çerçeveleme (`0xAA55`); aktör ofset haritası; sınıf kodları ve prefix tablosu
     (0x66/0xCA Rogue, 0x6B/0xCF, 0x6C/0xD0); globaller (0x1135A08 skill tablosu,
     0x1135A1C oyuncu aktörü, 0x1135A28 aktör ağacı, 0x1135ADC root slotu,
     0x1135AF4 bağlantı).
   - **Canlı kanıtla farklar:** (a) Rapor El Morad Archer = 108570, Karus = 208570
     diyor; bizim canlı karakterde manuel hotkey **208570 (0xD0)** yazdı ve bu kayıt
     çalıştı, 108570 reddedildi → ulus/sınıf eşlemesi canlı karakterin ulusuyla birlikte
     yeniden doğrulanmalı. (b) `0x895FF0` menzilinin `[skill+0xB4]` olduğu ifadesi
     Dark Pursuer kaydında `+0xB4=0` olmasıyla ve 31,76 birimde kabul edilen cast ile
     çelişiyor; tip-2 dalı silah menzili (`0x4FA1D0` kaydı `+0x10`) kullanıyor olabilir
     (ek canlı test gerekir). (c) `0x9292C0` giriş dump'ı bu turda eklendi.
4. **Animasyonsuz skill deep-dive — TESLİM EDİLDİ (27 Ara):**
   `Animasyonsuz_Skill_Deep_Analiz.md` (+ `disasm_dumps.py`, `disasm_dumps.py`'nin
   ürettiği anotasyonlu `.asm` çıktıları) ve görev notu
   `README_animasyon_derin_analiz.md` + yeni dump'lar (0x8CE980, 0x827F80, 0x8269A0,
   0x9292C0, 0x7A5E80). Özeti §4.4'tedir.

---

## 6. Repo durumu ve doğrulama

- Commit'ler (origin/main): `42e5fcb` (game_state + hareket), `65adb14` (skill_runner,
  Dark Pursuer canlı), `ec642f6` (combat_runner + wait_and_cast), `06513e2` (max_casts=None
  + session_driver cast metodları), `bbb3f5a` (resume_move + araştırma notları),
  `36ca3fd` (doğrudan paket/animasyon zamanlayıcı deney notları).
- Testler: **5240 OK** (`python -m unittest discover -s farmex_rebuild -p "test_*.py"`),
  `compileall` OK, manifest **1715/1715 doğrulandı** (bu belge eklenince 1716/1716).
- Yeni dosyalar: `farmex_rebuild/skill_runner.py`, `combat_runner.py`,
  `test_skill_runner.py`, `test_combat_runner.py`; `session_driver.py` güncellendi.
- Canlı betikler: `C:\Temp\farmex_live_20261225\` (`try_skill_runner_live.py`,
  `live_cast_until_dead.py`, `test_cast_while_moving_resume.py`, `test_animless_cast.py`,
  `test_direct_kill.py`, `sample_manual_cast.py`, `probe_skill_map.py`, ...).
- **Canlı oyun/Launcher şu an kapalı** (kullanıcı çıktı, Launcher kapatıldı); yeni canlı
  test için oyunun yeniden açılması gerekir.

---

## 7. Açık işler / sonraki adımlar

1. **Animasyonsuz skill deep-dive** (yardımcı ajan + biz): 0x894BE0 yan etkilerini
   tek tek eleyip sunucu kabulü için minimum çağrı kümesini bulmak; `0x89D0E0` doğrudan
   çağrısının neden etkisiz olduğunu çözmek.
2. **Loot:** `0x103EBC8`, `0x122E400`, `0x122E264`, `0x11ABB80` adaylarını salt-okunur
   okuyup 84 B'lik kayıt/8 item ID desenini doğrulamak; `0x26` pickup paketi için canlı
   (veya 0x708700 giriş gözlemiyle) doğrulama; loot listesi okuyucusu + toplama döngüsü.
3. **Aktör okuma:** aktör adı/HP/kind alanlarını canlı doğrulamak; hedef seçme
   fonksiyonu (Z tuşu yerine) ve etraftaki düşmanları listeleme.
4. **Skill çeşitliliği:** Archer prefix 208 için action ID taraması (`0x5066B0(208000+n)`),
   diğer skill'lerin menzil/SP/cooldown alanları; menzil formülünün canlı testi
   (30–40 birim aralığında kabul/ret sınırı).
5. **Ürünleştirme:** savaş döngüsünün `ObservedSessionDriver` + arka plan heartbeat ile
   uzun süreli çalıştırılması (yürürken `resume_move=True`), GUI/panel bağlantıları.
