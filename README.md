# Merged JINSB Repo

[![Update Repo](https://github.com/rAze-ux/jinsb_repo/actions/workflows/update.yml/badge.svg)](https://github.com/rAze-ux/jinsb_repo/actions/workflows/update.yml)
[![Last Commit](https://img.shields.io/github/last-commit/rAze-ux/jinsb_repo)](https://github.com/rAze-ux/jinsb_repo/commits/main)
[![Tweaks](https://img.shields.io/badge/tweaks-1200%2B-blue)](https://github.com/rAze-ux/jinsb_repo)
[![Sources](https://img.shields.io/badge/sources-26-green)](https://github.com/rAze-ux/jinsb_repo)
![Visitors](https://visitor-badge.laobi.icu/badge?page_id=rAze-ux.jinsb_repo)

**1200+ tweaks** from 26 JINSB repositories — all in one place.

## 📡 Usage in JINSB

Add this repo to your JINSB:
```

https://rAze-ux.github.io/jinsb_repo/repo.json

```

## ✨ Features

- ✅ **1200+ tweaks** (26 repositories merged)
- 🤝 **Direct line to the developers** — fast fixes
- ⏱ **Auto-update every 15 minutes** — always up-to-date base
- 🌐 Bilingual descriptions (English / Русский)
- 📂 Organized by 23 categories (Apps, Status Bar, Home Screen, Lock Screen, Dock, etc.)
- 🔗 All file/icon URLs are absolute — work immediately
- ⚙️ Auto-updated via GitHub Actions

## 🔄 Manual Update

Run locally:

```bash
python build.py
```

📁 Repo Structure

```
jinsb_repo/
├── repo.json              # Main index (this is the JINSB repo URL)
├── build.py               # Script to rebuild repo.json
└── .github/workflows/
    └── update.yml         # Auto-update workflow
```

🙏 Credits

Merged from 26 sources: Mr-P0tat00, jond-ie, NightVibes33, xnucade, mommy, nexiumdevv, rAze-ux, xandergreer, rin.pink, jayybg, DamiienL, cla33ic, ezvxxx, loberjailed, Alaaaya, bernardojsm89, Samae, adnan120hz, daokethinh, Afnas-shan, elixss, minhdepzai, LumiRepo, killed, YangJiiii.

```

**Что добавлено:**
- Строка `![Visitors](...)` — счётчик посетителей через `visitor-badge.laobi.icu`
- Счётчик привязан к `page_id=rAze-ux.jinsb_repo` — уникальный для твоего репозитория

**Примечание:** `visitor-badge.laobi.icu` — сторонний сервис, иногда может быть недоступен. Если счётчик не отображается, можно заменить на альтернативу:
```markdown
![Visitors](https://api.visitorbadge.io/api/visitors?path=https%3A%2F%2Fgithub.com%2FrAze-ux%2Fjinsb_repo&label=Visitors&countColor=%23263759)
```