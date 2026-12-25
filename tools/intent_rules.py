"""intent_rules — foydalanuvchi MAQSADINI aniqlaydigan shaffof qoidalar (0 token, deterministik).

Nega kerak: skill matnidagi so'z o'xshashligi "minus so'zlar", "oylik hisobot" yoki "reklamam pul yemayapti"
kabi oddiy gaplarda adashadi. Bu yerda har qoida bitta maqsadni bildiradi: qaysi agent, qaysi skill va qaysi
so'z-belgilar birga kelganda. Birinchi mos kelgan (eng yuqori ustuvorlikdagi) qoida yutadi va uning `id` si
router javobida ko'rinadi — "nega bu agent tanlandi" degan savolga aniq javob bor.

Matn tayyorlash: kichik harf, apostroflar olib tashlanadi (`so'z` = `soz` = `so‘z`), kirill matnga lotin
transliteratsiyasi qo'shiladi. Shuning uchun naqshlar apostrofsiz yoziladi.

Qoida qo'shish: `RULES` ga qator qo'shing, so'ng `python3 tools/skill-eval.py golden` bilan aniqlikni tekshiring.
"""

from __future__ import annotations

import re
from typing import Any, NamedTuple

_APOS = re.compile(r"['`ʻʼ‘’´\u02bb\u02bc]")
_CYR = str.maketrans({
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo", "ж": "j", "з": "z", "и": "i", "й": "y",
    "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f",
    "х": "x", "ц": "ts", "ч": "ch", "ш": "sh", "ъ": "", "ь": "", "э": "e", "ю": "yu", "я": "ya", "ў": "o", "қ": "q",
    "ғ": "g", "ҳ": "h", "ы": "i",
})


# Og'zaki yozuv -> adabiy shakl. Odamlar telefonda shunday yozadi: "nma qilay", "klent", "nechchi pul", "gugl".
_SPOKEN = tuple((re.compile(a), b) for a, b in (
    (r"\bn[iey]?ma(ga|ni|lar\w*)?\b", r"nima\1"), (r"\bk[il]*[ie]+nt(?!er|r)", "klient"), (r"\bnech+i\b", "necha"), (r"\bqanaqa(si)?\b", "qanday"),
    (r"\bgugl\w*", "google"), (r"\binsta(ga|da|ni|m)?\b", "instagram"), (r"\byand[ei]ks", "yandex"), (r"\b(vot|vo)t?i\b", "yapti"),
    (r"(\w)(vot|vo|yo)t?ti\b", r"\1yapti"), (r"\bfb\b", "facebook"), (r"\btg\b", "telegram"), (r"\boperatorlarim", "operator"), (r"\bmln\b", "million"),
))


def normalize(text: str) -> str:
    low = _APOS.sub("", str(text or "").lower()).replace("ё", "е")
    low = re.sub(r"\s+", " ", low).strip()
    for rx, to in _SPOKEN:
        low = rx.sub(to, low)
    if re.search(r"[а-яўқғҳ]", low):
        low = f"{low} | {low.translate(_CYR)}"
    return f" {low} "


