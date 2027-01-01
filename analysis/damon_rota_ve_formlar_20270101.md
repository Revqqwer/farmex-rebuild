# Damon — Rota sistemi ve formlar

Statik analiz. `0x4…` adresleri VA, diğerleri RVA. Captcha formu incelenmedi; eksik.

## Rota sistemi

Adımlar arayüzden eklenir (`0xABA20`–`0xAC358`), dosyaya kaydedilir (`0xAD29C` / `0xF0B38`), adım dizilerine
aktarılır (`0xF2510`). `0xF27BC` ada göre rota yükler, `0xF1888` durumu sıfırlayıp başlatır, `0xF1DC4` yürütür
(kaçış, tedarik mesajı, slota dönüş) ve her adım için `0xF926C` yorumlayıcısını çağırır.

Rota nesnesinin alanları: `+0x224` adım değerleri, `+0x5e8` adım durumu, `+0x5ec` adım sırası, `+0x5f4` bekleme
bayrağı, `+0x5f8` son işlem zamanı (64 bit).

### Adım türleri (`0x4f926c`)

| Adım | İşlev |
|---|---|
| `Town` | şehre dön (`48 00`), 2 sn bekleme |
| `Koordinat` | noktaya yürü, 2,0 birim yaklaşınca tamam |
| `Bekle` | ayardaki saniye |
| `Otur` / `Kalk` | oyunun `/Sit/Stand` komutu |
| `Gate Skill` | Mage/Priest sınıf+700 skilli (`31 01` + `31 03`) |
| `Gate Open` | `33` + 4 baytlık değer |
| `Gate` | `4B` + 4 baytlık değer |
| `Delos Gate Open` | `[Teleport Gate]` adlı NPC'ye yaklaş, `20 01` |
| `Delos Gate` | `55 00 10 "70…"` iletişim kutusu paketi |
| `Change Camp` | `27 04`; değer `Randomize` ise sıradaki kamp (`4c89a8`; rastgele sayı kullanılmıyor) |
| `NPC` | NPC ziyareti (`0xF7CBC`) |
| tanınmayan ad | işlem yapılmaz, adım tamamlanmış sayılır (`0x4fa2ed`) |

`Randomize` ayrı bir adım değil, `Change Camp` değeridir; `[Teleport Gate]` de adım değil, NPC adıdır.
Arayüz rotaya `Change Speed Hack` adımı ekleyebilir (`0xAC008`); yorumlayıcıda bu ada karşılık gelen dal yoktur, adım atlanır.

Rastgele rota listeleri maden (`0xC5844`), dönüş (`0xDF0C4`) ve tedarik (`0xEBA3C`) için ayrı tutulur.

## Formlar

| Form | İşlev |
|---|---|
| `frmMain` | ana pencere, bütün sekmeler |
| `frmFirst` | açılış penceresi |
| `frmBlackList` | kara liste |
| `frmCoordList` | gezinti koordinatları |
| `frmMiningRoutes` / `frmReturnRoutes` / `frmSupplyRoutes` | rastgele rota listeleri |
| `frmNoticeNickList` | Ban Notice kontrolünde duyuruda aranacak adlar (`0x6D4AC`, `0x6D944`) |
| `frmPMList` | PM kontrolünde aranacak adlar; hazır GM adları düğmesi var (`0x6D2FC`, `0xCC1E8`) |
| `frmDCWindow` | bağlantı kopunca DC edilecek karakterlerin listesi |
| `frmCaptcha` | captcha penceresi; incelenmedi |

Captcha penceresi dışındaki formların olay gövdeleri komutlarla karşılaştırıldı; sonuç aşağıda.

## Olay gövdeleri

- **Ayar olayları:** 403 olayın gövdesi aynı kalıpta. `0x56F449` bayrağına bakıyor, sonra kendi ayar grubunun okuyucusunu
  çağırıyor; başka iş yapmıyor. Yani bir kutuya dokunmak o gruptaki bütün ayarları yeniden okutuyor.
- **Bağlantılar:** ayar haritasında alanı olan bütün kutuların olayı, o alanı dolduran okuyucuya bağlı. Yanlış gruba bağlı
  veya olayı eksik kutu bulunmadı.
- **İş yapan olaylar:** düğme, liste ve pencere olayları tek bir iş fonksiyonunu çağırıyor; etiketler gövdeyle uyuşuyor.

### İşlevi olmayan düğmeler

