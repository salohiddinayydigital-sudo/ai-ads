# Tyrion 10.0 — operator qo'llanmasi

Bu hujjat Tyrion'dan har kuni foydalanadigan targetolog uchun: qayerda ishlash, ertalabki tekshiruv, hisobga o'zgarish kiritish va muammo chiqqanda nima qilish.

## 1. Ish papkasi

Tyrion plagin papkasiga hech narsa yozmaydi (u yangilanishda almashadi). Mijoz ma'lumotlari siz ishlayotgan loyiha papkasida turadi:

```
<loyiha>/
  .tyrion/            # sizning sozlamalaringiz, /learn saboqlari, MEMORY.md
    config.json       # {"live_execution": "off", "max_changes_per_day": 10}
  clients/<mijoz>/
    data/raw/         # MCP yoki eksportning xom javobi (o'zgartirilmaydi)
    data/metrics.v1.json
    changes/          # change packet'lar va log.jsonl (audit jurnali)
    pulse/            # kunlik pulse hisobotlari
```

Papka tanlash tartibi: `TYRION_WORKSPACE` → Claude Code loyihasi (`CLAUDE_PROJECT_DIR`) → joriy papka.

Yangi mijoz: `/mijoz` yoki "yangi mijoz ochamiz: <nom>". Tyrion `clients/<slug>/` ni yaratadi.

## 2. Eng tez yo'l: fayl tashlang

Ads Manager, Google Ads yoki Yandex'dan CSV yuklab, chatga tashlang va `/tekshir` deb yozing. Sayt havolasi va bitta mijozga to'lashga tayyor summangizni (maqsadli CPA) qo'shsangiz, javob aniqroq bo'ladi. Natija: birinchi gapda qancha pul behuda ketayotgani, keyin eng muhim 3 ta ish, to'liq ro'yxat faylda.

| Savolingiz | Buyruq |
|---|---|
| Qidiruvda qaysi so'zlarga pul ketyapti? | `/minus` + qidiruv so'rovlari hisoboti |
| Saytga kiryapti, nega ariza yo'q? | `/landing <havola>` |
| Bloger shu pulga arziydimi? | `/bloger` + narx, oxirgi postlar ko'rishi, bitta sotuvdan foyda |
| Mijoz "qimmat" desa nima deymiz? | `/sotuv` |

"Tasodif bo'lish ehtimoli 14%" degani: reklama aslida yaxshi bo'lsa ham, 100 holatdan 14 tasida shunday natija chiqadi. Foiz katta bo'lsa, o'chirishga shoshilmang.

Buyruqni eslab qolish shart emas. Oddiy tilda yozsangiz, Tyrion mutaxassisni o'zi tanlaydi.

## 3. Ertalabki triage (5–10 daqiqa)

`/morning-triage <mijoz>` deb yozing yoki oddiy tilda so'rang: "ertalabki triage, <mijoz>".

