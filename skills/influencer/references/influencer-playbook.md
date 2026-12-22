<!-- influencer-planner metodologiyasi. Asbob: tools/calculator.py influencer -->

# Bloger va Telegram kanal reklamasi

Foizlar va chegaralar `HEURISTIC_PRIOR_MODEL`; birinchi 2–3 reklamadan keyin o'z raqamlaringiz bilan almashtiring.

## 1. Narx arziydimi

`calculator influencer --price 3000000 --views 20000 --gross-profit 150000 --currency UZS`

Zanjir: ko'rish → klik → buyurtma → foyda. Uch raqam kerak:
- **Ko'rish:** oxirgi 10 ta post yoki storis **medianasi** (o'rtacha emas: bitta viral video o'rtachani buzadi).
- **Foyda:** bitta sotuvdan tannarx chiqqach qoladigan pul (sotuv narxi emas).
- **Klik va buyurtma foizi:** o'z tarixingizdan. Yo'q bo'lsa, asbobning 1% va 2% boshlang'ich qiymati `ASSUMPTION`.

Hukm: narx zararsiz chegaraning 70% igacha — sinashga arziydi; 70–100% — savdolashing; undan yuqori — rad eting yoki format o'zgartiring (storis o'rniga seriya, foizli hamkorlik).

## 2. Tanlash mezoni

| Savol | Dalil |
|---|---|
| Obunachisi mening xaridorimmi? | Statistika skrinshoti: shahar, jins, yosh |
| Tomoshabin haqiqiymi? | Pastdagi belgilar |
| Oldingi reklamalari qanday o'tgan? | 2–3 reklama beruvchidan so'rash |
| So'nggi 2 haftada raqobatchini reklama qildimi? | Lentani ko'rish |
| Obro'si tozami? | Qimor, janjal, soxta va'da bo'lsa — yo'q |

Kichik va tor mavzuli bloger ko'pincha savdoga, katta bloger tanilishga ishlaydi. Maqsadni oldin tanlang.

## 3. Nakrutka belgilari

- Obunachi ko'p, ko'rish juda kam yoki hamma postda deyarli bir xil.
- Izohlar umumiy ("zo'r 🔥"), savol yo'q; bir xil akkauntlar har postda.
- Bir kunda keskin o'sish, keyin sekin tushish.
- Telegram'da: obunachi oshgan, post ko'rishi oshmagan; ko'rishlar birinchi soatda emas, bir tekis kelgan.
- Mamlakat statistikasi mavzuga to'g'ri kelmaydi.

Bitta belgi isbot emas. Statistikaning **jonli ekran yozuvini** so'rang; bermasa — `unknown` va oldindan to'lov yo'q.

## 4. Reklama belgisi (O'zbekiston)

Raqobatni rivojlantirish va iste'molchilar huquqlarini himoya qilish qo'mitasi ijtimoiy tarmoqlardagi reklama «reklama» yoki «reklama huquqi asosida» deb belgilanishini talab qilmoqda; yashirin reklama nomaqbul hisoblanadi. 2026-yilda yigirmadan ortiq bloger va kanal ma'muriga chora ko'rilgan ([Spot, 2026-09-03](https://www.spot.uz/ru/2026/09/03/ad-regulations/)), noyabrda yana 12 blogerga ish ochilgan ([Spot, 2026-11-09](https://www.spot.uz/ru/2026/11/09/bloggers)). Qonun matni: [ЗРУ-776](https://lex.uz/ru/pdfs/6052633). Jarima miqdorini yozmang: rasmiy manbada tekshirilmagan. Shubhali holat → `compliance-reviewer`.

Instagram'da pulli hamkorlik uchun "Paid partnership" yorlig'i ham qo'yiladi. Blogerning postini reklama qilib yuritish (Partnership ads) uchun bloger ruxsat beradi yoki reklama kodini yuboradi ([Meta hujjati](https://developers.facebook.com/documentation/ads-commerce/marketing-api/ad-creative/partnership-ads/ads-creation)).

## 5. Brif (bir bet)

1. Kimga sotamiz va uning asosiy muammosi.
2. Bitta asosiy gap (bloger o'z so'zi bilan aytadi).
3. Majburiy: narx, shart, promo-kod, havola, «reklama» belgisi.
4. Mumkin emas: tasdiqlanmagan va'da, raqib nomi, tibbiy kafolat.
5. Format, sana, soat, storis soni, post qancha turadi.
6. Tasdiqlash: video chiqishidan 24 soat oldin ko'rsatiladi, 1 marta bepul tuzatish.

## 6. Shartnoma bandlari

- To'lov 50/50: yarmi oldin, yarmi chiqqandan keyin (statistika skrinshoti bilan).
- Eng kam ko'rish kafolati; yetmasa — bepul qayta chiqarish.
- Raqobatchini reklama qilmaslik muddati.
- Videoni o'z reklamangizda ishlatish huquqi (muddat, platformalar).
- O'chirib tashlansa yoki belgi qo'yilmasa — qaytarish.

## 7. O'lchov

Har blogerga alohida promo-kod va UTM (`capi-utm-builder`). 7 kundan keyin: sotuv soni, haqiqiy sotuv narxi, yangi mijoz ulushi. Promo-kodsiz kelganlar uchun "Bizni qayerdan bildingiz?" savoli.

- Sotuv narxi maqsadda → 2–3 haftada takrorlash, videosini Partnership ads bilan kuchaytirish.
- 1–2 marta yuqori → boshqa taklif bilan yana bir sinov.
- 2 martadan yuqori → to'xtatish, sababini jurnalga yozish (`/learn`).

## 8. Telegram kanal: post yoki rasmiy Telegram Ads

| | Kanal egasidan post | Telegram Ads |
|---|---|---|
| Matn | Uzun, rasm/video bilan | Qisqa homiylik xabari |
| Tanlov | Aniq kanal | Kanal, mavzu bo'yicha ([rasmiy](https://ads.telegram.org/getting-started): 1000+ obunachili ochiq kanallar) |
| Xavf | Nakrutka, belgisiz reklama | Moderatsiya |
| Kim | `influencer-planner` | `platform-auditor`, `campaign-launcher` |

Kanal narxini 1000 ko'rish uchun hisoblab (CPM), Telegram Ads narxi bilan solishtiring.
