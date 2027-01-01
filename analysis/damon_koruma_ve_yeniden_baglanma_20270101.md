# Damon — Koruma (Safety) ve Yeniden Bağlanma Alt Sistemleri

> Adres notu: büyük harfli `0x1E8F0` biçimindeki katalog adresleri **RVA**'dır (VA = RVA + 0x400000).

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
5. Bir ayar bayrağı açıksa **`WinExec("shutdown -s")`** (`0x45a835`–`0x45a863`): bilgisayarı kapatır.
6. `GetCurrentProcess` + **`TerminateProcess`**: süreci sonlandırır.

> **Düzeltme:** ilk sürümde `WinExec`'in loader'ı yeniden başlattığı ve zincirin baştan kurulduğu
> yazıyordu. Bu **yanlıştı**. Bu yolda yeniden başlatma gösterilemedi. `41334c`'nin sakladığı
> karakter/sunucu bilgisiyle yeniden giriş katalog etiketine dayanır, komut düzeyinde doğrulanmadı.

## Bağlantılar

- **Çoklu-istemci:** `46e52c`/`46e998` listedeki diğer oyun süreçlerinde çıkış kodu çalıştırır
  (katalog etiketi).
- **Zamanlı kapatma:** `chGameCloseClock` + `TerminateProcess`.

## Özet

Koruma: NP/para/seviye eşiklerinde town'a çekip durma, saatli kapatma, parti alarmları, partiden
buff/cure isteme. Kopma: botu durdurma, bilgi saklama, diğer süreçleri kapatma, alarm, ayara göre
bilgisayarı kapatma.
