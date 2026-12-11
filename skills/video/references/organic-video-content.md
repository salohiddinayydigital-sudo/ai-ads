# Organik, ekspert va brend video ssenariy — `organic`

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

> **Rejim:** `organic` · **Maqsad:** ishonch, qamrov, auditoriya yig'ish (sotuv emas, garchi oxirida yumshoq CTA bo'lishi mumkin).
> **Chegara:** faqat pre-production (g'oya, ssenariy, syomka ko'rsatmasi). Oylik/haftalik reja — `video-content-planning.md`; montaj — `video-editing.md`.
> **Manba qoidasi:** vaqt/ritm raqamlari `HEURISTIC_PRIOR_MODEL`; mavzu, keys va raqamlar mijozdan (`USER_PROVIDED`) yoki `[ADD VERIFIED ...]`. Hech qachon to'qilgan hikoya, sharh yoki natija yozilmaydi ([[00-manba]]).

Sotuvchi videodan farqi: har video **bitta aniq foyda** va **saqlash/ulashish sababi** beradi; hook "taklif" emas, "tushunish" va'dasi. Shablon: `templates/organic-video-script.md`.

## 1. Kirish ma'lumotlari

Soha va ekspert/brend kimligi · kontent ustuni (pillar) · funnel bosqichi (TOFU/MOFU/BOFU) · auditoriya savollari (haqiqiy komment/DM/sotuv suhbatlari) · platforma · davomiylik (15–60 s) · mavjud material · ekspertning ovoz-uslubi. Mavzu manbai yo'q bo'lsa — mijozdan **5 ta haqiqiy savol** so'ra, o'zing o'ylab topma.

## 2. Format kutubxonasi (8 ta)

| # | Format | Skelet | Qachon ishlaydi | Metrika (asosiy) |
|---|---|---|---|---|
| 1 | **Ekspert / Talking Head** | Aniq tezis → 3 amaliy nuqta → xulosa + "saqla" chaqirig'i | Murakkab soha, ishonch kerak | Watch time, Saves |
| 2 | **Mikro-storytelling / Case** | Ziddiyatli boshlanish → burilish nuqtasi → natija va saboq | Haqiqiy mijoz/ish hikoyasi bor | Hold, Shares |
| 3 | **Mif-buzar / Contrarian** | Keng tarqalgan xato fikr → nega noto'g'ri → to'g'ri yondashuv | Sohada keng tarqalgan afsona bor | Comments, Shares |
| 4 | **Jarayon / BTS** | Tayyorlash → jamoa/jihoz → sifat nazorati → yakuniy natija | Ishonch, "ichkaridan ko'rsatish" | Hold, Profil bosishlari |
| 5 | **Taqqoslash (A vs B)** | Mezonlar → ikki yondashuv yonma-yon → qaysi holatda qaysi biri | Tanlash bosqichidagi auditoriya | Saves, DM |
| 6 | **Savol-javob / e'tiroz** | Haqiqiy savol (ekranda) → qisqa javob → sabab → misol | Takroriy mijoz savollari | Comments, DM |
| 7 | **Listicle / Checklist** | "N ta xato/belgi/mezon" → har biri 1 gap + vizual → eng muhimi oxirida | Qamrov, saqlash | Saves |
| 8 | **Serial / Epizodik** | Part 1 → ochiq savol → Part 2 … (doimiy rukn nomi) | Doimiy ko'ruvchi yig'ish | Qaytib ko'rish, Follow |

Format tanlash: soha va material bo'yicha, hammasini majburlama. Bir haftada ≥ 3 xil format (monotoniya — charchoq).

## 3. Hook qoidalari (organik)

- Birinchi jumla 8–12 so'z, mustaqil ma'no ([[video-kreativ-tizimi]]); "Assalomu alaykum, bugun…" va o'zingizni tanishtirish bilan ochilmaydi (tanishtirish 3-soniyadan keyin, kerak bo'lsa).
- Hook turi funnel'ga mos: TOFU — muammo/qiziqish; MOFU — mif/case/taqqoslash; BOFU — e'tiroz va aniq qadam.
- Vizual + og'zaki + matnli hook uchalasi bo'lsin (matn 3–5 so'z). Hook va'dasi 3–10 s ichida o'zini oqlaydi (curiosity payoff).
- Hook kutubxonasi: `skills/content/references/social/references/short-form-video.md` (hook ro'yxatlari shu yerda; takrorlanmaydi).

## 4. Retention pacing va storytelling

- Har ~2–4 s da yangilik: rakurs, B-roll, matn kartochkasi, zoom, ovoz urg'usi (`HEURISTIC_PRIOR_MODEL`). Talking head'da — jump cut va ekrandagi kalit so'z.
- **Open loop:** savol ochiladi → javob keyinroq beriladi, lekin oxirigacha emas (oxirgi 20% da ham yangi qiymat).
- Storytelling (30–45 s): 0–3 ziddiyat · 3–12 kontekst (1–2 jumla) · 12–28 burilish va jarayon · 28–40 natija (faqat haqiqiy) · 40–45 saboq + saqlash sababi.
- Nutq: ~2.2–2.6 so'z/soniya; gap uzunligi ≤ 12 so'z; jonli og'zaki til, anti-cliché ro'yxati — `sales-video-scripting.md` §5.
- Oxiri: "saqla/ulash" uchun **konkret sabab** ("keyingi safar tanlayotganda kerak bo'ladi"), umumiy "obuna bo'ling" emas.

## 5. Serial / rukn qoidalari

Rukn nomi + qaytariladigan struktura (1-sekund vizual qolipi, bir xil sarlavha kartasi) · Part N oxirida ochiq savol · 1 serial = 3–5 qism (rejada oldindan) · har qism alohida ham tushunarli (yangi ko'ruvchi uchun) · serial ko'rsatkichi: qism-ma-qism hold va follow.

## 6. Chiqish formati

1. **Creative Brief Header** (maqsad: Trust/Reach; pillar; funnel; format; davomiylik; One Big Idea; asosiy metrika).
2. **6 ustunli AV-jadval:** `Vaqt | Bosqich | Vizual/Kadr | Spiker nutqi/VO | Ekrandagi matn (safe-zone) | Kamera, Ritm & SFX`.
3. **Production Notes:** intonatsiya, yorug'lik, B-roll ro'yxati, caption matni va heshteg, Self-Audit Score (`script-quality-rubric.md`; organikda "Konversiya/qiymat" mezoni = aniq foyda + saqlash/ulashish sababi).

Safe-zone va caption spetsifikatsiyasi — yagona manba: `sales-video-scripting.md` §8.

## 7. Tool

```bash
tyrion_run creative-matrix video-script --mode organic --lang uz --duration 30 \
  --niche edu --product "<ekspert/brend>" --problem "<auditoriya savoli>" --json
```

Handoff: reja va kalendar — `content-planner` (`video-content-planning.md`); ssenariy → `video-producer`; syomka kuni — batch plan.
