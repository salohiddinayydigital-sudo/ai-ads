---
name: hooks-readme
description: Tyrion hook qatlami — deterministik nazorat, nima uchun faqat o'lchanadigan dalil ishlatiladi
tags: [hooks, avtomatika, sifat]
source: "ECC delivery-gate naqshi (skills/delivery-gate/SKILL.md) asosida Tyrion uchun (2026-09-16)"
updated: 2026-11-12
---

# 🪝 HOOK QATLAMI

> Hook har sessiyada ishlaydi va **kontekstga matn qo'shadi** — shuning uchun faqat
> o'lchanadigan dalil ishlatiladi: fayl bor/yo'q, sana, regex, exit kod. LLM hukmi yo'q.

## Nima ishlaydi

| Hodisa | Skript | Nima qiladi | Bloklaydimi |
|--------|--------|-------------|-------------|
| `SessionStart` | `tyrion-hook.py brief` | 1 qator holat: qayd/agent soni, drift, loyiha xotirasi (`.tyrion/MEMORY.md`); graf eskiligi faqat maintainer rejimida | yo'q |
| `UserPromptSubmit` | `tyrion-hook.py route` | aniq reklama so'rovida 1 qatorli marshrut maslahati; faqat foydalanuvchi so'zlari tahlil qilinadi (`<system-reminder>` tashlanadi). Tyrion ish papkasidan tashqarida (plagin boshqa loyihada) kod/plagin haqidagi gaplarda jim turadi; kamida bitta reklama so'zi kerak (`ai-ads` kabi nomlar hisoblanmaydi) | yo'q |
| `PreToolUse` (Edit/Write/MultiEdit) | `tyrion-hook.py guard --warn-only --quiet` | sir fayllari (`.env`, kalit, sertifikat) va generatsiya fayllariga (`catalog.json`, `graph.json`) yozishni tekshiradi | **faqat `strict` profilida** (exit 2); `standard` da ogohlantiradi |
| `PreToolUse` (MCP yozish asboblari: `ads_create/update/activate/apply/duplicate/delete/creative/dataset_send/…`, Google `assets_*`, `labels_manage_*`, boshqa reklama serverlarining yozish asboblari) | `tyrion-hook.py spend` (mantiq: `tools/spend_gate.py`) | `clients/<slug>/changes/<id>.json` dagi tasdiqlangan `change-packet.v1` ni tekshiradi: `approved_by_user: true`, 24 soatdan yangi, rollback rejasi, `call: {tool, args}` chaqiruvning o'zi bilan **aynan bir xil** (`spend-guard packet-new` yozadi; `call` bo'lmagan paket faqat taklif), hali ishlatilmagan (tasdiq bir martalik), `spend-guard.py packet` o'tadi. So'rov matni chaqiruvning o'zidan tuziladi; fayl yuklash va sinov (preview) chaqiruvlari so'ramasdan o'tadi. Chaqiruvni o'qib bo'lmasa yoki tekshiruvda xato chiqsa ham jim o'tkazilmaydi: **ask** yoki **deny** | `strict` — **deny**; `standard` — **ask**; `minimal` — o'chirilgan; o'qish asboblari o'tadi. **`live_execution=approve` (v9)** bo'lsa har profilda `change-packet.v2` shartnomasi: aynan shu chaqiruv (tool+args sha256) tasdiqlangan, muddati o'tmagan, bajarilmagan bo'lsa **ask** (Claude Code baribir so'raydi), aks holda **deny**; delete/ARCHIVED/DELETED/draft discard doim **deny** |
| `PostToolUse` (o'sha MCP yozish asboblari) | `tyrion-hook.py spend-post` (ID: `post:spend`) | faqat `live_execution=approve`: mos packetni bajarilgan deb belgilaydi, `clients/<slug>/changes/log.jsonl` ga yozadi va `spend-guard live verify` ni eslatadi; `off` da launcher Python'ni ishga tushirmaydi | yo'q |
| `PostToolUse` (Edit/Write) | `tyrion-hook.py ingest` | yangi qayd `INDEX.md` da bormi, `LOG.md` bugun yangilanganmi | yo'q (ogohlantiradi) |
| `Stop` | `tyrion-hook.py dod --warn-only` | topshirish darvozasi: `doctor` xatolari + ingest | yo'q (ogohlantiradi) |
| `Stop` | `tyrion-hook.py evidence` (ID: `stop:evidence`, v9) | faqat Tyrion ish papkasida: oxirgi javobda ≥ 2 KPI raqami (CPA, CPL, CTR, ROAS …) bo'lsa-yu, birorta dalil yorlig'i yoki `Manba:` satri bo'lmasa, modeldan javobni bir marta yorliqlar bilan qayta yozishni so'raydi (kod bloklari va dev gaplar hisobga olinmaydi; `stop_hook_active` da takrorlanmaydi) | `decision: block` bir marta; `minimal` da o'chiq; boshqa loyihalarda launcher Python'ni ishga tushirmaydi |

## Nimani majburlaydi va nimani MAJBURLAMAYDI

Halol chegara: hook — bu **fayl nomi/yo'li bo'yicha** tekshiruv, xavfsizlik devori emas.

| Himoya | Majburlanadi? | Qanday |
|--------|---------------|--------|
| Sir faylga yozish (`.env`, `.env.*`, `*.pem`, `*.key`, `id_rsa`, `credentials.json`, `secrets.*`, `.netrc` ...) | `strict` — **ha** (exit 2, tool bloklanadi); `standard` — faqat **ogohlantirish** (stderr); `minimal` — hook o'chirilgan | `TYRION_HOOK_PROFILE=strict`. `.env.example/.sample/.template` ruxsat. `hooks.json` dagi `--warn-only` sirlarga ta'sir qilmaydi (strict baribir bloklaydi) |
| Generatsiya fayllariga qo'lda yozish (`manifests/catalog.json`, `graphify-out/graph.json`) | `strict` — ha; `standard` — hooks.json `--warn-only` bilan ogohlantirish | `catalog.py build` ishlating |
| Spend-Guard: MCP yozish asboblari (`ads_create_*`, `ads_update_entity`, `ads_activate_entity`, `ads_duplicate_entity`, `ads_delete_*`, `ads_creative_*`, `ads_apply_recommendation`, `ads_dataset_send_events`, hamkorga ruxsat so'rovi yuborish, Google `assets_*`; boshqa reklama MCP serverlarida (server nomida `ads`, `facebook`, `meta`, `adwords` yoki `yandex-direct` bo'lsa) nomi yozish fe'li bilan boshlanadigan asboblar) | `strict` — **ha** (`deny`); `standard` — **so'raydi** (`ask`) | `hooks.json` PreToolUse matcher + `tools/spend_gate.py`. **Chegara:** packet — fayl; `approved_by_user` ni model ham yozishi mumkin, hook insonning haqiqiy roziligini isbotlay olmaydi. Hook `allow` qaytarmaydi (valid packet bo'lsa jim o'tkazadi), shuning uchun Claude Code'ning o'z ruxsat so'rovi saqlanadi. Rasmiy Meta MCP'da undo yo'q — rollback majburiy. Server nomida reklama platformasi ko'rinmasa (masalan `my-server`) va asbob `ads_` bilan boshlanmasa — ushlanmaydi: serverni ulaganda nomiga `ads` qo'shing. Bash/curl orqali to'g'ridan-to'g'ri Graph API chaqirig'i ushlanmaydi |
| Sir **mazmuni** (kod ichiga yopishtirilgan token) | Yo'q | `tools/tyrion-shield.py scan` va `doctor.py` qo'lda/CI da ishlaydi; hook faylni o'qimaydi |
| Bash orqali yozish (`echo X > .env`, `sed -i`) | Yo'q | `pre:guard` faqat `Edit`, `Write`, `MultiEdit` ga ulangan |
| Sessiya oxiri `dod`, `post:ingest` | Yo'q (ogohlantiradi) va faqat maintainer rejimida (`TYRION_DEV=1` yoki ombor ildizi) | — |
| Hook xatosi | Fail-open: muhit xatosida (python topilmadi va h.k.) exit 0; `strict` da exit 2 | `run-hook.cjs` |

`TYRION_DISABLED_HOOKS=pre:guard` yoki `minimal` profili himoyani butunlay o'chiradi — bu foydalanuvchi qarori.

### Muhit o'zgaruvchilari (v9)

| O'zgaruvchi | Nima qiladi |
|---|---|
| `TYRION_PYTHON` | Hook va MCP uchun Python yo'li (birinchi tekshiriladi). Bo'lmasa: Windows — `py -3` → `python` → `python3` (Store stub'lardan qochish uchun), boshqa OS — `python3` → `python`. Talab: ≥ 3.10. Tanlov 24 soat temp papkada keshlanadi (PATH bo'yicha); interpreter yo'qolsa qayta qidiriladi |
| `TYRION_WORKSPACE` | Mijoz ma'lumotlari (`clients/`, `outputs/`) yoziladigan papka. Bo'lmasa `CLAUDE_PROJECT_DIR`, keyin joriy papka. Plagin papkasiga hech qachon yozilmaydi (yangilanishda o'chadi). O'rnatilgan bo'lsa, hook bu papkani "Tyrion ish papkasi" deb hisoblaydi |
| `TYRION_LIVE_EXECUTION` | `off` (default) yoki `approve`. Tartib: shu env → plagin sozlamasi `live_execution` (`CLAUDE_PLUGIN_OPTION_LIVE_EXECUTION`; source_status: unverified) → `<loyiha>/.tyrion/config.json` `{"live_execution": "approve", "max_changes_per_day": 10}` → `off`. Noma'lum qiymat = `off` |
| `TYRION_HOOK_PROFILE` | `minimal`, `standard` (default) yoki `strict`. Bo'lmasa plagin sozlamasi `hook_profile` olinadi |
| Plagin sozlamasi `hooks_enabled` | `false` qilinsa hamma hook o'chadi. Bitta istisno: jonli ijro (`approve`) yoqilgan bo'lsa Spend-Guard darvozasi ishlayveradi, uni o'chirish uchun avval jonli ijroni o'chiring |
| `TYRION_MARKET` | Bozor (`uz`, `us`, `eu` …). Bo'lmasa plagin sozlamasi `default_market`, u ham bo'lmasa `global`. Matnda bozor aniq ko'rinsa, o'sha ustun |
| Tyrion ish papkasi | repo'ning o'zi, `.tyrion/` yoki `clients/` papkasi bor loyiha: route hook bu yerda routerning o'z qaroriga tayanadi |
Chiqish kodi siyosati (barcha asboblar): `0` o'tdi · `1` darvoza bloklandi · `2` validatsiya xatosi yoki hook bloki.

Qo'lda **qat'iy** rejim (ishni bloklaydi, exit 1):

```powershell
python3 hooks/tyrion-hook.py dod              # to'siq bo'lsa exit 1
python3 hooks/tyrion-hook.py ingest           # faqat ingest
```

## O'rnatish

```powershell
python3 tools/install-hooks.py --dry-run      # nima qo'shilishini ko'rsatadi
python3 tools/install-hooks.py                # .claude/settings.json ga qo'shadi (nusxa olib)
python3 tools/install-hooks.py --target "claude-ads-main\.claude\settings.json"
```

`install-hooks.py` mavjud hook'larni **o'chirmaydi** — faqat o'zinikini qo'shadi (takrorlamaydi),
avval `settings.json.bak` nusxasini oladi.

## Nega Stop hook bloklamaydi

Har to'xtashda qat'iy tekshiruv ishni to'xtatib qo'yardi (katalog har tahrirdan keyin eskiradi).
Shuning uchun hook **ogohlantiradi**, qat'iy darvoza esa qo'lda yoki haftalik auditda ishlatiladi.

**Bog'liq:** [[AGENTS.md]] · [[50-topshirish-dod]] · [[tools/README|asboblar]] · [[haftalik-audit]]
