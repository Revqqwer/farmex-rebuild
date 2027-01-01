# Damon: arayüz ayarı → bellek alanı → okuyan fonksiyon

Form kaynakları (DFM), RTTI ve toplayıcı fonksiyonlardan otomatik çıkarıldı. Alan adresi VA, fonksiyon adresleri RVA (VA = RVA + 0x400000). Captcha ayarları incelenmedi; eksik.

"Okuyan kod yok": fonksiyonların komutları tarandı, bu alanı okuyan bir yer bulunamadı.

`+0x0` satırlarında alanın adresi nesnenin adresiyle aynıdır; yalnızca değeri okuyanlar yazıldı, nesneyi parametre alanlar yazılmadı.

| Alan (VA) | Nesne | Kontrol | Ad | Sekme | Okuyan |
|---|---|---|---|---|---|
| `0x56F415` | SpeedHack `+0x1` | `chsh` | Aktif | Genel > Speed Hack ( Tek Client Modunda Kullanilamaz !) | `0xAEDA8`, `0xE9394` (ölü kod) |
| `0x56F418` | SpeedHack `+0x4` | `rdswift` | Swift | Genel > Speed Hack ( Tek Client Modunda Kullanilamaz !) | belirsiz |
| `0x56F41C` | SpeedHack `+0x8` | `sbSpeedHack` |  | Genel > Speed Hack ( Tek Client Modunda Kullanilamaz !) | belirsiz |
| `0x56F458` | Bot `+0x30` | `rdmanuelsec` | Manuel Seçim | Bot > Hedef Seçimi | `0xBC20`, `0xD308`, `0x7254C`, `0x72620`, `0x9C498`, `0x9C640`, `0xD765C`, `0xD7800`, `0xE2198`, `0xE4098`, `0x109268`, `0x1094C0` |
| `0x56F4D0` | Bot `+0xA8` | `chratak` | R Atack | Bot > Saldırı Hareketleri | `0xDB4C`, `0x72E54`, `0x9BE88`, `0xD8520`, `0xE1CF4`, `0x10A350` |
| `0x56F4DC` | Bot `+0xB4` | `chcounteratak` | Bana Saldırana Saldır | Bot > Hedef Seçimi | `0xDDEA4` |
| `0x56F500` | Bot `+0xD8` | `chrunmob` | Hedefe Kos | Bot > Saldırı Hareketleri | `0xBA68`, `0xBC20`, `0xE3AC`, `0xE14B8` |
| `0x56F501` | Bot `+0xD9` | `chmerkezedon` | Hedef Bulunamazsa Otomatik Merkeze Dön | Bot > Saldırı Hareketleri | `0xBC20`, `0xE3AC` |
| `0x56F502` | Bot `+0xDA` | `chRunMobBoxWait` | Mob Ölünce Kutu Toplanana Kadar Bekle | Bot > Saldırı Hareketleri | `0xBA68` |
| `0x56F50C` | Bot `+0xE4` | `chmagetpmerkez` | TP Oldugum Koordinatı Merkez Al | Bot > Slot Merkezi (Bot Baslatınca Güncellenir) | okuyan kod yok |
| `0x56F50D` | Bot `+0xE5` | `chrandommerkezmob` | Slot Merkezini Rasgele Degistir Yarıçap : | Bot > Slot Merkezi (Bot Baslatınca Güncellenir) | okuyan kod yok |
| `0x56F510` | Bot `+0xE8` | `txtrandommerkezmob` |  | Bot > Slot Merkezi (Bot Baslatınca Güncellenir) | okuyan kod yok |
| `0x56F514` | Bot `+0xEC` | `rdUseLegalSkill` | Skilleri Legal Kullan | Bot > Saldırı Ayarları | `0x6DF34` |
| `0x56F515` | Bot `+0xED` | `chUseWCombo` | W Combo | Bot > Saldırı Hareketleri | `0x72E54`, `0x9BE88`, `0xD8520`, `0xE0DEC`, `0xE14B8`, `0xE1CF4`, `0x10A350` |
| `0x56F516` | Bot `+0xEE` | `chUseSCombo` | S Combo | Bot > Saldırı Hareketleri | `0x72E54`, `0x9BE88`, `0xD8520`, `0xE0DEC`, `0xE14B8`, `0xE1CF4`, `0x10A350` |
| `0x56F518` | Bot `+0xF0` | `txtNMobSelectSpeed` |  | Bot > Saldırı Ayarları >     | `0xAB70`, `0xAA7F0` |
| `0x56F51C` | Bot `+0xF4` | `txtNMobSelectDistance` |  | Bot > Saldırı Ayarları >     | `0xAB70`, `0xAA91C` |
| `0x56F520` | Bot `+0xF8` | `chNManuelAtackSpeed` | Manuel Saldırı Hızı | Bot > Saldırı Ayarları >     | `0xAB70` |
| `0x56F524` | Bot `+0xFC` | `txtNiManuelAtackSpeed` |  | Bot > Saldırı Ayarları >     | `0xAB70`, `0xAA898` |
| `0x56F528` | Bot `+0x100` | `txtNAtackDistance` |  | Bot > Saldırı Ayarları >     | `0xAB70`, `0xAA9A0` |
| `0x56F52C` | Bot `+0x104` | `txtLMobSelectSpeed` |  | Bot > Saldırı Ayarları >                                    | `0xAB70`, `0xAAA48` |
| `0x56F530` | Bot `+0x108` | `txtLMobSelectDistance` |  | Bot > Saldırı Ayarları >                                    | `0xAB70`, `0xAAB74` |
| `0x56F534` | Bot `+0x10C` | `chLManuelAtackSpeed` | Manuel Saldırı Hızı | Bot > Saldırı Ayarları >                                    | `0xAB70` |
| `0x56F538` | Bot `+0x110` | `txtLiManuelAtackSpeed` |  | Bot > Saldırı Ayarları >                                    | `0xAB70`, `0xAAAF0` |
| `0x56F53C` | Bot `+0x114` | `txtLAtackDistance` |  | Bot > Saldırı Ayarları >                                    | `0xAB70`, `0xAABF8` |
| `0x56F554` | Pot `+0x0` | `chhp` | HP Potion %  | Genel > Potion | `0xE898` |
| `0x56F555` | Pot `+0x1` | `chmp` | MP Potion % | Genel > Potion | `0xE898` |
| `0x56F558` | Pot `+0x4` | `txthp` |  | Genel > Potion | `0xE898` |
| `0x56F55C` | Pot `+0x8` | `txtmp` |  | Genel > Potion | `0xE898` |
| `0x56F560` | Pot `+0xC` | `cmbhppot` |  | Genel > Potion | `0xE898` |
| `0x56F564` | Pot `+0x10` | `cmbmppot` |  | Genel > Potion | `0xE898` |
| `0x56F574` | Pot `+0x20` | `chTransformation` | Tranformatin Scroll  : | Genel > Transformation | `0xF360` |
| `0x56F576` | Pot `+0x22` | `chototsnoslot` | Rota Islemlerinde TS Basma | Genel > Transformation | `0xF360` |
| `0x56F578` | Pot `+0x24` | `cmbTransformationSkill` |  | Genel > Transformation | `0xF360`, `0x569FC` |
| `0x56F57C` | Pot `+0x28` | `txttsbekle` |  | Genel > Transformation | `0xF360` |
| `0x56F580` | Pot `+0x2C` | `AutoScrollList` | DC Flash | Genel | `0xF548` |
| `0x56F581` | Pot `+0x2D` | `AutoScrollList` | WAR Flash | Genel | okuyan kod yok |
| `0x56F582` | Pot `+0x2E` | `AutoScrollList` | EXP Flash | Genel | `0xF548` |
| `0x56F583` | Pot `+0x2F` | `AutoScrollList` | Weapon Scroll | Genel | `0xF62C` |
| `0x56F584` | Pot `+0x30` | `AutoScrollList` | Armor Scroll | Genel | `0xF62C` |
| `0x56F585` | Pot `+0x31` | `AutoScrollList` | [ DC ] Weapon Scroll | Genel | `0xF62C` |
| `0x56F586` | Pot `+0x32` | `AutoScrollList` | [ DC ] Armor Scroll | Genel | `0xF62C` |
| `0x56F587` | Pot `+0x33` | `AutoScrollList` | Hyper Noah ( PUS ) | Genel | `0xF62C` |
| `0x56F588` | Pot `+0x34` | `AutoScrollList` | Tomato (Event) | Genel | `0xF62C` |
| `0x56F589` | Pot `+0x35` | `AutoScrollList` | Onion (Event) | Genel | `0xF62C` |
| `0x56F58A` | Pot `+0x36` | `AutoScrollList` | Potato (Event) | Genel | `0xF62C` |
| `0x56F58B` | Pot `+0x37` | `AutoScrollList` | Speed-up Potion | Genel | `0xF62C` |
| `0x56F58C` | Pot `+0x38` | `AutoScrollList` |  | Genel | `0xF62C` |
| `0x56F58D` | Pot `+0x39` | `AutoScrollList` |  | Genel | `0xF62C` |
| `0x56F58E` | Pot `+0x3A` | `AutoScrollList` |  | Genel | `0xF62C` |
| `0x56F58F` | Pot `+0x3B` | `AutoScrollList` |  | Genel | `0xF62C` |
| `0x56F590` | Pot `+0x3C` | `AutoScrollList` |  | Genel | `0xF62C` |
| `0x56F591` | Pot `+0x3D` | `AutoScrollList` |  | Genel | `0xF62C` |
| `0x56F592` | Pot `+0x3E` | `AutoScrollList` |  | Genel | `0xF62C` |
| `0x56F5E0` | Bot `+0x1B8` | `chAutoPetCall` | Otomatik Pet Cıkart | Bot > Pet | `0xFD0C` |
| `0x56F5E4` | Bot `+0x1BC` | `rdPetAtackMode` | Saldırı Modu | Bot > Pet | `0xFD0C` |
| `0x56F5E8` | Bot `+0x1C0` | `chPetAutoFood` | Pet ' i Otomatik Besle %  | Bot > Pet | `0xFD0C` |
| `0x56F5EC` | Bot `+0x1C4` | `txtPetAutoFood` |  | Bot > Pet | `0xFD0C` |
| `0x56F5F0` | Bot `+0x1C8` | `chkorddolas` | Koordinat Listesini Gez | Bot > Koordinat Gez | `0xE3AC` |
| `0x56F61C` | Bot `+0x1F4` | `Label43` |  |  | `0xE178` |
| `0x56F620` | Bot `+0x1F8` | `chFollow` | Takip Et : | Genel > Takip | `0xE3AC` |
| `0x56F624` | Bot `+0x1FC` | `rdFollowPartyLeader` | Party Lideri | Genel > Takip | `0xE3AC` |
| `0x56F6B8` | Genel `+0x20` | `chAutoStat` | Otomatik Stat Aktif | Diğer > Otomatik Skill / Stat | `0x59934` |
| `0x56F6B9` | Genel `+0x21` | `chAutoSkill` | Otomatik Skill Aktif | Diğer > Otomatik Skill / Stat | `0x59934` |
| `0x56F700` | Genel `+0x68` | `chChaosJoin` | Chaos War | Genel > Oto Event Join | `0x5B44C` |
| `0x56F701` | Genel `+0x69` | `chFTJoin` | Forgotten Temple | Genel > Oto Event Join | `0x5B44C` |
| `0x56F702` | Genel `+0x6A` | `chUTCJoin` | UTC | Genel > Oto Event Join | `0x5B44C` |
| `0x56F703` | Genel `+0x6B` | `chKnightRoyaleJoin` | Knight Royale | Genel > Oto Event Join | `0x5B44C` |
| `0x56F704` | Genel `+0x6C` | `chJRJoin` | Juraid Mountain | Genel > Oto Event Join | `0x5B44C` |
| `0x56F705` | Genel `+0x6D` | `chBDWJoin` | BDW | Genel > Oto Event Join | `0x5B44C` |
| `0x56F722` | Genel `+0x8A` | `chDCControl` | Karakter DC Olursa | Kontrol > Oto Login Ayarları | `0x5A4AC` |
| `0x56F723` | Genel `+0x8B` | `dcDCControlAlarm` | Alarm Cal | Kontrol > Oto Login Ayarları | `0x5A4AC` |
| `0x56F724` | Genel `+0x8C` | `chDCControlProc` | Islem Yap : | Kontrol > Oto Login Ayarları | `0x5A4AC` |
| `0x56F728` | Genel `+0x90` | `cmbDCControlProcIndex` |  | Kontrol > Oto Login Ayarları | `0x5A4AC` |
| `0x56F72C` | Genel `+0x94` | `txtDCAutoLoginWaitSeconds` |  | Kontrol > Oto Login Ayarları | `0x5A4AC` |
| `0x56F730` | Genel `+0x98` | `chDCControlStartBot` | Bot Baslat | Kontrol > Oto Login Ayarları | `0x70118` |
| `0x56F731` | Genel `+0x99` | `chRelogAfterReturnSlot` | Slota Git | Kontrol > Oto Login Ayarları | `0x70118` |
| `0x56F738` | Genel `+0xA0` | `chRelogAfterSendChat` | Chat     : | Kontrol > Oto Login Ayarları | `0x5AAEC` |
| `0x56F740` | Genel `+0xA8` | `cmbRelogAfterSendChat` |  | Kontrol > Oto Login Ayarları | `0x5AAEC` |
| `0x56F744` | Genel `+0xAC` | `chRelogAfterSendPM` | PM AT   : | Kontrol > Oto Login Ayarları | `0x5AAEC` |
| `0x56F750` | Genel `+0xB8` | `chGenieWithBot` | Bot Atack Baslatinca Genie Baslat | Kontrol > Genie Kullanimi | `0x5AB98`, `0x6FA0C` |
| `0x56F751` | Genel `+0xB9` | `chGenieStopWithBot` | Bot Durdurunca Genie Kapat | Kontrol > Genie Kullanimi | okuyan kod yok |
| `0x56F752` | Genel `+0xBA` | `chAutoGenieCoupon` | Genie Suresi Bitince Genie Coupon Kullan | Kontrol > Genie Kullanimi | `0x5AB98` |
| `0x56F753` | Genel `+0xBB` | `chNoRemainGenieTimeTown` | Bot Durdur | Kontrol > Genie Kullanimi | `0x5AB98` |
| `0x56F754` | Genel `+0xBC` | `chNoRemainGenieTimeAlarm` | Alarm Cal | Kontrol > Genie Kullanimi | `0x5AB98` |
| `0x56F755` | Genel `+0xBD` | `chZoneChangeBotStop` | Karakter Farklı Bölgeye Işınlanırsa Botu Durdur | Kontrol > Secenekler | `0xDDEA4` |
| `0x56F756` | Genel `+0xBE` | `chTownRequestBotStop` | Karakter Town Attığında Botu Durdur | Kontrol > Secenekler | `0xE9394` |
| `0x56F757` | Genel `+0xBF` | `chNPControl` | National Point (NP) Bitince Bot Durdur | Kontrol > Secenekler | `0x59AD4` |
| `0x56F758` | Genel `+0xC0` | `chCoinControl` | Coin az ise Town At ve Bot Durdur : | Kontrol > Secenekler | `0x59AD4` |
| `0x56F760` | Genel `+0xC8` | `txtCoinControlValue` |  | Kontrol > Secenekler | `0x59AD4` |
| `0x56F768` | Genel `+0xD0` | `chLevelKontrol` | Karakter Level Olunca Town at ve Bot Durdur | Kontrol > Secenekler | `0x59AD4` |
| `0x56F76C` | Genel `+0xD4` | `txtLevelKontrol` |  | Kontrol > Secenekler | `0x59AD4` |
| `0x56F770` | Genel `+0xD8` | `chGameCloseClock` | Belirtilen Saatte Oyunu Kapat     --> | Kontrol > Secenekler | `0x59AD4` |
| `0x56F774` | Genel `+0xDC` | `txtGameCloseHour` |  | Kontrol > Secenekler | `0x59AD4` |
| `0x56F778` | Genel `+0xE0` | `txtGameCloseMinute` |  | Kontrol > Secenekler | `0x59AD4` |
| `0x56F77C` | Genel `+0xE4` | `txtPartyControlCount` |  | Kontrol > Secenekler | `0x59AD4` |
| `0x56F780` | Genel `+0xE8` | `chPartyCountBotStop` | Bot Durdur | Kontrol > Secenekler | `0x59AD4` |
| `0x56F781` | Genel `+0xE9` | `chPartyCountAlarm` | Alarm Cal | Kontrol > Secenekler | `0x59AD4` |
| `0x56F782` | Genel `+0xEA` | `chPartyNotPriestBotStop` | Bot Durdur | Kontrol > Secenekler | `0x59AD4` |
| `0x56F783` | Genel `+0xEB` | `chPartyNotPriestAlarm` | Alarm Cal | Kontrol > Secenekler | `0x59AD4` |
| `0x56F784` | Genel `+0xEC` | `chDevilItemAlarm` | Devil Item Mevcutsa | Kontrol > Alarm Secenekleri | `0x59AD4` |
| `0x56F785` | Genel `+0xED` | `chAnyPMAlarm` | PM Gelirse Alarm | Kontrol > Alarm Secenekleri | `0x569FC` |
| `0x56F786` | Genel `+0xEE` | `chNoLootedItemAlarm` | 10 Dakika Kutu Gelmezse | Kontrol > Alarm Secenekleri | `0x59AD4` |
| `0x56F790` | Genel `+0xF8` | `chwh` | Wall Hack | Genel > Genel | `0x6DF34`, `0x70118` |
| `0x56F791` | Genel `+0xF9` | `chPartyBlock` | Party Block | Genel > Genel | `0xCBEBC`, `0x58228` (oyun belleğine yazıyor) |
| `0x56F792` | Genel `+0xFA` | `chTradeBlock` | Trade Block | Genel > Genel | `0x58228` (oyun belleğine yazıyor) |
| `0x56F793` | Genel `+0xFB` | `chCombatBlock` | Combat Block | Genel > Genel | `0xDDEA4` |
| `0x56F794` | Genel `+0xFC` | `chClanBlock` | Clan Block | Genel > Genel | `0xDDEA4` |
| `0x56F795` | Genel `+0xFD` | `chHideUsers` | Userleri Gizle | Genel > Genel | `0xDDEA4` |
| `0x56F796` | Genel `+0xFE` | `chHideMyNT` | Kendi Irkını Gizle | Genel > Genel | okuyan kod yok |
| `0x56F797` | Genel `+0xFF` | `chHideMerchantPre` | Merchant Önizlemeleri Gizle | Genel > Genel | okuyan kod yok |
| `0x56F798` | Genel `+0x100` | `chHideObject` | Objeleri Gizle | Genel > Genel | okuyan kod yok |
| `0x56F799` | Genel `+0x101` | `chTBLNoCastingFailed` | Anti Casting Failed | Genel > Genel | `0x58228` (skill tablosunu değiştiriyor) |
| `0x56F79A` | Genel `+0x102` | `chFreeGenie` | Free Genie | Genel > Genel | `0xDDEA4`, `0xE9394` (ölü kod) |
| `0x56F79B` | Genel `+0x103` | `chHelpChatBuff` | Buff yok ise | Diğer > Party Chat ' e Yaz | `0x59AD4` |
| `0x56F79C` | Genel `+0x104` | `chHelpChatAC` | AC yok ise | Diğer > Party Chat ' e Yaz | `0x59AD4` |
| `0x56F79D` | Genel `+0x105` | `chHelpChatSW` | Swift yok ise | Diğer > Party Chat ' e Yaz | `0x59AD4` |
| `0x56F79E` | Genel `+0x106` | `chHelpChatCure` | Cure Gerektiginde  | Diğer > Party Chat ' e Yaz | `0x59AD4` |
| `0x56F7B0` | Loot `+0x0` | `chAutoLoot` | Otomatik Kutu Topla | Item > Loot Ayarları | `0x17344`, `0xDDEA4` |
| `0x56F7B4` | Loot `+0x4` | `rdAllAutoLoot` | Hepsini Topla | Item > Loot Ayarları | `0x158CC` |
| `0x56F7B8` | Loot `+0x8` | `chLootBeforeWait` | Kutuyu Acmadan Bekle (ms) : | Item > Loot Ayarları | `0x17344` |
| `0x56F7BC` | Loot `+0xC` | `txtLootBeforeWait` |  | Item > Loot Ayarları | `0x17344`, `0xA9630` |
| `0x56F7C1` | Loot `+0x11` | `chLootNpcPrice` | Belirtilen NPC Satis Fiyatı Üstünü Topla  | Item > TOPLA Secenegi EVET Olan Itemler Icin ; | `0x158CC` |
| `0x56F7C4` | Loot `+0x14` | `txtLootNpcPrice` |  | Item > TOPLA Secenegi EVET Olan Itemler Icin ; | `0x158CC` |
| `0x56F7C8` | Loot `+0x18` | `chLootUpgrade` | Belirtilen Item Upg ve Üstünü Topla    + | Item > TOPLA Secenegi EVET Olan Itemler Icin ; | `0x158CC` |
| `0x56F7CC` | Loot `+0x1C` | `txtLootUpgrade` |  | Item > TOPLA Secenegi EVET Olan Itemler Icin ; | `0x158CC` |
| `0x56F7D0` | Loot `+0x20` | `chLootUnique` | Unique Itemleri Her Zaman Topla | Item > TOPLA Secenegi EVET Olan Itemler Icin ; | `0x158CC` |
| `0x56F7D1` | Loot `+0x21` | `chLootCountable` | Sayılabilir Itemleri Her Zaman Topla | Item > TOPLA Secenegi EVET Olan Itemler Icin ; | `0x158CC` |
| `0x56F7D3` | Loot `+0x23` | `chLootUpgradeBank` | Belirtilen Item Upg ve Üstünü Satma Bankaya Koy + | Item > TOPLA Secenegi EVET Olan Itemler Icin ; | `0x7117C`, `0xF50B0`, `0xF5710`, `0x106778` |
| `0x56F7D4` | Loot `+0x24` | `txtLootUpgradeBank` |  | Item > TOPLA Secenegi EVET Olan Itemler Icin ; | `0x7117C`, `0xF50B0`, `0xF5710`, `0x106778` |
| `0x5755E0` | Rogue `+0x0` | `chmnr` |  Minor Healing % | Job > Diger | `0xE2198`, `0xE4098` |
| `0x5755E4` | Rogue `+0x4` | `txtminor` |  | Job > Diger | `0xDFEB0` |
| `0x5755E8` | Rogue `+0x8` | `txtminorhız` |  | Job > Diger | `0xE2198`, `0xE4098` |
| `0x5755F0` | Rogue `+0x10` | `txtArchery3LuDistance` |  | Job > Archery Detaylı Ayarlar | `0xE0DEC`, `0xE3E78` |
| `0x5755F4` | Rogue `+0x14` | `txtArchery5LiDistance` |  | Job > Archery Detaylı Ayarlar | `0xE0DEC`, `0xE3E78` |
| `0x5755F8` | Rogue `+0x18` | `txtArcheryComboDistance` |  | Job > Archery Detaylı Ayarlar | `0xE0DEC` |
| `0x5755FC` | Rogue `+0x1C` | `charrowrain` | OK Yagmuru Aktif | Job > OK Yagmuru | `0xE4098` |
| `0x5755FD` | Rogue `+0x1D` | `chArrowRainMultiple` | Multiple S. ( 3 ) | Job > OK Yagmuru | `0xE5E88` |
| `0x5755FE` | Rogue `+0x1E` | `chArrowRainShower` | Arrow S. (5 ) | Job > OK Yagmuru | `0xE5E88` |
| `0x5755FF` | Rogue `+0x1F` | `chArrorRainNormal` | Normal ( 1 ) | Job > OK Yagmuru | `0xE5E88` |
| `0x575618` | Rogue `+0x38` | `lwRogueAssasin` | Stroke | Job > Assasinate | `0xE19A4`, `0xE33D4` |
| `0x575619` | Rogue `+0x39` | `lwRogueAssasin` | Stab | Job > Assasinate | `0xE19A4`, `0xE33D4` |
| `0x57561A` | Rogue `+0x3A` | `lwRogueAssasin` | Stab2 | Job > Assasinate | `0xE19A4`, `0xE33D4` |
| `0x57561B` | Rogue `+0x3B` | `lwRogueAssasin` | Jab | Job > Assasinate | `0xE19A4`, `0xE33D4` |
| `0x57561C` | Rogue `+0x3C` | `lwRogueAssasin` | Blood Drain | Job > Assasinate | `0xE2F34` |
| `0x57561D` | Rogue `+0x3D` | `lwRogueAssasin` | Pierce | Job > Assasinate | `0xE19A4`, `0xE33D4` |
| `0x57561E` | Rogue `+0x3E` | `lwRogueAssasin` | Shock | Job > Assasinate | `0xE19A4`, `0xE33D4` |
| `0x57561F` | Rogue `+0x3F` | `lwRogueAssasin` | Illusion | Job > Assasinate | `0xE2F34` |
| `0x575620` | Rogue `+0x40` | `lwRogueAssasin` | Thrust | Job > Assasinate | `0xE19A4`, `0xE33D4` |
| `0x575621` | Rogue `+0x41` | `lwRogueAssasin` | Cut | Job > Assasinate | `0xE19A4`, `0xE33D4` |
| `0x575622` | Rogue `+0x42` | `lwRogueAssasin` | Vampiric Touch | Job > Assasinate | `0xE2F34` |
| `0x575623` | Rogue `+0x43` | `lwRogueAssasin` | Spike | Job > Assasinate | `0xE19A4`, `0xE33D4` |
| `0x575624` | Rogue `+0x44` | `lwRogueAssasin` | Throwing Knife | Job > Assasinate | `0xE2F34` |
| `0x575625` | Rogue `+0x45` | `lwRogueAssasin` | Bloody Beast | Job > Assasinate | `0xE19A4`, `0xE33D4` |
| `0x575626` | Rogue `+0x46` | `lwRogueAssasin` | Blinding | Job > Assasinate | `0xE19A4`, `0xE33D4` |
| `0x575627` | Rogue `+0x47` | `lwRogueAssasin` | Beast Hiding | Job > Assasinate | `0xE19A4`, `0xE33D4` |
| `0x575664` | Rogue `+0x84` | `LwRogueArchery` | Archery | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x575665` | Rogue `+0x85` | `LwRogueArchery` | Archery2 | Job > Archery | `0xE0DEC`, `0xE3938` |
| `0x575666` | Rogue `+0x86` | `LwRogueArchery` | Through shot | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x575667` | Rogue `+0x87` | `LwRogueArchery` | Fire Arrow | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x575668` | Rogue `+0x88` | `LwRogueArchery` | Poison Arror | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x575669` | Rogue `+0x89` | `LwRogueArchery` | Multiple Shot | Job > Archery | `0xE0DEC`, `0xE3E78` |
| `0x57566A` | Rogue `+0x8A` | `LwRogueArchery` | Guided Arrow | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x57566B` | Rogue `+0x8B` | `LwRogueArchery` | Perfect Shot | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x57566C` | Rogue `+0x8C` | `LwRogueArchery` | Fire Shot | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x57566D` | Rogue `+0x8D` | `LwRogueArchery` | Poison Shot | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x57566E` | Rogue `+0x8E` | `LwRogueArchery` | Arc Shot | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x57566F` | Rogue `+0x8F` | `LwRogueArchery` | Explosive Shot | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x575670` | Rogue `+0x90` | `LwRogueArchery` | Viper | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x575671` | Rogue `+0x91` | `LwRogueArchery` | Arrow Shower | Job > Archery | `0xE0DEC`, `0xE3E78` |
| `0x575672` | Rogue `+0x92` | `LwRogueArchery` | Counter Strike | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x575673` | Rogue `+0x93` | `LwRogueArchery` | Shadow Shot | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x575674` | Rogue `+0x94` | `LwRogueArchery` | Shadow Hunter | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x575675` | Rogue `+0x95` | `LwRogueArchery` | Ice Shot | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x575676` | Rogue `+0x96` | `LwRogueArchery` | Lighting Shot | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x575677` | Rogue `+0x97` | `LwRogueArchery` | Dark Pursuer | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x575678` | Rogue `+0x98` | `LwRogueArchery` | Blow Arrow | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x575679` | Rogue `+0x99` | `LwRogueArchery` | Blinding Strafe | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x57567A` | Rogue `+0x9A` | `LwRogueArchery` | Power Shot | Job > Archery | `0xE0DEC`, `0xE3938`, `0xE5E88` |
| `0x5756B4` | Rogue `+0xD4` | `LwRogueSupport` | Sprint | Job > Destek | `0xE03D8`, `0xE2474` |
| `0x5756B5` | Rogue `+0xD5` | `LwRogueSupport` | Swift | Job > Destek | `0xE03D8`, `0xE2474` |
| `0x5756B6` | Rogue `+0xD6` | `LwRogueSupport` | Strenght of Wolf | Job > Destek | `0xE03D8`, `0xE2474` |
| `0x5756B7` | Rogue `+0xD7` | `LwRogueSupport` | Hide | Job > Destek | `0xE03D8`, `0xE2474` |
| `0x5756B8` | Rogue `+0xD8` | `LwRogueSupport` | Evade | Job > Destek | `0xE03D8`, `0xE2474` |
| `0x5756B9` | Rogue `+0xD9` | `LwRogueSupport` | Cat's eye | Job > Destek | `0xE03D8`, `0xE2474` |
| `0x5756BA` | Rogue `+0xDA` | `LwRogueSupport` | Light Feet | Job > Destek | `0xE03D8`, `0xE2474` |
| `0x5756BB` | Rogue `+0xDB` | `LwRogueSupport` | Safety | Job > Destek | `0xE03D8`, `0xE2474` |
| `0x5756BC` | Rogue `+0xDC` | `LwRogueSupport` | Lupine Eyes | Job > Destek | `0xE03D8`, `0xE2474` |
| `0x5756BD` | Rogue `+0xDD` | `LwRogueSupport` | Scaled Skin | Job > Destek | `0xE03D8`, `0xE2474` |
| `0x5756BE` | Rogue `+0xDE` | `LwRogueSupport` | Stealth | Job > Destek | `0xE03D8`, `0xE2474` |
| `0x5756BF` | Rogue `+0xDF` | `LwRogueSupport` | Critical Point | Job > Destek | `0xE19A4`, `0xE33D4` |
| `0x5756C0` | Rogue `+0xE0` | `LwRogueSupport` | Magic Shield | Job > Destek | `0xE03D8`, `0xE2474` |
| `0x5756F0` | Rogue `+0x110` | `chroguecure` | Oto Cure Curse | Job > Diger | `0xDFF28` |
| `0x5756F1` | Rogue `+0x111` | `chroguedisease` | Oto Cure Disease | Job > Diger | `0xDFF28` |
| `0x5756F4` | Priest `+0x0` | `lwPriestBasic` | Stroke | Job > Basic | `0xD710C`, `0xD815C` |
| `0x5756F5` | Priest `+0x1` | `lwPriestBasic` | Light Strike | Job > Basic | okuyan kod yok |
| `0x5756F6` | Priest `+0x2` | `lwPriestBasic` | Holy Atack | Job > Basic | `0xD710C`, `0xD815C` |
| `0x5756F7` | Priest `+0x3` | `lwPriestBasic` | Brightness | Job > Basic | okuyan kod yok |
| `0x5756F8` | Priest `+0x4` | `lwPriestBasic` | Light Magic Attack | Job > Basic | okuyan kod yok |
| `0x5756F9` | Priest `+0x5` | `lwPriestBasic` | Light Counter | Job > Basic | okuyan kod yok |
| `0x5756FA` | Priest `+0x6` | `lwPriestBasic` | Critical Light | Job > Basic | okuyan kod yok |
| `0x5756FB` | Priest `+0x7` | `lwPriestHeal` | Collision | Job > Heal | `0xD710C`, `0xD815C` |
| `0x5756FC` | Priest `+0x8` | `lwPriestHeal` | Shuddering | Job > Heal | `0xD710C`, `0xD815C` |
| `0x5756FD` | Priest `+0x9` | `lwPriestHeal` | Ruin | Job > Heal | `0xD710C`, `0xD815C` |
| `0x5756FE` | Priest `+0xA` | `lwPriestHeal` | Hellish | Job > Heal | `0xD710C`, `0xD815C` |
| `0x5756FF` | Priest `+0xB` | `lwPriestAura` | Wrath | Job > Aura | `0xD710C`, `0xD815C` |
| `0x575700` | Priest `+0xC` | `lwPriestAura` | Wield | Job > Aura | `0xD710C`, `0xD815C` |
| `0x575701` | Priest `+0xD` | `lwPriestAura` | Harsh | Job > Aura | `0xD710C`, `0xD815C` |
| `0x575702` | Priest `+0xE` | `lwPriestAura` | Collapse | Job > Aura | `0xD710C`, `0xD815C` |
| `0x575703` | Priest `+0xF` | `lwPriestSpirit` | Tilt | Job > Spirit | `0xD710C`, `0xD815C` |
| `0x575704` | Priest `+0x10` | `lwPriestSpirit` | Bloody | Job > Spirit | `0xD710C`, `0xD815C` |
| `0x575705` | Priest `+0x11` | `lwPriestSpirit` | Raving Edge | Job > Spirit | `0xD710C`, `0xD815C` |
| `0x575706` | Priest `+0x12` | `lwPriestSpirit` | Hades | Job > Spirit | `0xD710C`, `0xD815C` |
| `0x575707` | Priest `+0x13` | `lwPriestMaster` | Judgment | Job > Master | `0xD710C`, `0xD815C` |
| `0x575708` | Priest `+0x14` | `lwPriestMaster` | Helis | Job > Master | `0xD710C`, `0xD815C` |
| `0x575738` | Priest `+0x44` | `lwPriestSpirit` | Malice | Job > Spirit | `0xD5EAC` |
| `0x575739` | Priest `+0x45` | `lwPriestSpirit` | Slow | Job > Spirit | `0xD5EAC` |
| `0x57573A` | Priest `+0x46` | `lwPriestSpirit` | Clear Mana | Job > Spirit | `0xD5EAC` |
| `0x57573B` | Priest `+0x47` | `lwPriestSpirit` | Confusion | Job > Spirit | `0xD5EAC` |
| `0x57573C` | Priest `+0x48` | `lwPriestSpirit` | Sleep Wing | Job > Spirit | `0xD5EAC` |
| `0x57573D` | Priest `+0x49` | `lwPriestSpirit` | Sweep Mana | Job > Spirit | `0xD5EAC` |
| `0x57573E` | Priest `+0x4A` | `lwPriestSpirit` | Sleep Carpet | Job > Spirit | `0xD5EAC` |
| `0x57573F` | Priest `+0x4B` | `lwPriestSpirit` | Torment | Job > Spirit | `0xD5EAC` |
| `0x575740` | Priest `+0x4C` | `lwPriestSpirit` | Parasite | Job > Spirit | `0xD5EAC` |
| `0x575741` | Priest `+0x4D` | `lwPriestSpirit` | Reverse Life | Job > Spirit | `0xD5EAC` |
| `0x575742` | Priest `+0x4E` | `lwPriestSpirit` | Massive | Job > Spirit | `0xD5EAC` |
| `0x575743` | Priest `+0x4F` | `lwPriestSpirit` | Subside | Job > Spirit | `0xD5EAC` |
| `0x575744` | Priest `+0x50` | `lwPriestSpirit` | Superior Parasite | Job > Spirit | `0xD5EAC` |
| `0x575745` | Priest `+0x51` | `lwPriestSpirit` | Discountis | Job > Spirit | `0xD5EAC` |
| `0x575780` | Priest `+0x8C` | `lwPriestSupport` | Strenght | Job > Destek | `0xD6928`, `0xD7B28` |
| `0x575781` | Priest `+0x8D` | `lwPriestSupport` | Prayer of Cronos | Job > Destek | `0xD6928`, `0xD7B28` |
| `0x575782` | Priest `+0x8E` | `lwPriestSupport` | Prayer of God's Power | Job > Destek | `0xD6928`, `0xD7B28` |
| `0x575783` | Priest `+0x8F` | `lwPriestSupport` | Blasting | Job > Destek | `0xD6928`, `0xD7B28` |
| `0x575784` | Priest `+0x90` | `lwPriestSupport` | Wildness | Job > Destek | `0xD6928`, `0xD7B28` |
| `0x575785` | Priest `+0x91` | `lwPriestSupport` | Eruption | Job > Destek | `0xD6928`, `0xD7B28` |
| `0x5757A0` | Priest `+0xAC` | `lwPriestSupport` | Light Restore | Job > Destek | `0xD6928`, `0xD7B28` |
| `0x5757A1` | Priest `+0xAD` | `lwPriestSupport` | Restore | Job > Destek | `0xD6928`, `0xD7B28` |
| `0x5757A2` | Priest `+0xAE` | `lwPriestSupport` | Major Restore | Job > Destek | `0xD6928`, `0xD7B28` |
| `0x5757A3` | Priest `+0xAF` | `lwPriestSupport` | Great Restore | Job > Destek | `0xD6928`, `0xD7B28` |
| `0x5757A4` | Priest `+0xB0` | `lwPriestSupport` | Massive Restore | Job > Destek | `0xD6928`, `0xD7B28` |
| `0x5757A5` | Priest `+0xB1` | `lwPriestSupport` | Superior Restore | Job > Destek | `0xD6928`, `0xD7B28` |
| `0x5757A6` | Priest `+0xB2` | `lwPriestSupport` | Critical Restore | Job > Destek | `0xD6928`, `0xD7B28` |
| `0x5757A7` | Priest `+0xB3` | `lwPriestSupport` | Past Recovery | Job > Destek | `0xD6928`, `0xD7B28` |
| `0x5757A8` | Priest `+0xB4` | `lwPriestSupport` | Past Restore | Job > Destek | `0xD6928`, `0xD7B28` |
| `0x5757B4` | Priest `+0xC0` | `chSelfHeal` | HEAL | Job > Kendine ; | `0xD5330` |
| `0x5757B8` | Priest `+0xC4` | `txtSelfHealPercent` |  | Job > Kendine ; | `0xD5330` |
| `0x5757BC` | Priest `+0xC8` | `cmbSelfHeal` |  | Job > Kendine ; | `0xD5330` |
| `0x5757C0` | Priest `+0xCC` | `chPartyHeal` | HEAL | Job > Party Uyelerine ; | `0xD5330` |
| `0x5757C4` | Priest `+0xD0` | `txtPartyHealPercent` |  | Job > Party Uyelerine ; | `0xD4738` |
| `0x5757C8` | Priest `+0xD4` | `cmbPartyHeal` |  | Job > Party Uyelerine ; | `0xD5330` |
| `0x5757DC` | Priest `+0xE8` | `chSelfBuff` | BUFF | Job > Kendine ; | `0xD56EC` |
| `0x5757E0` | Priest `+0xEC` | `cmbSelfBuff` |  | Job > Kendine ; | `0xD56EC` |
| `0x5757E4` | Priest `+0xF0` | `chSelfAC` | AC | Job > Kendine ; | `0xD56EC` |
| `0x5757E8` | Priest `+0xF4` | `cmbSelfAC` |  | Job > Kendine ; | `0xD56EC` |
| `0x5757EC` | Priest `+0xF8` | `chPriSelfResistance` | Resistance | Job > Kendine ; | okuyan kod yok |
| `0x5757ED` | Priest `+0xF9` | `chPriSelfCure` | Cure Curse | Job > Kendine ; | `0xD6690` |
| `0x5757EE` | Priest `+0xFA` | `chPriSelfDisease` | Cure Disease | Job > Kendine ; | `0xD6690` |
| `0x5757EF` | Priest `+0xFB` | `chPartyBuff` | BUFF | Job > Party Uyelerine ; | `0xD56EC` |
| `0x5757F0` | Priest `+0xFC` | `cmbPartyBuff` |  | Job > Party Uyelerine ; | `0xD4890`, `0xD56EC` |
| `0x5757F4` | Priest `+0x100` | `chPartyAC` | AC | Job > Party Uyelerine ; | `0xD56EC` |
| `0x5757F8` | Priest `+0x104` | `cmbPartyAC` |  | Job > Party Uyelerine ; | `0xD4890`, `0xD56EC` |
| `0x5757FC` | Priest `+0x108` | `chPartyResistance` | Resistance | Job > Party Uyelerine ; | okuyan kod yok |
| `0x5757FD` | Priest `+0x109` | `chPartyCure` | Cure Curse | Job > Party Uyelerine ; | okuyan kod yok |
| `0x5757FE` | Priest `+0x10A` | `chPartyDisesase` | Cure Disease | Job > Party Uyelerine ; | okuyan kod yok |
| `0x575818` | Priest `+0x124` | `chMaliceHPControl` | Mob HP % üstünde ise Malice Kullan  | Job | okuyan kod yok |
| `0x57581C` | Priest `+0x128` | `txtMaliceHPControl` |  | Job | okuyan kod yok |
| `0x575820` | Priest `+0x12C` | `chPriestAutoSit` | Bostayken Otur ( C ) | Job | okuyan kod yok |
| `0x575821` | Priest `+0x12D` | `chPriRouteNotHeal` | Heal Skillerini Kullanma | Job > Tedarik / Rota Islemlerinde ; | `0xD5330` |
| `0x575822` | Priest `+0x12E` | `chPriRouteNotBuff` | Buff Skillerini Kullanma | Job > Tedarik / Rota Islemlerinde ; | `0xD56EC` |
| `0x575823` | Priest `+0x12F` | `chPriRouteNotSupport` | Restore , Strenght , Prayer Skillerini Kullanma | Job > Tedarik / Rota Islemlerinde ; | `0xD6928`, `0xD7B28` |
| `0x575824` | Warrior `+0x0` | `lwWarriorBasic` | Stroke | Job > Basic | `0x108594`, `0x109640` |
| `0x575825` | Warrior `+0x1` | `lwWarriorBasic` | Slash | Job > Basic | `0x108594`, `0x109640` |
| `0x575826` | Warrior `+0x2` | `lwWarriorBasic` | Crash | Job > Basic | `0x108594`, `0x109640` |
| `0x575827` | Warrior `+0x3` | `lwWarriorBasic` | Piercing | Job > Basic | `0x108594`, `0x109640` |
| `0x575844` | Warrior `+0x20` | `lwWarriorSupport` | Sprint | Job > Destek | `0x107DE8`, `0x109DA0` |
| `0x575845` | Warrior `+0x21` | `lwWarriorSupport` | Defence | Job > Destek | `0x107DE8`, `0x109DA0` |
| `0x57585C` | Warrior `+0x38` | `lwWarriorAtack` | Hash | Job > Atack | `0x108594`, `0x109640` |
| `0x57585D` | Warrior `+0x39` | `lwWarriorAtack` | Hoodwink (5) | Job > Atack | `0x108594`, `0x109640` |
| `0x57585E` | Warrior `+0x3A` | `lwWarriorAtack` | Shear (10) | Job > Atack | `0x108594`, `0x109640` |
| `0x57585F` | Warrior `+0x3B` | `lwWarriorAtack` | Pierce (15) | Job > Atack | `0x108594`, `0x109640` |
| `0x575860` | Warrior `+0x3C` | `lwWarriorAtack` | Leg Cutting (20) | Job > Atack | `0x108594`, `0x109640` |
| `0x575861` | Warrior `+0x3D` | `lwWarriorAtack` | Carving (25) | Job > Atack | `0x108594`, `0x109640` |
| `0x575862` | Warrior `+0x3E` | `lwWarriorAtack` | Sever (30) | Job > Atack | `0x108594`, `0x109640` |
| `0x575863` | Warrior `+0x3F` | `lwWarriorAtack` | Prick (35) | Job > Atack | `0x108594`, `0x109640` |
| `0x575864` | Warrior `+0x40` | `lwWarriorAtack` | Multiple Shock (40) | Job > Atack | `0x108594`, `0x109640` |
| `0x575865` | Warrior `+0x41` | `lwWarriorAtack` | Cleave (45) | Job > Atack | `0x108594`, `0x109640` |
| `0x575866` | Warrior `+0x42` | `lwWarriorAtack` | Mangling (50) | Job > Atack | `0x108594`, `0x109640` |
| `0x575867` | Warrior `+0x43` | `lwWarriorAtack` | Thrust (55) | Job > Atack | `0x108594`, `0x109640` |
| `0x575868` | Warrior `+0x44` | `lwWarriorAtack` | Sword Aura (57) | Job > Atack | `0x108594`, `0x109640` |
| `0x575869` | Warrior `+0x45` | `lwWarriorAtack` | Sword Dancing (60) | Job > Atack | `0x108594`, `0x109640` |
| `0x57586A` | Warrior `+0x46` | `lwWarriorAtack` | Howling Sword (70) | Job > Atack | `0x108594`, `0x109640` |
| `0x57586B` | Warrior `+0x47` | `lwWarriorAtack` | Blooding (75) | Job > Atack | `0x108594`, `0x109640` |
| `0x57586C` | Warrior `+0x48` | `lwWarriorAtack` | Hell Blade (80) | Job > Atack | `0x108594`, `0x109640` |
| `0x5758AC` | Warrior `+0x88` | `lwWarriorDefence` | Binding (30) | Job > Defence | okuyan kod yok |
| `0x5758AD` | Warrior `+0x89` | `lwWarriorDefence` | Provoke (45) | Job > Defence | `0x109268` |
| `0x5758C4` | Warrior `+0xA0` | `lwWarriorSupport` | Wall Of Iron (Defence 75) | Job > Destek | okuyan kod yok |
| `0x5758D4` | Warrior `+0xB0` | `lwWarriorFervor` | Wink (8) | Job > Fervor | `0x108594`, `0x109640` |
| `0x5758D5` | Warrior `+0xB1` | `lwWarriorFervor` | Pain Killer (15) | Job > Fervor | `0x108594`, `0x109640` |
| `0x5758D6` | Warrior `+0xB2` | `lwWarriorFervor` | Cutting (18) | Job > Fervor | `0x108594`, `0x109640` |
| `0x5758D7` | Warrior `+0xB3` | `lwWarriorFervor` | Blade of Hate (25) | Job > Fervor | `0x108594`, `0x109640` |
| `0x5758D8` | Warrior `+0xB4` | `lwWarriorFervor` | Shock (28) | Job > Fervor | `0x108594`, `0x109640` |
| `0x5758D9` | Warrior `+0xB5` | `lwWarriorFervor` | Wind (33) | Job > Fervor | `0x108594`, `0x109640` |
| `0x5758DA` | Warrior `+0xB6` | `lwWarriorFervor` | Blade of Hate (35) | Job > Fervor | `0x108594`, `0x109640` |
| `0x5758DB` | Warrior `+0xB7` | `lwWarriorFervor` | Rage (38) | Job > Fervor | `0x108594`, `0x109640` |
| `0x5758DC` | Warrior `+0xB8` | `lwWarriorFervor` | Blaze (43) | Job > Fervor | `0x108594`, `0x109640` |
| `0x5758DD` | Warrior `+0xB9` | `lwWarriorFervor` | Hate (53) | Job > Fervor | `0x108594`, `0x109640` |
| `0x5758DE` | Warrior `+0xBA` | `lwWarriorFervor` | Killer (58) | Job > Fervor | `0x108594`, `0x109640` |
| `0x5758DF` | Warrior `+0xBB` | `lwWarriorFervor` | Echo (60) | Job > Fervor | `0x108594`, `0x109640` |
| `0x5758E0` | Warrior `+0xBC` | `lwWarriorFervor` | Blade of Hell (60) | Job > Fervor | `0x108594`, `0x109640` |
| `0x5758E1` | Warrior `+0xBD` | `lwWarriorFervor` | Berserk Echo (75) | Job > Fervor | `0x108594`, `0x109640` |
| `0x5758E2` | Warrior `+0xBE` | `lwWarriorFervor` | Cry Echo (83) | Job > Fervor | `0x108594`, `0x109640` |
| `0x575924` | Warrior `+0x100` | `lwWarriorSupport` | Gain (5) | Job > Destek | `0x107DE8`, `0x109DA0` |
| `0x575925` | Warrior `+0x101` | `lwWarriorSupport` | Rise (10) | Job > Destek | `0x107DE8`, `0x109DA0` |
| `0x575926` | Warrior `+0x102` | `lwWarriorSupport` | Outrage (20) | Job > Destek | `0x107DE8`, `0x109DA0` |
| `0x575927` | Warrior `+0x103` | `lwWarriorSupport` | Restoration (30) | Job > Destek | `0x107DE8`, `0x109DA0` |
| `0x575928` | Warrior `+0x104` | `lwWarriorSupport` | Blaze Killer (30) | Job > Destek | `0x107DE8`, `0x109DA0` |
| `0x575929` | Warrior `+0x105` | `lwWarriorSupport` | Return to Life (40) | Job > Destek | `0x107DE8`, `0x109DA0` |
| `0x57592A` | Warrior `+0x106` | `lwWarriorSupport` | Regeneration (50) | Job > Destek | `0x107DE8`, `0x109DA0` |
| `0x57592B` | Warrior `+0x107` | `lwWarriorSupport` | Frenzy (Hate) (55) | Job > Destek | `0x107DE8`, `0x109DA0` |
| `0x57592C` | Warrior `+0x108` | `lwWarriorSupport` | Berserker (70) | Job > Destek | `0x107DE8`, `0x109DA0` |
| `0x57592D` | Warrior `+0x109` | `lwWarriorSupport` | HP Booster (80) | Job > Destek | `0x107DE8`, `0x109DA0` |
| `0x57592E` | Warrior `+0x10A` | `lwWarriorSupport` | Battle Cry (83) | Job > Destek | `0x107DE8`, `0x109DA0` |
| `0x57598C` | Warrior `+0x168` | `lwWarriorMaster` | Scream (2) | Job > Master | `0x108594`, `0x109640` |
| `0x57598D` | Warrior `+0x169` | `lwWarriorMaster` | Exceed Break (15) | Job > Master | `0x108594`, `0x109640` |
| `0x57598E` | Warrior `+0x16A` | `lwWarriorMaster` | Shock Stun (20) | Job > Master | `0x108594`, `0x109640` |
| `0x5759AC` | Warrior `+0x188` | `lwWarriorSupport` | Inevitable Muderus (Master 23) | Job > Destek | okuyan kod yok |
| `0x5759BC` | Warrior `+0x198` | `chProvokeMode` | Provoke Mod      Tekrarlama Süresi  ( sn ) : | Job | `0x1094C0` |
| `0x5759BE` | Warrior `+0x19A` | `chUseHate25` | Blade of Hate (25) | Job | `0x10A770` |
| `0x5759BF` | Warrior `+0x19B` | `chUseHate35` | Blade of Hate (35) | Job | `0x10A770` |
| `0x5759C0` | Warrior `+0x19C` | `chUseHate60` | Blade of Hell (60) | Job | `0x10A770` |
| `0x5759C1` | Warrior `+0x19D` | `chUseHate70` | Berseker Echo (75) | Job | `0x10A770` |
| `0x5759C4` | Warrior `+0x1A0` | `txtProvokeModeWait` |  | Job | `0x10A770` |
| `0x5759C8` | Warrior `+0x1A4` | `txtWaitProvoke` |  | Job | `0x10A770` |
| `0x5759CC` | Warrior `+0x1A8` | `txtHateWait` |  | Job | `0x10A770` |
| `0x5759EE` | Mage `+0x2` | `chMageDoubleSkill` | Cift Skill Kullan ( Sadece Normal Atak Modu ) | Job > Diger | okuyan kod yok |
| `0x5759EF` | Mage `+0x3` | `chMageHPTP` | Party Üyesinin HP az ise TP     HP % | Job > Otomatik TP | `0x9A190` |
| `0x5759F0` | Mage `+0x4` | `txtMageHPTP` |  | Job > Otomatik TP | `0x99EC8`, `0x9A190` |
| `0x5759F4` | Mage `+0x8` | `chMageConTP` | Belirtilen Kisiyi Sürekli TP : | Job > Otomatik TP | `0x9A190` |
| `0x5759FC` | Mage `+0x10` | `lwMageBlitz` | Light Shock | Job > Blitz | okuyan kod yok |
| `0x5759FD` | Mage `+0x11` | `lwMageBasic` | Stroke | Job > Basic | `0x9B0D4`, `0x9C80C` |
| `0x5759FE` | Mage `+0x12` | `lwMageFire` | Fire Burst | Job > Fire | `0x9C80C` |
| `0x5759FF` | Mage `+0x13` | `lwMageIce` | Ice Burst | Job > Ice | `0x9C80C` |
| `0x575A00` | Mage `+0x14` | `lwMageBlitz` | Thunder Burst | Job > Blitz | `0x9C80C` |
| `0x575A01` | Mage `+0x15` | `lwMageFire` | Meteor Fall | Job > Fire | `0x9C80C` |
| `0x575A02` | Mage `+0x16` | `lwMageFire` | Supernova | Job > Fire | `0x9C80C` |
| `0x575A03` | Mage `+0x17` | `lwMageFire` | Inferno | Job > Fire | `0x9C80C` |
| `0x575A04` | Mage `+0x18` | `lwMageIce` | Ice Storm | Job > Ice | `0x9C80C` |
| `0x575A05` | Mage `+0x19` | `lwMageIce` | Frost Nova | Job > Ice | `0x9C80C` |
| `0x575A06` | Mage `+0x1A` | `lwMageIce` | Blizzard | Job > Ice | `0x9C80C` |
| `0x575A07` | Mage `+0x1B` | `lwMageBlitz` | Chain Lightning | Job > Blitz | `0x9C80C` |
| `0x575A08` | Mage `+0x1C` | `lwMageBlitz` | Static Nova | Job > Blitz | `0x9C80C` |
| `0x575A09` | Mage `+0x1D` | `lwMageBlitz` | Thundercloud | Job > Blitz | `0x9C80C` |
| `0x575A6C` | Mage `+0x80` | `lwMageBasic` | Flash | Job > Basic | `0x9B0D4`, `0x9C80C` |
| `0x575A6D` | Mage `+0x81` | `lwMageBasic` | Shiver | Job > Basic | `0x9B0D4`, `0x9C80C` |
| `0x575A6E` | Mage `+0x82` | `lwMageBasic` | Flame | Job > Basic | `0x9B0D4`, `0x9C80C` |
| `0x575A6F` | Mage `+0x83` | `lwMageBasic` | Cold Wave | Job > Basic | `0x9B0D4`, `0x9C80C` |
| `0x575A70` | Mage `+0x84` | `lwMageBasic` | Spark | Job > Basic | `0x9B0D4`, `0x9C80C` |
| `0x575A71` | Mage `+0x85` | `lwMageBasic` | Magic Blade | Job > Basic | `0x9B0D4`, `0x9C80C` |
| `0x575A72` | Mage `+0x86` | `lwMageFire` | Burn | Job > Fire | `0x9B0D4`, `0x9C80C` |
| `0x575A73` | Mage `+0x87` | `lwMageFire` | Blaze | Job > Fire | okuyan kod yok |
| `0x575A74` | Mage `+0x88` | `lwMageFire` | Fire Ball | Job > Fire | `0x9B0D4`, `0x9C80C` |
| `0x575A75` | Mage `+0x89` | `lwMageFire` | Ignition | Job > Fire | `0x9B0D4`, `0x9C80C` |
| `0x575A76` | Mage `+0x8A` | `lwMageFire` | Fire Spear | Job > Fire | `0x9B0D4`, `0x9C80C` |
| `0x575A77` | Mage `+0x8B` | `lwMageFire` | Fire Blast | Job > Fire | `0x9B0D4`, `0x9C80C` |
| `0x575A78` | Mage `+0x8C` | `lwMageFire` | Hell Fire | Job > Fire | `0x9B0D4`, `0x9C80C` |
| `0x575A79` | Mage `+0x8D` | `lwMageFire` | Fire Blade | Job > Fire | `0x9B0D4`, `0x9C80C` |
| `0x575A7A` | Mage `+0x8E` | `lwMageFire` | Specter of Fire | Job > Fire | `0x9B0D4`, `0x9C80C` |
| `0x575A7B` | Mage `+0x8F` | `lwMageFire` | Pillar of Fire | Job > Fire | `0x9B0D4`, `0x9C80C` |
| `0x575A7C` | Mage `+0x90` | `lwMageFire` | Fire Thorn | Job > Fire | `0x9B0D4`, `0x9C80C` |
| `0x575A7D` | Mage `+0x91` | `lwMageFire` | Manes of Fire | Job > Fire | `0x9B0D4`, `0x9C80C` |
| `0x575A7E` | Mage `+0x92` | `lwMageFire` | Fire Impact | Job > Fire | `0x9B0D4`, `0x9C80C` |
| `0x575A7F` | Mage `+0x93` | `lwMageFire` | Incineration | Job > Fire | `0x9B0D4`, `0x9C80C` |
| `0x575A80` | Mage `+0x94` | `lwMageFire` | Fire Staff | Job > Fire | `0x9B0D4`, `0x9C80C` |
| `0x575A81` | Mage `+0x95` | `lwMageFire` | Vampiric Fire | Job > Fire | okuyan kod yok |
| `0x575A82` | Mage `+0x96` | `lwMageFire` | Igzination | Job > Fire | `0x9B0D4`, `0x9C80C` |
| `0x575A83` | Mage `+0x97` | `lwMageIce` | Freeze | Job > Ice | `0x9B0D4`, `0x9C80C` |
| `0x575A84` | Mage `+0x98` | `lwMageIce` | Chill | Job > Ice | okuyan kod yok |
| `0x575A85` | Mage `+0x99` | `lwMageIce` | Ice Arrow | Job > Ice | `0x9B0D4`, `0x9C80C` |
| `0x575A86` | Mage `+0x9A` | `lwMageIce` | Solid | Job > Ice | `0x9B0D4`, `0x9C80C` |
| `0x575A87` | Mage `+0x9B` | `lwMageIce` | Ice Orb | Job > Ice | `0x9B0D4`, `0x9C80C` |
| `0x575A88` | Mage `+0x9C` | `lwMageIce` | Ice Blast | Job > Ice | `0x9B0D4`, `0x9C80C` |
| `0x575A89` | Mage `+0x9D` | `lwMageIce` | Frostbite | Job > Ice | `0x9B0D4`, `0x9C80C` |
| `0x575A8A` | Mage `+0x9E` | `lwMageIce` | Frozen Blade | Job > Ice | `0x9B0D4`, `0x9C80C` |
| `0x575A8B` | Mage `+0x9F` | `lwMageIce` | Specter of Ice | Job > Ice | `0x9B0D4`, `0x9C80C` |
| `0x575A8C` | Mage `+0xA0` | `lwMageIce` | Ice Comet | Job > Ice | `0x9B0D4`, `0x9C80C` |
| `0x575A8D` | Mage `+0xA1` | `lwMageIce` | Manes of Ice | Job > Ice | `0x9B0D4`, `0x9C80C` |
| `0x575A8E` | Mage `+0xA2` | `lwMageIce` | Ice Impact | Job > Ice | `0x9B0D4`, `0x9C80C` |
| `0x575A8F` | Mage `+0xA3` | `lwMageIce` | Prismatic | Job > Ice | `0x9B0D4`, `0x9C80C` |
| `0x575A90` | Mage `+0xA4` | `lwMageIce` | Ice Staff | Job > Ice | `0x9B0D4`, `0x9C80C` |
| `0x575A91` | Mage `+0xA5` | `lwMageIce` | Freezing Distance | Job > Ice | `0x9B0D4`, `0x9C80C` |
| `0x575A92` | Mage `+0xA6` | `lwMageBlitz` | Charge | Job > Blitz | `0x9B0D4`, `0x9C80C` |
| `0x575A93` | Mage `+0xA7` | `lwMageBlitz` | Counter Spell | Job > Blitz | okuyan kod yok |
| `0x575A94` | Mage `+0xA8` | `lwMageBlitz` | Lightning | Job > Blitz | `0x9B0D4`, `0x9C80C` |
| `0x575A95` | Mage `+0xA9` | `lwMageBlitz` | Static Hemisphere | Job > Blitz | `0x9B0D4`, `0x9C80C` |
| `0x575A96` | Mage `+0xAA` | `lwMageBlitz` | Thunder | Job > Blitz | `0x9B0D4`, `0x9C80C` |
| `0x575A97` | Mage `+0xAB` | `lwMageBlitz` | Thunder Blast | Job > Blitz | `0x9B0D4`, `0x9C80C` |
| `0x575A98` | Mage `+0xAC` | `lwMageBlitz` | Discharge | Job > Blitz | `0x9B0D4`, `0x9C80C` |
| `0x575A99` | Mage `+0xAD` | `lwMageBlitz` | Charged Blade | Job > Blitz | `0x9B0D4`, `0x9C80C` |
| `0x575A9A` | Mage `+0xAE` | `lwMageBlitz` | Specter of Thunder | Job > Blitz | `0x9B0D4`, `0x9C80C` |
| `0x575A9B` | Mage `+0xAF` | `lwMageBlitz` | Static Orb | Job > Blitz | `0x9B0D4`, `0x9C80C` |
| `0x575A9C` | Mage `+0xB0` | `lwMageBlitz` | Static Thorn | Job > Blitz | `0x9B0D4`, `0x9C80C` |
| `0x575A9D` | Mage `+0xB1` | `lwMageBlitz` | Manes of thunder | Job > Blitz | `0x9B0D4`, `0x9C80C` |
| `0x575A9E` | Mage `+0xB2` | `lwMageBlitz` | Thunder Impact | Job > Blitz | `0x9B0D4`, `0x9C80C` |
| `0x575A9F` | Mage `+0xB3` | `lwMageBlitz` | Stun Cloud | Job > Blitz | `0x9B0D4`, `0x9C80C` |
| `0x575AA0` | Mage `+0xB4` | `lwMageBlitz` | Light Staff | Job > Blitz | `0x9B0D4`, `0x9C80C` |
| `0x575BB4` | Mage `+0x1C8` | `lwMageSupport` | Resist Fire | Job > Destek | `0x9A6F8` |
| `0x575BB5` | Mage `+0x1C9` | `lwMageSupport` | Endure Fire | Job > Destek | `0x9A6F8` |
| `0x575BB6` | Mage `+0x1CA` | `lwMageSupport` | Immunity Fire | Job > Destek | `0x9A6F8` |
| `0x575BB7` | Mage `+0x1CB` | `lwMageSupport` | Fire Armor | Job > Destek | `0x9A6F8` |
| `0x575BB8` | Mage `+0x1CC` | `lwMageSupport` | Resist Cold | Job > Destek | `0x9A6F8` |
| `0x575BB9` | Mage `+0x1CD` | `lwMageSupport` | Frozen Armor | Job > Destek | `0x9A6F8` |
| `0x575BBA` | Mage `+0x1CE` | `lwMageSupport` | Endure Cold | Job > Destek | `0x9A6F8` |
| `0x575BBB` | Mage `+0x1CF` | `lwMageSupport` | Frozen Shell | Job > Destek | `0x9A6F8` |
| `0x575BBC` | Mage `+0x1D0` | `lwMageSupport` | Immunity Cold | Job > Destek | `0x9A6F8` |
| `0x575BBD` | Mage `+0x1D1` | `lwMageSupport` | Ice Barrier | Job > Destek | `0x9A6F8` |
| `0x575BBE` | Mage `+0x1D2` | `lwMageSupport` | Ice Armor | Job > Destek | `0x9A6F8` |
| `0x575BBF` | Mage `+0x1D3` | `lwMageSupport` | Resist Lightning | Job > Destek | `0x9A6F8` |
| `0x575BC0` | Mage `+0x1D4` | `lwMageSupport` | Endure Lightning | Job > Destek | `0x9A6F8` |
| `0x575BC1` | Mage `+0x1D5` | `lwMageSupport` | Immunity Lightning | Job > Destek | `0x9A6F8` |
| `0x575BC2` | Mage `+0x1D6` | `lwMageSupport` | Lightning Armor | Job > Destek | `0x9A6F8` |
| `0x575BC3` | Mage `+0x1D7` | `lwMageSupport` | Absolute Power | Job > Destek | `0x9A6F8` |
| `0x575BC4` | Mage `+0x1D8` | `lwMageSupport` | Minor resist  | Job > Destek | `0x9A6F8` |
| `0x575BC5` | Mage `+0x1D9` | `lwMageSupport` | Mana Shield | Job > Destek | `0x9A6F8` |
| `0x575BCC` | Kurian `+0x0` | `LwKurianBasic` | Stroke | Job > Basic | `0x73274` |
| `0x575BCD` | Kurian `+0x1` | `LwKurianBasic` | Counter Attack | Job > Basic | `0x73274` |
| `0x575BCE` | Kurian `+0x2` | `LwKurianBasic` | Strike | Job > Basic | `0x73274` |
| `0x575BCF` | Kurian `+0x3` | `LwKurianBasic` | Power Strike | Job > Basic | `0x73274` |
| `0x575BF4` | Kurian `+0x28` | `LwKurianAtack` | Slide | Job > Atack | `0x73274` |
| `0x575BF5` | Kurian `+0x29` | `LwKurianAtack` | Smash | Job > Atack | `0x73274` |
| `0x575BF6` | Kurian `+0x2A` | `LwKurianAtack` | Slug | Job > Atack | `0x73274` |
| `0x575BF7` | Kurian `+0x2B` | `LwKurianAtack` | Hunger | Job > Atack | `0x73274` |
| `0x575BF8` | Kurian `+0x2C` | `LwKurianAtack` | Flyer | Job > Atack | `0x73274` |
| `0x575BF9` | Kurian `+0x2D` | `LwKurianAtack` | Bleeding | Job > Atack | `0x73274` |
| `0x575BFA` | Kurian `+0x2E` | `LwKurianAtack` | Cutting | Job > Atack | `0x73274` |
| `0x575BFB` | Kurian `+0x2F` | `LwKurianAtack` | Quick Smash | Job > Atack | `0x73274` |
| `0x575BFC` | Kurian `+0x30` | `LwKurianAtack` | Quick Slug | Job > Atack | `0x73274` |
| `0x575BFD` | Kurian `+0x31` | `LwKurianAtack` | Blow | Job > Atack | `0x73274` |
| `0x575BFE` | Kurian `+0x32` | `LwKurianAtack` | Smite | Job > Atack | `0x73274` |
| `0x575BFF` | Kurian `+0x33` | `LwKurianAtack` | Quick Bleeding | Job > Atack | `0x73274` |
| `0x575C00` | Kurian `+0x34` | `LwKurianAtack` | Power Smash | Job > Atack | `0x73274` |
| `0x575C01` | Kurian `+0x35` | `LwKurianAtack` | Critical Hunter | Job > Atack | `0x73274` |
| `0x575C02` | Kurian `+0x36` | `LwKurianAtack` | Critical Thunder | Job > Atack | `0x73274` |
| `0x575C03` | Kurian `+0x37` | `LwKurianAtack` | Slice Cutting | Job > Atack | `0x73274` |
| `0x575C04` | Kurian `+0x38` | `LwKurianAtack` | Hammer Ledge | Job > Atack | `0x73274` |
| `0x575C05` | Kurian `+0x39` | `LwKurianAtack` | Critical Smash | Job > Atack | `0x73274` |
| `0x575C06` | Kurian `+0x3A` | `LwKurianAtack` | Critical Bleeding | Job > Atack | `0x73274` |
| `0x575C9C` | Kurian `+0xD0` | `LwKurianSupport` | Defense | Job > Destek | `0x72830` |
| `0x575C9D` | Kurian `+0xD1` | `LwKurianSupport` | Crouch | Job > Destek | `0x72830` |
| `0x575C9E` | Kurian `+0xD2` | `LwKurianSupport` | Devil Transformation | Job > Destek | `0x72830` |
| `0x575C9F` | Kurian `+0xD3` | `LwKurianSupport` | Multi-Minor Healing | Job > Destek | `0x72830` |
| `0x575CA0` | Kurian `+0xD4` | `LwKurianSupport` | Multi-Major Healing | Job > Destek | `0x72830` |
| `0x575CA1` | Kurian `+0xD5` | `LwKurianSupport` | Multi-Power Healing | Job > Destek | `0x72830` |
| `0x575CA2` | Kurian `+0xD6` | `LwKurianSupport` | Cure of Spirit | Job > Destek | `0x72830` |
| `0x575CA3` | Kurian `+0xD7` | `LwKurianSupport` | Berserk | Job > Destek | `0x72830` |
| `0x575CA4` | Kurian `+0xD8` | `LwKurianDevil` | Drakey's Power | Job > Devil | `0x73788` |
| `0x575CA5` | Kurian `+0xD9` | `LwKurianDevil` | Drakey's Nemesis | Job > Devil | `0x73788` |
| `0x575CA6` | Kurian `+0xDA` | `LwKurianDevil` | Drakey's Curse | Job > Devil | `0x73788` |
| `0x575CA7` | Kurian `+0xDB` | `chKurianSelfHeal` | Otomatik Heal % | Job > Kurian / Porutu Healing | `0x72830` |
| `0x575CA8` | Kurian `+0xDC` | `txtKurianSelfHealPercent` |  | Job > Kurian / Porutu Healing | `0x72830` |
| `0x5761F8` | Tedarik `+0x54C` | `chTedarikBankadanAl` | Alınacak Item Bankada var ise Bankadan Al | Tedarik > Item Alıs Islemleri | okuyan kod yok |
| `0x5761F9` | Tedarik `+0x54D` | `chTedarikVipAl` | Alınacak Item ViP Storage ' da var ise Vip'ten Al | Tedarik > Item Alıs Islemleri | `0xF3EA0` |
| `0x5761FA` | Tedarik `+0x54E` | `chotohammer` | Otomatik  => | Tedarik > Magic Hammer / Silah Degistir | `0xE898` |
| `0x5761FC` | Tedarik `+0x550` | `rdmagichammer` | Magic Hammer / | Tedarik > Magic Hammer / Silah Degistir | `0xE898` |
| `0x576200` | Tedarik `+0x554` | `chmhzırh` | Hammer Kullanmak icin Giysilerin Yanmasını Bekle | Tedarik > Magic Hammer / Silah Degistir | `0xE898` |
| `0x576201` | Tedarik `+0x555` | `chweaponchange` | Silah RPR Gerektiginde, Silah Degistir | Tedarik > Magic Hammer / Silah Degistir | `0xF3EA0`, `0xF475C`, `0xF4A50` |
| `0x576202` | Tedarik `+0x556` | `chvipstorageat` | Otomatik Vip Storage Kullan | Tedarik > Vip Storage  / Magic Bag | `0x7168C`, `0xF3EA0`, `0xF7CBC` |
| `0x576203` | Tedarik `+0x557` | `chMSBag` | Monster Stone Magic Bag Koy | Tedarik > Vip Storage  / Magic Bag | okuyan kod yok |
| `0x576204` | Tedarik `+0x558` | `chMStoEXP` | Monster Stone EXP Cevir  | Tedarik > Vip Storage  / Magic Bag | `0xF3EA0` |
| `0x576205` | Tedarik `+0x559` | `chrprgit` | RPR Gerekirse   ----> | Tedarik > Tedarik Ayarları > Hangi Durumlarda Tedariğe Gidilsin  ? | `0xF3EA0` |
| `0x576206` | Tedarik `+0x55A` | `chnomh` | Magic Hammer Yoksa | Tedarik > Tedarik Ayarları > Hangi Durumlarda Tedariğe Gidilsin  ? | `0xF3EA0` |
| `0x576207` | Tedarik `+0x55B` | `chinvfull` | Inventory Yer Kalmayinca | Tedarik > Tedarik Ayarları > Hangi Durumlarda Tedariğe Gidilsin  ? | `0xF3EA0` |
| `0x576208` | Tedarik `+0x55C` | `chTedarikWeight` | Ağırlık Dolduğunda Git  % : | Tedarik > Tedarik Ayarları > Hangi Durumlarda Tedariğe Gidilsin  ? | `0xF3EA0` |
| `0x57620C` | Tedarik `+0x560` | `txtTedarikWeightLimit` |  | Tedarik > Tedarik Ayarları > Hangi Durumlarda Tedariğe Gidilsin  ? | `0xF3EA0` |
| `0x576210` | Tedarik `+0x564` | `chitemal` | Item Alımı Gerekince | Tedarik > Tedarik Ayarları > Hangi Durumlarda Tedariğe Gidilsin  ? | `0xF3EA0` |
| `0x576211` | Tedarik `+0x565` | `chSupplyTownAlarm` | Tedarige Gitme , Town At ve Alarm Cal | Tedarik > Tedarik Ayarları > Hangi Durumlarda Tedariğe Gidilsin  ? | `0xF3EA0` |
| `0x576212` | Tedarik `+0x566` | `chtedarikchat` | Tedarikten sonra partyden | Tedarik > Tedarik Ayarları | `0xF1DC4` |
| `0x576213` | Tedarik `+0x567` | `chtedarikpm` | Şu Kişiye PM Gönder    : | Tedarik > Tedarik Ayarları | `0xF1A94`, `0xF1DC4` |
| `0x576220` | Tedarik `+0x574` | `chlastkordmerkez` | Rotanın Son Koordinatini Merkez Al | Bot > Slot Merkezi (Bot Baslatınca Güncellenir) | `0xF1DC4` |
| `0x576222` | Tedarik `+0x576` | `chinslotchat` | Slota Gelince All Chat'ten yaz  : | Tedarik > Tedarik Ayarları | okuyan kod yok |
| `0x576234` | Tedarik `+0x588` | `chChangeSupplyRoute` | Tedariğe Farklı Rotalar ile Git | Tedarik > Tedarik Ayarları | `0xF27BC` |
| `0x576235` | Tedarik `+0x589` | `chChangeReturnRoute` | Slota Farklı Rotalar ile Dön | Kontrol > Karakter Ölürse ; | `0xF27BC` |
| `0x576236` | Tedarik `+0x58A` | `chAutoRespawn` | Oto Kalk , Kalkmadan Önce Bekle (sn) : | Kontrol > Karakter Ölürse ; | `0xF1C54` |
| `0x576237` | Tedarik `+0x58B` | `chSpawnAfterReturn` | Kalkınca Slota Dön | Kontrol > Karakter Ölürse ; | `0x6FA0C`, `0xF1C54` |
| `0x576238` | Tedarik `+0x58C` | `txtAutoRespawnWait` |  | Kontrol > Karakter Ölürse ; | `0xF1C54` |
| `0x57623C` | Tedarik `+0x590` | `chDeadAlarm` | Alarm Çal | Kontrol > Karakter Ölürse ; | `0xF1C54` |
| `0x576604` | Koruma `+0x8` | `chanticr` | Slota Gelenleri Kontrol Et | Koruma > Slot Kontrolu (Anti CR ) | `0x5AB98`, `0x6DBF4`, `0x6DF34`, `0xF1DC4` |
| `0x576605` | Koruma `+0x9` | `chanticralarm` | Alarm Cal | Koruma > Slot Kontrolu (Anti CR ) | `0x6DF34` |
| `0x576608` | Koruma `+0xC` | `txtanticr` |  | Koruma > Slot Kontrolu (Anti CR ) | `0x6DF34`, `0xF1DC4` |
| `0x57660C` | Koruma `+0x10` | `rdAntiCRDisconnect` | Karakter DC ( Kara Liste Kontrolu Yapılmaz ) | Koruma > Slot Kontrolu (Anti CR ) | `0x5AB98`, `0x6DF34`, `0xF1DC4` |
| `0x576610` | Koruma `+0x14` | `chanticrtssil` | TS SiL | Koruma > Slot Kontrolu (Anti CR ) | belirsiz |
| `0x576611` | Koruma `+0x15` | `chanticrlegalmod` | Skilleri Legal Kullan | Koruma > Slot Kontrolu (Anti CR ) | `0x6DF34` |
| `0x576612` | Koruma `+0x16` | `chanticropengenie` | Genie Aktif Et , Gidince Kapat | Koruma > Slot Kontrolu (Anti CR ) | `0x5AB98` |
| `0x576613` | Koruma `+0x17` | `chanticrgenienobotatack` | Genie Acik ise Bot ile Atak Yapma | Koruma > Slot Kontrolu (Anti CR ) | `0x5AB98` |
| `0x576614` | Koruma `+0x18` | `chanticrclosewh` | Wall Hack Kapat | Koruma > Slot Kontrolu (Anti CR ) | `0x6DF34` |
| `0x576615` | Koruma `+0x19` | `chanticrclosesh` | Speed Hack Kapat | Koruma > Slot Kontrolu (Anti CR ) | okuyan kod yok |
| `0x576616` | Koruma `+0x1A` | `chanticrwaitclosegenie` | Genie Kapatmadan Bekle (sn) :  | Koruma > Slot Kontrolu (Anti CR ) | `0x5AB98` |
| `0x576618` | Koruma `+0x1C` | `txtanticrwaitclosegenie` |  | Koruma > Slot Kontrolu (Anti CR ) | `0x5AB98` |
| `0x576624` | Koruma `+0x28` | `chantienemy` | Karsi Irk Kontrol Et | Koruma > Karsı Irk Kontrolu | `0x6DF34`, `0xF1DC4` |
| `0x576628` | Koruma `+0x2C` | `txtenemycontroldist` |  | Koruma > Karsı Irk Kontrolu | `0x6DF34`, `0xF1DC4` |
| `0x57662C` | Koruma `+0x30` | `chenemycontrolalarm` | Alarm | Koruma > Karsı Irk Kontrolu | `0x6DF34` |
| `0x576630` | Koruma `+0x34` | `rdantienemyroute` | Secilen Rota Uygula : | Koruma > Karsı Irk Kontrolu | `0x6DF34` |
| `0x576634` | Koruma `+0x38` | `chAntiEnemyInRouteEscape` | Slota Dönerken Karşı Irk ile Karşılaşırsam Kaç | Koruma > Karsı Irk Kontrolu | `0xF1DC4` |
| `0x576635` | Koruma `+0x39` | `chAntiCRDeadIgnore` | Ölü Karakterleri Yoksay | Koruma > Slot Kontrolu (Anti CR ) | `0x6DBF4` |
| `0x57663D` | Koruma `+0x41` | `chbnk` | Ban Notice Kontrol Et | Koruma > Ban Notice Kontrolu | `0x569FC`, `0x5AB98` |
| `0x57663F` | Koruma `+0x43` | `chbnkalarm` | Alarm Cal | Koruma > Ban Notice Kontrolu | `0x569FC` |
| `0x576640` | Koruma `+0x44` | `rdbnkdc` | Karakter DC OL | Koruma > Ban Notice Kontrolu | `0x569FC`, `0x5AB98` |
| `0x576644` | Koruma `+0x48` | `chbnkremovets` | + TS SiL | Koruma > Ban Notice Kontrolu | `0x569FC` |
| `0x576648` | Koruma `+0x4C` | `txtbnkgenieclosetime` |  | Koruma > Ban Notice Kontrolu | `0x5AB98` |
| `0x57664C` | Koruma `+0x50` | `chbnkingenienobotatack` | Genie Baslatinca Bot ile Atak Yapma | Koruma > Ban Notice Kontrolu | `0x5AB98` |
| `0x576654` | Koruma `+0x58` | `chbannamecheck` | Sadece Listeden Birisi Banlanirsa Islem Yap  | Koruma > Ban Notice Kontrolu | okuyan kod yok |
| `0x57667C` | Koruma `+0x80` | `chpmkontrol` | PM Kontrol Aktif | Koruma > PM Kontrolu | `0x57F74` |
| `0x57667D` | Koruma `+0x81` | `chPMControlAlarm` | Alarm Çal | Koruma > PM Kontrolu | `0x57F74` |
| `0x576680` | Koruma `+0x84` | `rdPMControlTownBotStop` | Town , Bot Durdur | Koruma > PM Kontrolu | `0x57F74` |
| `0x5766AC` | Koruma `+0xB0` | `chtpkontrol` | Karakter TP Olursa | Koruma > Diğer | `0xDDEA4` |
| `0x5766B0` | Koruma `+0xB4` | `rdtpkontrolstop` | Bot Durdur / | Koruma > Diğer | `0xDDEA4` |
| `0x5766B4` | Koruma `+0xB8` | `chhapiskapat` | Karakter Hapise Girerse Acik Tum Oyunlari Kapat | Koruma > Diğer | `0xDDEA4` |
| `0x5766B5` | Koruma `+0xB9` | `chdckapat` | Karakter DC Olursa Acik Tum Oyunlar DC | Koruma > Diğer | `0x5A4AC` |
| `0x5766B6` | Koruma `+0xBA` | `chdchkapatlist` | Sadece Listedeki Karakterler DC | Koruma > Diğer | `0x5A4AC`, `0xDDEA4` |
| `0x57671C` | Koruma `+0x120` | `chanticrblacklistdc` | Slota Gelen Kara Listede ise DC OL | Koruma > Slot Kontrolu (Anti CR ) | `0x6DF34` |
| `0x576724` | Chat `+0x0` | `chChatInfoLog` | Chat Log | Log | `0x569FC` |
| `0x576725` | Chat `+0x1` | `LwChatBlock` | Tümü | Genel | `0x56948` |
| `0x576726` | Chat `+0x2` | `LwChatBlock` | Normal | Genel | `0x56948` |
| `0x576727` | Chat `+0x3` | `LwChatBlock` | PM | Genel | `0x56948` |
| `0x576728` | Chat `+0x4` | `LwChatBlock` | Shout | Genel | `0x56948` |
| `0x576729` | Chat `+0x5` | `LwChatBlock` | Clan | Genel | `0x56948` |
| `0x57672A` | Chat `+0x6` | `LwChatBlock` | Party | Genel | `0x56948` |
| `0x57672B` | Chat `+0x7` | `LwChatBlock` | Merchant | Genel | `0x56948` |
| `0x57672C` | Chat `+0x8` | `LwChatBlock` | Noah Knight | Genel | `0x56948` |
| `0x57672D` | Chat `+0x9` | `chkmtdc` | Karakter DC | Diğer > Chat Komutlarına Göre İslem Yap | `0x569FC` |
| `0x57672E` | Chat `+0xA` | `chkmtmerkezdon` | Merkeze Dön | Diğer > Chat Komutlarına Göre İslem Yap | `0x569FC` |
| `0x57672F` | Chat `+0xB` | `chkmtbotbaslat` | Bot Başlat | Diğer > Chat Komutlarına Göre İslem Yap | `0x569FC` |
| `0x576730` | Chat `+0xC` | `chkmtbotdurdur` | Bot Durdur | Diğer > Chat Komutlarına Göre İslem Yap | `0x569FC` |
| `0x576731` | Chat `+0xD` | `chkmtgeniebaslat` | Genie Başlat | Diğer > Chat Komutlarına Göre İslem Yap | `0x569FC` |
| `0x576732` | Chat `+0xE` | `chkmtgeniedurdur` | Genie Dur. | Diğer > Chat Komutlarına Göre İslem Yap | `0x569FC` |
| `0x576733` | Chat `+0xF` | `chkmtkalk` | Kalk | Diğer > Chat Komutlarına Göre İslem Yap | `0x569FC` |
| `0x576734` | Chat `+0x10` | `chkmttown` | Town At | Diğer > Chat Komutlarına Göre İslem Yap | `0x569FC` |
| `0x576735` | Chat `+0x11` | `chinvitechat` | Chat veya PM'den Yazanı Party'e Al : | Diğer > Party Davet Ayarları | `0x569FC` |
| `0x576736` | Chat `+0x12` | `chPartyChatInviteListControl` | Sadece Listedeki Isimleri Party'e Al | Diğer > Party Davet Ayarları | `0x569FC` |
| `0x5768B0` | Chat `+0x18C` | `chChatTP` | Party Chat yada PM'den yazılırsa TP | Job > Otomatik TP | `0x569FC` |
| `0x5768DC` | Chat `+0x1B8` | `chChatSW` | Party Chat yada PM'den | Job > Diger | `0x569FC` |
| `0x57690C` | Chat `+0x1E8` | `chChatWolf` | Party Chat yada PM'den | Job > Diger | `0x569FC` |
| `0x57693C` | Chat `+0x218` | `chChatBuff` | BUFF | Job > Chat Komut ( Party veya PM ) | `0x569FC` |
| `0x57696C` | Chat `+0x248` | `chChatAC` | AC | Job > Chat Komut ( Party veya PM ) | `0x569FC` |
| `0x57699C` | Chat `+0x278` | `chChatUnd` | Undying | Job > Chat Komut ( Party veya PM ) | `0x569FC` |
| `0x5769CC` | Chat `+0x2A8` | `chChatStr15` | STR 15 | Job > Chat Komut ( Party veya PM ) | `0x569FC` |
| `0x5769FC` | Chat `+0x2D8` | `chChatCure` | CURE | Job > Chat Komut ( Party veya PM ) | `0x569FC` |
| `0x576A2C` | Chat `+0x308` | `chChatDisease` | DISEASE | Job > Chat Komut ( Party veya PM ) | `0x569FC` |
| `0x576C54` | Party `+0x1CC` | `chotoparty` | Party Davetlerini Kabul Et | Diğer > Party Davet Ayarları | `0xCBEBC` |
| `0x576C55` | Party `+0x1CD` | `rdAllPartyAccept` | Tümünü Kabul Et | Diğer > Party Davet Ayarları | `0xCBEBC` |
| `0x576C56` | Party `+0x1CE` | `chpartyred` | Liste Dışındakileri Reddet | Diğer > Party Davet Ayarları | `0xCBEBC` |
| `0x576C57` | Party `+0x1CF` | `chDisablePtBug` | Party Bug Engelle | Diğer > Party Davet Ayarları | `0xCBEBC` |
| `0x576CE4` | SellMerchant `+0x0` | `chStartSellMBot` | Bot Baslattigimda Sell Merchant Baslat | Sell Merchant > Sell Merchant ( Pazar ) Ayarlari | `0x211E0`, `0x2380C` |
| `0x576DAC` | SellMerchant `+0xC8` | `chSellMBotInvSort` | Itemleri Inventory Item Sırasına Gore Diz | Sell Merchant > Sell Merchant ( Pazar ) Ayarlari | `0x20B18`, `0x21630` |
| `0x576DAD` | SellMerchant `+0xC9` | `chSellMBotReMerchant` | Otomatik Boz Tekrar Kur ( dakika ) : | Sell Merchant > Sell Merchant ( Pazar ) Ayarlari | `0x21630` |
| `0x576DB0` | SellMerchant `+0xCC` | `txtSellMBotReMerchantTime` |  | Sell Merchant > Sell Merchant ( Pazar ) Ayarlari | `0x21630` |
| `0x576DB4` | SellMerchant `+0xD0` | `txtSellMBotExtraWait` |  | Sell Merchant > Sell Merchant ( Pazar ) Ayarlari | `0x21630` |
| `0x576DB8` | SellMerchant `+0xD4` | `rdSellMAnyItemStop` | Sell Merchant Durdur | Sell Merchant > Diger Ayarlar | `0x21630`, `0x529C8` |
| `0x576DBC` | SellMerchant `+0xD8` | `chSellMAnyItemAlarm` | Alarm Cal | Sell Merchant > Diger Ayarlar | `0x21630` |
| `0x576DBD` | SellMerchant `+0xD9` | `chSellMBotManuelRoute` | Manuel Banka Rotası  : | Sell Merchant > Diger Ayarlar | okuyan kod yok |
| `0x576DC4` | SellMerchant `+0xE0` | `chSellMBotChangeCoinAlarm` | Uzerimdeki Para Degisirse Alarm Cal | Sell Merchant > Diger Ayarlar | `0x21630` |
| `0x576DCC` | SellMerchant `+0xE8` | `txtSellMLastCoin` |  | Sell Merchant > Diger Ayarlar | `0x21630` |
| `0x576DF4` | SellMerchant `+0x110` | `chBuyMBotReMerchant` | Otomatik Boz ve Tekrar Kur ( Dk ) : | Buy Merchant > Buy Merchant ( Pazar ) Ayarlari | `0x227FC` |
| `0x576DF8` | SellMerchant `+0x114` | `txtBuyMBotReMerchantTime` |  | Buy Merchant > Buy Merchant ( Pazar ) Ayarlari | `0x227FC` |
| `0x576DFC` | SellMerchant `+0x118` | `txtBuyMBotExtraWait` |  | Buy Merchant > Buy Merchant ( Pazar ) Ayarlari | `0x227FC` |
| `0x576E00` | SellMerchant `+0x11C` | `rdBuyMAnyItemStop` | Buy Merchant Durdur | Buy Merchant > Diger Ayarlar | `0x227FC`, `0x529C8` |
| `0x576E04` | SellMerchant `+0x120` | `txtBuyMInvFullLimit` |  | Buy Merchant > Diger Ayarlar | `0x20E74`, `0x227FC` |
| `0x576E08` | SellMerchant `+0x124` | `chBuyMAnyItemAlarm` | Alarm Cal | Buy Merchant > Diger Ayarlar | `0x227FC` |
| `0x576E09` | SellMerchant `+0x125` | `chBuyMBotManuelRoute` | Manuel Banka Rotası  : | Buy Merchant > Diger Ayarlar | okuyan kod yok |
| `0x576F24` | ItemKir `+0x0` | `chAutoCrashItems` | Itemleri Otomatik Kır | Item Kır > Ayarlar | `0x71E7C` |
| `0x576F28` | ItemKir `+0x4` | `txtCrashItemSpeed` |  | Item Kır > Ayarlar | `0x71CCC` |
| `0x576F30` | ItemKir `+0xC` | `rdAbbys` | Abbys Gem | Item Kır > Kırılacak Itemler  | `0x71990`, `0x71B64`, `0x71CCC`, `0x71D2C` |
| `0x57CF94` | Maden `+0x5FF8` | `rdMiningStartKord` | Bot Baslattigim Koordinat | Maden > Kazı Alanı | `0x4F84C`, `0x78744`, `0x7B18C`, `0x7C614` |
| `0x57CF9C` | Maden `+0x6000` | `chChangeMiningRoute` | Her Turda Farklı Rota Kullan | Maden > Kazı Alanı | `0xF27BC` |
| `0x57CFC4` | Maden `+0x6028` | `chGoCrash` | Ore Kırmaya Git | Maden > Tedarik / Pitman Islemleri | `0x7B18C` |
| `0x57CFC5` | Maden `+0x6029` | `chGoCrashWait` | Tedarik / Pitman  Gitmeden Bekle (dk) : | Maden > Tedarik / Pitman Islemleri | `0x7A8E0` |
| `0x57CFC8` | Maden `+0x602C` | `txtGoCrashWait` |  | Maden > Tedarik / Pitman Islemleri | `0x7A8E0` |
| `0x57CFCC` | Maden `+0x6030` | `txtOreCrashSpeed` |  | Maden > Tedarik / Pitman Islemleri | `0x7A208` |
| `0x57CFD0` | Maden `+0x6034` | `chOreCrashWS` | Ore Kırarken W , S Bas | Maden > Tedarik / Pitman Islemleri | `0x7A208` |
| `0x57CFD1` | Maden `+0x6035` | `chPitmanFollow` | Kazı Alanındaki Pitman 'ı Takip Ederek Kır | Maden > Tedarik / Pitman Islemleri | `0x7A8E0` |
| `0x57CFD2` | Maden `+0x6036` | `chOreFullAlarm` | Pitman / Tedarik Gitme , Canta Dolunca Alarm Cal | Maden > Tedarik / Pitman Islemleri | `0x7B18C` |
| `0x57CFD3` | Maden `+0x6037` | `chMiningGoRPR` | RPR Gerektiginde Tedarik  Git | Maden > RPR | `0x7B18C` |
| `0x57CFD4` | Maden `+0x6038` | `chMiningUseMagicHammer` | RPR icin Magic Hammer Kullan | Maden > RPR | `0x7B18C` |
| `0x57CFD5` | Maden `+0x6039` | `chMiningMHBotStop` | Magic Hammer Biterse Bot Durdur | Maden > RPR | `0x7B18C` |
| `0x57CFD6` | Maden `+0x603A` | `chDontRPRWithSell` | Satis icin Sundries Gidince RPR Yapma | Maden > RPR | `0xF7CBC` |
| `0x57CFD7` | Maden `+0x603B` | `chMiningChangeMattock` | RPR Gerekirse Cantada Mattock varsa Degistir | Maden > RPR | `0x7B18C`, `0xF475C`, `0xF4A50` |
| `0x57CFD8` | Maden `+0x603C` | `chMiningAutoRespawn` | Ölünce Kalk , Kalkmadan Bekle (sn) : | Maden > Tedarik / Pitman Islemleri | `0x7C36C` |
| `0x57CFDC` | Maden `+0x6040` | `txtMiningAutoRespawn` |  | Maden > Tedarik / Pitman Islemleri | `0x7C36C` |
| `0x57CFE0` | Maden `+0x6044` | `chMiningAutoSell` | Otomatik NPC Sat | Maden > Tedarik / Pitman Islemleri | `0x78744` |
| `0x57CFE1` | Maden `+0x6045` | `chMiningAutoBank` | Otomatik Bankaya Koy | Maden > Tedarik / Pitman Islemleri | `0x78744` |
| `0x57CFE2` | Maden `+0x6046` | `chMattockExtract` | Pitman / Tedarik Giderken Mattock Cıkart | Maden > Tedarik / Pitman Islemleri | `0x7854C`, `0xF1DC4`, `0xF475C`, `0xF4A50` |
| `0x57CFE3` | Maden `+0x6047` | `chUseSpeedSkill` | Tedarikte Kullan : | Maden > Tedarik / Pitman Islemleri | `0x7C36C` |
| `0x57CFE4` | Maden `+0x6048` | `rdUseSprint` | Sprint | Maden > Tedarik / Pitman Islemleri | `0x4F84C`, `0x7BEF4` |
| `0x57CFE8` | Maden `+0x604C` | `chMiningVipStorage` | Vip Storage Kullan | Maden > Tedarik / Pitman Islemleri | `0x777EC`, `0x778B4`, `0x7A8E0`, `0x7B18C`, `0xF7CBC` |
