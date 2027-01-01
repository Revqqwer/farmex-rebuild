# Damon — Upgrade / Çanta Doldurma Modu Derin Analizi

> Adres notu: büyük harfli `0x1E8F0` biçimindeki katalog adresleri **RVA**'dır (VA = RVA + 0x400000).

Statik analiz (Damon_new.bin). Kare-başı ana döngünün mod dağıtıcısından çağrılan upgrade modu
(`0x4fee20`). Omurga: [[damon_cekirdek_motor_20270101]]. Adresler VA.

## Ana döngü — `0x4fee20`

İki işlevi birleştirir: (a) scroll ile **eşya basma (upgrade)** ve (b) NPC'den **çanta doldurma**.

1. `4643ec` yuva eşya adı; **`4fdb94` çantada adı eşleşen scroll gözünü bulma**.
2. **`4fe630` upgrade başlatma**: arayüzdeki işaretli gözleri listeye alma.
3. **`4fdca0` 5B 02 01 upgrade paketi** gönderme (scroll + hedef eşya).
4. `46483c` çanta dolu mu; mesafe (`4612c4`) ve `465a94` bilgi kutusu.
5. **`4fdd64` 21 01 satın alma paketi** — çanta doldurma (NPC'den alım).

## Upgrade hedeflerini toplama — `0x4fe630`

- Arayüzde bir **onay-kutulu ListView** (TListItems/TListItem.GetChecked) var: kullanıcı hangi
  eşyaların basılacağını işaretler.
- Her işaretli satır için hücre metni okunur (`460594` + `StrToInt` → eşya kimliği), scroll gözü
  (`4fdb94`) bulunur ve (eşya gözü, scroll gözü) çifti bir vektöre eklenir.
- Upgrade, bu listedeki her çift için sırayla denenir.

## Scroll gözü bulma — `0x4fdb94`

- Çanta gözlerini **0xe–0x29 (14–41)** aralığında tarar (KO ana envanter aralığı), adı eşleşen
  scroll'un bulunduğu gözü döndürür.

## Upgrade paketi — `0x4fdca0` (5B 02 01, anvil)

- Hedef eşya kimliği: `[ebp+0xc]+0xe` gözünden (`464220`); scroll kimliği: `[ebp+0x10]+0xe` gözünden.
- Sabit paket şablonu `0x55a408`'den kopyalanır (≈0x39 bayt) — başlık **5B 02 01** (anvil/upgrade
  isteği).
- `_memcpy`'lerle paket kurulur: göz indeksi (4), hedef eşya id (4), bir bayrak (1), scroll id (4)…
- Yani bir scroll ile bir eşyayı örste (anvil) birleştirip basma isteği. Sonucun nasıl okunduğu
  (gelen paket / ilgili işlev) **incelenmedi**.

## Çanta doldurma paketi — `0x4fdd64` (21 01, NPC alım)

- Adet `[ebp+0x14]`, eşya (`464808`).
- NPC adı sabit: **"Sundries"** (`0x55a4ca`) — genel erzak tüccarı.
- **21 01** NPC satın alma paketiyle, çanta doluncaya kadar Sundries NPC'sinden eşya alır
  (basma için harcanacak malzeme/scroll veya stok doldurma).

## Ayarlar (ilgili)

| Fonksiyon / ayar | İşlev |
|---|---|
| Arayüz ListView (onay kutuları) | basılacak eşya listesi (id) + scroll seçimi |
| `0xF62C` `AutoScrollList`, `Weapon Scroll`, `Armor Scroll`, `[ DC ] …` | otomatik scroll türleri |
| `0x8244` | çalışma modunu değiştirme (… upgrade …) |
| `0x7F38` `mode_upgrade.png` | etkin mod resmi |
| `0x7117C` `chLootUpgradeBank` / `BMerchant` | basılacak/loot'lanan eşyayı bankaya koyma |

## Özet

Upgrade modu: arayüzdeki onay-kutulu listeden seçilen eşyaları, çantadaki uygun scroll'larla
(gözler 14–41) eşleştirip **5B 02 01** anvil paketiyle sırayla basar (sonuç okuma yolu incelenmedi). Gerektiğinde **"Sundries"** NPC'sinden **21 01** alım paketiyle çanta doldurur (malzeme/stok).
Çanta dolunca veya iş bitince bilgi kutusu + alarm + bot durdurma. Tüm paketler gecikmeli kuyruktan,
zamanlama GetTickCount kapılarıyla.
