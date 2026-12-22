# `main` uchun branch protection (faqat yashil CI bilan merge)

2026-12 audit (#18): 9.0.0 release commit (`223326a`, run #128) va uning `main` ga merge'i (run #129) CI'da yiqildi:
`tyrion_run` Windows-uslubidagi yo'llarni (`C:/Windows/System32`, `..\x`) Linux/macOS da oddiy nisbiy nom deb o'tkazib yuborgan,
release esa faqat Windows'da tekshirilgan. `c4b0396` kodni tuzatdi, `tests/test_audit_2026_12_ci_regression.py` POSIX shoxini
istalgan OS da tekshiradi. Takrorlanmasligi uchun `main` ga faqat CI yashil bo'lgan commit'lar tushishi kerak.

Bu sozlamani Claude Code sessiyasi qo'yolmadi (API: `Write access to this GitHub API path is not permitted`), shuning uchun
repo egasi **bir marta** o'zi yoqadi:

```bash
gh api -X PUT repos/salohiddinayydigital-sudo/ai-ads/branches/main/protection \
  --input .github/branch-protection.main.json
```

yoki GitHub'da: **Settings → Branches → Add branch ruleset / protection rule → `main`** →
"Require status checks to pass before merging" va quyidagi checklarni tanlang:

- `Coverage gate (stdlib line coverage, minimum 75%)`
- `Verify (ubuntu-latest / Python 3.10)`, `Verify (ubuntu-latest / Python 3.12)`, `Verify (ubuntu-latest / Python 3.13)`
- `Verify (macos-latest / Python 3.12)`, `Verify (windows-latest / Python 3.12)`

Force-push va branch o'chirish taqiqlanadi. Admin uchun istisno (`enforce_admins: false`) qoldirilgan — qattiqroq qilish uchun
`.github/branch-protection.main.json` ichida `true` qiling. Qaytarish: `gh api -X DELETE repos/<owner>/<repo>/branches/main/protection`.