# --- Lug'at: bitta tushuncha = bitta naqsh (UZ lotin/kirill, RU, EN) --------------------------------------------- #
V: dict[str, str] = {
    # obyektlar
    "ad": r"reklam|реклам|\bads?\b|advert|объявлен|\belon|kampani|кампани|campaign|\btarget|таргет|kabinet|кабинет|akkaunt|аккаунт|account|\bbm\b|\bбм\b|\bhisob(im|ni|da|lar)",
    "campaign": r"kampani|кампани|campaign|ad ?set|адсет|group of ads",
    "platform": r"\bmeta\b|facebook|фейсбук|instagram|инстаграм|google|гугл|tiktok|тикток|telegram ads|телеграм эдс|yandex|яндекс|youtube|ютуб|linkedin|\bvk\b|\bвк\b|reddit|snapchat|pinterest|apple search|app ?store|play market|amazon",
    "client": r"mijoz|\bklient|мижоз|клиент|client|заказчик|buyurtmachi",
    "lead": r"\blid|\blead|лид|заявк|zayavk|murojaat",
    "sales": r"sotuv|sotish|sotib ol|продаж|sales|\bsale\b|savdo|xarid|покуп",
    "creative": r"kreativ|creativ|креатив|banner|баннер|\brasm|картин|изображ|\bimage|dizayn|дизайн|design|visual|vizual",
    "text": r"\bmatn|\btekst|(?<!кон)текст|\bcopy\b|copywrit|копирайт|headline|sarlavh|заголов|slogan|слоган|\bhooks?\b|\bхук(и|ов|а)?\b|\bxuk|primary text",
    "video": r"video|видео|reels|рилс|shorts|шортс|\bugc\b|rolik|ролик|tiktok uchun|монтаж|montaj",
    "script": r"skript|ssenar|stsenar|script|скрипт|сценари|storyboard|raskadrovka|раскадров",
    "post": r"\bpost(lar|ni|ga|i|im)?\b|\bposts\b|посты?\b|постов|karusel|карусел|carousel|stories|storis|сторис|highlights|\bbio\b|шапк",
    "content": r"kontent|контент|content",
    "blogger": r"bloger|blogger|блогер|influens|influenc|инфлюенс|лидер мнений|\bkol\b|creator",
    "competitor": r"raqobat|raqib|konkurent|конкурент|competitor|rival",
    "landing": r"landing|lending|лендинг|\bsayt|сайт|web ?site|sahifa|страниц|checkout|\bpage\b|oformlenie|корзин",
    "keyword": r"kalit ?s[ou]z|ключев\w* (слов|фраз)|keyword|qidiruv ?s[ou]z|search ?(term|quer)|поисков\w* (запрос|фраз)|n-?gram|semantik yadro|семантическ",
    "negative": r"minus[ -]*(s[ou]z|slov|slava|fraz|kalit)|минус[ -]*(слов|фраз)|negative keyword|\bnegatives\b",
    "report": r"hisobot|otch[iyeo]?t|отч[её]т|\breport",
    "audience": r"auditor|audio?turiya|аудитор|audience|lookalike|\blal\b|лукалайк|похож\w* аудит|qiziqish|(?<!п)интерес|\binterest|retarget|ремаркет|ретаргет|targeting|таргетинг|kimga (\w+ )?(kor|reklama)|kimlarga|кому (показ|реклам|крут)|who (should|to) (see|target)|show (it|ads) to|segment|сегмент|custom audience",
    "budget": r"byudjet|budjet|бюджет|budget|\bdollar|\$|\bstavka|ставк\w|\bbid\b|spend\b|xarajat|расход|затрат",
    "tracking": r"pixel|piksel|пиксел|\bcapi\b|conversions? api|\butm\b|\bga4\b|google analytics|\bgtm\b|tag manager|метрик[аеиу]\b|metrika|tracking|treking|трекинг|server[- ]?side|event_id|\bemq\b|событи|\bevents?\b|atribut|атрибуц|attribut",
    "crm": r"\bcrm|\bсрм|amocrm|bitrix|битрикс",
    "file": r"\bcsv\b|\bxlsx?\b|excel|eksel|эксел|\bfayl|файл|eksport|экспорт|export|vigruzka|выгруз|jadval|таблиц|google sheet",
    "caller": r"menejer|менеджер|manager|sotuvchi|продав|sales ?(rep|person|team|man)|operator|оператор|otdel prodaj|отдел\w* продаж",
    "call": r"qongir|telefonda|zvonok|звон[ок]|\bcall|созвон|обзвон|телефону",
    "objection": r"etiroz|возражен|objection|qimmat de|oylab kor|подумаю|\bдорого\b|expensive",
    "dm": r"dire[ck]t|директ\w*|\bdm\b|\bdms\b|whats ?app|ватсап|вотсап|telegram(da)? (bot|yoz)|\bbot(i|da|ga)?\b|\bбот|chatbot|чат-?бот|avtojavob|автоответ|auto ?repl",
    "form": r"lead ?form|lid ?form|лид[ -]?форм|instant form|\bforma(?!t)|анкет|quiz|kviz|квиз",
    "policy": r"qonun|закон|legal|\blaw|compliance|qoidalar|правил\w|polic|политик\w рекл|mumkinmi|можно ли|разреш\w* ли|запрещ|taqiq|allowed|can i (advertis|run|promot)|bolad?imi\b|litsenziya|лиценз|\bgdpr\b|maxsus toifa|special ad categor",
    "sensitive": r"tibb|dori|лекарств|medic|\bbad\b|\bбад|klinik|клиник|kredit|кредит|loan|qarz|займ|crypto|kripto|крипт|alkogol|алкогол|tamaki|vape|вейп|gambl|kazino|казино|bukmeker|ozdir|похуде|weight loss|slimming|supplement|siyosiy|политическ|onlyfans|adult",
    "ban": r"blok(lan|la[dbsy]|ka)|заблок|блокиров|\bban(ned)?\b|забан|chekla|ограничен|огранич\w* (аккаунт|реклам|кабинет)|restrict|disabled|rad (et|qil)|отклон|reject|disapprov|apellyats|апелляц|appeal|нарушен\w* правил|policy violation",
    # harakatlar
    "check": r"tekshir|audit|аудит|korib chiq|проверь|провер[кя]|review|tahlil|analiz|анализ|разбер|разбор|посмотри|diagnos|диагност|baho(la| ber)|оцени|\bcheck\b|analy[sz]|nima xato|qanday ahvol|yaxshimi|yaxshi ishla",
    "write": r"\byoz|\bnapishi|напиши|\bwrite|придумай|generatsiya|сгенер|generate|yarat|создай|ga? kerak|\bkerak\b|\bнуж[енн]|variant|вариант|\bidea|goya|иде[яи]|taklif qil",
    "calc": r"hisobla|посчита|рассчит|расч[её]т|calculat|compute|qancha|сколько|how much|nech(a|ta|pul)|nisbat|foyda|прибыл|profit|окуп|rentabel",
    "many": r"\bplan|\bреж[аи]|\breja|план|strategi|стратег|strategy",
    # qisqa shikoyatlar: kim/nima + "yo'q, kam, tushib ketdi, to'xtadi"
    "want": r"\blid|\blead|лид\w*|заявк|заявок|ariza|buyurtma|заказ|\borders?\b|murojaat|savdo|sotuv|продаж|\bsales\b|zapis|записей",
    "people": r"mijoz|klient|клиент|xaridor|покупател|customer|client|bemor|пациент|patient|oquvchi|talaba|ученик|учащи|студент|student|mehmon|гостей|guests?\b|abituriyent|\bodam(lar)? kel",
    "few": r"\byoq\b|\bkam\b|kamay|\bozay|\btushib|\btushdi|\btushmay|kelmay|kelmadi|\btoxta|мало|\bнет\b|\bнету\b|ноль|перестал|упал|меньше|снизил|пропал|\bno\b|\bfew\b|\bzero\b|dropped|stopped|declin|went down|not coming|slow",
    "bad": r"ishlamay|yomon|past\b|tushib|tushdi|не работа|плох|not work|underperform|nega|нима учун|nima uchun|почему|\bwhy\b|sababi|xato|muammo|проблем|problem|ошибк",
}


class Rule(NamedTuple):
    priority: int
    id: str
    agent: str
    skill: str
    all_of: tuple[str, ...]
    none_of: tuple[str, ...] = ()
    max_words: int = 0  # 0: cheklovsiz; qisqa shikoyat qoidasi uzun, tafsilotli savolni tortib ketmasin


SHORT = 7


def _p(token: str) -> str:
    """`@nom` — lug'atdagi tushuncha, aks holda oddiy regex."""
    return V[token[1:]] if token.startswith("@") else token


