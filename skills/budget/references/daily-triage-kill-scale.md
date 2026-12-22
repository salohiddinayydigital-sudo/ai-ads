<!-- v8.3 Targetolog Copilot Pack: daily-optimizer metodologiyasi. Ref: agents/daily-optimizer.md, rules/40-xavfsizlik-va-hisob.md -->

# Ertalabki 5 daqiqalik triage — KILL / HOLD / ITERATE / SCALE

> Har ertalab har bir Ad Set / Ad uchun bitta qaror. Barcha chegaralar `HEURISTIC_PRIOR_MODEL` — akkaunt tarixi (`MEASURED_ACCOUNT_DATA`) bo'lsa, u ustun.

## 1. Kirish

Oxirgi **1 / 3 / 7 kun**: spend, natija (lid/xarid), CPA/CPL, CTR (link), CPM, frequency, hook rate (3s view / impressions), CVR (natija / link click). Maqsadli CPA va break-even CPA (`tyrion_media_calculator`).

## 2. Qaror daraxti

`ad-export-analyzer analyze --target-cpa <n>` aynan shu jadval bo'yicha hukm beradi (chegaralar koddagi doimiylar bilan bir xil):

| Holat (7 kun asosida, 1–3 kun tasdiq) | Asbob hukmi | Qaror | Harakat |
|---|---|---|---|
| Natija 0, spend < 1.5 × maqsadli CPA | `KEEP_AND_MONITOR` | **HOLD** | Kutish — ma'lumot yetarli emas (kill taqiqlangan) |
| Natija 0, spend 1.5–2 × maqsadli CPA | `WATCH_ZERO_CONV` | **HOLD** | 2 × ga yetguncha kutish, kill summasini oldindan aytish |
| Natija 0, spend ≥ 2 × maqsadli CPA | `KILL_ZERO_CONV` | **KILL** | Pauza tavsiyasi (Spend-Guard draft) |
| CPA > 1.35 × maqsad, tasodif ehtimoli > 20% | `WATCH_HIGH_CPA` | **HOLD** | O'chirmaslik: konversiya soni hali kam |
| CPA > 1.35 × maqsad, tasodif ehtimoli ≤ 20%, ROAS zararsizdan past | `KILL_OR_REBUILD` | **KILL** yoki **ITERATE** | CTR tushgan va frequency oshgan bo'lsa kreativni almashtirish, aks holda pauza |
| CPA maqsaddan 0–35% yuqori | `KEEP_AND_MONITOR` | **ITERATE** | Offer, landing va CVR tekshiruvi |
| CPA ≤ 0.85 × maqsad, natija ≥ 15, frequency < 2.8 | `SCALE (+20% / 48h)` | **SCALE** | +15–20% / 48–72 soat yoki gorizontal (yangi kreativ/angle) |
| Learning Phase ichida (< 50 konversiya / 7 kun, oxirgi tahrirdan < 72 soat) | — | **HOLD** | Tegma (agar KILL sharti bo'lmasa) |

**Tasodif ehtimoli** — "reklama aslida maqsadli CPA bilan ishlasa ham, shunchaki omadsizlikdan shunday natija chiqish ehtimoli" (Puasson). Masalan, 2 × CPA sarflanib 0 lid bo'lsa, bu 13.5%: ya'ni maqsadga to'liq yetadigan yetti reklamadan taxminan bittasi ham boshida shunday ko'rinadi. Qimmat test yoki yagona kreativ bo'lsa, 3 × (5%) gacha kutish ham to'g'ri qaror. Bu raqamni foydalanuvchiga ayting.

Maqsadli CPA berilmasa, asbob akkaunt o'rtachasi bilan solishtiradi va KILL uchun 3 × talab qiladi. Bu ichki taqqoslash, foydalilik emas: `calculator breakeven` bilan maqsadni hisoblang.

Har KILL/SCALE qarorida: spend, natija soni, minimal sarf chegarasi bajarilganmi (`spend_threshold_met`).

## 3. CPL sakrashi tashxisi — CPM × CTR × CVR

`CPL = CPM / (1000 × CTR × CVR)` — qaysi omil o'zgarganini ajrat:

| O'zgargan omil | Ehtimoliy sabab | Kimga |
|---|---|---|
| **CPM ↑** | auksion raqobati (bayram, oy oxiri), tor auditoriya, frequency ↑, past sifat reytingi | `daily-optimizer` (auditoriya kengaytirish) / `audience-architect` |
| **CTR ↓** | kreativ charchog'i, hook zaif, mos kelmagan auditoriya | `creative-strategist` (fatigue brief) |
| **CVR ↓** | landing/Direct javobi sekin, offer o'zgargan, forma buzilgan, tracking uzilgan | `funnel-cro-doctor` / `tracking-specialist` |

Bir vaqtda faqat bitta ildiz sabab bo'yicha harakat — aks holda nima ishlaganini bilmaysiz.

## 4. Charchoq (fatigue) signallari

- Frequency (7 kun) > 3–4 (prospecting) va CTR 3 kunda > 20% tushgan.
- Hook rate pasaygan, hold rate (ThruPlay / 3s) barqaror → hook almashtir, body qolsin.
- Ikkalasi tushgan → yangi angle (`creative-strategist`).

## 5. Xavfsiz masshtablash

- **Vertikal:** +15–20% har 48–72 soatda; > +20% → majburiy `tyrion_spend_guard` paketi (rollback bilan).
- **Gorizontal:** yangi kreativ/angle mavjud g'olib ad set ichida yoki yangi auditoriya.
- **Taqiq:** byudjetni bir kunda 2× oshirish, learning ichida kuniga bir necha marta tahrirlash.

## 6. Breakdown Effect eslatmasi

Placement/ad set CPA yuqori ko'rinsa ham, marginal CPA `tyrion_breakdown_effect` bilan tekshirilmaguncha kesilmaydi — algoritm arzon natijalarni shu qimmat segment hisobiga olayotgan bo'lishi mumkin.
