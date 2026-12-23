---
disable-model-invocation: true
description: Meta Ads auditoriya arxitekturasi — 4-qatlamli voronka, 6-statusli Detailed Targeting Accuracy tekshiruvi, Exclusion matritsasi, Overlap (<20%) va Saturation hisobi
argument-hint: "<nisha: ecom|edu|real-estate|medical|b2b|beauty|auto|local> <kunlik_byudjet> [mijoz]"
---

> **Plugin root:** relative paths in this file (`rules/…`, `skills/…`, `tools/…`, `wiki/…`, `markets/…`, `schemas/…`) mean `${CLAUDE_PLUGIN_ROOT}/<path>` — `Read` and run them from there, not from the user's project folder.

# /auditoriya — Meta Ads Auditoriya & Detailed Targeting Arxitektori (Andromeda 2 + UZ Standarti)

> CLI: `tyrion_run <tool> <args…>` = MCP tool `tyrion_run` `{"tool": "<tool>", "args": [...]}`; runs from any folder, client data stays in the current project (repo fallback: `python3 tools/<tool>.py …`).

Vazifa: **$ARGUMENTS**

## 1. Avtomatik Hisob-Kitob (`tools/meta-audience.py` & `tools/meta-targeting-engine.py`)

Ishni boshlashdan oldin deterministik Meta Audience va Detailed Targeting Accuracy dvigatellarini ishga tushiring:

```bash
# 1. 4-qatlamli auditoriya rejasi va Exclusion matritsasi (unit-ekonomika bilan)
tyrion_run meta-audience architect --niche <niche> --daily-budget <byudjet> --aov <chek> --margin-pct <marja> --geo <tashkent|regions|uzbekistan> --has-pixel --has-crm

# 2. Detailed Targeting (Interest/Behavior) variantlarini rasmiy Meta API orqali qidirish va tekshirish
tyrion_run meta-targeting-engine search --product "<mahsulot>" --problem "<muammo>" --customer-profile "<mijoz>" --intent "<xarid_niyati>" --complementary "<yondosh_mahsulotlar>" --niche <niche> --account-id <act_id> --max-queries 12

# 3. Ustma-ust tushish (Static Pool Overlap < 20%) va Charchash oynasi (Saturation Sensitivity Window)
tyrion_run meta-audience overlap --size-a <A> --size-b <B> --shared <S>
tyrion_run meta-audience saturation --audience-size <hajm> --daily-budget <byudjet> --cpm 3.2
```

## 2. Qat'iy Qoidalar ([[meta-auditoriya-arxitekturasi]] · [[meta-ads-interest-api]])

1. **Uydirma Interest Taqiqlanadi:** Hech qachon tasdiqlanmagan AI taxminini yoki statik lug'atni (`RELATED_UNVERIFIED`) Meta Ads Manager'da mavjud (`VERIFIED_AVAILABLE`) deb ko'rsatmang.
2. **Solventnost Gipotezasi:** `iPhone`, `Frequent International Travelers`, `Page Admin` kabi signallar daromad kafolati emas, balki sinovdan o'tkaziladigan marketing gipotezasidir (`MARKETING_HYPOTHESIS`).
3. **Geo-Split va Til Izolyatsiyasi:** Toshkent shahri va Viloyatlar bitta CBO kampaniyada aralashtirilmaydi; O'zbek (lotin/kirill) va Rus tilidagi kreativlar alohida ad setlarga bo'linadi.
4. **Exclusion Matritsasi:** Barcha sovuq (TOF) ad setlardan `Purchase_180d`, `CRM_Active_Clients` va `LeadForm_Submitted_90d` istisno qilinadi; Advantage+ savdo kampaniyasida mavjud mijozlar alohida, sarfi cheklangan ad setga ajratiladi (eski Existing Customer Cap olib tashlangan).

## 3. Natija Format

1. **Live Tekshiruv Holati (`live_check_status`)**
2. **Tasdiqlangan Targeting Variantlari (`VERIFIED_AVAILABLE` / `FOUND_NOT_VALIDATED`)**
3. **Eskirgan yoki Birlashtirilgan Variantlar (`UNAVAILABLE_OR_CONSOLIDATED`)**
4. **Tasdiqlanmagan Mazmunan Mos G'oyalar (`RELATED_UNVERIFIED`)**
5. **Topilmagan So'rovlar (`NOT_FOUND`)**
6. **Tavsiya Etilgan Auditoriya Kombinatsiyasi va Cheklovlar**
