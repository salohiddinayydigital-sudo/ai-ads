---
name: tools-readme
description: Tyrion asboblari — har biri nima qiladi, qachon ishlatiladi (yagona jadval)
tags: [tools, asboblar, index]
source: "2026-09-16 ECC naqshi asosida qurilgan qatlam"
updated: 2026-12-22
---

# 🛠 TYRION ASBOBLARI

> Hammasi Python 3 + stdlib (faqat `PyYAML` ixtiyoriy — bor bo'lsa YAML qat'iy tekshiriladi).
> Har skript `--help` beradi; xato bo'lsa chiqish kodi 0 emas (avtomatlashtirishga yaroqli).
>
> **Chiqish kodi siyosati (barcha asboblar, `tyrion_core.EXIT_*`):** `0` — muvaffaqiyat · `1` — darvoza BLOKLANDI
> (spend-guard `passed:false`, doctor FAIL) · `2` — validatsiya xatosi (nan/inf, manfiy/nol pul qiymati, fayl topilmadi,
> noto'g'ri eksport sarlavhasi, argparse xatosi) yoki natijada `error` maydoni bor. Pul/byudjet argumentlari
> `tyrion_core.require_number` / `positive_float` dan o'tadi.

## Reklama tahlili (eng ko'p ishlatiladi)

| Asbob | Buyruq | Nima qiladi |
|-------|--------|-------------|
| **quick-audit** | `python3 tools/quick-audit.py --files a.csv b.csv --target-cpa 5 --url https://… --html tekshiruv.html` | Fayllar turini o'zi taniydi, kerakli asboblarni ishga tushiradi va pul bo'yicha tartiblangan bitta ro'yxat beradi. `--pdf` uchun Chrome/Edge kerak (`TYRION_CHROME` bilan yo'l beriladi) |
| **ad-export-analyzer** | `python3 tools/ad-export-analyzer.py analyze --file eksport.csv --target-cpa 5` | Meta/Google/Yandex/Telegram eksporti: o'chirish, kutish, ko'paytirish; har hukmda tasodif ehtimoli |
| **search-ads** | `python3 tools/search-ads.py terms --file sorovlar.csv --target-cpa 5` | Qidiruv so'rovlari: behuda sarf, n-gram, yaxshi so'rovni to'sib qo'ymaydigan minus so'zlar. Yana: `negatives`, `share`, `shopping`, `pmax` |
| **landing-audit** | `python3 tools/landing-audit.py --url https://… --ad-text "…"` | Sahifa HTML'i: taklif mosligi, forma, ishonch, mobil, tracking. Ko'rinmagan narsa "bilinmadi" bo'ladi, "yo'q" emas |
| **calculator** | `python3 tools/calculator.py breakeven / mer / influencer / ladder` | Zararsiz CPA/ROAS · butun biznes bo'yicha qaytim va yangi mijoz narxi · bloger narxi arziydimi · byudjet zinapoyasi |
| **normalize** · **pulse** | `python3 tools/normalize.py meta_csv …` · `python3 tools/pulse.py run --client <slug>` | Eksportni `metrics.v1` ga o'tkazish · kunlik ogohlantirishlar |
| **report-html** | `python3 tools/report-html.py --client <slug> --out hisobot.html [--pdf hisobot.pdf]` | Mijozga hisobot (HTML yoki PDF) |

## Kundalik

