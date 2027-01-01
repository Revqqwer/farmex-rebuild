# Damon — Çekirdek Motor (AI Beyni) Derin Analizi

Statik analiz (Damon_new.bin, 2.064.896 B). Botun karar omurgasının komut düzeyinde
çıkarımı: kare-başı ana döngü → mod dağıtıcısı → savaş karar zinciri → sınıf saldırı
yönlendirmesi. Adresler VA (RVA+0x400000). Captcha alt sistemi kapsam dışı.

## Omurga (çağrı zinciri)

```
0x470118  kare-başı ana döngü   (cag=0 → enjekte edilen hook; oyunun her karesinde çalışır)
   └─ 0x46fa0c  normal saldırı ana döngüsü
         ├─ 0x40d308  hedef edinme durum makinesi
         ├─ 0x40e3ac  hareket (dolaşma / moba koşma / takip)
         └─ 0x40d63c  sınıfa göre saldırı dağıtımı
```

`0x470118`'in doğrudan `call` çağıranı yoktur; oyunun fonksiyon tablosuna **kanca olarak** konur.
Kuran komut: karakter seçim ekranı kancası içinde `0x412D9F`–`0x412DAF` (`push 0x470118`, hedef
`[0x55e980]`, `call 0x46c524`).

## 1) Kare-başı ana döngü — `0x470118`

Her karede sırayla (özet):

1. `45eb30` oyun belleğinden durum okuma (enjekte süreç içi erişim).
2. `46f9a8` denetim bağlantısı hazır mı + ilk karşılama; `46f8c4` bot penceresini kur.
3. `46f958` CPU tasarrufu beklemesi + **bütünlük denetimi**; `408bf8` istatistikleri 200 ms'de güncelle.
4. `4634b4` oyun sunucusuna bağlı mı; `45a4ac` kopunca alarm/kapatma/geri sayım/yeniden bağlan.
5. `4653f4` **duvar geçme (WH)** aç/kapa; `4fce4c` **skill bekleme (cooldown) kaldırma** kaydı.
6. `40ae2c` bot başlat/durdur; `45aaec` yeniden girişte PM/sohbet.
7. `4f27bc` ada göre rota yükle/başlat; `465430` koordinata yürü.
8. `46ff34` **captcha zinciri — kapsam dışı, incelenmedi** (burada sadece döngüdeki yeri belirtiliyor).
9. `4597ac` bekleyen eşya kullanımları; `4c78b0` gecikmeli paket kuyruğunu gönder.
10. `50701c`/`47168c` VIP depo / banka döngüleri.
11. `4f50b0` işaretli itemları sil; `45b44c` **etkinliklere otomatik katıl** (Chaos, BDW, Knight Royale, FT, UTC…).
12. `459ad4` **koruma denetimleri**: NP, para, seviye, saat, parti, yardım sohbeti.
13. **Mod dağıtıcısı:**

| Çağrı | Fonksiyon | Mod |
|---|---|---|
| `4706aa` | `0x46fa0c` | Normal saldırı |
| `4706bf` | `0x47c36c` | Maden (mining) |
| `4706d5` | `0x4fee20` | Upgrade / çanta doldurma |
| `4706e6` | `0x46fdb0` | Pazar (market) |
| `4706fb` | `0x471e7c` | Eşya kırma |

## 2) Normal saldırı döngüsü — `0x46fa0c` (karar sırası)

