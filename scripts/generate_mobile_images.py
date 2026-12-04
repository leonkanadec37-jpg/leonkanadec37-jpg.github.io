#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Генератор мобильных WebP-изображений (320w, 400w, 750w, 1080w) для Livi Jewelry.
Создает оптимизированные копии фотографий:
- 320w (quality 70, method 6) для 2-колоночной мобильной сетки (<= 390px)
- 400w (quality 72, method 6) для 2-колоночной мобильной сетки и планшетов
- 750w (quality 76, method 6) для экранов 1-2x и планшетов
- 1080w (quality 78, method 6) для Hero-обложки на экранах высокой плотности
"""

import os
import json
import sys
from PIL import Image, ImageOps

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from product_images import get_product_images

ROOT_DIR = os.path.dirname(_SCRIPTS_DIR)
PRODUCTS_FILE = os.path.join(ROOT_DIR, "products.json")

# Standalone hero/cover images and required widths
STANDALONE_CONFIG = {
    "assets/hero-kole-iz-naturalnogo-zhemchuga-80000.webp": [
        (750, 76, "-750w.webp"),
        (1080, 78, "-1080w.webp"),
    ]
}


def resize_image(full_path, target_width, quality, out_path, force=False):
    # Check if out_path exists and is newer than source
    if not force and os.path.exists(out_path) and os.path.getmtime(out_path) >= os.path.getmtime(full_path):
        return False

    with Image.open(full_path) as im:
        im = ImageOps.exif_transpose(im)
        w, h = im.size
        if w > target_width:
            new_w = target_width
            new_h = int(h * (target_width / w))
            im_resized = im.resize((new_w, new_h), Image.Resampling.LANCZOS)
            im_resized.save(out_path, "WEBP", quality=quality, method=6)
        else:
            im.save(out_path, "WEBP", quality=quality, method=6)
    return True


def generate_mobile_images(force=False):
    if not os.path.exists(PRODUCTS_FILE):
        print(f"Error: {PRODUCTS_FILE} not found.")
        return

    with open(PRODUCTS_FILE, "r", encoding="utf-8") as f:
        products = json.load(f)

    generated = 0
    skipped = 0

    # 1. Product images (primary + additional gallery photos): 320w, 400w, and 750w
    seen_paths = set()
    for p in products:
        for rel_path in get_product_images(p):
            if not rel_path or rel_path in seen_paths:
                continue
            seen_paths.add(rel_path)
            full_path = os.path.join(ROOT_DIR, rel_path)
            if not os.path.exists(full_path):
                continue

            base, _ = os.path.splitext(full_path)

            for target_w, q, suffix in [
                (320, 66, "-320w.webp"),
                (400, 64, "-400w.webp"),
                (750, 76, "-750w.webp"),
            ]:
                try:
                    if resize_image(full_path, target_w, q, f"{base}{suffix}", force=force):
                        generated += 1
                    else:
                        skipped += 1
                except Exception as e:
                    print(f"Error generating {target_w}w for {full_path}: {e}")

    # 2. Standalone hero images
    for rel_path, configs in STANDALONE_CONFIG.items():
        full_path = os.path.join(ROOT_DIR, rel_path)
        if not os.path.exists(full_path):
            continue
        base, _ = os.path.splitext(full_path)
        for w, q, suffix in configs:
            out_path = f"{base}{suffix}"
            try:
                if resize_image(full_path, w, q, out_path, force=force):
                    generated += 1
                else:
                    skipped += 1
            except Exception as e:
                print(f"Error generating {suffix} for {full_path}: {e}")

    print(f"[Mobile Images] Done: {generated} generated, {skipped} up-to-date.")


if __name__ == "__main__":
    generate_mobile_images(force=("--force" in sys.argv))
