# Damon — Koruma denetimleri, bağlantı kopması ve yeniden giriş

Statik analiz (`Damon_new.bin`). `0x4…` adresleri VA, diğerleri RVA. Koşullar komut düzeyinde okundu,
ayar adları [ayar haritasından](damon_ayar_haritasi.md) alındı. Captcha zinciri incelenmedi; eksik.

## Koruma denetimleri — `0x459ad4`

Ayarları arayüzden `0x58228` okur; `0x459ad4` bot açıkken her tick kullanır.

| Ayar | Koşul | Eylem |
|---|---|---|
| `chNPControl` | NP (`463494`) **0** | bot dur, `/Town` |
| `chCoinControl` | para (`463308`) sınıra **eşit veya altında** | bot dur, `/Town` |
| `chLevelKontrol` | seviye (`4633ec`) ayardakine **eşit** | bot dur, `/Town` |
| `chGameCloseClock` | yerel saat ve dakika ayara eşit | `TerminateProcess` (oyun süreci) |
| `chPartyCountBotStop` / `chPartyCountAlarm` | parti sayısı (`465360`) ayardakinden **az** (yalnız normal modda) | bot dur + `/Town` / alarm |
| `+0xEA` / `+0xEB` | partide Priest yok | bot dur + `/Town` / alarm |
| `chHelpChatBuff` / `AC` | buff (`46504c`) / AC (`4650e0`) yok | parti sohbetine yazma (`4c9a84`) |
| `chHelpChatSW` | Swift yok: okunan hız alanı `0x3f80` | parti sohbetine yazma |
| `chHelpChatCure` | zararlı etki var (`465174`) | parti sohbetine yazma |
| `chNoLootedItemAlarm` | 10 dakika kutu gelmemiş | alarm |
| `chDevilItemAlarm` | çantada `… of Devil` parçalarından biri | alarm |

Yardım mesajlarının her biri en az 10 sn arayla yazılır.

`0x6DF34` çevredeki oyunculara (kara liste, karşı ırk) tepki verir; `0x6DBF4` oyuncu taramasıdır.

## Bağlantı kopması — `0x45a4ac`

`4634b4` bağlı değil derse ana döngüden çağrılır. Nesne `0x56F698`.

1. `chdckapat` açıksa `46e52c` çalışan bütün oyun süreçlerinde, `chdchkapatlist` açıksa `46e998` yalnız
   listedeki karakterlerde küçük bir kod parçası çalıştırır (`4655b0`). Arayüzdeki adı "Acik Tum Oyunlar DC".
2. `chDCControl` açıksa bot durdurulur; `dcDCControlAlarm` açıksa alarm çalar.
3. `chDCControlProc` açıksa `cmbDCControlProcIndex` seçimi uygulanır:

| Değer | Eylem |
|---|---|
| 0 | `WinExec("shutdown -s")` |
| 1 | `TerminateProcess` (oyun süreci) |
| 2 | yeniden giriş |

## Yeniden giriş

Loader yeniden başlatılmaz; giriş aynı oyun sürecinde yapılır.

1. `0x45a8c4` `0x56f70c` (giriş isteniyor) ve `0x56f70d` (geri sayım) bayraklarını 1 yapar. `41334c` sunucu ve
   karakter sırasını saklar.
2. `txtDCAutoLoginWaitSeconds` boyunca saniyede bir "… Saniye Sonra Relog Atilacak.." yazılır; süre bitince
   geri sayım bayrağı silinir.
3. Giriş ekranı kancası `0x412EE8`, `0x56f70c` açıkken en az 5 sn arayla `4128a4`'ü çağırır. Bu fonksiyon
   `Settings.ini`'den okunan kullanıcı bilgilerini oyunun giriş fonksiyonuna verir.
4. Karakter seçim kancası `0x412CBC` aynı bayrağa bakıp karakteri seçer (`412ca0`, `412c70`).
5. Oyuna girilince ana döngü bayrağı siler, 5 sn bekler; ayarlara göre PM/sohbet yazar
   (`chRelogAfterSendPM`, `chRelogAfterSendChat`), slota döner (`chRelogAfterReturnSlot`) ve botu başlatır
   (`chDCControlStartBot`).

`0x56F706` bayrağına bağlı ayrı bir geri sayım kolu daha var. Kodda bu bayrağı açan komut yok, başlangıç değeri 0;
bu sürümde o kol çalışmıyor ([ayrıntı](damon_fonksiyon_ayrintilari_20270101.md)).