R = Rule
RULES: tuple[Rule, ...] = (
    # 95+ — chalkashmaydigan, tor maqsadlar
    R(99, "platform_account_audit", "platform-auditor", "audit", (r"audit|аудит|to?liq tekshir|полн\w* проверк", r"google ads|гугл (рекл|эдс)|pmax|performance max|яндекс\w* директ|yandex direct|\bvk\b|вконтакте"), ("@report",)),
    R(99, "telegram_ads_audit", "platform-auditor", "audit", (r"telegram ads|телеграм эдс|tg ads", "@check"), ("@write.*@text|@text.*@write",)),
    R(98, "account_closed", "account-recovery-specialist", "audit", (r"kabinet|кабинет|akkaunt|аккаунт|account|biznes menejer|business manager", r"yopil(ib|di)|закрыли|отключили|was (closed|disabled)|got (closed|disabled)")),
    R(98, "account_ban", "account-recovery-specialist", "audit", ("@ban", "@ad"), ("@client.*(xabar|yoz|javob)", "@lead", "special ad categor")),
    R(97, "account_ban_short", "account-recovery-specialist", "audit", (r"apellyats|апелляц|\bappeal\b",)),
    R(97, "negatives", "search-query-analyst", "search", ("@negative",)),
    R(96, "influencer", "influencer-planner", "influencer", ("@blogger",), (r"\bугц\b|\bugc\b|competitor|raqobat|конкурент",)),
    R(96, "channel_post", "influencer-planner", "influencer", (r"kanal(ga|da|dan|lar)|канал(е|ах|ов|ы)?\b|channel", r"post ber|reklama (ber|ol|qil)|narx|qancha turadi|посев|разместить|купить рекл|рекламу купить|buy ads?|placement"), ("telegram ads|телеграм эдс", "@content.*reja", "youtube kanal", "@check")),
    R(95, "policy_forbidden_words", "compliance-reviewer", "audit", (r"(deyish|yozish|aytish|korsatish|ishlatish) mumkin (emas|bol)|nima (deyish )?mumkin emas|нельзя (писать|говорить|показывать|обещать)|что нельзя|not allowed to (say|claim)|can.?t say", )),
    R(95, "policy_pass", "compliance-reviewer", "audit", ("@sensitive|@text|\\byoz|напис", r"ot(a|sh)di?mi\b|o(ta|tadi)mi|пропуст[ия]т|пройд[её]т|will (it|they) (pass|approve)")),
    R(95, "policy_sensitive", "compliance-reviewer", "audit", ("@policy", "@sensitive")),
    R(94, "policy_question", "compliance-reviewer", "audit", (r"qonunan|qonuniy|законно|\blegal\b|\bgdpr\b|special ad categor|reklama qonun|закон\w* о рекламе|reklama qoida|правила рекламы",)),
    R(94, "policy_run", "compliance-reviewer", "audit", (r"qoida|правил|polic", "@sensitive")),
    # sotuv (lid kelgandan keyin odam bilan gaplashish)
    R(93, "sales_call", "sales-closer", "sales", ("@call", r"@script|@sales|@lead|@caller"), ("@tracking",)),
    R(93, "client_why_no_sales", "client-comms-lead", "report", (r"client objection|mijoz etirozi|возражени\w* (клиента|заказчика)", r"no sales|sotuv yoq|нет продаж|нега|nega|why")),
    R(92, "sales_objection", "sales-closer", "sales", ("@objection", r"@caller|@sales|(mijoz|client|клиент)\w* .{0,18}(desa|говорит|says?)"), (r"@report", "@text")),
    R(92, "sales_objection_said", "sales-closer", "sales", (r"(qimmat|oylab koraman|keyin yozaman|narxi baland)\W* (desa|deydi|deyapti)|как .{0,24}отвечать на .{0,12}(дорого|подумаю)",)),
    R(91, "sales_team_speed", "sales-closer", "sales", ("@caller", r"@lead|javob|ответ|@objection|@script|qanday sot"), ("@client.*hisobot", r"ads manager|business manager|tag manager|biznes menejer", "@video|@text")),
    R(92, "sales_price_gone", "sales-closer", "sales", (r"@client|xaridor|odam", r"narx\w* (eshit|kor|bil|ayt)|qimmatsin|uzoqlash|узна\w* цен|услыша\w* цен|hear the price", r"yoqol|ket|jim|yozma|пропада|уход|исчеза|disappear|leave|gone"), ("@report", "@landing")),
    R(92, "sales_what_to_say", "sales-closer", "sales", (r"what (do|should) i (say|answer|reply)|nima (deb )?(deyman|deysan|deyay)|что (говорить|сказать|отвечать)", r"expensive|qimmat|дорог|think about|oylab|подума"), ()),
    R(91, "lead_silent", "sales-closer", "sales", (r"@lead|@client", r"(\d+|ikki|uch|два|три|трет\w+|two|three) (kun|день|дня|дней|days?)", r"nima (deb )?yoz|думает|молчит|написать|jim|oylayapti|thinking|silent|what to (write|say)"), ("@report",)),
    R(91, "sales_team_script", "sales-closer", "sales", (r"@caller|qongiroqchi", r"gaplash|shablon|шаблон|talk|template|разговор"), ("@client.*@report", r"ads manager|business manager|tag manager", "@video")),
    R(91, "sales_followup", "sales-closer", "sales", (r"follow[- ]?up|dojim|дожим|дожать|qayta aloqa|telefon\w* ko(tar|tarm)|qayta (qongiroq|yoz)|не (берут|отвечают)|dont answer|do not answer|javob bermay", "@lead|@client|@sales"), ("@report",)),
    R(90, "sales_closing", "sales-closer", "sales", (r"(qanday|как|how to) .{0,20}(sotuvni yop|yopish|закрыть сделк|закрывать сделк|close (the )?(deal|sale))|sotuv skript|скрипт\w* продаж|sales script|sotuvchi\w* oqit",)),
    # mijoz bilan ish
    R(90, "client_proposal", "client-onboarder", "strategy", (r"tijorat taklif|коммерческ\w* предлож|\bкп\b|\bkp\b|proposal|(mijozga|klientga) taklif\b", ), (r"byudjet",)),
    R(90, "client_intake", "client-onboarder", "strategy", (r"(yangi|янги) (mijoz|klient|мижоз|клиент)|нов\w* клиент|new .{0,18}client|onboard|онборд", ), ("strateg|стратег",)),
    R(89, "client_access", "client-onboarder", "strategy", ("@client", r"ruxsat|dostup|доступ|access|savollar royxat|\bbrif|\bбриф|\bbrief|anketa|анкет")),
    R(93, "client_angry", "client-comms-lead", "report", ("@client", r"urush|jahl|baqir|ruga|руга|кричит|злит|ishonmay|shikoyat|жал[уо]|complain"), ("@caller",)),
    R(89, "client_asks", "client-comms-lead", "report", ("@client", r"sora(yapti|di|sa|moqda)|спрашива|asks?\b|asking", r"qayerda|qani|nega|где|почему|where|why|natija|sotuv|продаж|sales|результат"), ("@caller", "@objection.*@script")),
    R(89, "client_talk", "client-comms-lead", "report", ("@client", r"janjal|xafa|norozi|недовол|руга|angry|unhappy|upset|kondir|убедить|уговор|convince|persuade|upsell|yoqotib qoy|ketib qol|уход[ия]т|churn|tushuntir|объясни|explain|nega sotuv yoq|update message|xabar yoz|сообщени|напиши клиенту|что ответить|nima (deb )?(javob|yoz|xabar|hisobot)"), ("@caller", "@call")),
    R(88, "client_digest", "client-comms-lead", "report", ("@client", "@report", r"telegram|телеграм|whats ?app|qisqa|коротк|short|digest|xabar|сообщени")),
    # hisobot va fayl
    R(87, "report", "data-analyst", "report", ("@report",), ("@competitor", "@tracking", "@negative|@keyword", r"\bkelmay|не приходит")),
    R(88, "client_report_write", "client-comms-lead", "report", ("@client(ga|им|у)", r"@report|xabar", r"nima|qanday|yoz|что|как|write"), (r"\bcsv|excel|fayl",)),
    R(87, "search_wrong_people", "search-query-analyst", "search", (r"qidiruv(da|dan|ga)|google (da|dan|orqali)|в поиске", r"(ish|vakansiya|bepul|boshqa narsa) qidir|kirib ket|qaysi s[ou]z|kakie slova|по каким словам"), (r"\bseo\b", "@competitor")),
    R(87, "search_waste", "search-query-analyst", "search", (r"google|гугл|yandex|яндекс|директ\w*|qidir(uv|gan|ish)|поиск\w*|ищут|search", r"keraksiz|ortiqcha|chiqmasin|korinmasin|bepul|tozala|почист|очист|мусор|лишн|нецелев|irrelevant|useless|waste|junk|clean"), (r"\bseo\b", "pmax|performance max", "@landing", "@competitor", "@creative")),
    R(86, "search_terms", "search-query-analyst", "search", ("@keyword",), (r"\bseo\b|\bсео\b|pmax|performance max|@post|@content", "@competitor")),
    R(85, "shopping_feed", "search-query-analyst", "search", (r"shopping|shoping|шоппинг|merchant center|tovar(lar)? feed|товарн\w* (фид|кампани)|product feed|\bfeed|\bфид\b|zombie sku",), ("social feed|instagram feed|lenta",)),
    R(85, "impression_share", "search-query-analyst", "search", (r"impression share|доля показов|korsatish ulushi|\bis lost|lost is|quality score|показатель качества",)),
    R(84, "test_readout", "data-analyst", "experiments", (r"\ba ?/ ?b\b|\bа ?/ ?б\b|\bab[- ]test|split[- ]?test|сплит[- ]?тест|eksperiment|эксперимент|experiment|\btest(im|i)? natija|significan|значим|ahamiyatli", r"natija|result|результ|ishonch|significan|значим|ahamiyat|yutdi|won|winner|qaysi|readout|tahlil|достовер")),
    R(83, "export_file", "data-analyst", "analyze", ("@file",), ("@competitor", "@negative|@keyword", r"\bvideo|видео", "@tracking")),
    R(83, "cbo_abo", "campaign-launcher", "strategy", (r"\bcbo\b|\babo\b|\bцбо\b|\bабо\b",), ("@check.*(audit|аудит)",)),
    # tracking
    R(82, "sales_not_shown", "tracking-specialist", "tracking", (r"sotuv|xarid|продаж|покупк|sale|purchase|zayavka|заявк", r"facebook|фейсбук|meta|google|kabinet|кабинет|ads manager", r"korsatmay|korinmay|yozilmay|не (видно|показывает|отобража|пишет|фиксир)|not (show|record|track)"), ()),
    R(82, "tracking_mismatch", "tracking-specialist", "tracking", (r"farq qil|mos kelma|не совпада|расход[ия]т|discrepan|(do ?nt|not) match|ikki marta|\b2 marta (hisob|yozil)|дубл|задво|duplicat|double[- ]?count", r"@tracking|konversiya|конверс|conversion|raqam|цифр|number|@crm|facebook|google")),
    R(82, "tracking_crm", "tracking-specialist", "lead-quality", ("@crm", r"@platform|metaga|qayt|ula|connect|integrat|интеграц|подключ|yubor|отправ|передав")),
    R(81, "tracking_setup", "tracking-specialist", "tracking", ("@tracking",), ("@audience.*(tuz|yarat|qil)", r"(sayt|landing|sahifa).*(konversiyasi past)", "@event(im|ga|lar uchun)")),
    # raqobatchi, bozor
    R(80, "competitor_strategy", "strategist", "competitors", ("@competitor", r"position|pozitsiya|позицион|strategi|стратег|strategy|farqlan|отстро|ustun kel|ajralib")),
    R(79, "competitor_ads", "ad-spy-analyst", "competitors", ("@competitor", r"@ad|@creative|@video|librar|библиот|kutubxona|\bspy|aksiya|акци[юия]|promo|krut|крут|qanday .{0,20}qilyapti|nima qilyapti"), ("strategi|стратег|strategy",)),
    R(79, "ad_library", "ad-spy-analyst", "competitors", (r"ads? library|библиотек\w* рекл|reklama kutubxona|creative center|adlibrary",)),
    R(78, "market_research", "research-verifier", "competitors", (r"bozor(ni|i)?\W.{0,16}(organ|tahlil|tadqiq|hajm)|bozor tahlil|рын(ок|ка).{0,30}(анализ|исслед|объ[её]м|изуч)|(анализ|исслед\w*|изуч\w*|объ[её]м) .{0,12}рын|market (size|research|analysis)|custdev|кастдев|fakt.?chek|manbani tekshir",)),
    R(77, "competitor_research", "research-verifier", "competitors", ("@competitor",), ("@ad", "@creative")),
    # voronka
    R(76, "lead_form", "funnel-cro-doctor", "funnel", ("@form",), ("@platform.*(bid|stavka)",)),
    R(76, "dm_script", "funnel-cro-doctor", "funnel", (r"@dm", r"@script|javob|ответ|repl|savol|вопрос|voronk|воронк|funnel|yozgan|пишут|matn|yoqol|drop|konversiya|конверс"), (r"yandex|яндекс|директ (настро|запуск|реклам)|@negative|@report", r"minus")),
    R(76, "chat_no_buy", "funnel-cro-doctor", "funnel", (r"yoz(yap|ish|moqda|adi)|kir(yap|ish)|bos(yap|ish)|пишут|клика|заход|переход|click|visit|message", r"(sotib ol|xarid qil|buyurtma ber)m[ao]|ol(may|mas)|не (покупа|заказыва|оставля)|nobody (buys?|orders?)|no one (buys?|orders?)|(do ?nt|not|never) (buy|order|convert)|sotuv yoq|никто не"), ("@caller", "@tracking")),
    R(76, "first_reply", "funnel-cro-doctor", "funnel", (r"birinchi|перв\w+|first", r"xabar|nima (deb )?yoz|javob|сообщен|ответ|написать|message|reply"), ("@call", "@client.*yangi", "@report")),
    R(76, "cold_dm", "funnel-cro-doctor", "funnel", (r"avtojavob|автоответ|auto ?repl",)),
    R(75, "landing_cro", "funnel-cro-doctor", "funnel", ("@landing", r"@check|@bad|конверт|convert|konvert|kirish(yap|mo|adi)|qoldirma|не оставля|купить не|chiqib ket|уход|fix|yaxshila|улучш|improve|bounce|отказ"), (r"\bseo\b|\bсео\b", "@tracking", "brend|brand|бренд", "@keyword")),
    R(75, "leads_bad", "funnel-cro-doctor", "funnel", ("@lead", r"пуст(ые|ой)|нецелев|мусорн|фейк|bosh lid|fake|junk|garbage|low quality|notogri raqam|aldab"), ("@tracking|@crm", "@ad")),
    R(74, "leads_no_sales", "funnel-cro-doctor", "funnel", ("@lead", r"sotuv (yoq|bolmay|kam)|sotib olma|sotuvga aylan|продаж нет|нет продаж|не покупа|no sales|(do ?nt|not) buy|sotuv yoq"), ()),
    # kundalik holat: reklama to'xtadi / narx sakradi / nimani o'chirish
    R(73, "no_delivery", "daily-optimizer", "pulse", (r"pul (yemay|sarflama|ketmay|yechma)|impression\w* (yoq|kam|0|tush)|korsat(il)?may|korinma[yd]|otkruch|(не|плохо|слабо) (откручива|крут|тратит|показыва)|нет показов|toxtab (qol|ket)|not (deliver|spend|running|show)|no (impressions|delivery|spend)|zero (impressions|delivery)|0 impression|показ\w* (нет|упал)|learning limited|sarflanmay",), ("@tracking",)),
    R(73, "ctr_fatigue", "creative-strategist", "creative", (r"\bctr|frequency|chastota|частот|hook rate|charcha", r"tushib|tushdi|упал|просел|drop|fell|osh(di|ib|yap)|вырос|раст[её]т|\d+[.,]?\d* ?(bol|ga chiq)|frequency \d|past|низк|low|charcha"), (r"qaysi|какие|which",)),
    R(72, "cost_spike", "daily-optimizer", "pulse", (r"\bcpl|\bcpa|\bcpc|\bcpm|\bctr|\broas|lid narx|narxi|стоимост|цена (лида|заявки|клиента)|\blid|лид|natija|результат|sotuv|frequency|chastota|частот", r"os(h|hi)b (ket|bor)|oshdi|sakra|keskin|tushib ket|tushdi|spik|jump|drop|rose|went up|go(es|ing) up|rising|oshyap|раст[её]т|вырос|подорож|упал|просел|скач|резко|qimmatla|\d+ (marta|baravar|barobar)|в \d+ раз|frequency \d|\d+ bolib"), (r"qancha|agar|oshirsam|haftalik|sifat|audit", )),
    R(71, "kill_or_scale", "daily-optimizer", "pulse", (r"qaysi|какие|какое|which|bugun|сегодня|today|ertalab|утр|morning|kunlik|ежеднев|daily|har kuni", r"ochir|toxtat|отключ|выключ|оставить|\bkill|pause|turn off|scale|kopaytir|масштаб|qoldir|keep|triage|tekshir|korib chiq|qaror|провер|check|routine|rutina|optimi|оптимиз"), (r"saytim|@landing|@video|@text|@competitor|@tracking|@audience", "@policy")),
    R(74, "seen_not_clicked", "creative-strategist", "creative", (r"kor(yap|ish)|показ|view|impression|видят|see", r"(hech kim|никто|nobody|no one).{0,16}(bos|клик|нажим|click|tap)|bos(may|mas)|не (кликают|нажимают)|(do ?nt|not) click"), ("@landing",)),
    R(71, "no_leads_yet", "daily-optimizer", "pulse", ("@ad|kun|dollar|\\$|сум|som", r"(@lead|natija|sotuv|sales|заявок|заявк\w*|konversiya)\W*(\w+\W+){0,2}(yoq|ноль|0\b|нет|kelma|bolma|none)|hali (bitta|birorta)|(bitta|birorta) ham|stopped (getting|bringing)|no (leads|sales|results)|not getting"), ("@tracking", "@landing", "@dm", "@caller", "@competitor", "@report")),
    R(71, "money_eaten", "daily-optimizer", "pulse", (r"(kecha|bugun|\d+ kun|вчера|сегодня|yesterday|today).{0,40}(yedi|yeb|sarf|ketdi|потрат|слил|съел|spent)", r"@lead|sotuv|natija|konversiya|заявк|продаж|sale"), ("@tracking",)),
    R(70, "money_eaten_no_result_named", "daily-optimizer", "pulse", (r"(kecha|bugun|\d+ kun|вчера|сегодня|yesterday|today).{0,20}\d+\s?(\$|dol|som|ming|mln|сум|тыс|долл?ар|usd).{0,20}(yedi|yeb|потрат|слил|съел|ate|burn)|(kecha|bugun|вчера|сегодня|yesterday|today).{0,20}\$\s?\d+.{0,20}(yedi|yeb|потрат|слил|съел|ate|burn|spent)|(вчера|сегодня|yesterday|today).{0,20}(слил|съел|потрат|burn|spent|wasted).{0,12}(\$\s?)?\d+",), ("@tracking",)),
    R(71, "wait_or_stop", "daily-optimizer", "pulse", (r"kut(ay|ish|sam|ib tur)|ждать|подождать|\bwait\b", r"ochir|toxtat|выключ|отключ|останов|stop|pause|turn off")),
    # video va kreativ
    R(70, "video_edit", "video-producer", "video", (r"montaj|монтаж|subtitr|субтитр|subtitle|motion|animats|анимац|\bcapcut|kadr|edit (the |this |my )?video|videoni (qisqart|kes)",)),
    R(69, "video_script", "video-producer", "video", ("@video", r"@script|\byoz|напиши|write|снять|suratga|syomka|съ[её]м|idea|goya|иде[яи]|reja|plan|план|tuz"), ("@tracking", r"reklama tuz|kampaniya|@report|@competitor", "@landing", "youtube reklama")),
    R(68, "ad_copy", "creative-strategist", "creative", ("@text", r"@write|@ad|sotadigan|sotuvchi|продающ|selling|\d+ ?ta|\d+ facebook|matni|teksti|copy"), (r"blog|блог|stat(ya|i)|maqola|стать|email|imeyl|рассылк|newsletter|e-?mail", "@landing|@post", "@dm", "@report", "@tracking")),
    R(68, "creative_fatigue", "creative-strategist", "creative", ("@creative", r"charcha|выгор|fatigue|tired|eskir|yangila|новы[ейх]|yangi|fresh|refresh"), ("@competitor",)),
    R(67, "creative_make", "creative-strategist", "creative", ("@creative", r"@write|\bber\b|qil|sdela|сдела|make|brif|бриф|brief|test|matritsa|matrix|\d|tahlil|audit|format|razmer|размер"), ("@competitor", "@landing", "@report", "@budget.*qancha|how much")),
    R(66, "brand_profile", "creative-strategist", "creative", (r"brand (profile|dna|kit|voice|book)|brend(im|ni|ing)?\w* (profil|dnk|uslub|ovoz|kitob)|бренд[- ]?(профил|бук|днк)|brendimni organ|tone of voice|тон\w* бренд",)),
    # kontent
    R(65, "email_content", "content-planner", "content", (r"\be-?mail|\bimeyl|\bемейл|email|рассылк|newsletter|xat ketma",)),
    R(64, "seo", "content-planner", "content", (r"\bseo\b|\bсео\b|поисков\w* оптимиз|organik qidiruv|blog|блог(?!ер)|maqola|стать[яюи]",)),
    R(70, "what_to_post", "content-planner", "content", (r"\bpost(lar)?(ga|im|imga)?\b|пост(ы|ить)?\b|\bposts?\b", r"nima (yoz|qoy|joyla)|что (писать|постить|выклад)|what (to|should i) post|har kuni|каждый день|every ?day"), (r"reklama",)),
    R(63, "ad_post", "creative-strategist", "creative", (r"reklama post|рекламн\w* пост|\bad post", r"yoz|matn|напис|текст|придума|write|tayyorla|qil"), ("@blogger", "@audience", "@competitor", "@report")),
    R(63, "organic_posts", "content-planner", "content", (r"@post|@content|контент[- ]?план|\bsmm\b|\bсмм\b|editorial calendar",), (r"reklama post|@audience.*(tuz|topib)|@competitor|@report|рекламн\w* пост|@creative .{0,14}(test|matritsa)",)),
    # auditoriya
    R(80, "market_audience_offer", "strategist", "strategy", ("@audience", r"@competitor|ra[bq]o[bt]?a?t?chi", r"taklif|offer|оффер|предложен")),
    R(62, "audience", "audience-architect", "audience", ("@audience",), (r"@competitor|@report|strategi|стратег|strategy|qanday reklama|@negative|@budget.*qancha", "telegram kanal")),
    R(62, "customer_exclusion", "audience-architect", "audience", (r"exclude .{0,20}(customer|buyer|client)|исключ\w* .{0,20}(клиент|покупател)|(mijoz|xaridor)\w* (chiqarib tashla|istisno)",)),
    # byudjet va matematika
    R(61, "unit_math", "budget-analyst", "budget", (r"\bmer\b|\bncac\b|\bcac\b|\bltv\b|\broi\b|\broas\b.*(margin|marja|profit|break|безуб|hisob|рассч|yaxshi|good|foyda)|(break[- ]?even|безубыт|zararsiz)|payback|(?<!п)окупа|unit ?[- ]?(ekonom|econom|iqtisod)|юнит|marja|маржа|margin|tannarx|себестоим",), ("@report", "@tracking")),
    R(61, "client_cost", "budget-analyst", "budget", ("@client|@lead|xaridor|заявк|покупател", r"(necha|qancha|сколько|how much)\W+(\w+\W+){0,2}(pul|som|tush|dollar|стои|cost|обход)"), ("@blogger", "@text", "@objection")),
    R(60, "ad_money", "budget-analyst", "budget", ("@ad|маркетинг|marketing", r"(qancha|necha|сколько|how much) (pul|пул|mablag|денег|стоит|money|kerak|sarfla|надо|нужно|потрат|тратить|вложить|to spend)|қанча"), ("@blogger", "telegram kanal|kanalga", "@report", "@check")),
    R(60, "price_of_lead", "budget-analyst", "budget", ("@lead|@client|cpa|cpl|sotuv|заказ|buyurtma", r"(qancha|necha|сколько|how much).{0,30}(tola|olaman|keladi|plat|плат|стоит|pay|cost|получ|get|lid)|qancha .{0,14}(cpa|cpl)|foyda(da)? qol"), ("@blogger",)),
    R(62, "profit_or_loss", "budget-analyst", "budget", (r"foyda\w* (bormi|kor|qil).{0,20}(zarar|yoq)?|zarar(ga|da|mi)|в (минус|убыток)|(в|на) (плюс|ноль) (выш|уход)|qayt(di|ib kel)\w*(mi)?\b.{0,8}|losing money|making (a )?(profit|money)|tikdim|вложил", r"@ad|@budget|pul|деньг|money|som|\\d"), ("@tracking", "@client.*yoz", "@negative", "@keyword", "@audience")),
    R(59, "budget_plan", "budget-analyst", "budget", ("@budget", r"@calc|taqsim|bol(ish|ib|sam)|распредел|allocat|split|qanday bol|какой|oylik|месяц|oshirs|увелич|increase|scale|masshtab|масштаб|barobar|yetadimi|хватит|enough|test|need"), ("@client.*(kondir|xabar)|mijozim", r"strategi|стратег|strategy|reklama reja|marketing plan", "nima qilamiz|что делаем|yandex|яндекс", "@creative.*(tuz|yoz)")),
    R(58, "price_change", "budget-analyst", "budget", (r"narx(ni|im)? (oshir|tushir|kotar)|поднять цен|raise (the |my )?price|chegirma (qil|ber).*(qancha|foyda)",)),
    # ishga tushirish
    R(57, "campaign_structure", "campaign-launcher", "strategy", (r"\bcbo\b|\babo\b|advantage\+|naming|nomla|nomlari|нейминг|названи\w* кампани|struktur|структур|tuzilma|structure|nechta (ad ?set|adset|guruh|kampaniya)|blueprint|launch checklist|pre-?launch|chek-?list.*(ishga|запуск)",), ("@competitor", "@landing", "@report")),
    R(57, "vk_yandex_setup", "campaign-launcher", "audit", (r"\bvk\b|\bвк\b|вконтакте|yandex|яндекс", r"ishga tushir|запусти|запуск|launch|sozla|настро|set ?up|yoqib|включи|qoyib ber"), ("@tracking", "@bad", "@check")),
    R(56, "campaign_setup", "campaign-launcher", "strategy", ("@ad|@platform", r"ishga tushir|запусти|запуск|launch|sozla|настро|set ?up|yoqish|yoqib|включи|\bsetup\b|qoyib ber|install"), ("@tracking", "@bad", r"strategi|стратег|strategy|@many", "@creative|@text|@video", "@check")),
    # audit
    R(55, "full_audit", "platform-auditor", "audit", ("@ad|@platform", "@check"), ("@competitor", "@landing", "@creative|@text|@video", "@audience", "@lead.*sifat", "@budget.*(hisobla|taqsim)", r"strategi|стратег|strategy|kontent|контент")),
    R(56, "is_it_good", "platform-auditor", "audit", ("@ad", r"any good|yaxshimi|qalay|нормальн|хорош(ая|ий|о)\b|is it ok"), ("@landing", "@blogger", "@competitor")),
    R(54, "not_working", "platform-auditor", "audit", ("@ad", "@bad"), ("@creative|@text|@video", "@landing", "@competitor", "@tracking")),
    # strategiya (keng so'rovlar)
    R(68, "creative_strategy", "creative-strategist", "creative", (r"kreativ strateg|креативн\w* стратег|creative strategy",)),
    R(51, "yandex_vk_strategy", "strategist", "audit", (r"strategi|стратег|strategy", r"yandex|яндекс|\bvk\b|\bвк\b")),
    R(50, "strategy", "strategist", "strategy", (r"strategi|стратег|strategy|marketing (reja|plan)|маркетинг\w* план|go[- ]to[- ]market|position|pozitsiya|позицион|\bicp\b|media ?plan|медиаплан",), ("@content|@post", r"\bseo\b", "@video", "@competitor.*@ad")),
    R(49, "offer", "strategist", "strategy", (r"\boffer|\bофф?ер|aksiya|акци[юия]|lead magnet|лид-?магнит|chegirma|скидк|promo ?(kod|code)|bonus|utp\b|\bутп\b|\busp\b",), ("@competitor", "@creative|@text", "@video", "@dm", "@email")),
    R(48, "season_campaign", "strategist", "strategy", (r"ramazon|рамадан|ramadan|navro.?z|навруз|yangi yil|новый год|new year|black friday|ч[её]рная пятниц|qora juma|8[- ]?mart|8 марта|14[- ]?fevral|valentin|maktab mavsum|back to school|hayit|mavsum|сезон|season",), ("@text|@creative|@video|@post",)),
    # qisqa kundalik shikoyatlar (bir-uch so'z): yuqoridagi aniq qoidalar mos kelmasa
    R(53, "site_no_orders", "funnel-cro-doctor", "funnel", (r"@landing|traffic|трафик|trafik", r"@want|@people|не прода|не покупа|sotma|not (sell|convert|buy)", r"@few|не прода|не покупа|не приводит|sotma|olib kelma|not (sell|convert|buy)|but no"), ("@tracking", r"\bseo\b|\bсео\b", "@budget.*@calc", "@keyword"), max_words=SHORT),
    R(53, "ads_no_delivery", "daily-optimizer", "pulse", (r"@ad", r"aylanm|korsatilma|chiqmay|yurmay|не показыва|не крут|не откруч|нет показов|not (showing|running|deliver|spending)|no impressions"), ("@tracking",), max_words=SHORT),
    R(53, "frequency_high", "daily-optimizer", "pulse", (r"chastota|частот|frequency", r"baland|yuqori|osh(di|ib|gan|yap)|kotaril|высок|вырос|больш|уже \d|high|\d"), ("@report", r"nima (degani|bu)|что такое|what is"), max_words=SHORT),
    R(53, "nobody_writes", "daily-optimizer", "pulse", ("@dm", r"hech kim|никто не|nobody|no one", r"yoz|пиш|writ|messag|dm"), (r"javob|отвеча|repl",), max_words=SHORT),
    R(53, "views_low", "content-planner", "content", (r"korish|просмотр|\bviews?\b|qamrov|охват|\breach\b|obunachi|подписчик|followers?", "@few"), ("@ad", "@budget", "@report"), max_words=SHORT),
    R(52, "money_no_result", "daily-optimizer", "pulse", (r"\bpul\b|деньг|money|\d+\s?(\$|dol|som|ming|mln|million|сум|тыс|долл?ар|usd|руб|₽)|\$\s?\d+", r"ket(di|yap|ib|moqda)|yedi|yeb|sarfla|потрат|слил|уходят|ушл|spent|burn|wast|gone", r"natija|foyda|nafi|result|результат|ничего|nothing|толку|\bnol\b|yoq|\bнет\b"), ("@tracking", "@competitor"), max_words=SHORT),
    R(46, "orders_no_sales", "funnel-cro-doctor", "funnel", (r"sotuv|savdo|продаж|\bsales\b", "@few"), ("@report", "@competitor", "@text|@creative|@video|@post", "@script"), max_words=SHORT),
    R(46, "leads_dropped", "daily-optimizer", "pulse", ("@want", "@few"), ("@report", "@competitor", "@text|@creative|@video|@post", "@script", "@tracking|@crm", "@audience"), max_words=SHORT),
    R(46, "few_customers", "strategist", "strategy", ("@people", r"@few|kerak|yigish|yigib|topish|topib|jalb|набрать|набор|привлеч|нужн|\bneed\b|\bfind\b|attract|\bmore\b"), ("@report", "@competitor", "@text|@creative|@video|@post", "@script", "@tracking|@crm", "@audience", "@dm", r"javob|отвеча|repl"), max_words=SHORT),
    R(47, "business_goal", "strategist", "strategy", (r"(uchun|для|for) .{0,28}(@lead|reklama|реклам|marketing|маркетинг|\bads?\b|target|таргет)|(@lead|mijoz|клиент\w*|xaridor|sotuv).{0,8} (kerak|нужны|topib|привлеч|kopaytir)|qanday reklama|nima qilamiz|что делаем|нужн\w* (заявк|лид|клиент|продаж)|need (more )?(leads|customers|sales|clients)|get more (leads|customers|sales|clients)|filial ochya|открываем", ), ("@creative|@text|@video|@post|@content", "@tracking", "@audience", "@competitor", "@check", "@landing", "@bad", "@budget.*@calc", "@script")),
)


