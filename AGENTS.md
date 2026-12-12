# Правила проекта Livi Jewelry для AI-ассистента

## 1. Архитектура и продакшен-цепочка

Проект состоит из **двух связанных репозиториев**:

1. **Боевой сайт (`livijewelry.kz`)**:
   - Репозиторий: `leonkanadec37-jpg/leonkanadec37-jpg.github.io`, ветка `main`.
   - Локальная папка: `D:\Livi_jewelry (Antigravity)`.
   - Хостинг: **GitHub Pages** (`CNAME` → `livijewelry.kz`, DNS-зона у `hoster.kz` указывает A-записями на `185.199.108-111.153` и `www` CNAME на `leonkanadec37-jpg.github.io`). Любой `git push` в `main` = немедленный деплой в production.
   - Бэкенда и CMS на сайте нет: каталог хранится в `products.json`, ценовые правила в `scripts/pricing_rules.json`, отзывы в `reviews.json`.
   - **Корзины на сайте нет** (`cart.html` — служебная заглушка), единственный канал заказа — **WhatsApp** (`scripts/wa-order.js`).
   - Три локали: RU (`/`), KZ (`/kz/`), UZ (`/uz/`).

2. **Веб-кабинет управления товарами**:
   - URL: `https://livi-jewelry-admin-production.up.railway.app/` (FastAPI + PWA).
   - Репозиторий: `leonidmetalnikov90-dotcom/Livi-Jewelry-Admin`, локальная копия: `D:\Projects\livi-jewelry-admin`.
   - Хостинг: Railway (`perfect-essence` / `production` / сервис `Livi-Jewelry-Admin`, volume `/data`).
   - Кабинет держит клон сайта в `/data/site-repo`, добавляет/редактирует/удаляет товары, запускает генераторы из `build_all.py` и пушит коммиты прямо в `main` репозитория сайта от имени `Livi Jewelry Admin <admin@livijewelry.kz>`.

> **Критично перед локальными правками:** всегда делай `git fetch origin` и проверяй, не ушёл ли `origin/main` вперёд из-за коммитов веб-кабинета. При изменении формата `products.json`, структуры `assets/` (`320w/400w/750w`) или `STEPS` в `build_all.py` обязательно проверяй совместимость с `Livi-Jewelry-Admin`.

## 2. Добавление и управление товарами

1. **Основной рабочий процесс (СТРОГОЕ ПРАВИЛО)**:
   - Товары добавляются, редактируются (цена, фото, статус «Продано») и удаляются вручную через веб-кабинет на Railway (`https://livi-jewelry-admin-production.up.railway.app/`).
   - **Google Диск больше не используется.** Скрипт `sync_drive.py` и `excluded_products.json` имеют статус **deprecated** (оставлены временно как legacy-зависимость для `scripts/add_product.py` и теста №35 в `scripts/verify_audit.py`; не использовать для новых загрузок).

2. **Политика ассортимента**:
   - В каталог допускаются все авторские украшения без отсечения по материалам (включая чешское и ювелирное стекло), если нет прямого указания владельца.

3. **Защита от дубликатов (СТРОГОЕ ПРАВИЛО)**:
   - Никогда не добавлять товары повторно, если они уже есть в `products.json`.
   - Проверка дубликатов выполняется по визуальному сходству фотографии (перцептивный отпечаток) и по нормализованному названию + цене.

4. **Стандарты медиафайлов**:
   - Все фотографии конвертируются в **WebP** (качество 82, метод 6) с обязательным `ImageOps.exif_transpose(im)` и пропорциями карточек 3:4 (max `1440x1920`).
   - Мобильные варианты (`-320w.webp`, `-400w.webp`, `-750w.webp`) генерируются скриптом `scripts/generate_mobile_images.py` (встроен в `build_all.py`). При удалении товара обязательно удалять все производные (`-320w/-400w/-750w/-1080w.webp`) и HTML-страницы во всех 3 локалях (`product/`, `kz/product/`, `uz/product/`).

