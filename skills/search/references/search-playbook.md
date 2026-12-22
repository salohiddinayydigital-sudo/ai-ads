<!-- search-query-analyst metodologiyasi. Asbob: tools/search-ads.py -->

# Qidiruv reklamasi: so'rovlar, minus so'zlar, ko'rsatish ulushi

Chegaralar (10 klik, 1× va 2× maqsadli CPA) — `HEURISTIC_PRIOR_MODEL`; platforma qoidalari yonida manba turadi.

## 1. So'rovni o'qish

Bitta so'rov kam klik yig'adi, shuning uchun alohida qaralsa hech narsa isbotlanmaydi. Asbob so'rovlarni so'z va so'z birikmalariga (n-gram) bo'lib yig'adi: "bepul" so'zi 14 xil so'rovda uchrab, birga 40 klik va 0 sotuv bergan bo'lsa, bu endi dalil.

| Guruh | Shart | Nima qilinadi |
|---|---|---|
| `block` | ≥10 klik; 0 konversiya tasodif bo'lish ehtimoli ≤5% va sarf ≥1× CPA, yoki sarf ≥2× CPA | Minusga qo'shish taklif qilinadi |
| `review` | Sarf bor, dalil yetmaydi | Kutiladi |
| `intent` | Ma'nosi xarid emas: ish, vakansiya, bepul, o'zi qilish, darslik, pdf | Odam ko'rib tasdiqlaydi |
| `protected` | Konversiya bergan, faol kalit so'z yoki brend | Tegilmaydi |

## 2. Minus so'z mexanikasi

**Google** ([rasmiy yordam](https://support.google.com/google-ads/answer/2453972)): minus so'z yaqin variantlarni yopmaydi. Birlik va ko'plik, sinonimlar alohida qo'shiladi; imlo xatosi va katta-kichik harf hisobga olinadi.
- `broad` minus: hamma so'z qatnashsa yopadi, tartibi muhim emas.
- `phrase` minus: aynan shu tartibda uchrasa yopadi.
- `exact` minus: faqat shu so'rovning o'zini yopadi.

**Yandex Direct** ([rasmiy yordam](https://yandex.com/support/direct/ru/keywords/negative-keywords)): minus-ibora ko'pi bilan 7 so'z.

**Daraja:** "ish", "vakansiya" kabi hech qachon kerak bo'lmaydigan so'zlar umumiy ro'yxatga; bitta mahsulotga xalaqit berayotgan so'z faqat o'sha kampaniyaga.

**UZ bozori:** bir ma'no uch yozuvda keladi: `kurs narxi`, `курс нархи`, `курсы цена`. Minus ham, kalit so'z ham har yozuvda alohida.

## 3. Moslik turi

| Tur | Qachon |
|---|---|
| Exact | Isbotlangan so'zlar, brend, kichik byudjet |
| Phrase | Boshlash uchun muvozanat |
| Broad | Faqat konversiya kuzatuvi ishonchli, avtomatik stavka yoqilgan va minuslar haftada ko'rilayotgan bo'lsa |

Dynamic Search Ads: Google bu turdagi kampaniyalarni AI Max'ga o'tkazmoqda; xabarlarga ko'ra yangi DSA yaratish 2027-yil yanvarda to'xtaydi, avtomatik ko'chirish fevraldan ([Search Engine Land](https://searchengineland.com/google-delays-dynamic-search-ads-migration-to-ai-max-480049), 2026-12 da tekshirildi). DSA ishlatayotgan mijozda ko'chirishdan oldin so'rovlar hisobotini saqlab qo'ying.

## 4. Ko'rsatish ulushi: byudjetmi yoki reytingmi

| Holat | Hukm | Ish |
|---|---|---|
| Byudjet sabab yo'qotish ≥10%, CPA maqsadda | `BUDGET` | +20% dan, 48 soatda bir marta |
| Byudjet sabab yo'qotish bor, CPA yomon | `FIX_FIRST` | Pul qo'shilmaydi, avval so'rov va landing |
| Reyting sabab yo'qotish katta | `RANK` | E'lon mosligi, landing, stavka |
| Ikkalasi past | `HOLD` | Hajm uchun yangi so'z yoki hudud kerak |

Brend kampaniyasi alohida ko'riladi: uning arzon CPA'si umumiy o'rtachani chiroyli ko'rsatib qo'yadi.

## 5. Yangi qidiruv kampaniyasi

1. So'zlarni niyat bo'yicha ajrat: sotib olish ("narxi", "buyurtma", "yaqinimda"), solishtirish ("qaysi yaxshi"), o'rganish ("nima bu"). Pul avval birinchisiga.
2. Bir guruh — bir ma'no — bir landing. Sarlavhada so'rovning o'zi bo'lsin.
3. Boshlang'ich minuslar: ish, vakansiya, bepul, darslik, o'zi qilish, ishlatilgan (agar yangi sotilsa), raqib nomlari (qarorga qarab).
4. Search partners va Display alohida tekshirilmaguncha o'chiq; joylashuv "Presence".
5. Birinchi 2 hafta so'rovlar hisoboti haftasiga ikki marta ko'riladi.

## 6. Haftalik tartib (15 daqiqa)

`search-ads terms` → isbotlangan minuslar → `search-ads share` → byudjet qarori → yangi foydali so'rovlarni exact qilib qo'shish.