def _compile(expr: str) -> re.Pattern[str]:
    """`@nom` larni naqshga yoyadi. `@a|@b` va `@a.*@b` kabi birikmalar ham ishlaydi."""
    return re.compile(re.sub(r"@(\w+)", lambda m: f"(?:{V[m.group(1)]})" if m.group(1) in V else m.group(0), expr))


_COMPILED = [
    (r, tuple(_compile(x) for x in r.all_of), tuple(_compile(x) for x in r.none_of))
    for r in sorted(RULES, key=lambda r: -r.priority)
]


def match(query: str) -> dict[str, Any] | None:
    """Eng yuqori ustuvorlikdagi mos qoidani qaytaradi: {rule, agent, skill, matched[]} yoki None."""
    text = normalize(query)
    words = len(str(query or "").split())
    for rule, need, ban in _COMPILED:
        if rule.max_words and words > rule.max_words:
            continue
        hits = []
        for rx in need:
            m = rx.search(text)
            if not m:
                break
            hits.append(m.group(0).strip())
        else:
            if any(rx.search(text) for rx in ban):
                continue
            return {"rule": rule.id, "agent": rule.agent, "skill": rule.skill, "matched": hits, "priority": rule.priority}
    return None


def validate(agents: Any, skills: Any) -> list[str]:
    """Qoidalar mavjud agent va skillga ishora qilayotganini tekshiradi (testlar va `doctor` uchun)."""
    errors = [f"{r.id}: agent yo'q: {r.agent}" for r in RULES if r.agent not in agents]
    errors += [f"{r.id}: skill yo'q: {r.skill}" for r in RULES if r.skill not in skills]
    ids = [r.id for r in RULES]
    errors += [f"takroriy id: {i}" for i in sorted({i for i in ids if ids.count(i) > 1})]
    return errors
