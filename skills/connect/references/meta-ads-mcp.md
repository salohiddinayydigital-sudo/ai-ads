# Rasmiy Meta Ads MCP

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

`source_status: verified` — rasmiy Meta hujjatidan o'qildi (2026-11-19): [Get started](https://developers.facebook.com/documentation/ads-commerce/ads-ai-connectors/ads-mcp-server/ads-mcp-server-get-started), [Overview](https://developers.facebook.com/documentation/ads-commerce/ads-ai-connectors/ads-mcp-server/ads-mcp-server-overview), [Ad creation and management](https://developers.facebook.com/documentation/ads-commerce/ads-ai-connectors/ads-mcp-server/ads-mcp-server-tools-ad-creation-and-management), [Rules best practices](https://developers.facebook.com/documentation/ads-commerce/ads-ai-connectors/ads-mcp-server/ads-mcp-server-rules-best-practices). Hujjat indeksi: https://developers.facebook.com/documentation/ads-commerce/llms.txt

- **Manzil:** `https://mcp.facebook.com/ads` — Meta hosting qiladigan masofaviy MCP server.
- **Ulash (Claude Code):** `claude mcp add --transport http --client-id <META_APP_ID> meta-ads https://mcp.facebook.com/ads` (rasmiy hujjatdagi buyruq). Meta ilovasi egasi bo'lish shart emas: ilovasiz yo'l — [How to set up Meta ads AI connectors](https://www.facebook.com/business/help/1456422242197840) (bu sahifa bu muhitdan ochilmadi, o'qilmadi).
- **Meta ilovasi bilan:** developers.facebook.com/apps da ilova yarating yoki mavjudini oching va **Create & manage ads with ads MCP server** use case'ini qo'shing. OAuth uchun ilovadagi *redirect URL* MCP klient bilan mos bo'lishi kerak (Facebook Login for Business).
- **Autentifikatsiya (3 usul):** OAuth (Facebook Login for Business) · user access token (Graph API Explorer yoki o'z OAuth oqimi) · system user access token (**faqat Employee-rol**; Admin-rol tokenlari serverga kira olmaydi). Dasturiy ulanish: `Authorization: Bearer <ACCESS_TOKEN>` sarlavhasi.
- **Ruxsatlar:** kamida `ads_mcp_management` va `ads_read` yoki `ads_management`; qo'shimcha asboblar uchun `ads_management`, `catalog_management`, `business_management`, `pages_show_list`, `instagram_basic`.
- **Yozish asboblari entity'ni PAUSED holatda yaratadi;** `ads_activate_entity` esa uni faol qiladi va **sarf boshlanadi**. Hujjat: faollashtirishdan oldin AI klient tasdiq so'raydi. Tyrion Spend-Guard bu oldiga qo'shimcha darvoza qo'yadi.

## O'qish asboblari (erkin ishlatiladi)

`ads_get_ad_accounts`, `ads_get_ad_entities`, `ads_insights_performance_trend`, `ads_insights_anomaly_signal`, `ads_insights_industry_benchmark`, `ads_insights_performance_vs_peers`, `ads_get_opportunity_score`, `ads_get_dataset_quality`, `ads_library_search`, `ads_account_get_activity_logs`, `ads_experiment_abtest_create_test` / `ads_experiment_lift_create_test` (nomida `create` bor, lekin test tayyorlaydi: faqat change packet bilan, `skills/connect/references/snapshot-pattern.md`).

Nomlar sessiyada kuzatilgan; yozish asboblarining rasmiy ro'yxati (2026-11-19, hujjatdan): `ads_create_campaign`, `ads_create_ad_set`, `ads_create_ad` (paused), `ads_update_entity`, `ads_activate_entity`, `ads_create_creative`, `ads_boost_ig_post`, `ads_create_custom_audience`, `ads_update_custom_audience`, `ads_update_custom_audience_users` (hashlangan shaxsiy ma'lumot yuklaydi), `ads_delete_custom_audience`. `ads_get_ad_entities` — asosiy hisobot asbobi. Versiyaga qarab o'zgarishi mumkin.

**Katta javob.** Javob sig'masa, Claude Code uni `…/tool-results/mcp-…ads_….txt` ga saqlaydi va yo'lini aytadi. Nusxalash shart emas: `tyrion_run normalize meta_mcp --input <o'sha yo'l> --level <daraja> --date … --date-end …`.

## Yozish asboblari (Spend-Guard bilan himoyalangan)

`ads_create_*`, `ads_update_entity`, `ads_activate_entity`, `ads_duplicate_entity`, `ads_delete_*`, `ads_creative_*`, `ads_apply_recommendation` (Meta tavsiyasini reklamaga qo'llaydi), `ads_dataset_send_events` (yuborilgan hodisa qaytarilmaydi), `ads_fb_partner_permission_manager` / `ads_ig_partnership_permission_manager` (faqat so'rov **yuborganda**; tekshirish erkin).

1. Avval packet: `tyrion_run spend-guard packet-new --client <slug> --tool <asbob> --args '<aniq argumentlar JSON>' --currency <KOD> --current-daily <hozirgi> --max-cap <kunlik ship> --reason … --rollback … --stop-loss …` → `clients/<slug>/changes/<id>.json`. Yangi kampaniya/ad set uchun `--current-daily` yo'q, `--max-cap` shart. Umumiy (lifetime) byudjet uchun `--current-lifetime` va `--max-lifetime-cap`. Qo'lda yozilgan, `call` siz packet darvozani ochmaydi.
2. Packet'da **rollback rejasi majburiy**: o'qilgan rasmiy sahifalardagi asboblar ro'yxatida o'zgarishni qaytaruvchi (undo) asbob ko'rsatilmagan; Tyrion uni mavjud deb hisoblamaydi.
3. Packet mazmunini foydalanuvchiga ko'rsating; rozi bo'lsa `tyrion_run spend-guard packet-approve --packet <fayl> --user-reply "<so'zma-so'z javob>"`.
4. Tasdiq aynan shu chaqiruvga, 24 soatga va **bir marta** amal qiladi: boshqa obyekt, boshqa summa yoki packet'da yo'q maydon bo'lsa hook qayta so'raydi. `strict` profilda packet'siz yozish `deny`, `standard` da `ask` ([[40-xavfsizlik-va-hisob]]).
5. Hook oynasida chaqiruvning o'zi oddiy tilda yoziladi (nima, qaysi obyekt, eski → yangi summa). Pul sarflamaydigan qadamlar (rasm/video yuklash, `confirmation_token` siz draft ko'rish, `confirmed` siz boost rejasi) so'ramasdan o'tadi. Summalar MCP'ga eng kichik birlikda ketadi (13.00 USD = 1300).

