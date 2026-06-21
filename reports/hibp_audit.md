# Superseded HIBP prototype audit

This report is retained as historical debugging evidence for an earlier
prototype that emitted plausible addresses on public email domains. It is not
part of the current `ProfileFoundry-Synthetic-Person-Objects` release evidence. The current
release emits reserved ProfileFoundry domains and records email safety in
`reports/v1_release/leakage.{json,md}` as a syntax/uniqueness audit.

## Historical result

- Mode: `hibp_live`
- SDK version: `0.1.0.dev0`
- Reference manifest hash: `98acfeeb251450d2`
- Profiles checked: 497
- Unique emails: 812
- Emails queried: 500  (110 network, 390 cached)
- Rate: 9 RPM (12.9 min wall-clock)
- **Breached-account coincidences:** 103
- **Coincidence rate:** superseded prototype metric; see current release leakage report.

## Locale mix in the sample

| Locale | Profiles |
|---|---|
| AU | 100 |
| CA | 100 |
| IN | 100 |
| UK | 97 |
| US | 100 |

## Interpretation

This result applied to a prototype that emitted plausible local-parts on public
email domains. It should not be used as current release evidence. The current
release emits the same style of realistic local-parts under reserved
ProfileFoundry domains, so its email-safety evidence is syntax and uniqueness
over `*.profilefoundry.example` addresses. A live HIBP run is only meaningful
after a downstream user intentionally substitutes public domains, and should be
labeled as an account-overlap diagnostic rather than a release leakage metric.

## Breached-account coincidences (hashed prefixes, not addresses)

Only the first 8 hex chars of the SHA-256 of the email are shown, plus the list of breach corpora that contain it. The raw email is never written to disk.