| Asbob | Buyruq | Nima qiladi |
|-------|--------|-------------|
| **doctor** | `python3 tools/doctor.py` | Butun tizim sog'lig'i: bilim, katalog, drift, botlar, graf, sirlar, testlar — bitta hisobot |
| **meta-audience** | `python3 tools/meta-audience.py architect / interests / overlap / saturation` | **Meta Ads Audience Engine**: 4-qatlamli voronka, 8 nisha Interest/Solventnost filtri, Overlap va Saturation hisobi |
| **catalog** | `python3 tools/catalog.py summary` | Tizimda nima bor (qayd, agent, skill, bot, asbob) — fayl tizimidan generatsiya |
| **brain-search** | `python3 tools/brain-search.py search "so'z"` | **LLM'siz, 0 token** bilim qidiruvi — grafdan **oldin** shu |
| **skill-search** | `python3 tools/skill-search.py brief "<vazifa>" --agent <nom>` | **0 token** skill routeri — agent ishini boshlashdan oldin unga ulangan skillni topadi |
| | `python3 tools/skill-search.py agent <nom>` · `search "<vazifa>"` · `list` · `check` | agentga ulangan skilllar · qidiruv · butun reyestr · ulanish butunligini tekshirish |
| **skill-attach** | `python3 tools/skill-attach.py set <skill> --agents <agent>` | Skill'ni agentga ulash — **ikki tomonlama** frontmatter (`attached_agents:` ↔ `skills:`), `--dry-run` bilan, idempotent |
| | `python3 tools/skill-attach.py list` · `remove` · `set <skill> --standalone` | Ulanishlar ro'yxati · bitta agentdan uzish · agentsiz (konduktor) skill |
| **video-run** | `python3 tools/video-run.py new --client <m> --topic "<mavzu>" --format 9x16` | Video ishi uchun **ish maydoni** (scaffold): `assets/ renders/ build.py props.json MANIFEST.md qa.md` — standart tuzilma, mavjudini ustiga yozmaydi |
| | `python3 tools/video-run.py list` · `status <run_id>` · `new --force` | Run'lar ro'yxati · nima bor/nima yetishmayapti · skeletlarni yangilash (eskisi `_archive/`) |
| **brain-graph** | `python3 tools/brain-graph.py build` | Grafni wikilinklardan quradi (**0 token, lahzali**) — graf eskirmaydi |
| **gy.cmd** | `tools\gy.cmd query "savol" --budget 1200` | Bilim grafidan javob (munosabat kerak bo'lganda) |

## Tekshiruv

| Asbob | Buyruq | Nima qiladi |
|-------|--------|-------------|
| **vault-audit** | `python3 tools/vault-audit.py [--gate\|--write]` | Bilim qatlami: frontmatter, YAML, wikilink, orphan, Delivery Gate (`--gate`) va INDEX auto-fix (`--write`) |
| **tyrion-shield** | `python3 tools/tyrion-shield.py scan` | **ECC AgentShield analogi**: sirlar (.env), hook/MCP, barcha agent Prompt Defense va skill tekshiruvi |
| **instincts** | `python3 tools/instincts.py list / add / promote / check` | **ECC Continuous Learning (`/learn`)**: tasdiqlangan marketing instinktlari reestri |
| **catalog check** | `python3 tools/catalog.py check` | Katalog haqiqatga mos keladimi (farq bo'lsa xato kodi) |
| **catalog drift** | `python3 tools/catalog.py drift` | Nusxalar kanonikdan farq qiladimi (agent/buyruq) |
| **hook dod** | `python3 hooks\tyrion-hook.py dod` | Topshirish darvozasi: doctor + ingest, faqat deterministik dalil |
| **skill-search check** | `python3 tools/skill-search.py check` | Skill ↔ agent ulanishi ikki tomonlama butunmi (uzilgan ulanish = xato kodi) |
| **skill-eval** | `python3 tools/skill-eval.py` · `python3 tools/skill-eval.py golden` | Xulq stsenariylari · router aniqligi (so'zlashuv tilidagi savollar to'plami) |
| **intent_rules** | `tools/intent_rules.py` | Routerning nomli maqsad qoidalari (modul; `golden` bilan tekshiriladi) |
| **testlar** | `python3 -m pytest -q tests` | Asboblar uchun testlar |

## Tuzatish

| Asbob | Buyruq | Nima qiladi |
|-------|--------|-------------|
| **catalog build** | `python3 tools/catalog.py build` | `manifests/catalog.json` ni qayta yozadi |
| **catalog sync-mirrors** | `python3 tools/catalog.py sync-mirrors` | Nusxalarni kanonikdan qayta quradi (eskisi `archive/` ga) |
| **catalog sync-claims** | `python3 tools/catalog.py sync-claims` | Hujjatlardagi raqamlarni katalogga moslashtiradi |
| **install-hooks** | `python3 tools/install-hooks.py [--dry-run]` | Hook va buyruqlarni `.claude/` ga o'rnatadi (mavjudlarini o'chirmaydi) |

## Qoida

1. **Kanonik manba bitta** — `catalog.py` doim fayl tizimini o'qiydi, qo'lda yozilgan ro'yxatga ishonmaydi.
2. **Nusxa qo'lda tahrirlanmaydi** — `.claude/agents/`, `.claude/commands/` generatsiya/ko'chirish natijasi.
3. **Hech narsa o'chirilmaydi** — eski nusxa `archive/` ga ko'chiriladi.

