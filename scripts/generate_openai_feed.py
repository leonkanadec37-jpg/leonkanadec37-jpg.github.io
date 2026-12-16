#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Генератор товарного фида OpenAI / ChatGPT Shopping & Ads (Livi Jewelry):
  - openai_feed.csv (корень сайта, https://livijewelry.kz/openai_feed.csv)

Соответствует спецификации OpenAI Commerce Product Feed (CSV UTF-8):
  - Полная выгрузка товаров из products.json с сохранением стабильных item_id
  - Детальные описания и полные цены комплектов без заглушек (catalog_pricing)
  - Разметка наличия (in_stock / pre_order / out_of_stock) и флагов search/ads/checkout
  - Гео-теги для Казахстана (target_countries=["KZ"], store_country="KZ", валюта KZT)
"""

import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from catalog_pricing import has_from_price
from generate_feed import (
    PRODUCTS_FILE,
    SITE_URL,
    build_rich_description,
    infer_color,
)
from product_images import get_product_images

OUTPUT_CSV = "openai_feed.csv"

OPENAI_CATEGORY_MAP = {
    "Necklaces": "Apparel & Accessories > Jewelry > Necklaces",
    "Lariats": "Apparel & Accessories > Jewelry > Necklaces",
    "Chains": "Apparel & Accessories > Jewelry > Necklaces",
    "Bracelets": "Apparel & Accessories > Jewelry > Bracelets",
    "Earrings": "Apparel & Accessories > Jewelry > Earrings",
    "Rings": "Apparel & Accessories > Jewelry > Rings",
    "Brooches": "Apparel & Accessories > Jewelry > Brooches & Lapel Pins",
    "Sets": "Apparel & Accessories > Jewelry > Jewelry Sets",
}

FIELDNAMES = [
    "item_id",
    "title",
    "description",
    "url",
    "brand",
    "seller_name",
    "seller_url",
    "image_url",
    "additional_image_urls",
    "availability",
    "price",
    "condition",
    "product_category",
    "material",
    "color",
    "gender",
    "age_group",
    "shipping_price",
    "accepts_returns",
    "return_deadline_in_days",
    "return_policy",
    "seller_privacy_policy",
    "seller_tos",
    "target_countries",
    "store_country",
    "is_eligible_search",
    "is_eligible_checkout",
    "is_ads_eligible",
]


def _clean_text(text: str, max_len: int) -> str:
    collapsed = " ".join((text or "").split())
    if len(collapsed) <= max_len:
        return collapsed
    return collapsed[: max_len - 3].rstrip() + "..."


def _resolve_availability(product: dict, search_blob: str) -> str:
    if product.get("archived") or not product.get("inStock", True):
        return "out_of_stock"
    if "под заказ" in search_blob:
        return "pre_order"
    return "in_stock"


def build_openai_row(product: dict) -> dict[str, str]:
    """Build one OpenAI Commerce CSV row from a products.json entry."""
    prod_id = str(product.get("id", "")).strip()
    raw_title = (product.get("title") or "").strip()
    title = _clean_text(raw_title, 150)

    rich_desc = build_rich_description(product)
    description = _clean_text(rich_desc, 5000)

    suffix = "?v=full" if has_from_price(product) else ""
    item_url = f"{SITE_URL}/product/{prod_id}.html{suffix}"

    images = get_product_images(product)
    if not images:
        primary_rel = (product.get("image") or "").strip().lstrip("/")
        images = [primary_rel] if primary_rel else []
    image_url = f"{SITE_URL}/{images[0]}" if images else ""
    additional_urls = ",".join(f"{SITE_URL}/{img}" for img in images[1:11])

    availability = _resolve_availability(product, f"{raw_title} {rich_desc}".lower())
    is_active = availability != "out_of_stock"

    price_val = int(product.get("price", 0))
    materials = product.get("materials") or ["Натуральный жемчуг", "Ювелирный сплав"]
    category = product.get("category", "Necklaces")

    return {
        "item_id": prod_id,
        "title": title,
        "description": description,
        "url": item_url,
        "brand": "Livi Jewelry",
        "seller_name": "Livi Jewelry",
        "seller_url": SITE_URL,
        "image_url": image_url,
        "additional_image_urls": additional_urls,
        "availability": availability,
        "price": f"{price_val}.00 KZT",
        "condition": "new",
        "product_category": OPENAI_CATEGORY_MAP.get(category, "Apparel & Accessories > Jewelry"),
        "material": ", ".join(materials[:3]),
        "color": infer_color(materials, raw_title),
        "gender": "female",
        "age_group": "adult",
        "shipping_price": "4000.00 KZT",
        "accepts_returns": "true",
        "return_deadline_in_days": "14",
        "return_policy": f"{SITE_URL}/delivery.html",
        "seller_privacy_policy": f"{SITE_URL}/privacy.html",
        "seller_tos": f"{SITE_URL}/terms.html",
        "target_countries": json.dumps(["KZ"]),
        "store_country": "KZ",
        "is_eligible_search": "true" if is_active else "false",
        "is_eligible_checkout": "false",
        "is_ads_eligible": "true" if is_active else "false",
    }


def generate_openai_feed(products_path: str = PRODUCTS_FILE, output_path: str = OUTPUT_CSV) -> int:
    if not os.path.exists(products_path):
        raise FileNotFoundError(f"Products file not found: {products_path}")

    with open(products_path, "r", encoding="utf-8") as f:
        products = json.load(f)

    rows = [build_openai_row(p) for p in products]

    with open(output_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES, quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        writer.writerows(rows)

    active_count = sum(1 for r in rows if r["is_eligible_search"] == "true")
    print(f"Successfully generated {output_path}: {len(rows)} total rows ({active_count} active in search).")
    return len(rows)


if __name__ == "__main__":
    generate_openai_feed()