1. `417344` **oto-loot**: kutu aç, içeriği al, eskiyeni sil.
2. `4f1c54` ölünce bekle + yeniden doğ.
3. `4f27bc` rota yükle/başlat; `4f1dc4` rota yürüt (kaçış, tedarik mesajı, slota dönüş).
4. `4f3ea0` **tedarik gerekli mi**: çanta, ağırlık, onarım, eksik eşya.
5. `46df34` **yabancı/düşman oyuncu görülünce tepki**.
6. `4c6ca8`/`4c6af4` Monster Stone: bölgeye gir, hedefe/merkeze yürü.
7. `465360`/`4cb8c4` parti sayısı + üyelerin kimlik/sınıf/HP/ad okuma.
8. `45ab98` Genie denetimi; `40f360` dönüşüm skilli; `40fd0c` pet çağır/besle.
9. `459934` **oto stat & skill puanı dağıtımı** (500 ms).
10. `40f2f0` POT döngüsü; `40f548` DC/EXP Flash kartı (≥2 sn); `40f62c` oto scroll/iksir (2 sn).
11. **`40d308` hedef edinme → `40e3ac` harekete geç → `40d63c` sınıfa göre saldırı.**
12. `45dc58` flood (süreli mesaj); `4c057c`/`42380c` pazar tarayıcı/seçimi.

## 3) Hedef edinme durum makinesi — `0x40d308`

Bir **bot-durum nesnesi** (`this` = [ebp+8]) üzerinde çalışır. Çıkarılan alan haritası:

| Ofset | Anlamı |
|---|---|
| `this+0x38` | bot aktif (0 → çık) |
| `this+0x84` | duraklat bayrağı |
| `this+0x30` | hedef kipi: **1=elle, 2=en yakın, 3=parti liderinin hedefi** |
| `this+0x118` | mevcut hedef kimliği |
| `this+0x11c` | mevcut hedef (ikincil kimlik) |
| `this+0x128` | hedef-var bayrağı |

- Kip 1 (elle): `4633ac` seçili hedef kimliği → `46578c` varlık arama → `4659b0` saldırılabilir mi → uygunsa hedefi yaz.
- Kip 2/3: `40b2b4` mob listesini hazırla → `40ba68` mevcut hedef bırakılsın mı (ölüm, görünmezlik, kutu bekleme, mesafe) → `[0x55e378]/[0x55e37c]` GetTickCount tabanlı bekleme zamanlayıcısı.

## 4) Sınıfa göre saldırı dağıtımı — `0x40d63c` — KRİTİK BULGU: iki saldırı yolu

Oyuncunun **sınıf adı string'ini** (oyun içi `4634e4` ile okunur) "Rogue"/"Priest"/"Warrior"/
"Mage"/"Kurian" ile karşılaştırıp ilgili işleyiciye yönlendirir. Her sınıfın **iki ayrı yolu** var:

- **Legal yol:** oyunun kendi skill fonksiyonunu çağırır (istemci eylemi gibi görünür, tespiti zor).
- **Paket yolu:** ham skill paketini doğrudan sokete yazar (hızlı, ama tespit edilebilir).

| Sınıf | Legal yol | Paket yolu |
|---|---|---|
| Mage | `0x49c498` | `0x49c640` |
| Priest | `0x4d7800` | `0x4d765c` |
| Rogue | `0x4e2198` | `0x4e4098` |
| Warrior | `0x5094c0` | `0x509268` |
| Kurian | `0x472620` | `0x47254c` (yalnızca temel vuruş) |

Bu legal/paket ikiliği, daha önce opcode haritasında görülen `31 03` skill paketlerinin
(paket yolu) ne zaman kullanıldığını açıklar: bot, ayara göre ya oyunun fonksiyonunu çağırır
ya da paketi kendi üretir. En düşük seviye atomik eylem `0x40db4c` (mesafe+süre uygunsa temel
vuruş "R" paketi).

## Sonuç

Damon'ın karar mimarisi baştan sona çıkarıldı: enjekte edilen kare-başı hook → koruma/bakım
fazları → beş moddan birine dağıtım → savaş modunda loot/tedarik/parti/destek → hedef edin →
hareket et → sınıfa özel saldırı (legal veya paket). Bot-durum nesnesinin çekirdek alanları
haritalandı. [[damon_paket_opcode_haritasi_20270101]], [[damon_skill_id_kodlamasi_20270101]] ve
[[damon_rota_ve_formlar_20270101]] bu omurganın yaprak düğümlerini ayrıntılandırır.