Formda olay bağlanmamış, kodda da alanına erişen yer yok: "Alarm Sustur [ ESC ]" (`btnAlarmMute`), "ROTALI GiT"
(`btnGoKordRoute`), "DRAKI TOWER GIR" (`Button12`, pasif), görev sekmesindeki "Hepsini Ver" (`Button18`, pasif). Liste pencerelerindeki
"Party Uyelerini Ekle" (`Button98`) ile "Etrafımdakileri Ekle" (`Button10`, `btnAddPMListNearest`) düğmelerine de olay bağlanmamış.

### Kodun okumadığı ayarlar

Aşağıdaki 50 denetimin değeri hiçbir karar fonksiyonuna ulaşmıyor. `*` işaretliler ayar dosyasına yazılıp geri yükleniyor ama
kullanılmıyor; ötekilere kod hiç erişmiyor. `†` formda pasif (tıklanamıyor), `‡` başlangıçta gizli.

| Sekme | Denetimler |
|---|---|
| Bot | Obje Varsa Mob Degistir (`CheckBox29`)†, Hedefi Büyüt (`CheckBox28`)†, `Edit19`†, Etrafindan Dolas (`RadioButton13`)†, Normal (`RadioButton15`) |
| Job | Party'e Minor Healing % (`CheckBox17`)†‡, `Edit5`†‡ |
| Kontrol | *Bekle (sn) (`chDCControlWaitSecond`)†, *Manuel Rota (`chRelogAfterUseManuelRoute`)†, *Karakter Hapise Girerse (`chPrisonAlarm`), *Manuel Rota Kullan (`chReturnManuelRoute`)†‡, *Bilgisayarı Kapat (`chDeadShutdown`), *sn Mob Secilmez ise Genie Durdur Baslat (`chGenieStartStopNoMob`), *`txtGenieStartStopNoMob` |
| MS - Draki | Direkt Git (`RadioButton1`), Rotalı Git ( Yakında ! ) (`RadioButton4`)†, Draki Tower Modu Aktif (`CheckBox1`)†, Manuel Kat No (`RadioButton5`)†, `Edit1`†, 1. Kat (`RadioButton6`)†, Girebildigim En Yuksek Kat (`RadioButton9`)†, Bot'u Durdur (`RadioButton10`)†, Oyunu Kapat (`RadioButton11`)†, Rota Uygula (`RadioButton12`)†, `ComboBox7`†, Alarm Cal (`CheckBox2`)†, Draki Tower ' da Otomatik Kat Cık (`CheckBox3`)†, Otomatik Draki Tower Gir (`CheckBox4`)†, Belirlenen Kata Gelince Draki ' den Cık (`CheckBox5`)†, `Edit2`† |
| Upgrade | Upgrade scroll bitince satın al (`CheckBox12`)†, Otomatik Item Satın Al (`CheckBox13`)†, Set Armor (`RadioButton7`)†, Tek Tür Armor (`RadioButton8`)†, `cmbUpgArmorList2`†, `ComboBox1`†, Otomatik Bankaya Koy Upgrade >= (`CheckBox14`)†, `Edit4`†, Upgrade Limitine Ulasınca Relog At (`CheckBox15`)†, Tam Otomatik Upgrade Aktif (`CheckBox16`)† |
| Item Kır | Gem - Fragment (`rdGem`)†, Box - Chest (`rdBox`)†, Narki Items (`rdNarki`)†, Bankaya Konulacak Itemleri Kırma ( Narki ) (`CheckBox6`), Unique Itemleri Kırma ( Narki ) (`CheckBox7`), Kırdırma Rotası Bitince Tekrarla (`CheckBox9`), Kırdırılacak Item Bitince Alarm Çal (`CheckBox10`), Kırdırma Rotası ile Otomatik Kır (`CheckBox11`) |
| Rota düzenleyici | Liste Sonuna (`RadioButton2`)‡, Secili Yere (`RadioButton3`)†‡ |

Bunlara ek olarak değeri belleğe alınan ama okunmayan 36 alan var; [ayar haritasında](damon_ayar_haritasi.md) "okuyan kod yok"
yazıyor. Dört seçenek düğmesi de okunmuyor, çünkü kod grubun diğer düğmesine bakıp bunları "aksi hâlde" sayıyor:
`rdFollowManuelNick`, `rdListPartyAccept`, `rdgeniehammer`, `rdtpkontroldc`.

Tarama, formun alan konumlarına yapılan erişimlere dayanıyor; denetime adıyla ulaşan bir kod varsa görünmez.