5. **Правило соответствия цен и детального описания комплектов**:
   - Описание товара на сайте должно полностью соответствовать фактической цене.
   - Для товаров-комплектов (`category: "Sets"`):
     - В поле `price` указывается **полная стоимость комплекта** (сумма всех элементов).
     - В `bundle_options` и в `description` **обязательно указывается реальная разбивка стоимости каждого элемента** (без заглушек `70/30` «Основное украшение комплекта» / «Дополнительный элемент сета»).
     - При изменении цены комплекта должны синхронно обновляться `price`, `bundle_options` и текст `description`.
     - Пометка `(под заказ)` сохраняется в названии и описании (`preOrder="5"` в `kaspi_feed.xml`).

6. **Сборка, фиды и проверка (ОБЯЗАТЕЛЬНО)**:
   - **НЕ редактируй вручную сгенерированные файлы**: `product/`, `kz/`, `uz/`, 21 SEO-хаб, `cart.html`, `sitemap.xml`, `*_feed.xml`, `feeds/*.csv`. Меняй исходники (`products.json`, `scripts/`, `styles.css`) и запускай:
     ```bash
     python build_all.py
     ```
     Оркестратор пересобирает RU/KZ/UZ страницы, мобильные WebP, фиды (Google Shopping, Kaspi `kaspi_feed.xml` + `feeds/kaspi_catalog.csv`, 2ГИС, Pinterest), `sitemap.xml` и прогоняет автотесты `scripts/verify_audit.py`.
   - Профильные тесты в `tests/`: `test_pricing_rules.py`, `test_product_gallery.py`, `test_mobile_menu_visual.py`, `test_safari_iphone.py`.
   - Не запускай `scripts/ai_preview_*.py` (платный Gemini API) без отдельной команды владельца.

## 3. Строгая архитектура папок и размещение файлов (СТРОГОЕ ПРАВИЛО)

**ЗАПРЕЩЕНО складывать в корень проекта новые рекламные скрипты, CSV-отчёты, дампы, временные тесты и документацию.** Все файлы должны строго раскладываться по профильным папкам:

1. **`marketing/google_ads/`** — реклама Google Ads и поисковая аналитика (`scripts/`, `data/`, `docs/`), отчёты в `marketing/reports/`, архив в `marketing/ads_archive/`.
2. **`assets/`** — исключительно медиафайлы боевого сайта (`.webp` фото товаров и их `320w/400w/750w/1080w` варианты, видео/постеры витрины, логотипы) и `assets/icons/`.
3. **`feeds/`** — CSV-каталоги для маркетплейсов и соцсетей (`feeds/kaspi_catalog.csv`, `feeds/2gis_catalog.csv`, `feeds/pinterest_bulk_pins.csv`).
4. **`tests/`** — автотесты (`test_*.py`) и временные фикстуры в `tests/fixtures/` (игнорируются Git).
5. **`docs/`** — техническая документация проекта и отчёты аудитов.
6. **`scripts/`** — генераторы сайта и фидов (`generate_*.py`), модуль цен (`catalog_pricing.py`, `pricing_rules.json`), автотесты (`verify_audit.py`), клиентские модули (`wa-order.js`, `product-gallery.js`, `storefront-menu.js`, `catalog-pricing.js`).
7. **`backups/`** — локальные резервные копии (в `.gitignore`, не коммитятся).
8. **Корень проекта (`/`)** — содержит **только**:
   - Боевые страницы сайта (`index.html`, `shop.html`, `cart.html`, сервисные страницы и 21 кластерный SEO-хаб) и языковые директории (`kz/`, `uz/`, `product/`).
   - Публичные XML-фиды и карты сайта (`kaspi_feed.xml`, `feed.xml`, `google_merchant_feed.xml`, `2gis_feed.xml`, `pinterest_feed.xml`, `sitemap.xml`, `robots.txt`).
   - Базу каталога (`products.json`, `reviews.json`, legacy `excluded_products.json`).
   - Главный пульт сборки (`build_all.py`, legacy `sync_drive.py`), инструкции агентов (`AGENTS.md`, `CLAUDE.md`).
   - Конфиги веб-сервера и PWA (`CNAME`, `.nojekyll`, `site.webmanifest`, `service-worker.js`, `styles.css`, `favicon.ico`, `requirements.txt`).
