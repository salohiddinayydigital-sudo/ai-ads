---
name: telegram-ads-platformasi
description: "Telegram Ads rasmiy platformasi (ads.telegram.org / Fragment), kanallarni tanlash, 160 belgili matn andozalari, bot voronkasi va server-side konversiya o'lchash tizimi"
tags: [telegram, ads, platforma, voronka, marketing]
source: "https://ads.telegram.org/getting-started + https://ads.telegram.org/guidelines (2026-12-25) + ichki amaliyot"
source_status: url_cited
updated: 2026-12-25
---

# Telegram Ads rasmiy platformasi va konversiya voronkasi

> Bog'lanishlar: [[telegram-voronka-va-email-minimum]] · [[30-ozbekiston-konteksti]] · [[voronka-metrikalari]] · [[blended-roas-net-cash]]

Telegram Ads — O'zbekiston va MDH bozorida eng yuqori diqqat va o'qilish darajasiga ega bo'lgan rasmiy reklama platformasi hisoblanadi.

---

## 1. Platforma xususiyatlari va kirish

- **Boshqaruv:** `ads.telegram.org`. `Fragment` boshqaruv paneli emas: faqat balansni Gram (sobiq Toncoin) bilan to'ldirish joyi. Telegram Stars bilan faqat **o'z** kanalingiz yoki botingiz reklamasiga to'lanadi (balansdagi Stars, 30% chegirma).
- **Format:** Matnli e'lon (maksimal 160 ta belgi).
- **Harakatga chaqiruv (CTA):** Tugma ko'rinishida (`Kanalga o'tish`, `Botni ochish`, `Postni ko'rish`). Tashqi sayt: rasmiy sahifalar zid — getting-started taqiqlaydi, guidelines 4.2–4.3 saytlar uchun talab yozadi. Saytga trafik rejalashtirishdan oldin kabinetda tekshiring.
- **Auksion:** CPM (har 1,000 ko'rsatish uchun narx) modeli.

---

## 2. Targetlash turlari va kanal tanlash

Telegram Ads'da ikkita asosiy targetlash usuli mavjud:

1. **Aniq kanallar bo'yicha (Channel-Specific Targeting) — TAVSIYA ETILADI:**
   - Reklama faqat qo'lda tanlangan, tasdiqlangan kanallarda chiqadi.
   - Platforma qoidasi: reklama faqat **1000+ obunachili** ommaviy kanallarda chiqadi.
   - Ichki tanlov mezoni (rasmiy emas, `unverified`): Engagement Rate on Reach (ERR) $\ge 15\%$, auditoriya mavzusi mahsulotga to'g'ridan-to'g'ri mos.
   - Soxta (nakrutka) qilingan yoki nofaol kanallar darhol chiqarib tashlanadi (Negative Channels).
2. **Keng mavzular bo'yicha (Topic/Category Targeting)** — *ochiq rasmiy sahifalarda topilmadi (`unverified`), kabinetda borligini tekshiring:*
   - Moliya, IT, Ko'chmas mulk, Ta'lim kabi sohalar bo'yicha.
   - Ehtiyotkorlik: Keng mavzular byudjetni tez yeydi, konversiya aniq kanallarga nisbatan past bo'lishi mumkin (o'z hisobingizda o'lchang).

---

## 3. 160 Belgili Sotuvchi Matn Formulalari

Telegram moderatsiyasi juda qat'iy:
- **Taqiqlanadi:** ALL CAPS so'zlar, haddan tashqari emoji (rasmiy qoidada aniq son yo'q; 1 ta — ichki ehtiyot chorasi), **qator tashlash, bullet va raqamli ro'yxat**, yolg'on va'dalar ("100% kafolat", "$10,000 daromad"), agressiv clickbait.
- **Ruxsat etiladi:** Aniq fakt, xolis taklif, muammo va yechim.

### Ishlaydigan 3 ta formula:
1. **Muammo $\to$ Aniq Yechim:**
   `Qimmat reklamadan charchadingizmi? Telegram Ads'da lid narxini qanday pasaytirishni ko'ring. Bepul qo'llanmani oling:`
2. **Keys / Ijtimoiy dalil:**
   `[Hudud]dagi [HAQIQIY SON] kompaniya Telegram bot orqali qanday sotyapti? Keysni botdan o'qing:` (son faqat isbotingiz bo'lsa)
3. **Auditoriyani chaqirish:**
   `Kompaniya rahbarlari uchun: biznes jarayonlarini avtomatlashtirish bo'yicha 5 ta tayyor shablon. Yuklab oling:`

---

## 4. Konversiya va Bot Voronkasi

Telegram'da brauzer piksellari ishlamagani uchun voronka bot orqali o'lchanadi:

```
Telegram Reklama (160 belgi)
        ↓
Bot Deep Link (t.me/BrandBot?start=tgads_reklama1)
        ↓
Avtomatik xush kelibsiz xabari (< 10 soniyada) + Lead Magnit
        ↓
3-5 kunlik ishonch kontenti (avtomatik xabarlar)
        ↓
Menejer bilan shaxsiy muloqot (DM) $\to$ Sotuv
```

**Telemetriya:**
Bot backendidan CRM tizimiga (AmoCRM, Bitrix24) har bir `/start`, lead magnit yuklash va kontakt qoldirish hodisasi **webhook** orqali uzatiladi. Natijada har bir Telegram kanalidan tushgan **sof tushum (Net Revenue)** aniq o'lchanadi.

---

## 2026 yangilanishlari (tekshiruv: 2026-11-19 va 2026-12-25)

**Rasmiy manbadan o'qildi (`verified`)** — ads.telegram.org bosh sahifasi, `/tos`, `/guidelines` (2026-11-19):
- Reklama matni 160 belgigacha, Telegram havolasi va joylashtiriladigan kanallar belgilanadi; kanallarni qo'lda tanlash mumkin.
- Minimal CPM: getting-started sahifasida **0.1 Toncoin** (koinning hozirgi nomi Gram; fragment.com/ads to'lovni "Grams (GRAM)" deb yozadi).
- To'lov Gram kriptovalyutasida; kanal egalariga reklama daromadining 50% beriladi.
- Shartlar (ToS): joylashtirish **auksion** orqali, eng yaxshi taklif qilingan CPM bo'yicha; reklama uchun **Maximum Budget** belgilanadi va unga yetganda reklama to'xtatib qo'yiladi (`on hold`); Telegram **minimal CPM** va mavjud joylashtirish joylarini istalgan vaqtda o'zgartirish huquqini saqlab qoladi.

**Rasmiy sahifalarda topilmadi (`unverified`, ikkilamchi manbalar, zid):**
- EUR kabinetidagi minimal CPM raqamlari (€1, €0.7, €0.60/€0.30/€0.75): ikkilamchi manbalarda bor, o'zaro zid. Kabinetda ko'rinadigan stavkani foydalanuvchidan oling.
- Foydalanuvchi o'z kabinetidagi stavkani `USER_PROVIDED` deb beradi; global CPM benchmarklari o'ylab topilmaydi.

## Manbalar
- Rasmiy (2026-12-25 da ochib o'qilgan): https://ads.telegram.org/getting-started · https://ads.telegram.org/guidelines · https://fragment.com/ads · https://core.telegram.org/api/stars
- `skills/audit/references/ads/telegram-audit.md`
- `claude-ads-main/local/raw/claudes-bilim/marketolog/KNOWLEDGE.md`
