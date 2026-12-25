---
name: meta-breakdown-effekti
description: "Meta Ads 'Breakdown Effect' (Marginal vs Average CPA) — nega o'rtacha CPA baland ko'ringan placement yoki segmentni o'chirish umumiy natijani buzadi"
tags: [meta-ads, breakdown-effect, cpa, auktsion, algoritm]
source: "https://www.facebook.com/business/help/965529646866485 (2026-12-25)"
source_status: url_cited
updated: 2026-12-25
---

# 📉 META ADS "BREAKDOWN EFFECT" (MARGINAL VS AVERAGE CPA)

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

## 1. Muammo: Targetologlarning #1 Xatosi
Meta Ads Manager'da `Breakdown -> By Placement` (yoki `Yosh / Jins / Hudud`) ochilganda ko'pincha shunday manzara ko'rinadi (raqamlar — tushuntirish uchun misol, o'lchov emas):
- **Instagram Reels:** Sarf `$750` (83%), Konversiya `50` ta → **O'rtacha CPA = `$15.00`**
- **Facebook Feed:** Sarf `$150` (17%), Konversiya `12` ta → **O'rtacha CPA = `$12.50`**

Tajribasiz targetolog *"Facebook Feed arzonroq ekan ($12.50 vs $15.00), Instagram Reels'ni o'chirib, butun pulni Facebook Feed'ga beraman"* deb o'ylaydi. Natijada umumiy CPA (misolda `$14.52`) pasaymaydi, **oshadi**: Meta'ning o'z misolida qimmatroq ko'ringan joylashuvni o'chirish o'rtacha narxni $3.00 dan $3.25 ga ko'targan, natijani 9 tadan 8 taga tushirgan ([Meta](https://www.facebook.com/business/help/965529646866485)).

## 2. Sabab: Marginal CPA vs Average CPA
Meta'ning yetkazish tizimi (delivery; Andromeda emas — [u faqat nomzod reklamalarni saralash bosqichi](https://engineering.fb.com/2024/12/02/production-engineering/meta-andromeda-advantage-automation-next-gen-personalized-ads-retrieval-engine/)) **o'rtacha CPA (Average CPA)** bo'yicha emas, balki **navbatdagi konversiya narxi (Marginal CPA)** bo'yicha pul taqsimlaydi:
1. Algoritm avval `Facebook Feed` dagi eng arzon `12` ta konversiyani terib oladi (`$12.50`).
2. `13-chi` konversiyaning marginal narxi Facebook Feed'da `$19.00` ga chiqib ketgani sababli, algoritm byudjetni `Instagram Reels` ga yo'naltiradi (chunki u yerda `$15.00` dan o'nlab konversiya olish imkoni bor).
3. Agar siz dominant placement (`Instagram Reels`) ni majburan o'chirsangiz, Meta butun `$900` byudjetni `Facebook Feed` ning qimmat marginal egri chizig'iga sarflashga majbur bo'ladi.

## 3. Deterministik Tekshiruv (`0 token`)
Har qanday placement yoki segmentni o'chirishdan oldin Tyrion CLI orqali tekshiring:
```bash
tyrion_run ad-export-analyzer breakdown-effect --seg-a-name "Instagram Reels" --seg-a-spend 750 --seg-a-conv 50 --seg-b-name "Facebook Feed" --seg-b-spend 150 --seg-b-conv 12
```

**Bog'liq:** [[andromeda-scalability-signal]] · [[learning-phase-qoidalari]] · [[meta-auditoriya-arxitekturasi]] · [[akkaunt-audit-xatolari]]
