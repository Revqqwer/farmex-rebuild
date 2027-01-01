# Damon — Koruma (Safety) ve Yeniden Bağlanma Alt Sistemleri

Statik analiz (Damon_new.bin). Kare-başı ana döngünün mod-dışı iki büyük bileşeni: koruma/güvenlik
denetimleri (`0x459ad4`) ve bağlantı kopması/yeniden giriş (`0x45a4ac`). Omurga:
[[damon_cekirdek_motor_20270101]]. Adresler VA.

> Not: "anti-CR" (captcha tepkisi) ayarları (`rdAntiCRDisconnect`, `chanticr*`) ve captcha
> algılama/çözme zinciri kalıcı olarak kapsam dışıdır; burada yalnızca var oldukları belirtilir,
> mekaniği incelenmez.

## Koruma denetimleri — `0x459ad4`

Ayarlar `0x59AD4`'te okunur: `chNPControl`, `chCoinControl`, `chLevelKontrol`, `chGameCloseClock`,
`chPartyCountAlarm`, `chPartyCountBotStop`, `chHelpChatBuff/AC/Cure/SW`, `chDevilItemAlarm`,
`chNoLootedItemAlarm`. Zincir:

| Denetim | Eylem |
|---|---|
| **NP** (`463494`) | eşik aşılınca bot dur + `/Town` (`4663bc`) |
| **Para** (`463308`) | coin sınırı aşılınca bot dur + `/Town` |
| **Seviye** (`4633ec`) | hedef seviyeye ulaşınca bot dur + `/Town` |
| **Saat** (`_time`/`_localtime`) | `chGameCloseClock`: belirlenen saatte **`TerminateProcess`** (oyunu kapat) |
| **Parti sayısı** (`465360`) | alarm (`404278`) ve/veya bot durdurma |
| **Yardım sohbeti** | buff yok (`46504c`) / AC yok (`4650e0`) / üzerinde zararlı etki (`465174`) → `4c9a84` sohbet paketiyle partiden buff/cure/AC iste |
| Devil eşyası / ganimetsizlik | alarm |

İlgili: `0x6DBF4` çevredeki 3000 kimliği tarayıp oyuncu/düşman/kara-liste denetimi;
`0x6CDC8`/`0x6CED4` ad beyaz/kara listede mi; `0x58228` 75 koruma ayarı (`chPartyBlock`,
`chTradeBlock`, `chTBLNoCastingFailed`).

## Bağlantı kopması / yeniden giriş — `0x45a4ac`

Sunucu bağlantısı koptuğunda (`4634b4` "bağlı mı" negatifken ana döngüden çağrılır):

1. `40ae2c` botu durdur; oyun belleğini oku/yaz (`45ed38`) — durum temizliği.
2. **`41334c` yeniden giriş için karakter sırası + sunucu bilgisini saklama** (hangi slot/sunucu).
3. **`46e52c` / `46e998` diğer/listedeki oyun süreçlerinde çıkış kodu çalıştırma** — **çoklu-istemci**
   yönetimi: kopunca yönetilen diğer KO süreçlerini de düzgün kapatır.
4. `404278` alarm.
5. **`WinExec` (`50ec9a`)** ile istemciyi/loader'ı **yeniden başlatma**.
6. `GetCurrentProcess` + **`TerminateProcess`** ile ölü süreci kapatma.
7. Kayıtlı karakter/sunucuya **otomatik yeniden giriş** (TTabSheet sayfa indeksi ile hesap sekmesi).

Bu, aşamalı başlatma zincirine bağlanır: WinExec ile yeniden başlatılan loader, tekrar
Stephan→Salvatore→Damon enjeksiyon zincirini kurar ([[FarmexBot_dosya_baglanti_haritasi_20270101]]).

## Bağlantılar

- **Çoklu-istemci:** `46e52c`/`46e998` birden çok KO sürecini yönettiğini gösterir; kopma hepsinde
  temizlik tetikler. Farm çiftlikleri için çoklu pencere desteği.
- **Zamanlı kapatma:** `chGameCloseClock` + `TerminateProcess`, belirli saatte oturumu sonlandırma
  (gözetimsiz çalışma güvenliği).
- **Yeniden giriş:** `41334c` sakladığı slot/sunucu bilgisiyle WinExec sonrası otomatik login —
  loader'ın login akışına ([[FarmexBot_loader_cozumlemeler_20270101]]) bağlanır.

## Özet

Damon'ın mod-dışı iki omurga bileşeni: (1) **koruma** — NP/para/seviye eşiklerinde town'a çekip
durma, saatli oyun kapatma, parti alarmları, partiden otomatik buff/cure isteme; (2) **yeniden
bağlanma** — kopunca çoklu istemciyi temizleyip WinExec ile yeniden başlatma ve kayıtlı
karaktere oto-giriş. İkisi de botun gözetimsiz, uzun süreli ve çoklu-pencere farm senaryosunu
destekler.
