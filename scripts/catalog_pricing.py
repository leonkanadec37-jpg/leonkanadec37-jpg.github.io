#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Единый модуль правил ценообразования каталога Livi Jewelry.
Для комплектов (товаров с реальной разбивкой в bundle_options) в каталоге
отображается цена главного (самого дорогого) отдельного предмета с пометкой «от».
"""

import json
import os
import re
import sys
from typing import Optional

# Правила (имена-заглушки, подписи «от / бастап / dan», валюта) лежат в одном файле pricing_rules.json —
# его же встраивает в себя браузерный scripts/catalog-pricing.js (см. sync_js ниже).
RULES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pricing_rules.json")
JS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalog-pricing.js")
JS_BLOCK_RE = re.compile(
    r"(/\* pricing_rules\.json:begin \*/)(.*?)(/\* pricing_rules\.json:end \*/)", re.S
)


def load_rules(path: str = RULES_PATH) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        rules = json.load(f)
    rules.pop("_comment", None)
    return rules


RULES = load_rules()
PLACEHOLDER_OPTION_NAMES = frozenset(RULES["placeholder_option_names"])
CURRENCY = RULES["currency_symbol"]
THOUSANDS_SEPARATOR = RULES["thousands_separator"]


def _from_label(lang: str) -> dict:
    labels = RULES["from_price_labels"]
    return labels.get(lang) or labels[RULES["default_lang"]]


def _valid_int_price(value) -> Optional[int]:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        iv = int(value)
        return iv if iv > 0 else None
    return None


def real_bundle_options(product: dict) -> list[dict]:
    """
    Возвращает исходный список bundle_options, если это настоящая разбивка комплекта:
    - bundle_options является непустым списком словарей;
    - ни один вариант не носит имя заглушки PLACEHOLDER_OPTION_NAMES;
    - есть хотя бы один вариант с is_full=False и ценой > 0.
    Иначе возвращает [].
    """
    if not isinstance(product, dict):
        return []
    opts = product.get("bundle_options")
    if not isinstance(opts, list) or not opts:
        return []

    has_non_full = False
    for opt in opts:
        if not isinstance(opt, dict):
            return []
        name = str(opt.get("name") or "").strip()
        if name in PLACEHOLDER_OPTION_NAMES:
            return []
        if not opt.get("is_full") and _valid_int_price(opt.get("price")) is not None:
            has_non_full = True

    return opts if has_non_full else []


def has_from_price(product: dict) -> bool:
    return bool(real_bundle_options(product))


def main_bundle_option(product: dict) -> Optional[tuple[int, dict]]:
    """
    Возвращает (orig_index, opt) с максимальной ценой среди is_full=False.
    При равенстве цен выбирается элемент с меньшим исходным индексом.
    """
    opts = real_bundle_options(product)
    if not opts:
        return None

    best_idx = None
    best_opt = None
    best_price = -1
    for idx, opt in enumerate(opts):
        if opt.get("is_full"):
            continue
        p = _valid_int_price(opt.get("price"))
        if p is None:
            continue
        if p > best_price:
            best_price = p
            best_idx = idx
            best_opt = opt

    if best_idx is None or best_opt is None:
        return None
    return best_idx, best_opt


def catalog_price(product: dict) -> int:
    """Цена для витрин и карточек каталога: главный предмет комплекта или полная price."""
    main = main_bundle_option(product)
    if main is not None:
        return int(main[1]["price"])
    return int((product or {}).get("price") or 0)


def ordered_bundle_options(product: dict) -> list[tuple[int, dict]]:
    """
    Возвращает [(orig_index, opt), ...]:
    сначала отдельные предметы (is_full=False) по убыванию цены (стабильно по orig_index),
    затем полный комплект (is_full=True) последним.
    """
    opts = real_bundle_options(product)
    if not opts:
        return []

    non_full = [(i, o) for i, o in enumerate(opts) if not o.get("is_full")]
    full = [(i, o) for i, o in enumerate(opts) if o.get("is_full")]
    non_full.sort(key=lambda pair: (-int(_valid_int_price(pair[1].get("price")) or 0), pair[0]))
    return non_full + full


def full_option_index(product: dict) -> Optional[int]:
    opts = real_bundle_options(product)
    for idx, opt in enumerate(opts):
        if opt.get("is_full"):
            return idx
    return None


def variant_param(orig_index: int, opt: dict) -> str:
    return "full" if opt.get("is_full") else str(orig_index)


def format_price_num(amount: int) -> str:
    return f"{int(amount):,}".replace(",", THOUSANDS_SEPARATOR)


def format_from_price(amount: int, lang: str = "ru") -> str:
    amt = f"{format_price_num(amount)} {CURRENCY}"
    label = _from_label(lang)
    return f"{label['word']} {amt}" if label["position"] == "prefix" else f"{amt} {label['word']}"


def price_html(product: dict, lang: str = "ru") -> str:
    amt = f"{format_price_num(catalog_price(product))} {CURRENCY}"
    if not has_from_price(product):
        return amt
    label = _from_label(lang)
    word = f'<span class="price-from">{label["word"]}</span>'
    return f"{word} {amt}" if label["position"] == "prefix" else f"{amt} {word}"


# ---------- синхронизация с браузерным scripts/catalog-pricing.js ----------


def rules_js_literal(rules: Optional[dict] = None) -> str:
    return json.dumps(rules if rules is not None else RULES, ensure_ascii=False, indent=2)


def embedded_js_rules(js_path: str = JS_PATH) -> dict:
    with open(js_path, "r", encoding="utf-8") as f:
        m = JS_BLOCK_RE.search(f.read())
    if not m:
        raise ValueError(f"{js_path}: не найден блок /* pricing_rules.json:begin */ … /* pricing_rules.json:end */")
    return json.loads(m.group(2))


def sync_js(js_path: str = JS_PATH) -> bool:
    """Встраивает pricing_rules.json в catalog-pricing.js. True — файл изменён."""
    with open(js_path, "r", encoding="utf-8") as f:
        src = f.read()
    if not JS_BLOCK_RE.search(src):
        raise ValueError(f"{js_path}: не найден блок pricing_rules.json")
    new_src = JS_BLOCK_RE.sub(lambda m: f"{m.group(1)} {rules_js_literal()} {m.group(3)}", src, count=1)
    if new_src == src:
        return False
    with open(js_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(new_src)
    return True


if __name__ == "__main__":
    # python scripts/catalog_pricing.py          — встроить правила в JS (шаг сборки)
    # python scripts/catalog_pricing.py --check  — только проверить, что JS совпадает с JSON
    if "--check" in sys.argv[1:]:
        if embedded_js_rules() != RULES:
            print("[FAIL] scripts/catalog-pricing.js расходится с scripts/pricing_rules.json — запустите python scripts/catalog_pricing.py")
            sys.exit(1)
        print("[OK] Правила цен в catalog-pricing.js совпадают с pricing_rules.json")
    else:
        changed = sync_js()
        print("[OK] Правила цен встроены в catalog-pricing.js" + (" (обновлено)" if changed else " (без изменений)"))