Tyrion quyidagilarni bajaradi (hammasi faqat o'qish):

1. Meta MCP ulangan bo'lsa, `ads_get_ad_entities` orqali oxirgi 28 kunni kunlik qatorlar bilan o'qiydi. Ulangan bo'lmasa, Ads Manager eksportini so'raydi.
2. Xom javobni qanday kelgan bo'lsa shunday `clients/<mijoz>/data/raw/` ga saqlaydi va `normalize meta_mcp --merge` bilan `metrics.v1` ga qo'shadi.
3. `pulse` ishga tushadi: CPA/CPL drift, charchoq, tracking uzilishi, pacing, sarf sakrashi. Lid, qo'ng'iroq, Direct yozishma va xarid alohida hisoblanadi: qo'ng'iroq reklamasining puli lid narxiga qo'shilmaydi.
4. `ad-export-analyzer --days 7` har reklama uchun qaror beradi: KILL / HOLD / ITERATE / SCALE.

Natijani o'qishda nimaga qarash kerak:

- Har raqam yonida dalil yorlig'i bo'ladi: `MEASURED_ACCOUNT_DATA` (hisobdan), `USER_PROVIDED` (siz bergan), `HEURISTIC_PRIOR_MODEL` / `ASSUMPTION` (taxmin). Yorliqsiz raqamga ishonmang.
- `pagination_incomplete: true` chiqsa, ma'lumot to'liq emas. Xulosa qilishdan oldin qolgan sahifalarni oldiring.
- `insufficient_data`: konversiya kam, hozircha qaror qilmang.

## 4. Hisobga o'zgarish kiritish

### Standart rejim: `live_execution = off`

Tyrion hisobga o'zi yozmaydi. U o'zgarish paketini (change packet) tayyorlaydi: nima o'zgaradi, nega, oldingi holat va qanday qaytariladi. Paketni Ads Manager'da o'zingiz bajarasiz.

Claude'ga "o'zing qil" desangiz, Meta asbobi ishlashidan oldin oyna chiqadi. Unda nima bo'lishi oddiy tilda yoziladi, masalan: "OSHIRADI: ad set «Qo'ng'iroq» kunlik byudjeti 10.00 → 13.00 USD (+30%)". Summa va nom siz aytgandek bo'lsagina ruxsat bering. Bir marta bergan roziligingiz faqat shu o'zgarishga amal qiladi. Rasm yuklash kabi pul sarflamaydigan qadamlarda oyna chiqmaydi.

### Tasdiq bilan ijro: `live_execution = approve`

Yoqish uchun uchta yo'l bor (birini tanlang):

- plagin sozlamasida `live_execution` → `approve`;
- `<loyiha>/.tyrion/config.json` faylida `"live_execution": "approve"`;
- muhit o'zgaruvchisi `TYRION_LIVE_EXECUTION=approve`.

Bu rejimda tartib quyidagicha:

1. Tyrion entity'ning hozirgi holatini MCP orqali o'qiydi va paket qoralamasini ko'rsatadi: masalan, "Reklama A: ACTIVE → PAUSED, sabab: CPL 7 kunda +180%, qaytarish: ACTIVE".
2. Siz chatda javob berasiz ("ha" yoki "yo'q"). Javobingiz paketga so'zma-so'z yoziladi.
3. Tyrion MCP asbobini **aynan** paketdagi argumentlar bilan chaqiradi. Claude Code baribir ruxsat so'raydi. Oynada paketning qisqacha mazmuni turadi, oxirgi qaror o'sha tugmada.
4. Bajarilgach, natija `changes/log.jsonl` ga yoziladi. Tyrion entity'ni qayta o'qib, holat kutilganday ekanini tekshiradi (`live verify`).
5. Qaytarish kerak bo'lsa: "oxirgi o'zgarishni qaytar". Bunda yangi paket tuziladi va u ham alohida tasdiq talab qiladi.

Har doim taqiqlangan narsalar:

- o'chirish, `DELETED` yoki `ARCHIVED` holatiga o'tkazish, draftni tashlab yuborish;
- tasdiqlanmagan yoki tasdiqdan keyin o'zgartirilgan chaqiruv;
- 24 soatdan eski yoki allaqachon bajarilgan paket;
- bir entity byudjetini kuniga jami +20% dan ortiq oshirish;
- bir mijoz uchun kuniga 10 tadan ortiq o'zgarish (`max_changes_per_day`).

Holatni ko'rish: "jonli ijro holati" deb so'rang (`spend-guard live status`). Javobda rejim, bugungi o'zgarishlar va kutayotgan paketlar chiqadi.

Bitta cheklovni bilib qo'ying: "tasdiq" fayldagi yozuv xolos, uni model ham yozishi mumkin. Haqiqiy himoya — Claude Code'ning har bir yozishdan oldingi ruxsat oynasi. Shuning uchun Meta yozish asboblariga hech qachon "doim ruxsat" bermang.

## 5. O'rganish va xotira

- `/learn` — kampaniyadan chiqqan saboqni saqlaydi (`.tyrion/instincts.json`). Saboq tasdiqlangach, `.tyrion/MEMORY.md` ga ko'tariladi va keyingi sessiyalarda eslatiladi.
- Saboqlar loyihangizda qoladi: plagin yangilanganda yo'qolmaydi.

## 6. Muammo bo'lsa

| Belgi | Nima qilish kerak |
|---|---|
| Hook "Python topilmadi" deydi | Python 3.10+ o'rnating. Windows'da `py -3` ishlashini tekshiring yoki `TYRION_PYTHON` ga to'liq yo'l bering |
| `tyrion-core` MCP ulanmadi | `/doctor` ni ishga tushiring; Claude Code'ni qayta oching |
| Router noto'g'ri mutaxassisni tanladi | So'rovni aniqroq yozing ("ertalabki triage", "CPL oshdi") yoki agent nomini ayting |
| Javobda yorliqsiz raqamlar | Stop hook modeldan javobni bir marta yorliqlar bilan qayta yozishni so'raydi; baribir bo'lmasa, manbasini so'rang |
| `normalize` "level noma'lum" deydi | MCP so'rovidagi `level` ni bering (`--level ad`) |
| PDF chiqmadi | Chrome yoki Edge kerak; joyi boshqacha bo'lsa `TYRION_CHROME` ga to'liq yo'l bering. HTML fayl baribir tayyor bo'ladi |
| Jonli o'zgarish rad etildi | Rad etish sababini o'qing (muddat, xesh, limit, o'chirish). Kerak bo'lsa yangi paket tuzdiring |

Batafsil: `hooks/README.md` (hook'lar va muhit o'zgaruvchilari), `skills/connect/references/meta-ads-mcp.md` (Meta MCP tartibi), `rules/40-xavfsizlik-va-hisob.md`, `rules/00-manba.md`.