## Tasdiq bilan ijro (v9, opt-in: `live_execution=approve`)

Default `off`: Tyrion faqat packet qoralamasini beradi, o'zgarishni foydalanuvchi Ads Manager'da qiladi. `approve` rejimida:

1. **Holatni o'qing:** `ads_get_ad_entities` (`status`, `effective_status`, `daily_budget` …) — bu `pre_state`.
2. **Qoralama:** `tyrion_run spend-guard live draft --client <slug> --spec '<json>'` — spec: `change_type`, `reason`, `evidence{label,source}`, `entity{id,level,name}`, `pre_state`, `call{tool,args}` (MCP'ga yuboriladigan aniq argumentlar; `fields` JSON matn), `expected_post_state`, `rollback{tool,args}`. Byudjet minimal birlikda (`currency_offset`), qadam ≤ +20%.
3. **Ko'rsating va so'rang:** chiqqan `summary` ni foydalanuvchiga ko'rsating; u rozi bo'lsa `tyrion_run spend-guard live approve --packet <fayl> --user-reply "<so'zma-so'z javob>"`.
4. **Bajaring:** MCP asbobini **aynan** `call.tool` + `call.args` bilan chaqiring (meta-maydonlar — `client_conversation_id`, `advertiser_request` … — xeshga kirmaydi). Hook `ask` qaytaradi: Claude Code baribir so'raydi.
5. **Tekshiring:** `ads_get_ad_entities` bilan qayta o'qing → `tyrion_run spend-guard live verify --packet <fayl> --observed '<json>'`. Kerak bo'lsa `live rollback-draft` (yangi tasdiq talab qiladi).

Har doim rad etiladi: `ads_delete_*`, `status: DELETED/ARCHIVED`, `discard_draft_changes`, tasdiqsiz yoki o'zgartirilgan chaqiruv, muddati o'tgan (24 soat) yoki bajarilgan packet, kuniga `max_changes_per_day` (10) dan ortiq o'zgarish, bir entity byudjeti kuniga jami +20% dan ortiq. Jurnal: `clients/<slug>/changes/log.jsonl`. Holat: `tyrion_run spend-guard live status`.

## Dalil yorliqlari

- Hisob ma'lumoti: `MEASURED_ACCOUNT_DATA`.
- `ads_insights_industry_benchmark` / `ads_insights_performance_vs_peers` natijasi: `PLATFORM_BENCHMARK` ([[00-manba]]).

## Meta tomonidagi qoidalar (server-side Rules) — ikkinchi himoya qatlami

Hujjat (2026-11-19): *ads MCP server rules* AI agentning aniq harakatini aniq reklama hisobi yoki katalogda **rad etadi**. Masalan: byudjetni 20% dan ortiq oshirishni yoki yetkazib berish holatini o'zgartirishni taqiqlash. Harakatlar: `create_campaign`, `create_ad_set`, `create_ad`, `edit_budget` (`percentage_change` / `absolute_change` / `absolute_max`), `edit_targeting`, `edit_creative`, `edit_status`, `all`. API: `https://ads-api.facebook.com/v25.0/marketing-api/businesses/<BUSINESS_ID>/accounts/act_<AD_ACCOUNT_ID>/ads_mcp_rules`. **Cheklangan mavjudlik:** biznes ro'yxatdan o'tmagan bo'lsa, hisob endpoint'i xato kodi 10, katalog endpoint'i HTTP 403 qaytaradi. Avtomatlashtirish uchun system user tokeni tavsiya etiladi. Tyrion hook'i (lokal) va Meta qoidalari (server) bir-birini almashtirmaydi: ikkalasini yoqing.
