# Changelog

All notable changes to **Tyrion (`ai-ads`)** are documented in this file following [Semantic Versioning](https://semver.org/).


## [10.2.0] — 2026-12-25 — "Haqiqiy hisob"

Maqsad: Tyrion haqiqiy Meta hisobidan kelgan javobni to'g'ri o'qisin va pulga tegadigan har qadamni aniq aytsin. O'qish qismi 163 ta haqiqiy MCP javobida sinaldi (mijoz ma'lumoti omborga kirmagan, testlardagi raqamlar sun'iy).

### Tuzatildi
- **Meta MCP javobi o'qilmasdi.** Haqiqiy javob matnli o'ram ichida keladi, dollar belgisi va "natija" matn ko'rinishida bo'ladi. `normalize meta_mcp` endi javobni qanday kelsa shunday o'qiydi (`tools/meta_mcp_reader.py`). Juda katta javobni Claude Code o'z papkasiga saqlasa, `tyrion_run normalize --input <o'sha fayl>` uni joyidan o'qiydi (faqat o'qish, faqat reklama asbobi javobi).
- **Qo'ng'iroq va Direct natija deb sanalmasdi.** Qo'ng'iroq reklamasi "0 natija, o'chiring" degan hukm olardi. Endi lid, qo'ng'iroq, yozishma va xarid alohida sanaladi, har pul o'z maqsadining narxiga kiradi (`tools/goal_events.py`: `pulse`, hisobot, kreativ tahlili, eksport tahlili, `/tekshir`).
- **Eksport fayli.** "Jami" qatori ikkinchi marta qo'shilmaydi, yosh yoki hudud bo'yicha bo'lingan qatorlar bir-birini o'chirmaydi, "Results" ustuni o'sha hodisaning alohida ustuni bilan ikki marta sanalmaydi.
- **Pul darvozasi boshqa o'zgarishni ham o'tkazib yuborardi.** Bitta tasdiq o'sha hisobdagi istalgan chaqiruvga yarab qolardi. Endi paket chaqiruvning o'zini saqlaydi: birorta argument farq qilsa, tasdiq o'tmaydi; muddati 24 soat, bir martalik. Umumiy (lifetime) byudjet ham shiftga solishtiriladi. O'qib bo'lmagan chaqiruv jim o'tmaydi. 394 ta haqiqiy yozish chaqiruvida qayta sinaldi.
- **Tushunarsiz ruxsat oynasi.** Endi chaqiruvning o'zi oddiy tilda yoziladi: nima, qaysi obyekt, eski va yangi summa. Rasm yuklash va sinov rejasi kabi pul sarflamaydigan qadamlarda oyna chiqmaydi.
- **MCP asboblari xato argumentni jim yutardi.** `budget: 20` yuborilsa, reja $100 dan tuzilardi; `margin_pct: 0.4` maqsadli narxni $0.00 qilardi; noma'lum nisha "internet do'kon" bo'lib ketardi. Endi xato va to'g'ri nom aytiladi.
- **CRM.** Bitta katakdagi ikki telefon raqami bitta noto'g'ri raqamga aylanardi, endi alohida yuboriladi. `90/123/45/67` kabi yozilgan bitta raqam ham o'qiladi, ikki raqam bo'laklaridan uchinchisi yasalmaydi.
- **Qo'shib bo'lmaydigan pullar.** Dollar va so'm bitta jamiga qo'shilmaydi (aniq xato chiqadi); kampaniya va uning ichidagi reklamalar bitta pul sifatida bir marta sanaladi; bitta hisobning uch xil yozilgan ID'si (`2000000003`, `act_2000000003`, `unknown`) bir kunni uch marta sanatmaydi; bir necha saqlangan javobning har biri o'z davri va hisobida qoladi.
- **Hisobot.** Google eksportidagi umumiy "conversion" "0 lid" bo'lib ko'rinmaydi: kanal o'z natijasi bilan baholanadi. Hisobot papkasi o'zi ochiladi.
- **Launch-blueprint berilgan maqsadni olmasdi.** `target_cpa`, `measured_cpa`, `mechanism` va `competitors` endi ishlatiladi; rejim ishlatmaydigan maydonlar `ignored_args` da aytiladi. "Toshkent" tadqiqot havolasida `UZ` bo'ladi.
- **Nisha nomlari.** "o'quv markaz", "avto salon", "coffee shop", "real estate" kabi oddiy nomlar to'g'ri o'qiladi.
- **Boshqa loyihalarda ortiqcha buyruq.** Bitta tasodifiy so'z ("sotuv") uchun endi buyruq emas, taklif chiqadi.
- **Windows.** Node 24 bilan yiqiladigan 3 ta test tuzatildi, har bir test fayli yakka o'zi ham ishlaydi.