| Hash prefix | Breach corpora | Synthetic profile refs |
|---|---|---|
| `307ecde1` | Poshmark, Gravatar, Eye4Fraud | pf_us_0000011.personal_email |
| `39a75805` | Lifeboat, RiverCityMedia, Edmodo, Collection1, VerificationsIO | pf_us_0000021.personal_email |
| `ecba0903` | MySpace, Dropbox, Collection1, VerificationsIO, PDL | pf_us_0000030.personal_email |
| `94151618` | MySpace, iDressup, RiverCityMedia, ExploitIn, 2844Breaches | pf_us_0000031.personal_email |
| `c0d47d67` | Adobe, BTSec, MySpace, DLH, ModernBusinessSolutions | pf_us_0000032.personal_email |
| `aff3757e` | VerificationsIO, Mangatoon, NationalPublicData | pf_us_0000033.personal_email |
| `41e4867c` | ModernBusinessSolutions, VerificationsIO, PDL | pf_us_0000051.personal_email |
| `20295d22` | QuinStreet, RiverCityMedia, VerificationsIO, PDL | pf_us_0000060.personal_email |
| `50ee2e96` | RiverCityMedia, VerificationsIO, Zynga, Wattpad, HotTopic | pf_us_0000080.personal_email |
| `9adb14e3` | Adobe, ModernBusinessSolutions, RiverCityMedia, OnlinerSpambot, VerificationsIO | pf_us_0000081.personal_email |
| `719d3544` | Adobe, MySpace, RiverCityMedia, ExploitIn, Collection1 | pf_us_0000091.personal_email |
| `568645a3` | ModernBusinessSolutions, SCDailyPhoneSpamList, RiverCityMedia, ExploitIn, DataEnrichment | pf_us_0000101.personal_email |
| `d3b913ec` | Lifeboat, LinkedIn, MySpace, Dropbox, Leet | pf_us_0000102.personal_email |
| `4a5035d8` | SynthientCredentialStuffingThreatData | pf_us_0000111.personal_email |
| `d5e56592` | Adobe, MySpace, RiverCityMedia, AntiPublic, ExploitIn | pf_us_0000120.personal_email |
| `75239cbd` | Adobe, LinkedIn, MySpace, Dropbox, ExploitIn | pf_us_0000123.personal_email |
| `40e61781` | MyFitnessPal, Evite, SynthientCredentialStuffingThreatData, CanadianTire | pf_us_0000131.work_email |
| `6a0b33c8` | LinkedIn, MySpace, ModernBusinessSolutions, RiverCityMedia, Evony | pf_us_0000150.personal_email |
| `ded332f9` | SynthientCredentialStuffingThreatData | pf_us_0000160.personal_email |
| `5f295c28` | TelegramCombolists, SynthientCredentialStuffingThreatData | pf_us_0000162.personal_email |
| `8e3c083f` | VerificationsIO | pf_us_0000181.personal_email |
| `9348b3cf` | LinkedIn, MySpace, iDressup, ModernBusinessSolutions, RiverCityMedia | pf_us_0000200.personal_email |
| `3f230e28` | AntiPublic, ExploitIn, SynthientCredentialStuffingThreatData | pf_us_0000210.personal_email |
| `2512a67e` | Houzz, MGM, MGM2022Update, Luxottica, HotTopic | pf_us_0000231.personal_email |
| `d39b7849` | SynthientCredentialStuffingThreatData | pf_us_0000240.personal_email |
| `c088b456` | Dropbox, Dubsmash, ClashOfKings | pf_us_0000250.personal_email |
| `44710a5b` | MySpace, RiverCityMedia, ExploitIn, Collection1, VerificationsIO | pf_us_0000260.personal_email |
| `1e8d5d95` | LinkedIn, MySpace, Neopets, Dropbox, ModernBusinessSolutions | pf_us_0000270.personal_email |
| `af1a1e9a` | HauteLook, NeimanMarcus | pf_us_0000281.personal_email |
| `8673bb04` | MySpace, ModernBusinessSolutions, SpecialKSpamList, SCDailyPhoneSpamList, RiverCityMedia | pf_us_0000290.personal_email |
| `941b527b` | R2Games, Lifeboat, LinkedIn, Tumblr, MySpace | pf_us_0000300.personal_email |
| `82a152fb` | ExploitIn, Collection1, VerificationsIO, LuminPDF, Aptoide | pf_us_0000302.personal_email |
| `5f7b5363` | MySpace, RiverCityMedia, AntiPublic, VerificationsIO, PDL | pf_us_0000303.personal_email |
| `753419ba` | LinkedIn, MySpace, SCDailyPhoneSpamList, RiverCityMedia, ExploitIn | pf_us_0000320.personal_email |
| `bf82300e` | SynthientCredentialStuffingThreatData | pf_us_0000330.personal_email |
| `53f92f89` | NotAcxiom | pf_us_0000332.personal_email |
| `2fa31c92` | LinkedIn, MySpace, RiverCityMedia, AntiPublic, ExploitIn | pf_us_0000341.personal_email |
| `d96739b2` | iMesh, RiverCityMedia, ExploitIn, OnlinerSpambot, Exactis | pf_us_0000342.personal_email |
| `7adec4f4` | RiverCityMedia, VerificationsIO, NationalPublicData | pf_us_0000351.personal_email |
| `0c624d86` | LinkedIn, MySpace, iMesh, NetEase, Dodonew | pf_us_0000370.personal_email |
| `0ed951ae` | CanadianTire | pf_us_0000401.work_email |
| `08462ab3` | VerificationsIO, PDL | pf_us_0000411.personal_email |
| `b11b3529` | MySpace, RiverCityMedia, AntiPublic, ExploitIn, Pemiblanc | pf_us_0000420.personal_email |
| `a609e6f6` | RiverCityMedia, MyHeritage, VerificationsIO, Houzz, PDL | pf_us_0000421.personal_email |
| `a0a9c90a` | AntiPublic, ExploitIn, Collection1, SynthientCredentialStuffingThreatData | pf_us_0000432.personal_email |
| `48846db0` | NexusMods, RiverCityMedia, Evony, Exactis, KayoMoe | pf_us_0000433.personal_email |
| `feba832c` | VerificationsIO, PDL | pf_us_0000440.personal_email |
| `eb5a1099` | LinkedIn, Tumblr, MySpace, Leet, SCDailyPhoneSpamList | pf_us_0000441.personal_email |
| `b6c41e01` | BVD | pf_us_0000442.personal_email |
| `c6f3a35d` | Adobe, LinkedIn, MySpace, iMesh, ModernBusinessSolutions | pf_us_0000443.personal_email |
| `ac26508c` | VerificationsIO, PDL, Straffic, Gravatar, Luxottica | pf_us_0000450.personal_email |
| `45c7065f` | Deezer, NationalPublicData, SynthientCredentialStuffingThreatData | pf_us_0000451.personal_email |
| `9f5cbcc6` | RiverCityMedia, SHEIN, Hurb, AdvanceAutoParts, NotSOCRadar | pf_uk_0000050.personal_email |
| `0a6da883` | Adobe, Lifeboat, LinkedIn, Tumblr, MySpace | pf_uk_0000052.personal_email |
| `0c081b38` | Zynga | pf_uk_0000081.personal_email |
| `23b25f9c` | OnlinerSpambot | pf_uk_0000091.personal_email |
| `912ba1dd` | OnlinerSpambot | pf_uk_0000100.personal_email |
| `983c973e` | FlexBooker | pf_uk_0000111.personal_email |
| `5769f2d0` | RiverCityMedia, OnlinerSpambot, MyHeritage, VerificationsIO, ToonDoo | pf_uk_0000120.personal_email |
| `fbff9ef1` | VerificationsIO, PDL, NotAcxiom, AdvanceAutoParts, NationalPublicData | pf_uk_0000121.personal_email |
| `c5765494` | CashCrate, Apollo, MyFitnessPal, Canva, ParkMobile | pf_uk_0000122.personal_email |
| `117eb620` | RiverCityMedia, Exactis, VerificationsIO, NotAcxiom | pf_uk_0000130.personal_email |
| `77882cb1` | OnlinerSpambot, MyFitnessPal, Wattpad, SynthientCredentialStuffingThreatData | pf_uk_0000140.personal_email |
| `809508e4` | AntiPublic, ExploitIn, OnlinerSpambot, Collection1, Oxfam | pf_uk_0000150.personal_email |
| `4f25d27c` | VerificationsIO | pf_uk_0000201.personal_email |
| `7b18ccc7` | ModernBusinessSolutions, BinWeevils, OnlinerSpambot, Dubsmash, piZap | pf_uk_0000221.personal_email |
| `dcea87e2` | OnlinerSpambot, VerificationsIO, Deezer, SoundCloud | pf_uk_0000230.personal_email |
| `a6670270` | AntiPublic, ExploitIn, OnlinerSpambot, Collection1, SynthientCredentialStuffingThreatData | pf_uk_0000231.personal_email |
| `d5928b0a` | MySpace, ExploitIn, Zomato, MyFitnessPal, Evite | pf_uk_0000232.personal_email |
| `77694e8c` | NotSOCRadar, SynthientCredentialStuffingThreatData | pf_uk_0000252.personal_email |
| `fde8cb58` | TelegramCombolists | pf_uk_0000260.personal_email |
| `f7aa9481` | Leet, Deezer, SynthientCredentialStuffingThreatData | pf_uk_0000272.personal_email |
| `bb90a33a` | OnlinerSpambot, Hopamedia, SynthientCredentialStuffingThreatData | pf_uk_0000273.personal_email |
| `b6b6bc31` | MySpace, AntiPublic, OnlinerSpambot, Collection1, SynthientCredentialStuffingThreatData | pf_uk_0000290.personal_email |
| `eebc607b` | RiverCityMedia | pf_uk_0000300.personal_email |
| `d3eaf2d3` | Leet, Edmodo, OnlinerSpambot, MyFitnessPal, Zynga | pf_uk_0000310.personal_email |
| `5cafebf6` | OnlinerSpambot | pf_uk_0000320.personal_email |
| `36288c50` | OnlinerSpambot | pf_uk_0000330.personal_email |
| `ef9f9dbf` | LinkedIn, Evony, OnlinerSpambot, Collection1, SynthientCredentialStuffingThreatData | pf_uk_0000372.personal_email |
| `75011dcf` | MySpace, Evony, ExploitIn, Collection1, Twitter200M | pf_uk_0000380.personal_email |
| `c164834b` | OnlinerSpambot, VerificationsIO, PDL | pf_uk_0000390.personal_email |
| `a5277f56` | ModernBusinessSolutions, SpecialKSpamList, SCDailyPhoneSpamList, RiverCityMedia, OnlinerSpambot | pf_uk_0000400.personal_email |
| `577ffa94` | TelegramCombolists, SynthientCredentialStuffingThreatData | pf_uk_0000401.personal_email |
| `01486036` | Zynga, Wishbone2020, Twitter200M, TelegramCombolists, SynthientCredentialStuffingThreatData | pf_uk_0000402.personal_email |
| `019f71ab` | OnlinerSpambot | pf_uk_0000420.personal_email |
| `cfba7e95` | SCDailyPhoneSpamList, RiverCityMedia, DataEnrichment, OnlinerSpambot, Exactis | pf_uk_0000450.personal_email |
| `e7480fc2` | OnlinerSpambot, VerificationsIO, PDL | pf_uk_0000500.personal_email |
| `90e3022d` | VerificationsIO, PDL | pf_in_0000012.personal_email |
| `55dadac5` | SynthientCredentialStuffingThreatData | pf_in_0000013.personal_email |
| `c69aca57` | Adobe, NetEase, Dodonew, SpecialKSpamList, RiverCityMedia | pf_in_0000030.personal_email |
| `a6881bad` | Dailymotion, OnlinerSpambot, SHEIN, Canva, Zynga | pf_in_0000090.personal_email |
| `e793f2f9` | Mashable | pf_in_0000111.personal_email |
| `7f38760a` | SCDailyPhoneSpamList, RiverCityMedia, OnlinerSpambot, Gaadi, DataAndLeads | pf_in_0000120.personal_email |
| `2e5c630f` | DominosIndia, RailYatri | pf_in_0000142.personal_email |
| `d79867f8` | bigbasket | pf_in_0000144.personal_email |
| `1f77a019` | Adobe, PDL, Zynga, bigbasket, DominosIndia | pf_in_0000172.personal_email |
| `2c2d5b9a` | Moneycontrol | pf_in_0000200.personal_email |
| `46c40a89` | Dailymotion | pf_in_0000203.personal_email |
| `1782f838` | Paytm, HDBFinancialServices | pf_in_0000244.personal_email |
| `8dafe01a` | Experian, SCDailyPhoneSpamList, RiverCityMedia, OnlinerSpambot, Exactis | pf_in_0000250.personal_email |
| `b949067d` | Dubsmash, bigbasket, AlienStealerLogs, SynthientCredentialStuffingThreatData | pf_in_0000251.personal_email |
| `4159bb40` | Adobe, LinkedIn, RiverCityMedia, VINs, Yatra | pf_in_0000283.personal_email |
| `0e035e2e` | MySpace, iMesh, Dropbox, Leet, SpecialKSpamList | pf_ca_0000060.personal_email |
