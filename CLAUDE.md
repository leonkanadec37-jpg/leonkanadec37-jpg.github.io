# CLAUDE.md — Livi Jewelry (`livijewelry.kz`)

1. Прочитай `AGENTS.md` в корне этого репозитория — это единый источник правил проекта (Google Диск больше не используется, `sync_drive.py` — deprecated).
2. Перед любыми правками проверь `git fetch origin`, `git status --short --branch` и `.ai-collab/ACTIVE_TASK`: в `main` пушит веб-кабинет на Railway (`Livi Jewelry Admin`) и работают другие агенты. Чужие незакоммиченные правки не откатывай.
3. Контуры проекта:
   - Сайт (`D:\Livi_jewelry (Antigravity)` → `leonkanadec37-jpg/leonkanadec37-jpg.github.io`, GitHub Pages `main`).
   - Веб-кабинет (`D:\Projects\livi-jewelry-admin` → `leonidmetalnikov90-dotcom/Livi-Jewelry-Admin`, Railway `perfect-essence` / `production` / `Livi-Jewelry-Admin`).
4. Не редактируй вручную сгенерированные файлы (`product/`, `kz/`, `uz/`, 21 SEO-хаб, `cart.html`, `sitemap.xml`, `*_feed.xml`, `feeds/*.csv`). Меняй исходники (`products.json`, `scripts/`, `styles.css`) и пересобирай: `python build_all.py`.
5. Корзины на сайте нет — единственный канал заказа WhatsApp (`scripts/wa-order.js`).
6. После правок обязательно прогоняй `python build_all.py` (включая `scripts/verify_audit.py`) и профильные тесты из `tests/`. Не запускай `scripts/ai_preview_*.py` (платный Gemini API) и не делай `git push` / деплой без отдельной команды владельца.
