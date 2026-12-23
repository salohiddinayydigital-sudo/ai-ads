---
disable-model-invocation: true
name: utm
description: "Meta/Google dinamik UTM shablonlari, Telegram Bot <=64 belgi deep-link (?start=) va Meta CAPI v26.0 SHA-256 payload + EMQ ballini generatsiya qilish"
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# `/utm` — Meta CAPI v26.0 Payload, EMQ va Telegram Bot UTM Generator

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Foydalanuvchi `/utm [url yoki bot]` deb chaqirganda:

1. **Dinamik UTM va Telegram Bot Deep-Link (`<=64` belgi chegarasi bilan):**
   ```bash
   tyrion_run capi-utm-builder utm --url "<landing_url>" --platform <meta|google|telegram> --campaign "<kampaniya_nomi>" --bot "<telegram_bot_username>"
   ```
2. **Meta Conversions API (CAPI v26.0) SHA-256 Payload va EMQ Balli:**
   ```bash
   tyrion_run capi-utm-builder capi-payload --event "Lead" --phone "<telefon>" --email "<email>" --country uz --value <summa> --currency UZS --order-id "<CRM id>" --event-source-url "<sahifa>" --user-agent "<brauzer UA>" --fbp "<_fbp>" --fbc "<_fbc>"
   ```
   Faqat haqiqiy qiymatlarni bering, yo'g'ini yozmang: asbob hech narsani o'zi to'ldirmaydi va yetishmaganini `missing_fields` da aytadi. EMQ bali taxminiy (`HEURISTIC_PRIOR_MODEL`), haqiqiysi Events Manager'da.
3. **Qoida:** Browser Pixel va Server CAPI bir xil `event_id` yuborishi (`deduplication >= 95%`) va Event Match Quality (`EMQ >= 6.5/10`) bo'lishini tekshiring ([[40-xavfsizlik-va-hisob]]).