### Bilim qaydlari
- 5 ta qayd rasmiy sahifalar bilan solishtirildi (2026-12-25): Telegram Ads, matn limitlari, Google avtomatlashtirish, Meta sozlamalari, Breakdown Effect. Eskirgan yoki noto'g'ri 13 ta da'vo tuzatildi: Video Action yopilgani, offline konversiya Data Manager API'ga o'tgani, Google limitlari qat'iy ekani, "narx 3 kunda $20 ga sakraydi" degan asossiz raqam olib tashlandi. Qolgan 68 qayd hali tekshirilmagan va shunday belgilangan.
- `spend-guard copy` endi "Telegram qoidasi: 1 ta emoji" demaydi (rasmiy qoidada son yo'q), qator tashlash va ro'yxatni esa rad etadi.

### Yangi
- **`spend-guard packet-new` va `packet-approve`**: o'zgarish paketini chaqiruvning o'zidan tuzadi va roziligingizni so'zma-so'z yozib qo'yadi. `budget --new` oldingi byudjeti yo'q yangi kampaniya uchun.
- **Router nomzod aytadi.** Aniq qoida topilmasa, 600 ga yaqin namunaviy savol bilan solishtirib, eng yaqin mutaxassislarni ko'rsatadi (`tools/router_examples.py`). Oldin ko'rilmagan 110 savoldan 89 tasida to'g'ri mutaxassis nomi javobda bor (avval 54), "ishonchli, lekin noto'g'ri" javoblar 12 dan 6 ga tushdi.

## [10.1.1] — 2026-12-23

Maqsad: ishlatganda qoqiladigan joylar qolmasin. Har bir asbob oddiy foydalanuvchi kabi ishlatib ko'rildi.

### Tuzatildi
- **`tyrion-core` serveri ombor ochilganda ulanmasdi.** Claude Code `.mcp.json` dagi `${CLAUDE_PLUGIN_ROOT}` ni faqat plagin rejimida ochadi, shuning uchun omborning o'zida mutaxassislar asbobsiz qolardi. Endi o'rnatilgan plagin serverni `plugin.json` dan (faqat plagin papkasidagi kod), ombor esa `.mcp.json` dan oladi. `doctor` ikkala rejimni ham ulab ko'radi.
- **Router javobi juda katta edi.** Bitta savolga 165–443 ming belgi qaytarardi va Claude Code uni kesib tashlardi. Takror matn olib tashlandi: javob 60 mingdan oshmaydi, asosiy skill to'liq keladi.
- **Qilinmagan ish "bajarildi" deyilardi.** `execute` namunaviy narx va telefon bilan hisob qilib, "completed" derdi. Endi `needs_input` va nima kerakligini, holatda esa `ready_for_conductor` ni yozadi.
- **Valyuta.** "40 dollar" deb yozilsa ham o'zbekcha savolda so'm deb olinardi. "Kecha 40 dollar yedi" kabi qisqa shikoyat ham endi tushuniladi.
- **Qisqa savollar rad etilardi.** "Мало заявок с сайта", "sotuv yo'q", "chastota baland" kabi 45 ta kundalik savoldan 14 tasi "mavzudan tashqari" deb qaytardi. Endi hammasi mutaxassisga boradi. "Не по**купа**ют" ichidan "окупа" (qoplash) so'zi topilib, byudjetga ketib qolishi ham tuzatildi.
- **Mijoz hisoboti.** Ogohlantirishlarda ichki kod nomlari chiqardi, grafikda sana yo'q edi, telefonda sig'masdi. Endi oddiy gap, uz/ru/en tilida, sanali grafik, natijasiz kunlar ko'rinadi. Demo ma'lumot "o'lchangan" deb belgilanmaydi.
- **Bosh buyruq.** `tyrion.py check eksport.csv` turgan papkangizdagi faylni topmasdi. Endi fayl va havolani bayroqsiz bersa bo'ladi, imlo xatosida yaqin buyruqni aytadi, argumentsiz chaqirilsa namuna ko'rsatadi.
- **Bilim qidiruvi.** "lid" so'zi "va**lid**ate" ichidan topilardi, natijaga sinov savollari chiqardi. Endi so'z boshidan qidiradi, ruscha va inglizcha so'zni o'zbekcha tengdoshi bilan ham topadi: 30 ta sinov savolidan 29 tasida kerakli qayd birinchi uchtada (avval 26).
- **Google hisobotidagi maslahat.** Qidiruv va PMax kampaniyasiga "Hook'ni yangilang" deyilardi, brend kampaniyasini ko'paytirish tavsiya qilinardi. Endi so'rovlar, kanal va tovarlarni tekshirish aytiladi, brend alohida tushuntiriladi.
- **Hujjatdagi buyruqlar.** 27 faylda `meta-audience architect --budget` kabi yo'q bayroq yozilgan edi. `tests/test_documented_commands.py` endi hujjatdagi har bir buyruqni haqiqiy asbob bilan solishtiradi.
- **Eskirgan Meta maslahati.** Tyrion Advantage+ savdo kampaniyasida "Existing Customer Budget Cap 25–30%" qo'yishni aytardi, Meta esa bu sozlamani olib tashlagan. Endi mavjud mijozlarni alohida, sarfi cheklangan ad setga ajratish tavsiya qilinadi (rasmiy hujjat havolasi bilan).
- **`launch-pack` va `intel`** Python yozuvi o'rniga o'qiladigan ro'yxat chiqaradi. MCP asbobi yetishmagan maydonni nomi bilan aytadi.

## [10.1.0] — 2026-12-23 — "Halol raqam"

Maqsad: siz aytmagan raqam yoki va'da hech qachon tayyor javob bo'lib chiqmasin.

### Tuzatildi
- **To'qima isbot reklama matnida.** Isbot berilmasa `meta-audience market-intel` va `launch-blueprint` "30 kunda 240+ tasdiqlangan mijoz", "3.2x ROAS" deb yozardi; `creative-matrix ad-copy` "14 kunda natija", "kafolat", "0% bo'lib to'lash" va'dalarini qo'shardi. Endi berilmagan har narsa `[...]` bo'lib qoladi va `not_provided` da sanaladi. Segmentlarning manbasiz "35% bozor" ulushlari olib tashlandi.
- **O'zi qo'ygan raqam ustidan "sog'lom" hukmi.** `diagnose` va `fatigue` siz bermagan chastota, FTIR va sotuv foizini o'zi qo'yib, "me'yorda" derdi. Endi `not_checked` da aytadi. CPC berilmasa CPM va CTR dan hisoblanadi (avval doim $0.35 edi). `retargeting` faqat siz bergan auditoriyani sanaydi.
- **Launch-blueprint narxi.** Maqsadli narx hisobida liddan sotuvga o'tish foizi tushib qolardi: bitta lid uchun $3.90 o'rniga $20 chiqardi. Chek va marja berilmasa endi maqsad ham, to'xtatish chegarasi ham o'ylab topilmaydi.
- **Yangi mijoz brifi.** `client-workspace new` byudjet, chek va marjani $1,500 / $100 / 40% deb yozib qo'yardi. Endi "noma'lum (mijozdan so'rang)" deydi va ro'yxatini beradi.
- **Kalkulyatorlar.** `telegram-funnel` qaysi foizlar taxmin ekanini nomma-nom aytadi, chek berilmasa daromad hisoblamaydi. `google-sculpt` dagi "eng yuqori foydali CPC" doim o'rtacha CPC ga teng chiqardi, endi haqiqiy konversiyadan (`--cvr`) hisoblanadi. HTML kalkulyatordagi manbasiz "CPA 1.38 barobar yomonlashadi" olib tashlandi.
- **So'mdagi byudjet.** `meta-audience architect` 300 000 so'mni 300 000 dollar deb qabul qilib, kichik byudjetga katta hisob tuzilmasini tavsiya qilardi. Endi kurs berilmasa (`--usd-rate`) eng sodda tuzilmani oladi va buni aytadi; so'mli natijada `_usd` maydonlari yo'q. `client-workspace new` ga `--currency` qo'shildi.
- **Arzon mahsulot.** Lid narxi maqsadi $0.50 dan past chiqsa, asbob uni $0.50 ga ko'tarib qo'yardi va zararli narx "maqsad" bo'lib ko'rinardi. Endi hisobdagi raqam o'zgarmaydi.
- **Reklama matni.** Telegram'ning 160 belgisiga sig'magan matn so'z yoki isbot o'rni yarmidan kesilardi, endi sig'magan gap butunlay tushadi. So'mdagi narx `450 000 so'm` deb yoziladi, "Klarna" taklif qilinmaydi. Muammo aytilmasa uning o'rni `[MUAMMO: ...]` bo'lib qoladi.
- **Ruscha va inglizcha video ssenariylar** "9 из 10 клиентов теряют бюджет", "Более сотни клиентов уже проверили", "14-Day Result", "risk-free guarantee" deb gapirardi. Endi o'zbekchasi kabi: isbot o'rni bo'sh turadi, narx mijoz tilida yoziladi. Tekshiruvchi "сотни клиентов", "500+ mijoz" kabi sonlarni ham belgilaydi.
- **Ishga tushirish rejasidagi bo'sh bo'limlar.** Istisnolar, targeting holati va tavsiya etilgan to'plamlar doim `None` chiqardi, endi to'ladi.
- **Gipotezalar.** "1 500 ko'rsatuvda CTR +12%" kabi manbasiz va'dalar olib tashlandi: kutilgan farq va hajm `experiments design` bilan hisoblanadi.
- **Windows.** Bilim grafi fayllarni boshqa tartibda qurib, `doctor` uni doim "eskirgan" derdi.
- **Yiqiladigan buyruqlar.** `creative-matrix iterate --help` xato bilan yopilardi. `tests/test_every_command_runs.py` endi har bir asbobning har bir buyrug'ini ochib ko'radi.
- **Meta CAPI.** Payload'ga soxta `fbp`/`fbc`, "tashkent", `CRM_1001` va `brand.uz` tushardi, EMQ bali shundan sun'iy ko'tarilardi. Endi faqat siz bergan maydonlar ketadi, yetishmagani `missing_fields` da. Telefon mamlakat kodi bilan bir xil ko'rinishga keltiriladi (`90 123 45 67`, `0151…`, `8 901…`), aks holda Meta mijozni topa olmasdi. Qiymat valyutasiz yuborilmaydi.
- **UTM** `#bo'lim` li havolada belgidan keyin tushib, hisobotga yetib bormasdi.
- **Change Packet.** Ichida "qaytarish" va "chegara" so'zlari bo'lgan har qanday matn tekshiruvdan o'tardi. Endi teskari qadam va to'xtatish mezonining o'zi yozilgan bo'lishi shart, to'ldirilmagan andoza o'tmaydi.
- **Telegram matni.** ⭐, bayroq va raqamli emoji sanalmasdi, ЎҚҒҲ harfli katta so'zlar o'tib ketardi. Ruscha va inglizcha "oson pul" va'dalari ham ushlanadi.
- **Sonlar.** `450 000 so'm`, `1 200 ₽`, `(120)` va Excel'ning maxsus bo'shliqli sonlari 0 bo'lib qolmaydi.
- **Plagin sozlamalari** `hooks_enabled`, `hook_profile` va `default_market` hech narsaga ta'sir qilmasdi, endi ishlaydi. Jonli ijro yoqilgan bo'lsa Spend-Guard darvozasi `hooks_enabled=false` da ham o'chmaydi.
- **MCP:** `ping` ga javob; `tyrion_capi_utm` endi CAPI payload ham quradi; asbob o'qiydigan hamma maydon sxemada ko'rinadi.
- `doctor` yangi klonda bilim grafini bekorga "eskirgan" demaydi. Maslahatlardagi `tools\\...` yo'llari macOS va Linux'da ham ishlaydigan qilindi.

### Tartibga keltirildi
- **Teglar:** bitta tushuncha bitta teg (`funnel`/`voronka`, `budget`/`byudjet`, `copywriting`/`kopirayter` va h.k. birlashtirildi). Eski so'z bilan qidirsangiz ham topadi. `tests/test_note_tags.py` qayta chalkashishga yo'l qo'ymaydi.

Bu tuzatishlarning bir qismi 7.0.1 uchun yozilib, main'ga tushmay qolgan PR #1 dan olindi.

## [10.0.0] — 2026-12-22 — "Jamoa"

Maqsad: Tyrion bilan ishlash oson bo'lsin. Fayl tashlaysiz, oddiy tilda yozasiz, raqamga ishonsa bo'ladigan javob olasiz.

### Tuzatildi
- **Eksport hisobi.** Ads Manager, Google Ads va Yandex interfeysidan yuklangan haqiqiy fayllarda sonlar noto'g'ri o'qilardi: `1 234,56`, UTF-16, sarlavha ustidagi qatorlar, "Jami" qatorining qo'shilib ketishi, ruscha va o'zbekcha ustun nomlari. Endi `tests/test_real_exports.py` shu shakllarni tekshiradi.
- **Shoshqaloq hukm.** Maqsadli CPA berilmasa asbob uni o'ylab topmaydi. Har "o'chirish" hukmi yonida tasodif bo'lish ehtimoli ko'rsatiladi; ma'lumot kam bo'lsa "kuting" deydi va qancha pulgacha kutishni aytadi.
- **Router.** So'zlashuv tilidagi savollar ("kecha 40 dollar yedi 1 ta lid berdi nma qilay") boshqa mutaxassisga ketardi. Hech qachon sozlashda ishlatilmagan 50 savolda birinchi tanlov aniqligi 24% → 52%. Qolganida router endi yolg'on ishonch ko'rsatmaydi: `agent_choice.trust: low` va jamoa ro'yxatini beradi, mutaxassisni model tanlaydi. "Ishonchli" deganlarining 18/21 tasi to'g'ri. O'lchov: `python3 tools/skill-eval.py golden`.
- **Himoyadagi teshik.** Meta tavsiyasini qo'llash (`ads_apply_recommendation`), konversiya hodisasini yuborish (`ads_dataset_send_events`), blogerga ruxsat so'rovi va boshqa reklama serverlarining yozish asboblari (Google `mutate`, `pause_campaign` …) Spend-Guard'dan jim o'tib ketardi. Endi rasmiy Meta serverining hamma asboblari ro'yxat bo'yicha sinaladi.
- **Qotib qolish va yiqilish.** Eksportda juda katta son bo'lsa hisob soatlab aylanardi; manfiy konversiya (Google qaytarib olganda) va bir klikda bir nechta konversiya bo'lsa asbob yiqilardi. Minglab buzilgan fayl bilan sinaldi.
- **CRM fayli.** Summa `450 000` yoki `1 500 000,50` deb yozilsa `crm-bridge` uni jimgina 0 deb olardi, Excel'ning `;` ajratuvchili fayli esa umuman o'qilmasdi. AmoCRM/Bitrix24 dan ruscha ustunlar bilan yuklangan CSV esa xatosiz "0 lid" qaytarardi. Endi ruscha/o'zbekcha ustun nomlari, summa, mahalliy sana (`01.12.2026 10:00`), UTF-16/cp1251 va Bitrix24'ning o'z sana maydonlari o'qiladi; summasi o'qilmagan yoki vaqti yo'q hodisa Meta'ga yuborilmaydi va soni ko'rsatiladi. Noto'g'ri tuzilgan fayl uchun Python xatosi o'rniga bitta tushunarli qator chiqadi.
- **O'lik havolalar.** Skill matnlaridagi 88 uzilgan havola, 128 eski yo'l va `/savol` dagi mavjud bo'lmagan buyruq tuzatildi; yangi test (`tests/test_doc_references.py`) ularni qaytarmaydi.
- `/audit` mavjud bo'lmagan `audit-<platforma>` agentlarini, router esa mavjud bo'lmagan `ads` konduktorini ko'rsatardi.
- 2026-12 auditidagi 18 ta tuzatish (PR #20) shu versiyaga kiradi: AI o'z o'zgarishini o'zi tasdiqlay olmaydi, `max_daily_cap` majburiy, plagin yo'llari, MCP xatolari va h.k. "CLI asbob" soni endi faqat ishga tushiriladigan skriptlarni sanaydi (39).
- `marketplace.json` dagi eskirgan sonlar ("63 skill", "29 tools"); README'dagi ikki til aralashmasi.

### Qo'shildi
- **3 yangi agent va skill:** `search-query-analyst` (Google/Yandex so'rovlari, minus so'zlar, tovar kampaniyalari), `influencer-planner` (bloger va kanal narxi, nakrutka, shartnoma), `sales-closer` (qo'ng'iroq skripti, e'tirozlar, jim qolgan lidlar).
- **`/tekshir` (`/check`)** — bir nechta eksport va sayt havolasidan pul bo'yicha tartiblangan bitta ro'yxat, HTML yoki PDF (`tools/quick-audit.py`). Hisoblar turli valyutada bo'lsa: `--target-cpa USD=7,UZS=90000`.
- **`/minus` (`/negatives`)** — behuda so'rovlar, n-gram, yaxshi so'rovni to'sib qo'ymaydigan minus so'zlar (`tools/search-ads.py`).
- **`/landing`** — sahifa tekshiruvi: taklif mosligi, forma, ishonch, mobil, tracking (`tools/landing-audit.py`). Faqat HTML ko'riladi, ko'rinmagan narsa "bilinmadi" deb yoziladi.
- **`/bloger` (`/influencer`)**, **`/sotuv` (`/sales`)**.
- `calculator mer` (butun biznes bo'yicha qaytim, yangi mijoz narxi) va `calculator influencer` (ko'pi bilan qancha to'lash mumkin).
- `report-html --pdf`.
- Ikki yangi oqim: `search_cleanup`, `influencer_campaign`.

### O'zgardi
- **Javob uslubi (hamma agentlarda):** avval oddiy tilda javob va pul miqdori, keyin ko'pi bilan 3 ta ish, jadval va yorliqlar oxirida. Ichki kodlar ko'rsatilmaydi.
- 8 ta yozuvchi va qaror beruvchi agent (`strategist`, `platform-auditor`, `creative-strategist`, `video-producer`, `funnel-cro-doctor`, `sales-closer`, `client-comms-lead`, `compliance-reviewer`) endi siz tanlagan sessiya modelida ishlaydi (`model: inherit`), avval doim `sonnet` edi. Kuchliroq model tanlangan bo'lsa, sifat bilan birga sarf ham oshadi.
- `compliance-reviewer` O'zbekistondagi bloger reklamasiga belgi qo'yish talabini tekshiradi.
- `tools/tyrion.py` menyusi oddiy tilda.
- Testlar: agent/skill/buyruq soni kutilmalari 19/19/42 → 22/22/51.

## [9.0.0] — 2026-12-11 — "Operator"

Maqsad: Tyrion operatorning kundalik ish quroli bo'lsin — istalgan papkada ishlasin, so'rovni to'g'ri yo'naltirsin, jonli hisobga faqat tasdiq bilan tegsin.

### Tuzatildi
- Route hook foydalanuvchi so'zlari o'rniga Claude Code qo'shadigan `<system-reminder>` matni bo'yicha yo'naltirardi ("Ha, boshla" kabi qisqa javoblar ham agentga ketardi); endi harness bloklari tashlanadi, slash-buyruqlar va 8 belgidan qisqa matn jim o'tadi.
- Router: agent triggerlari oraliq so'zlar bilan ham mos keladi ("CPL 3 baravar oshdi" ~ "cpl oshdi"), aniq ibora baribir kuchliroq; CPL/CPA spike endi `daily-optimizer` ga (avval `platform-auditor`).
- Til aniqlash: qisqa o'zbekcha ("CPA 2 marta oshdi") va ў/қ/ғ/ҳ siz yozilgan o'zbek kirill ("Менга реклама стратегияси керак") to'g'ri; ruscha "топ" endi o'zbekcha deb olinmaydi.
- `pyproject.toml` versiyasi `VERSION` bilan sinxronlanadi (`catalog.py sync-claims`).
- Mijoz ma'lumotlari (`clients/`), video run'lar va demo chiqishi endi plagin papkasiga emas, operatorning loyiha papkasiga yoziladi (`TYRION_WORKSPACE` > `CLAUDE_PROJECT_DIR` > cwd). Plagin yangilanganda ular yo'qolmaydi.

### Qo'shildi
- `tyrion_run` MCP asbobi: oq ro'yxatdagi 25 ta operator asbobini istalgan papkadan ishga tushiradi (python3/PATH taxmini shart emas). Loyihadan va plagindan tashqaridagi yo'llar, tashqariga yuborish (`crm-bridge send --confirm`, argparse qisqartmalari bilan) va maintainer buyruqlari rad etiladi; sirlar chiqishdan tozalanadi. Hamma 19 agentga ulangan.
- Model ko'radigan hujjatlarda (agents, skills, commands, rules, wiki …) `python3 tools/X.py` → `tyrion_run X` (271 joy) va bir qatorli izoh; router chiqishida `tool_calls`. Maintainer asboblari (catalog, skill-eval, harness-export) repo shaklida qoldi.
- Hook launcher Python'ni ishonchli topadi: `TYRION_PYTHON` → Windows'da `py -3` birinchi; versiya ≥ 3.10 tekshiriladi; tanlov 24 soat keshlanadi, interpreter yo'qolsa qayta qidiriladi. Har prompt ~0,9 s → ~0,5 s (jim holat ~0,27 s); marketingga aloqasiz prompt router va katalogni umuman yuklamaydi. `doctor` interpreter yo'lini ko'rsatadi.
- Route hook doirasi: plagin boshqa loyihada o'rnatilgan bo'lsa, kod/plagin haqidagi gaplarda jim turadi va kamida bitta reklama so'zini talab qiladi (`ai-ads` kabi nomlar sanalmaydi); Tyrion ish papkasida (`.tyrion/`, `clients/`, repo) router o'zi hal qiladi.
- `/learn` (instincts) plagin rejimida saboqlarni `<loyiha>/.tyrion/instincts.json` va `.tyrion/MEMORY.md` ga yozadi; plagin bilan kelgan saboqlar ham ko'rinadi. SessionStart loyiha xotirasini eslatadi; graf eskiligi xabari faqat maintainer uchun.
- Jonli Meta o'qish yo'li: `normalize meta_mcp` rasmiy Meta Ads MCP `ads_get_ad_entities` javobini o'qiydi (`amount_spent`, `link_click`, `lead`, `omni_purchase(_values)`, `results`; `{"values":[…attribution_windows]}` dan `default` oyna; `ad_entities` o'rami, sahifalar ro'yxati, MCP `content[].text` o'rami). Level noma'lum bo'lsa taxmin qilinmaydi (`--level` so'raladi); `next_cursor` qolsa `pagination_incomplete: true`. Eski Graph-shakl snapshotlar o'qilaveradi. Maydonlar nomi asbob katalogidan; jonli javob o'rami hali haqiqiy snapshot bilan tekshirilmagan (`source_status: unverified`).
- `normalize --merge`: kunlik tortishlar tarixga qo'shiladi (bir xil sana+entity yangilanadi). `ad-export-analyzer analyze --days N`: ertalabki triage uchun faqat oxirgi N kun.
- `/morning-triage` va `daily-optimizer`: MCP snapshot → `clients/<slug>/data/raw/` → `normalize meta_mcp --merge` → `pulse run` + `ad-export-analyzer --days 7` zanjiri hujjatlashtirildi va uchidan-uchigacha test qilindi (sintetik ma'lumot, jonli hisobga tegilmadi).
- Tasdiq bilan jonli ijro (opt-in, default `off`): `live_execution=approve` (plagin sozlamasi, `TYRION_LIVE_EXECUTION` yoki `<loyiha>/.tyrion/config.json`) bo'lsa Meta/Google MCP yozuvi faqat `change-packet.v2` bilan o'tadi — aynan shu chaqiruvning sha256 xeshi (meta-maydonlarsiz, `fields` JSON matni ochilgan holda) tasdiqlangan, 24 soat ichida, bir martalik; hook `ask` qaytaradi, ya'ni Claude Code har yozishda baribir so'raydi. Doim rad: `ads_delete_*`, `status: DELETED/ARCHIVED`, `discard_draft_changes`; byudjet bir entity uchun kuniga jami ≤ +20%; kuniga ≤ 10 o'zgarish (`max_changes_per_day`). PostToolUse `spend-post` hook natijani packetga va `clients/<slug>/changes/log.jsonl` ga yozadi; `spend-guard live draft|approve|verify|status|rollback-draft` CLI. Cheklov o'zgarmadi: tasdiq — fayldagi yozuv; haqiqiy inson darvozasi Claude Code so'rovi. Jonli hisobda sinalmagan (faqat sintetik payloadlar).
- Dalil yorliqlari majburiy: audit, launch packet, kreativ brief va haftalik hisobot andozalarida "Dalil va manba" bo'limi (har raqamga yorliq + `Manba:` satri). Yangi Stop hook `evidence`: Tyrion ish papkasida javobda yorliqsiz KPI raqamlari bo'lsa, model javobni bir marta yorliqlar bilan qayta yozadi (`minimal` profilda va boshqa loyihalarda o'chiq).
- Hujjatlar: `docs/operator-runbook.uz.md` (operator qo'llanmasi), `MIGRATION.md` da 8.x → 9.0 bo'limi.
- Katalog: MCP asboblari soni (`mcp_tools`) va wiki qaydlari soni plagin manifestlari, `.mcp.json`, `AGENTS.md` va MCP tavsifida avtomatik sinxronlanadi (eski "100 notes", "10 tools" e'lonlari tuzatildi); `sync-claims` Windows'da ham LF bilan yozadi. README token da'vosi o'lchovga moslandi (≈2.7K, `token-budget.py`).
- Testlar: `tests/test_route_hook.py`, `tests/test_tyrion_run.py`, `tests/test_hook_runtime.py`, `tests/test_meta_mcp_triage.py`, `tests/test_live_execution.py`, `tests/test_evidence_hook.py`, router/til testlari, `pyproject` versiya testi.

## [9.0.0] — Router audit (shu relizga kirdi)

Marshrutlash auditi: 30+ real so'rov sinab ko'rildi, topilgan nuqsonlar kodda tuzatildi.

### Tuzatildi
- Scope-darvoza: A/B test, eksperiment, statistik ahamiyat, variant, CBO/ABO, naming, custdev kabi so'zlar marketing lug'atida yo'q edi — "A/B test natijasi statistik ahamiyatli mi" noto'g'ri `out_of_scope` bo'lardi. Endi agent trigger iboralari ham scope-darvozadan o'tadi.
- Qurish niyati ("kampaniya tuz", "составь/создай/build") platforma nomi tufayli `audit`/`platform-auditor` ga ketardi; endi `apply_intent_bias` (audit niyati bo'lmasa) `strategy`/`campaign-launcher` ga yo'naltiradi. Aniq `agent_hint` ustun.
- Agent tanlashda ko'p so'zli aniq trigger ibora kuchliroq signal; teng ballda alifbo tartibi hal qilardi ("landing sahifa konversiyasi past" → `content-planner`, endi `funnel-cro-doctor`).
- Qisqa o'zbekcha jumlalar `lang=en` deb aniqlanardi (akkauntim, tuz, yoz, sahifa, byudjet…); lug'at kengaytirildi.
- `video_script` workflow DM/Direct skriptlarni egallamaydi.
- Skill triggerlari: `experiments` (test natijasi, variant yutdi…), `strategy` (kampaniya tuz, план запуска…); agent triggerlari: `data-analyst`, `funnel-cro-doctor`, `campaign-launcher`, `creative-strategist`, `account-recovery-specialist`, `research-verifier`, `release-verifier`, `strategist`.
- So'rov butunlay bitta agentning trigger iborasiga teng bo'lsa, boshqa agentli workflow uni bosib ketmaydi ("pinterest ads" → `platform-auditor`, avval `audience-architect`). Barcha 383 agent triggeri o'z egasiga yo'naladi.
- 13 ta bir tomonlama handoff tuzatildi: yuboruvchi agent qabul qiluvchi charterning `Upstream` qatoriga qo'shildi (platform-auditor, creative-strategist, compliance-reviewer, client-comms-lead, campaign-launcher, video-producer, budget-analyst).
- `graphify-out/` bilim grafi deterministik (0 token) qayta qurildi.

### Qo'shildi
- `tests/test_agent_handoff_reciprocity.py`.
- `tests/test_router_intent.py` (13 marshrut + til + out-of-scope + hint testlari); `evals/scenarios.json` 59 → 64 (R38–R42).

## [9.0.0] — Hardening (`chore/v8.0.2-hardening` tarmog'idan, shu relizga kirdi)

### Tuzatildi
- `spend_gate`: change packet'dagi `current_daily`/`proposed_daily` nan, 0, matn yoki bir tomonlama bo'lsa +20% qoidasi jimgina o'tkazib yuborilardi; endi darvoza yopiq tomonga xato qiladi.
- `skill-search` PyYAML'siz zaxira parser: inline `[]`/`[a, b]` ro'yxatlar to'g'ri o'qiladi (`skills:check` endi PyYAML'siz ham o'tadi).
- `catalog.py`: `pyproject.toml` versiyasi `VERSION` bilan sinxronlanmasdi (8.0.1 da qolib ketgandi); `pyproject-version` naqshi qo'shildi, `sync-claims` uni avtomatik yangilaydi.

### Qo'shildi
- `pyproject.toml` (nol bog'liqlik, `requires-python >=3.10,<3.14`), `package.json` `engines.node >=18`, `doctor` Python/Node versiya tekshiruvi.
- 92 ta yangi test: `tyrion_core`, MCP server (JSON-RPC, nan/inf, 1 MB limit, timeout), spend-guard/spend_gate chegaralari, runtime tekshiruvi.

### O'zgardi
- `tyrion.py`, `tyrion_core.py`, `spend_gate.py`, `spend-guard.py` docstring/izohlari inglizchaga o'tkazildi; o'lik importlar va ishlatilmagan o'zgaruvchilar olib tashlandi (CLI bayroqlari va MCP sxemalari o'zgarmadi).

## [8.3.1] — 2026-11-25

Ishlatishga tayyorlik: v8.3 hisobotidagi barcha follow-up'lar yopildi.

### Qo'shildi
- Golden eval'lar (`claude plugin eval`): `onboard-uz-1`, `ad-spy-ru-1`, `launch-plan-en-1`, `morning-triage-uz-1`, `cro-dm-ru-1`, `appeal-cyrl-1`, `client-update-uz-1` (32 → 39 case).
- `evals/scenarios.json`: 8 ta `universal_route` ssenariy (7 targetolog agent + `data-analyst`), 51 → 59, 100% pass.
- `skills/tyrion/references/workflow-recipes.md`: E–J bo'limlari — 6 ta targetolog oqimining domen qoidalari.

### O'zgardi
- `data-analyst`: 17 ta UZ/RU/EN trigger (eksperiment natijasi, statistik ahamiyat, tanlama hajmi, metrics.v1); eksport tahlili ataylab `results_analysis` oqimida qoldi.
- Marshrut tuzatishlari: `meta_strategy` endi rad etilish/apellyatsiya so'rovlarini, `weekly_review` esa Telegram/e'tiroz xabarlarini egallamaydi ("Meta reklama rejected bo'ldi, apellyatsiya matnini tayyorla" → `account-recovery-specialist`; "Mijozga telegram hisobot ... bu hafta" → `client-comms-lead`). 232+105 trigger regressiya tekshiruvida boshqa o'zgarish yo'q.
- `README.md` / `README.uz.md`: 7 targetolog agent va buyruqlari ro'yxatda.

## [8.3.0] — 2026-11-25

Targetolog Copilot Pack: yadro 12 agentni takrorlamasdan amaliyotchi targetologning kunlik operatsion ishlarini yopadigan 7 yordamchi agent (jami 19 kanonik agent: 12 core + 7 targetolog).

### Qo'shildi
- Agentlar (Charter v2): `client-onboarder`, `ad-spy-analyst`, `campaign-launcher`, `daily-optimizer`, `funnel-cro-doctor`, `account-recovery-specialist` (faqat white-hat), `client-comms-lead` + `.claude/agents/` mirror.
- Buyruqlar (`disable-model-invocation`): `/onboard`, `/ad-spy`, `/launch-plan`, `/morning-triage`, `/cro-dm`, `/appeal`, `/client-update` (commands 35 → 42).
- Workflow'lar (`manifests/workflows.json`, 16 → 22): `new_client_onboarding`, `campaign_build_to_launch`, `morning_media_buyer_triage`, `lead_quality_and_dm_fix`, `competitor_ad_spy`, `account_restriction_recovery`.
- Playbooklar: `skills/strategy/references/client-onboarding-framework.md`, `skills/competitors/references/ad-library-spy-playbook.md`, `skills/budget/references/daily-triage-kill-scale.md`, `skills/funnel/references/direct-dm-and-leadform-cro.md`, `skills/audit/references/account-recovery-whitehat.md`, `skills/report/references/client-comms-playbooks.md`.
- `schemas/agent-handoff.schema.json`: +7 paket (`client_onboarding_packet`, `ad_spy_packet`, `launch_blueprint_packet`, `daily_triage_packet`, `cro_fix_packet`, `recovery_action_packet` (`white_hat_only: true`), `client_comms_packet`).
- `tests/test_targetolog_agents.py` — 7 agent, 7 buyruq, 6 DAG, 21 so'rovli UZ/RU/EN routing matritsasi, trigger to'qnashuvi, white-hat va Spend-Guard chegaralari.

### O'zgardi
- `compliance-reviewer` — pre-flight policy/regulyator; reaktiv "reklama bloklandi / ad rejected / модерация отклонила / блокировка рекламы" triggerlari `account-recovery-specialist` ga ko'chirildi (to'qnashuv yo'q).
- Skill ulanishlari (ikki tomonlama): `client`, `competitors`, `strategy`, `pulse`, `funnel`, `system`; yangi targetolog triggerlari `client`, `competitors`, `pulse`, `funnel`, `system` skilllarida.
- Router: scope-darvoza lug'atiga targetolog atamalari (`cpl`, `akkaunt`, `apellyatsiya`, `brif`, `onboarding`, `direct`, `triage`, `optimizatsiya`); `client_report` Telegram/e'tiroz xabarlarini `client-comms-lead` ga qoldiradi.
- Yadro charterlar handoff'lari yangi agentlarga ulandi; `AGENTS.md` §3.1 va §3a, `CLAUDE.md`, `rules/70-charter-baseline.md` (19 agent) yangilandi.

## [8.2.0] — 2026-11-25

Charter v2: barcha 12 kanonik agent "yupqa qobiq"dan rejimli, o'zini ballaydigan va typed handoff'li mutaxassislarga ko'tarildi.

### Qo'shildi
- `schemas/agent-handoff.schema.json` — `tyrion.agent_handoff/v1` konverti va 7 typed paket (`strategic_brief`, `audit_findings_packet`, `analytics_readout_packet`, `budget_guard_packet`, `tracking_spec_packet`, `compliance_clearance_packet`, `verified_research_packet`).
- Sifat rubrikalari: `skills/{strategy,creative,budget,analyze,content}/references/quality-rubric.md`; `skills/analyze/references/data-analyst-playbook.md` (metrics.v1 validatsiya, tanlama hajmi, atributsiya oynasi, anomaliya triage).
- `tests/test_agents_charter_v2.py` — 6 majburiy blok, rolga xos output_contract, buzilgan yo'llar, maxTurns tabaqalari, "36 agent" drifti, schema va routing regressiyasi.

### O'zgardi
- `agents/*.md` (12) + `.claude/agents/` mirror: `## Rejimlar`, `## Qaror tartibi`, `## Anti-Patternlar va Qat'iy Taqiqlar`, rolga xos `## Output contract`, `## Self-Audit Sifat Darvozasi` (>= 85/100 yoki Pass/Fail, 1 majburiy qayta yozish), `## Handoff Kontrakti`; takroriy boilerplate `rules/70-charter-baseline.md` ga ko'chirildi.
- `maxTurns` yuklama bo'yicha tabaqalandi: 28 (strategist, platform-auditor, creative-strategist) · 24 (6 agent) · 18 (compliance/research/release-verifier).
- `rules/70-charter-baseline.md`: "36 agent" drifti tuzatildi (son `catalog.py sync-claims` bilan avtomatik), umumiy Agent sikli va Charter v2 standarti qo'shildi; `.cursor/rules` va `.windsurfrules` qayta eksport qilindi.
- `AGENTS.md` §3: rejimlar, darvozalar, maxTurns va handoff paketlari jadvali.

## [8.1.0] — 2026-11-22

Video pre-production tizimi (4 ustun): sotuvchi video, organik/ekspert video, video kontent reja + syomka kuni, motion video blueprint. Montaj/render qatlami (`video-editing.md`, `tools/video-run.py`) o'zgarmagan.

### Qo'shildi
- `skills/video/SKILL.md` — 4 ustunli Intent Router (Sales / Organic / Plan / Motion + alohida Post-Production); yangi referencelar: `sales-video-scripting.md`, `organic-video-content.md`, `video-content-planning.md`, `motion-video-scripting.md`, `script-quality-rubric.md` (100 ball, o'tish 85).
- `tools/creative-matrix.py video-script --mode sales|organic|plan|motion --lang uz|ru|en --duration 15|30|45|60 --hooks 3..5` (stdlib-only; rejimsiz eski chaqiruv o'zgarmagan).
- Buyruqlar: `/video-ssenariy`, `/video-reja`, `/motion-ssenariy` + EN aliaslar `/video-script`, `/video-plan`, `/motion-script` (commands 29 → 35).
- `templates/`: `sales-video-script.md`, `organic-video-script.md`, `video-content-plan.md`, `motion-video-blueprint.md`; `schemas/`: `video-script-schema.json`, `motion-blueprint-schema.json`.
- Evals: `sales-video-uz-1`, `organic-video-uz-1`, `video-plan-uz-1`, `motion-script-uz-1` + 4 ta `skill_route` stsenariy; `tests/test_video_scripting.py`.

### O'zgardi
- `agents/video-producer.md` (+ `.claude/` mirror): rejimlar, majburiy AV-jadval, Self-Audit >= 85/100, handoff; `content-planner` va `creative-strategist` ga video handoff.
- Takrorlanish olib tashlandi: safe-zone/3-Capture yagona manbasi `sales-video-scripting.md` §8; `video-ad-scripts-and-specs.md` va `short-form-video.md` qisqartirilib havolaga o'tkazildi; `reels-scripting.md` orqaga moslik bilan saqlandi.
- `wiki/video-kreativ-tizimi.md`, `wiki/video-skript-shablonlari.md` yangi tizimga moslandi.

## [8.0.1] — 2026-11-19

Birinchi haqiqiy `claude plugin eval` run'idan keyingi tuzatishlar.

### Tuzatildi
- Eval graderlari: JS regex'da yaroqsiz `(?i)` (38 ta), `max: 0` li `tool_used` graderlarda `min: 0` yo'q edi; case'lar `Read` va `Bash` oladi.
- Marshrutlash: route hooki, Cursor kirish qoidasi va dirijyor matni o'chirilgan `tyrion-universal` nomiga ishora qilardi; endi `tyrion`.
- Windows: `crm-bridge` va boshqa yangi asboblarning `--help` chiqishi cp1252 konsolida yiqilardi (UTF-8 stdout); CI smoke qadami bash'da ishlaydi.

### Hujjat
- `docs/v8-eval-results.md`: o'lchangan natija — 5/28 case ≥ 0.8, o'rtacha ball 0.558, plaginsiz baseline'dan farq +0.183 (`--runs 1`, bitta run). Suite o'tmaydi; `tool-run` graderlari sandbox'siz mashinada baholanmaydi.

## [8.0.0] — 2026-11-19

Yopiq siklli media-buyer miyasi. 7.x dan o'tish: [MIGRATION.md](MIGRATION.md).

### Qo'shildi
- **Lean Core:** skill 61 → 19, agent 36 → 12, model ko'radigan buyruq 12 (UZ aliaslar `disable-model-invocation`). Doimiy description narxi ≈10.4K → ≈2.0K token (`tools/token-budget.py`, CI darvozasi 3500). Eski matnlar `references/` va `legacy-agents/` ga ko'chirildi; `manifests/migration-v8.json` + router alias.
- **Ma'lumot qatlami:** `schemas/metrics.v1.json`, `tools/normalize.py` (meta_mcp, meta_graph, google_ads, tiktok_csv, telegram_csv, generic_csv), "MCP → snapshot → kod" naqshi, `connect` skilli va `docs/integrations.md`, dalil yorlig'i `PLATFORM_BENCHMARK`.
- **Spend-Guard hook:** MCP yozish asboblari uchun `PreToolUse` darvozasi (`tools/spend_gate.py`): tasdiqlangan, yangi, rollback'li `change-packet.v1`; `strict` — deny, `standard` — ask.
- **Client Brain:** `schemas/client-state.v1.json`, `client-workspace.py` v2 (`state`, `baseline`, `decision`).
- **Pulse va eksperimentlar:** `tools/pulse.py`, `tools/experiments.py` (design/register/readout/promote/packet), `ledger.jsonl`.
- **Lid sifati va kreativ:** `tools/crm-bridge.py` (AmoCRM/Bitrix24/CSV → Meta CAPI, dry-run), `tools/creative-analytics.py`, `tools/adlib-mine.py`, `lead-quality` skilli, `production-pipeline.md`.
- **Audit v2:** `tools/audit_scoring.py` (health + evidence coverage), ChatGPT Ads reference (CG01–CG09), Telegram 2026 / rasmiy MCP / Advantage+ qaydlari (`url_cited` yoki `unverified`).
- **Hisobot va onboarding:** `tools/report-html.py`, `tyrion.py demo`, `/start` wizard, README qayta yozildi.
- **Sifat:** 29 golden eval case (`evals/`), `docs/v8-eval-results.md` (LLM eval bu muhitda ishga tushirilmagan), coverage darvozasi 75%.

### O'zgardi
- Eski ad-export/creative-matrix/calculator asboblari `--metrics` / `--from-metrics` qabul qiladi.
- Workflow'lar yangi agentlarga moslandi; `uzbekistan-market-intel` `markets/uz/` ga ko'chdi (faqat `market=uz`).

### Ma'lum cheklovlar
- Spend-Guard hook fayl belgisiga tayanadi (`approved_by_user` ni model ham yozishi mumkin) va Bash/curl orqali to'g'ridan-to'g'ri API chaqirig'ini ushlamaydi.
- Rasmiy Meta/Google/OpenAI/Telegram sahifalari bu muhitdan ochilmadi: bog'liq faktlar `unverified`/`url_cited`.
- Router (`skill-search.py`) hajmi qisqartirilmadi (docs/v8-decisions.md D5).

## [Unreleased] — Plugin readiness fixes

### Fixed
- `agents: "./agents/"` in all three plugin manifests made `claude plugin validate` fail ("must end with .md"), so agents could not load on install; field removed (the `agents/` directory is auto-discovered). Verified with a real `claude --plugin-dir` session: plugin loaded, `tyrion-core` MCP connected, 36 `tyrion:*` agents and `tyrion:tyrion-universal` registered.
- The `prompt:route` hint was advisory and the model answered without the conductor; it is now an explicit mandatory first step. Verified in a real session: the `Skill` tool invoked `tyrion-universal`, the router and `creative-matrix.py` ran, the niche playbook was read.
- Cursor and Windsurf exports had rules only; they now carry a generated entry rule (`tyrion-00-entry.mdc`, top of `.windsurfrules`: route via `tyrion_universal_router`, read before claiming, single-conductor fallback). The generated files are committed and a test fails if they go stale.

### Added
- `.claude-plugin/icon.png` (plugin directory icon requirement).

## [Unreleased-2] — Universal conductor, Meta strategy and creative intelligence

### Added
- **`skills/tyrion-universal`**: single conductor and default entry point (route -> read -> delegate/fallback -> validate -> synthesize) with `references/orchestration-protocol.md` and `references/workflow-recipes.md`. Not routable as a specialist; specialists never load it.
- **`manifests/workflows.json` + `tools/tyrion_workflows.py`**: single source of truth for cross-agent routing (16 workflows as validated DAGs with parallel levels, optional stages, platform-aware audit agent, anti-recursion guards). `route_task` now returns `execution_plan`, `stage_skills_deferred`, `caller_role`, `delegation_allowed`; `--as-specialist` / `caller: "specialist"` / `agent_hint` disable delegation.
- `UserPromptSubmit` hook `prompt:route` (stdin forwarded by `run-hook.cjs`) and a SessionStart entry-point reminder.
- `calculator.py funnel-economics` (break-even/target CPA, CPL, ROAS, test budget, labelled scenarios, +20% scaling steps; no forecast without a user-supplied CPL).
- `creative-matrix.py iterate` / MCP `mode: "iterate"` (funnel-stage diagnostic hypotheses from real metrics vs account baselines; what to change / keep) and `claim_safety` linter on generated creative.
- `skills/ads-plan/references/meta-strategy-deliverable.md` (evidence rules, funnel applicability, ABO/CBO/Advantage+ decisions, 15-section client deliverable, roadmap) and `skills/reels-scripting/references/performance-video-system.md` (research, concept diversity, script package, test/diagnose/iterate).
- `tests/test_universal_orchestration.py` (46 tests).

### Fixed
- Router misrouted core requests ("Meta Ads strategiya tuz" -> read-only `audit-meta`; "Kreativlarimni yaxshilash" -> no route; "reklama natijalarini tahlil qil" -> `orch-weekly-review`).
- Progressive router slices were reported as `full_instructions_loaded: True`; now `truncated` and excluded from `applied_skills_verified` (`read_in_full_before_claiming` lists what to read).
- `creative-matrix.py` invented statistics ("90% of people", "14 kunda natija", "Yuzlab mijozlarimiz") and silently used a default price of 100 for the installment anchor; now placeholders + `claim_safety`, unknown price stays unknown. `meta-audience.py --help` crashed on unescaped `%`.
- MCP `tyrion_creative_matrix` invented a price (default 100) and ignored `duration`.

### Removed (merged into the conductor)
- Skills `tyrion` (loader) and `orch-audit`, `orch-campaign-launch`, `orch-creative-sprint`, `orch-weekly-review`: their domain rules moved to `skills/tyrion-universal/references/workflow-recipes.md`, stage graphs to `manifests/workflows.json`. Inventory: 61 skills, 30 tools.

## [Unreleased-prev] — Agent charters as real sub-agents (all 36)

### Added
- `.claude/agents/` generated from `agents/` by `tools/install-hooks.py` (`--agents-only`, `sync_agents`, `render_project_agent`): rewrites plugin MCP names (`mcp__plugin_tyrion_tyrion-core__*`) to project names (`mcp__tyrion-core__*`) and drops `skills:`. Mirrors all 36 (`MIRRORED_AGENTS = None`).
- `tests/test_agent_charters.py`: charter text vs `tools:` fit, MCP names exist on the server, paths exist on disk, mirror drift. 

### Changed (all 36 charters)
- `tools:` now covers every procedure step (`tyrion-core` MCP first; `Bash` only for `meta-audience.py overlap|saturation|retargeting|lookalike`, which has no MCP equivalent); no Write/Edit on audit agents.
- Uniform `Agent sikli` (`completed` / `needs_input` / `blocked_mutation_approval`, `execution_evidence`), "when to invoke" descriptions, root-relative paths, "Tyrion Conductor". `commands/audit.md` now dispatches workers in parallel via the `Agent` tool and reports `execution_mode: native_subagent_dispatch | single_conductor_fallback`. Dangling `control-plane/` schema references replaced by explicit field lists. Router is called with `context_mode: "manifest"` (~6 KB instead of 180 KB+).

## [7.1.0] — 2026-11-12 (VK Ads skill)

### Added
- **`ads-vk` skill** (VK Ads / VK Реклама / ВКонтакте), attached to `audit-meta`; Russian VK requests now route to it. +1 eval scenario, +2 router tests. No benchmark numbers; availability and policy rules are marked unverified.

## [7.0.1] — 2026-11-12 (Hardening, no new features)

### Fixed
- **`ad-export-analyzer.py`:** header normalisation (case, whitespace, currency suffix; Meta/Google/Telegram/Russian headers), delimiter/BOM/locale-number detection (`1,234.50`, `1 234,50`), explicit errors (exit 2) for missing spend column / empty file, `unmapped_columns` in the result.
- **Numeric validation:** `tyrion_core.require_number` + argparse converters; `spend-guard`, `calculator`, MCP tools and all money CLI args reject `nan`/`inf`/negative values. Exit-code policy: `0` ok · `1` gate blocked · `2` validation/`error` field.
- **MCP:** `.mcp.json` resolves the root via `CLAUDE_PLUGIN_ROOT` → `CLAUDE_PROJECT_DIR` → cwd; `doctor` performs a real stdio handshake of the exact `.mcp.json` command.
- **Router:** `out_of_scope` / `needs_clarification` statuses (+ clarifying questions), stronger Uzbek-Latin detection, English live-mutation patterns, new `ads-yandex` skill for Yandex Direct, 22 extra negative/edge eval scenarios.
- **Hooks:** `pre:guard` blocks secret-file writes in `strict`, warns in `standard`; `hooks/README.md` states honestly what is and is not enforced (Spend-Guard is policy-level only).
- **Consistency:** single version source (`VERSION`), `catalog.py sync-claims` + `doctor` cover versions and inventory numbers; wiki `source_status` (`verified` / `url_cited` / `unverified`) enforced by `vault-audit.py`; platform notes older than 180 days warn in `doctor`.
- **Tests/CI:** `test_tyrion_tools.py` split per tool, direct tests for `spend-guard`, `market_locale`, `install-hooks`, hooks; CI runs on all branches with a stdlib coverage gate (`tests/coverage_gate.py`, min 70%).

## [7.0.0] — 2026-10-29 (Practitioner Targetology, `/ad-creative` Video Studio & Meta 2026 5-System AI Stack)

### Added
- **`/ad-creative` Skill & Slash Command (`skills/ad-creative/SKILL.md`, `commands/ad-creative.md`):** Full integration of the 4-mode Ad Creative & Video Ad Studio (`Generate from Scratch`, `Iterate from Performance Data`, `Grounded Static & Video Batches`, `Creative Strategy Roadmap & Retro`) with the 2026 S->F Meta Ad Format Tier List (`meta-creative-formats.md`), 9:16 vertical video safe-zone spec (`720x1200` inside `1080x1920`, `video-ad-scripts-and-specs.md`), Falsifiable Test Hypotheses, and strict No-AI-Tells linter (`no-ai-tells-and-hypotheses.md`).
- **Zero-Friction Video Ad Scripting (`tools/creative-matrix.py video-script`, `skills/reels-scripting/SKILL.md`):** Generates ready-to-shoot 9:16 scripts across 7 S/A-tier formats (`ugc_reaction_demo`, `founder_authority`, `no_yapping_split_screen`, `imessage_reveal`, `chatgpt_reveal`, `greenscreen_proof`, `faceless_motion_explainer`) with 3 opening hook variants, time-coded storyboards, and `720x1200` safe-zone overlays — with zero mandatory external API keys (`APIFY_API_TOKEN` removed) and zero coding required.
- **Andromeda Entity-ID & Persona-Desire-Awareness (PDA) Engine (`tools/creative-matrix.py pda-matrix`):** Builds 6–9 visually distinct concepts across Personas x Desires x Schwartz's 5 Awareness Stages so Meta Andromeda's computer-vision clustering assigns independent retrieval tickets.
- **Platform-Validated Ad Copy & AI-Tell Linter (`tools/creative-matrix.py ad-copy`):** Character-counted copy generation for Meta (`125/40/30`), Google RSA (`30/90`), TikTok (`80/100`), LinkedIn (`150/70/100`), and Telegram (`160`) with automatic removal of AI tells (*"It's not X, it's Y"*, *"Stop scrolling"*, em-dashes).
- **Meta 2026 Five-System AI Stack & Practitioner Targetologist Playbook (`tools/meta-targeting-engine.py`, `tools/meta-audience.py`, `skills/ads/references/meta-ai-stack.md`):** Added `GEM` (Teacher Foundation Model), `Andromeda` (Retrieval + Entity ID), `Lattice` (Unified Ranking + Sequence Learning), `UTIS` (User True Interest Survey Calibrator), `Adaptive Ranking Model` (`<100ms`), `Value Rules` (`+200%` to `-90%` bid multipliers), `GUIDED_CREATION` ASC API (`v25.0+`), Meta AI Chat Signal regional GDPR carve-outs, and the 9-section practitioner zero-coding Ads Manager setup guide.
- **Shared Product Marketing Context Template (`templates/product-marketing.md`):** Compatible with `.claude/product-marketing.md` and `.agents/product-marketing.md`.

## [6.0.0] — 2026-10-21 (Breaking: Global Architecture & Cross-Platform Release)

### Breaking Changes
- **Default Market Pack (`default_market`):** Changed default market in `plugin.json` from `"uz"` to `"global"`. `rules/30-ozbekiston-konteksti.md` and `uzbekistan-market-intel` are now loaded **only** when `market=uz` is active or detected.
- **Canonical English Slash Commands:** Added canonical English commands (`/audience`, `/creative`, `/funnel`, `/export`, `/report`, `/client`, `/competitors`, `/ask`) while preserving all Uzbek commands (`/auditoriya`, `/kreativ`, `/voronka`, `/eksport`, `/hisobot`, `/mijoz`, `/raqobatchi`, `/savol`) as aliases.
- **Canonical Hook Configuration:** Consolidated hooks into `hooks/hooks.json` using `${CLAUDE_PLUGIN_ROOT}` and `hooks/run-hook.cjs`; removed duplicate root `hooks.json` and `.claude/settings.json`.

### Added
- **Cross-Platform Node Hook & MCP Launcher (`hooks/run-hook.cjs`):** Automatically resolves `${CLAUDE_PLUGIN_ROOT}`, detects `python3` -> `python` -> `py -3` across Windows, macOS, and Linux, gates `ingest` and `dod` behind `TYRION_DEV=1` (or plugin repo root), caps `Stop` timeout at 5s, and fails open (`exit 0`) unless `TYRION_HOOK_PROFILE=strict`.
- **9 Regional Market Packs (`markets/`):** Added `global`, `uz`, `us`, `eu`, `uk`, `mena`, `latam`, `sea`, and `in` packs with currencies, BNPL providers (`Klarna`, `Afterpay`, `Affirm`, `Tabby`, `Tamara`, `Pix`, `Atome`, `Simpl`, `Uzum Nasiya`), seasonality calendars, privacy regulations, and source-cited `benchmarks.md`.
- **3 UI/CLI Locales (`locales/`):** Added `en`, `uz`, and `ru` message bundles and `core/` market-independent English rules and playbooks.
- **ISO 4217 Multi-Currency & Zero-Decimal Support:** Added `--currency` across CLI tools (`EUR`, `GBP`, `BRL`, `INR`, `JPY`, `KRW`, `UZS`, `USD`) and neutral currency keys alongside legacy `_usd` fields.
- **Global Privacy & CAPI Consent Gate (`tools/capi-utm-builder.py`):** Added `--consent-granted` / `--no-consent` PII gate, Google Consent Mode v2 signals, Meta Limited Data Use (`data_processing_options=['LDU']`), and GDPR/CCPA/LGPD/DPDP checks.
- **6 Regional Platform Audit Skills:** Added Yandex Direct, VK Ads, LINE Ads, Naver/Kakao, Baidu/Douyin/WeChat, and Taboola/Outbrain audit skills under `markets/*/skills/`.
- **Progressive Disclosure Router (`<= 15 KB` Budget):** Default `progressive` context mode keeps single-step query context under 15 KB.
- **Upstream MIT Attributions:** Added `AgriciDaniel/claude-ads` and `affaan-m/everything-claude-code` notices in `LICENSE`, `NOTICE`, and `THIRD_PARTY.md`.

---

# Changelog

All notable changes to **Tyrion** are documented in this file.

## [5.0.0] - 2026-10-20 — Calibrated Recommendation Engine, Live Meta Insights Sync & Single-Source Parity

### Added
- **Universal Auto-Router & Autonomous Agent Orchestrator (`tools/skill-search.py`, `tools/tyrion.py route`, MCP `tyrion_universal_router`)**:
  - Automatic natural-language task routing across Uzbek Latin, Uzbek Cyrillic, Russian, and English without manual `/skill-search` or `/agent` selection.
  - Enriched metadata across all 62 skills and 36 agents (`triggers`, `aliases`, `domains`, `platforms`, `related_skills`, `references`, `risk_level`, `output_contract`, `authority_boundary`).
  - Session-cached disk loading (`SessionContextCache`), dynamic mid-task re-routing (`--reroute-with`), universal conductor fallback, and Spend-Guard mutation gate.
- **Detailed Targeting Pagination, Payload & Cache Hardening (`tools/meta-targeting-engine.py`, `tools/catalog.py`)**:
  - Per-query `pages_fetched`, `is_truncated`, and `results_count` diagnostics; explicit truncation disclosures; separation of `MALFORMED_ITEM_PAYLOAD` from genuine `NOT_FOUND`; context-isolated cache keys (`special_ad_category`, `country`, `objective`, `language`, `locale`, `ad_account_id`, `api_version`, `api_base_url`); and CRLF-resilient SHA-256 in `catalog.py`.
- **Detailed Targeting Accuracy Engine (`tools/meta-targeting-engine.py`, `docs/DETAILED-TARGETING-ACCURACY.md` & MCP `tyrion_meta_detailed_targeting`)**:
  - Zero-hallucination 6-status verification system (`VERIFIED_AVAILABLE`, `FOUND_NOT_VALIDATED`, `UNAVAILABLE_OR_CONSOLIDATED`, `RELATED_UNVERIFIED`, `NOT_FOUND`, `API_UNAVAILABLE`).
  - Multi-endpoint Meta Marketing API v26.0 integration (`/search?type=adinterest`, `/{ad-account-id}/targetingsearch`, `/{ad-account-id}/targetingsuggestions`, `/{ad-account-id}/targetingvalidation`) with `paging.next` pagination, `(id, type)` deduplication, multilingual query expansion (`uz_latin`, `uz_cyrillic`, `ru`, `en`), and TTL cache validation.
- **Live Meta Ads Insights Connector (`tools/meta-insights-sync.py` & MCP `tyrion_meta_live_insights`)**: Pulls live campaign, ad set, and ad telemetry from [Meta Graph API v26.0](https://developers.facebook.com/docs/graph-api/changelog/version26.0/) (`/act_<id>/insights`) or validates raw Graph API JSON exports (`actions`, `action_values`), normalizes conversions/revenue, and pipes them into `ad-export-analyzer.py`.
- **Confidence Intervals & Model Disclosures (`tools/meta-audience.py`)**:
  - `saturation` now accepts `--active-reach-ratio` and `--measured-freq-7d`, outputs `estimated_fatigue_window_days` (`conservative_early_fatigue_day`, `baseline_fatigue_day`, `optimistic_late_fatigue_day`), and includes `model_disclosure` (`HEURISTIC_PRIOR_MODEL` vs `MEASURED_ACCOUNT_DATA`).
  - `architect` now derives `target_cpa` from unit economics (`--aov`, `--margin-pct`, `--lead-to-sale-cvr`) or user targets, and labels fallback estimates as `PROVISIONAL_HEURISTIC_FALLBACK` inside `evidence_and_assumptions`.
  - `lookalike` now exposes `heuristic_seed_readiness_score_100` with explicit disclosure (`is_meta_internal_score: False`).
- **Python AST & Dead-Code Scanner (`tools/tyrion-shield.py`)**: Added 6th check verifying zero syntax errors and zero unreachable statements across all Python modules, removed `tests/` from `SKIP_DIRS`, and added `scope_and_limitations` disclosure.

### Fixed & Changed
- **Fixed 3 Concrete Bugs in `tools/meta-audience.py`**:
  1. Removed 16 lines of unreachable dead code after `return` in `query_live_graph_api`.
  2. Added `--no-telegram-bot` / `--has-telegram-bot false` CLI flags in `retargeting`.
  3. Removed artificial `100/500/1000/200` minimum pool floors in `calc_retargeting` when source traffic is `0` (now returns `0` pool size and `INSUFFICIENT_RETARGETING_POOL`).
- **Unified 20% Audience Overlap Threshold**: Standardized `calc_overlap` warning threshold to `20.0%` (`<20%` = `HEALTHY_ISOLATION`, `20%–29.9%` = `MODERATE_OVERLAP`, `>=30%` = `CRITICAL_COLLISION`) matching all documentation, and added explicit distinction between `STATIC_AUDIENCE_POOL_INTERSECTION` and live auction delivery overlap.
- **Upgraded Default Meta Graph API Version to `v26.0`**: Updated `.env.example`, `tools/meta-audience.py`, `tools/capi-utm-builder.py`, and `tools/meta-insights-sync.py` to default to `v26.0` and dynamically interpolate `META_GRAPH_API_VERSION`.
- **Single-Source Version & Inventory Parity (`v5.0.0`)**: Synchronized all version strings (`v5.0.0`) and inventory counts (`36` agents, `62` skills, `100` wiki notes, `18` commands, `9` playbooks, `6` contexts, `29` tools) across all manifests, docs, and scripts.

## [4.0.0] - 2026-10-18 — Single-Root ECC Architectural Overhaul

### Added
- **Unified Master CLI (`tools/tyrion.py`)**: Single entrypoint routing across `status`, `doctor`, `shield`, `audience`, `creative`, `client`, `calc`, `guard`, `search`, `skills`, `instincts`, `catalog`, `graph`, and `audit`.
- **Meta Ads Audience Studio (`tools/meta-audience.py`)**: Added deterministic engines (`retargeting`, `lookalike`, and `diagnose`) alongside `architect`, `interests`, `overlap`, and `saturation`.
- **Andromeda 2 Creative Matrix & Hook Studio (`tools/creative-matrix.py`)**: Deterministic 3x3 Angle x Format matrix builder (`matrix`), 3-language Hook generator (`hooks`), and creative fatigue radar (`fatigue`).
- **Client Workspace Scaffolder (`tools/client-workspace.py` & `/mijoz`)**: Instant 1-command client workspace generator.
