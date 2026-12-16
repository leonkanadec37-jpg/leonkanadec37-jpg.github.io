#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Единый оркестратор сборки и проверки сайта Livi Jewelry (livijewelry.kz):
Последовательно запускает все генераторы кодовой базы и тестовый сьют.
Корзины на сайте нет: единственный канал заказа — WhatsApp (scripts/wa-order.js).
  1) generate_product_pages.py (RU страницы товаров + пререндеринг витрин)
  2) generate_seo_hubs.py (21 кластерный SEO-хаб на RU, KZ, UZ)
  3) generate_kz_pages.py (витрина KZ + казахские страницы товаров)
  4) generate_uz_pages.py (витрина UZ + узбекские страницы товаров)
  5) generate_feed.py (Google Merchant Center feed.xml)
  6) generate_kaspi_feed.py (товарный фид и каталог Kaspi.kz)
  7) generate_2gis_catalog.py (товарный фид и каталог 2ГИС)
  8) generate_pinterest_assets.py (каталог и пины Pinterest)
  9) generate_sitemap.py (XML карта сайта sitemap.xml)
  10) verify_audit.py (автотесты всех 45 SEO/технических инвариантов)

При любой ошибке процесс немедленно прерывается с кодом выхода != 0.
"""

import os
import sys
import subprocess
import time

sys.dont_write_bytecode = True
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT_DIR)

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

STEPS = [
    ("scripts/catalog_pricing.py", "0/10 Встраивание правил цен pricing_rules.json в catalog-pricing.js"),
    ("scripts/generate_mobile_images.py", "0/10 Генерация мобильных 750w WebP изображений"),
    ("scripts/patch_static_pages.py", "0/10 Единая шапка (WhatsApp вместо корзины) на статичных страницах"),
    ("scripts/generate_product_pages.py", "1/10 Генерация RU страниц товаров и пререндеринг витрин"),
    ("scripts/generate_seo_hubs.py", "2/10 Генерация 21 кластерного SEO-хаба (RU, KZ, UZ)"),
    ("scripts/generate_kz_pages.py", "3/10 Генерация казахской витрины и KZ страниц товаров"),
    ("scripts/generate_uz_pages.py", "4/10 Генерация узбекской витрины и UZ страниц товаров"),
    ("scripts/generate_cart_pages.py", "4/10 Служебные cart.html (RU/KZ/UZ): корзина отключена, заказ в WhatsApp"),
    ("scripts/generate_feed.py", "5/10 Генерация товарного фида Google Shopping"),
    ("scripts/generate_kaspi_feed.py", "6/10 Генерация товарного фида и каталога Kaspi.kz"),
    ("scripts/generate_2gis_catalog.py", "7/10 Генерация товарного фида и каталога 2ГИС"),
    ("scripts/generate_pinterest_assets.py", "8/10 Генерация каталога и пинов Pinterest"),
    ("scripts/generate_openai_feed.py", "8/10 Генерация товарного фида OpenAI / ChatGPT (openai_feed.csv)"),
    ("scripts/generate_sitemap.py", "9/10 Генерация карты сайта sitemap.xml"),
    ("scripts/verify_audit.py", "10/10 Запуск валидации технического аудита и 45 тестов инвариантов"),
]


def run_step(script_name: str, desc: str):
    print(f"\n========================================================")
    print(f">> [{desc}]")
    print(f"   Выполняется: python {script_name}...")
    print(f"========================================================")

    start_time = time.time()
    cmd = [sys.executable, script_name]
    res = subprocess.run(cmd)
    time.sleep(0.15)
    elapsed = time.time() - start_time

    if res.returncode != 0:
        print(f"\n[FAIL] Шаг {script_name} завершился с ошибкой (код {res.returncode}) за {elapsed:.2f}с")
        sys.exit(res.returncode)

    print(f"[OK] Шаг {script_name} успешно выполнен за {elapsed:.2f}с")


def main():
    print("========================================================")
    print("НАЧАЛО ПОЛНОЙ СБОРКИ И ВЕРИФИКАЦИИ LIVI JEWELRY")
    print("========================================================")

    total_start = time.time()
    for script, desc in STEPS:
        run_step(script, desc)

    total_elapsed = time.time() - total_start
    print("\n========================================================")
    print(f"ВСЕ ЭТАПЫ СБОРКИ И ТЕСТЫ УСПЕШНО ПРОЙДЕНЫ ({total_elapsed:.2f}с)!")
    print("========================================================\n")


if __name__ == "__main__":
    main()
