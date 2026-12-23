<p align="center">
  <img src="./assets/tyrion-banner.svg" alt="Tyrion" width="100%" />
</p>

# Tyrion v10.1 — AI yordamchingiz ichidagi reklama jamoasi

[![Version](https://img.shields.io/badge/version-10.1.1-7C3AED.svg)](./CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)

<!-- tyrion:catalog agents=22 skills=22 wiki=101 playbooks=9 contexts=6 commands=51 rules=9 tools=39 -->

Nima kerakligini oddiy tilda yozasiz: o'zbekcha, ruscha yoki inglizcha. Tyrion kerakli mutaxassisni o'zi tanlaydi, **har bir raqamni kod bilan hisoblaydi**, javobni avval oddiy so'z bilan beradi va sizdan tasdiq olmasdan jonli hisobga tegmaydi. Claude Code, Codex, Cursor va Windsurf'da ishlaydi.

## O'rnatish

```bash
/plugin install tyrion --marketplace salohiddinayydigital-sudo/ai-ads
```

Python 3.10–3.13 va Node 18+ kerak. Reklama hisobisiz sinab ko'rish:

```bash
python3 tools/tyrion.py demo
```

## Nimadan boshlash

Ads Manager'dan yuklangan fayllar va sayt havolasini chatga tashlab, `/tekshir` deb yozing. Eng ko'p pul ketayotgan joydan boshlab tartiblangan bitta ishlar ro'yxati chiqadi. Uni HTML yoki PDF qilib mijozga yuborsa bo'ladi.

| Nima kerak | O'z so'zingiz bilan ayting yoki shuni yozing |
|---|---|
| Pul qayerga behuda ketayotganini topish | `/tekshir` + CSV fayllar, maqsadli CPA, havola |
| Bugun nimani o'chirish, nimani ko'paytirish | `/morning-triage` |
| Google va Yandex'da keraksiz so'rovlarni to'xtatish | `/minus` + qidiruv so'rovlari hisoboti |
| Saytga kirib, nega ariza qoldirmayotganini bilish | `/landing <havola>` |
| Bloger yoki kanal shu pulga arziydimi | `/bloger` |
| "Qimmat", "o'ylab ko'raman" va jim qolgan lidlar | `/sotuv` |
| Reklama matni, hook, video ssenariy | `/kreativ`, `/video-ssenariy` |
| Mijozga hisobot | `/hisobot`, `/client-update` |

Agent, skill yoki asbobni siz tanlamaysiz.

## Qanday fayllarni o'qiydi

Meta, Google Ads va Yandex Direct eksportini qanday yuklangan bo'lsa, shundayligicha: vergul yoki nuqta-vergul, tab, UTF-16, sarlavha ustidagi ortiqcha qatorlar, `1 234,56` va `1,234.56` ko'rinishidagi sonlar; ustun nomlari inglizcha, ruscha yoki o'zbekcha. Ustun yetishmasa, taxmin qilmaydi, shuni aytadi.

Jonli ulanish (yaxshisidan boshlab):

1. **Rasmiy Meta Ads MCP** (OAuth) — `https://mcp.facebook.com/ads` *(Meta hujjatidan tekshirilgan, 2026-11-19)*.
2. **Google Ads MCP** — [googleads/google-ads-mcp](https://github.com/googleads/google-ads-mcp).
3. Graph API token (`META_ACCESS_TOKEN`), keyin CSV/JSON eksport, keyin skrinshot.

Batafsil: [docs/integrations.md](docs/integrations.md).

## Nima qilmaydi

- **Jonli hisobni o'zicha o'zgartirmaydi.** Yozish so'rovlarini hook ushlaydi: yangi, tasdiqlangan va orqaga qaytarish rejasi bor o'zgarish paketi kerak. Bu himoyaning chegaralari: [hooks/README.md](hooks/README.md).
- **Taxminni fakt qilib ko'rsatmaydi.** Raqam yonida manbasi turadi: hisobdan o'lchangan, siz bergan yoki taxminiy.
- **Reklamani shoshilib "o'lgan" demaydi.** Konversiya nol bo'lsa, bu shunchaki omadsizlik bo'lish ehtimolini ko'rsatadi; ma'lumot kam bo'lsa, "kuting" deydi.

## Tarkib

**22 ta ixtisoslashgan agent**, **22 ta platforma va marketing skilli**, **51 ta slash buyruq**, **39 ta 0-token deterministik Python CLI asbob**, bilim qaydlari va bozor paketlari. O'zbekiston paketi (Telegram, amoCRM, Payme/Click, bo'lib to'lash) `market=uz` bo'lganda yuklanadi.

- Kundalik ish tartibi: [docs/operator-runbook.uz.md](docs/operator-runbook.uz.md)
- Eski versiyadan o'tish: [MIGRATION.md](MIGRATION.md)
- Nima o'zgardi: [CHANGELOG.md](CHANGELOG.md)

## Litsenziya

[MIT](./LICENSE) · [NOTICE](NOTICE) · [THIRD_PARTY.md](THIRD_PARTY.md)
