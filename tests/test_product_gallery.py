#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for multi-photo gallery rendering across RU/KZ/UZ generators."""

import json
import os
import sys
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(ROOT_DIR, "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from product_images import (
    get_product_images,
    render_card_multi_badge,
    render_product_gallery_html,
)


class TestProductGallery(unittest.TestCase):
    def test_get_product_images_dedup_and_order(self):
        p = {
            "image": "/assets/a.webp",
            "images": ["assets/a.webp", "/assets/b.webp", "assets/c.webp", ""],
        }
        self.assertEqual(
            get_product_images(p),
            ["assets/a.webp", "assets/b.webp", "assets/c.webp"],
        )

    def test_single_photo_renders_classic_markup(self):
        p = {"id": "prod_01", "image": "assets/kole-iz-naturalnogo-zhemchuga-80000.webp"}
        self.assertEqual(render_card_multi_badge(p), "")
        html_ru = render_product_gallery_html(
            p,
            alt_text="Колье",
            instagram_url="https://instagram.com/livi_jwl",
            ig_aria="IG",
            ig_label="Instagram",
            lang="ru",
        )
        self.assertIn('data-gallery-count="1"', html_ru)
        self.assertNotIn("product-gallery--multi", html_ru)
        self.assertNotIn("pg-thumbs", html_ru)

    def test_multi_photo_renders_swipe_gallery_and_badge(self):
        p = {
            "id": "prod_999",
            "image": "assets/a.webp",
            "images": ["assets/a.webp", "assets/b.webp", "assets/c.webp"],
        }
        badge = render_card_multi_badge(p)
        self.assertIn("card-photo-count", badge)
        self.assertIn("<span>3</span>", badge)

        for lang in ("ru", "kk", "uz"):
            html_out = render_product_gallery_html(
                p,
                alt_text="Украшение",
                instagram_url="https://instagram.com/livi_jwl",
                ig_aria="IG",
                ig_label="Instagram",
                lang=lang,
            )
            self.assertIn('product-gallery--multi', html_out)
            self.assertIn('data-gallery-count="3"', html_out)
            self.assertIn('class="pg-track"', html_out)
            self.assertIn('class="pg-thumbs"', html_out)
            self.assertEqual(html_out.count('class="pg-slide"'), 3)
            self.assertEqual(html_out.count('data-index="'), 3)
            self.assertIn('<span class="pg-counter-cur">1</span> / 3', html_out)

    def test_ru_kz_uz_page_builders_include_multi_photo_gallery(self):
        from generate_product_pages import build_product_page_html
        from generate_kz_pages import build_kz_product_page, translate_product_kz
        from generate_uz_pages import build_uz_product_page, translate_product_uz

        with open(os.path.join(ROOT_DIR, "products.json"), "r", encoding="utf-8") as f:
            products = json.load(f)
        with open(os.path.join(ROOT_DIR, "index.html"), "r", encoding="utf-8") as f:
            home_html = f.read()

        sample = dict(products[0])
        second_img = products[1]["image"]
        sample["images"] = [sample["image"], second_img]

        ru_html = build_product_page_html(sample, products, home_html)
        self.assertIn("product-gallery--multi", ru_html)
        self.assertIn('class="pg-thumbs"', ru_html)
        self.assertIn("/scripts/product-gallery.js", ru_html)
        self.assertIn(second_img.lstrip("/"), ru_html)

        kz_sample = translate_product_kz(sample)
        kz_all = [translate_product_kz(p) for p in products]
        kz_html = build_kz_product_page(kz_sample, kz_all)
        self.assertIn("product-gallery--multi", kz_html)
        self.assertIn('class="pg-thumbs"', kz_html)
        self.assertIn("/scripts/product-gallery.js", kz_html)

        uz_sample = translate_product_uz(sample)
        uz_all = [translate_product_uz(p) for p in products]
        uz_html = build_uz_product_page(uz_sample, uz_all)
        self.assertIn("product-gallery--multi", uz_html)
        self.assertIn('class="pg-thumbs"', uz_html)
        self.assertIn("/scripts/product-gallery.js", uz_html)


if __name__ == "__main__":
    unittest.main()
