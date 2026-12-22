---
name: skill-router
description: "Skill router — agent ishni boshlashdan oldin 'skill talash so'rovi' chiqaradi va faqat o'ziga ulangan skill bo'yicha ishlaydi; ulanish frontmatter orqali, tekshiruv tools/skill-search.py bilan"
tags: [skill, agent, router, protokol]
source: "2026-09-21 Tyrion ishi (video-producer + 2 skill); tools/skill-search.py sinovlari"
source_status: verified
updated: 2026-09-21
---

# Skill router (agent ↔ skill ulash protokoli)

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

> Bog'lanishlar: [[sop-xarita]] · [[20-token-gigiyena]] · [[AGENTS.md]] · [[50-topshirish-dod]]

## Muammo

Skill papkalari 4 xil joyda yotadi (`skills/`, `.agents/skills/`,
`.claude/skills/`, `.hermes/skills/`) va **qaysi skill qaysi agentga ulanganligi hech qayerda
yozilmagan** edi. Natijada agent ishni "eslab qolgan" uslubda boshlardi: mos skill bor bo'lsa ham
yuklanmasdi, ikki agent bir xil ishni har xil tartibda qilardi.

## Yechim — ikki tomonlama ulanish (attach)

```yaml
# skill: skills/video/references/video-editing.md
attached_agents: [video-producer]
triggers: [montaj, edit qil, kesib ber, ...]     # qidiruv kuchaytirgichi

# agent: agents/video-editor.md
skills: [video-editing, video-motion-graphics]
```

`tools/skill-search.py check` ikki tomonni solishtiradi: skillda `attached_agents` bor-u agentda
`skills:` yo'q bo'lsa (yoki fayl umuman yo'q bo'lsa) — **uzilgan ulanish** deb xato qaytaradi.
Sabab: bir tomonlama ulanish jim buziladi — skill yangilanadi, agent uni topmaydi, ish skillsiz
davom etadi va buni hech kim sezmaydi.

## Ish tartibi (agent uchun majburiy 0-qadam)

1. E'lon: `Skill so'rovi: "<vazifa>" · agent: <nom>`
2. Qidiruv (0 token, LLM'siz, ish papkasi `D:/tyrion`):
   `tyrion_run skill-search brief "<vazifa>" --agent <nom>`
3. Chiqqan `fayl:` yo'lidagi `SKILL.md` o'qiladi va **faqat shu tartib** bo'yicha ishlanadi
   (`qo'shimcha:` ko'rsatgan `references/*.md` — kerak bo'lganda).
4. Mos skill topilmasa (chiqish kodi 1) — **ish boshlanmaydi**: conductor'ga `needs_input`
   qaytariladi. Skillsiz taxminiy ish — taqiqlanadi.

Nega so'rov **chiqariladi**: qidiruv natijasi ko'rinib turadi — conductor va foydalanuvchi qaysi
skill bo'yicha ishlanayotganini biladi; xato routing darhol seziladi.

## Buyruqlar

| Buyruq | Nima qiladi |
|---|---|
| `skill-search.py brief "<vazifa>" --agent <nom>` | agentga ulangan skilllardan eng mosini tanlaydi (so'rov bloki + `fayl:`) |
| `skill-search.py agent <nom>` | agentga ulangan skilllar ro'yxati (ulanishni tekshirish) |
| `skill-search.py search "<vazifa>"` | butun reyestr bo'ylab qidiruv (agent tanlanmagan holat) |
| `skill-search.py list [--layer operator]` | reyestr ko'rinishi |
| `skill-search.py check` | ikki tomonlama ulanish + frontmatter nazorati (doctor ham chaqiradi) |
| `skill-attach.py set <skill> --agents <agent...>` | **ulash** — ikki tomonni ham yozadi (`--dry-run` bilan sinab ko'rish mumkin) |
| `skill-attach.py set <skill> --standalone` | agentsiz skill (konduktor darajasidagi skill, masalan `tyrion`) |
| `skill-attach.py remove <skill> --agent <nom>` | bitta agentdan uzish |
| `skill-attach.py list` | operator skilllar va ularning agentlari |

Chiqish kodlari: `0` — topildi/butun · `1` — topilmadi yoki uzilgan ulanish · `2` — argument xatosi.

Qidiruv vazni: nom (8) → trigger butun so'z (8) → trigger qismi (4) → tavsif (3) → tana (≤2.5),
so'ng **IDF** ko'paytmasi — reyestrda ko'p skillda uchraydigan so'z ("reels", "video") kamroq,
faqat bittasiga xos so'z ("animatsion", "kinetik") ko'proq vazn beradi. Sabab: regressiyada
"animatsion reels yasab ber" so'rovi `video` ga ketib qolgan edi ([[50-topshirish-dod]]).

## Joriy holat (2026-09-21)

- **21 operator skill:** 20 tasi agentga ulangan, 1 tasi `standalone` (`tyrion` — konduktor darajasi).
- **13 agent** skill oladi: `video-producer` (2) · `creative-strategist` (4) · `strategist` (2) ·
  `research-verifier` (2) · `content-planner` (2) va boshqalar.
- **33 platforma skill** (`skills/ads-*`) ulanish talab qilmaydi — ularni
  `skills/audit/references/ads-conductor.md` orchestration routeri boshqaradi.
- Nazorat: `tyrion_run doctor` → "Skill reyestri" qatori (ulanishlar soni va uzilishlar).

## Qoidalar

- **Nusxa emas, havola:** agent charterida skill mazmuni takrorlanmaydi — faqat ulanish yoziladi.
- Yangi skill qo'shilsa: papka `SKILL.md` bilan + `attached_agents` + agentda `skills:` + `check` o'tishi.
- Skill tavsifi (`description`) va `triggers` — qidiruv sifati shu yerga bog'liq; erkin tarzda
  "after effects", "montaj qil" kabi **foydalanuvchi aytadigan so'zlar** yoziladi.
- Har ish oxirida: `tyrion_run skill-search check` va `tyrion_run doctor` — skill qatlami
  sog'ligi boshqa qatlamlar kabi nazoratda ([[50-topshirish-dod]]).

## Bog'liq

- Kanonik agent shartnomasi: [[AGENTS.md]] §2 (Skill router qatori), §6 (ish tartibi), §7 (tekshiruv)
- Operator xotirasi: `MEMORY.md` §2 qoida 10, §4 avto-skill xaritasi
- Misol: `agents/video-editor.md` → `.agents/skills/video/references/video-editing/`, `.agents/skills/video/references/video-motion-graphics/`


## Universal Auto-Router v10.0 (To'liq Kontekst Yuklash va Amaliy Ijro)

- **6-Bosqichli Kanonik Oqim:** `tyrion_run skill-search execute "<vazifa>"` (yoki `route "<vazifa>" --load`) tabiiy tildagi so'rovdan `primary_agent`, `supporting_agents`, `required_skills` va `references_to_load` ni tanlaydi hamda ularning **to'liq matnini (`compiled_context_package`)** yuklaydi.
- **Keshlash (`SessionContextCache`):** Odatiy holatda bitta Python/MCP jarayoni ichida xotirada (`in-memory`) ishlaydi; CLI chaqiruvlar oralig'ida saqlash uchun `--persist-session-cache` (`output/.cache/router_session_cache.json`) yoki `--session-cache-file` ishlatiladi va fayl SHA-256 o'zgarganda avtomatik yangilanadi ([[token-gigiyenasi]], [[bosh-agent-protokoli]]).
