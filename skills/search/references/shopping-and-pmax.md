<!-- search-query-analyst: Shopping va Performance Max. Asbob: tools/search-ads.py shopping | pmax -->

# Shopping tovarlari va Performance Max

## 1. Tovarlar: `search-ads shopping --file tovarlar.csv --breakeven-roas <n>`

| Hukm | Ma'nosi | Ish |
|---|---|---|
| `BLEEDER` | Sarf bor, zararsiz ROAS'dan past | Kampaniyadan chiqarish yoki stavkasini tushirish; avval narx, qoldiq va rasmni tekshirish |
| `HERO` | Tushumning asosiy qismini beradi | Alohida guruhga, byudjet +20% dan |
| `ZOMBIE` | Ko'rsatish yo'q | Sarlavha, kategoriya, GTIN, narx, rad etilganmi |
| `OK` | O'rtacha yoki ma'lumot kam | Tegilmaydi |

Zararsiz ROAS = 1 / marja. Marja 40% bo'lsa, 2.5. Har kategoriya marjasi boshqacha bo'lsa, bitta umumiy raqam noto'g'ri hukm beradi: kategoriya bo'yicha alohida tekshiring.

## 2. Tovar feed'i sifati

- **Sarlavha:** xaridor yozadigan tartibda: tur + brend + asosiy belgi + o'lcham/rang. Misol: "Erkaklar krossovkasi Nike Air 42 qora".
- **Rasm:** oq fon, matnsiz asosiy rasm.
- **Narx va qoldiq:** sayt bilan bir xil. Farq bo'lsa, tovar rad etiladi.
- **Custom label:** marja, mavsum yoki tezlik bo'yicha belgi qo'ying; shunda byudjetni foyda bo'yicha bo'lish mumkin.

## 3. Performance Max: `search-ads pmax --file kanallar.csv`

Kanalning sarf ulushi uning natija ulushidan ancha katta bo'lsa — `CHECK`. Bu "yomon kanal" degani emas: PMax kanallari bir-biriga yordam berishi mumkin. Tekshirish tartibi:

1. Brend so'rovlari PMax ichida emasmi? Brend istisnosini qo'ying, so'ng natijani qayta ko'ring.
2. Joylashuvlar hisobotida bolalar kanallari va o'yin ilovalari bormi? Hisob darajasida istisno.
3. Aktivlar guruhi bitta mavzuga bag'ishlanganmi? Aralash bo'lsa, ajrating.
4. Oddiy Shopping bilan yonma-yon sinov: bir xil tovarlar, 2–4 hafta, umumiy tushum bo'yicha hukm.

PMax'ni birdaniga o'chirish o'rniga byudjetini bosqichma-bosqich kamaytirib, umumiy savdo o'zgarishini kuzating.
