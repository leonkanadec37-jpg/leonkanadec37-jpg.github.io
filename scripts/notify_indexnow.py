#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Отправка уведомлений в IndexNow (Bing, Yandex и партнёрские поисковые индексы)
о новых и обновлённых страницах Livi Jewelry.

По умолчанию читает все URL из sitemap.xml и поддерживает --dry-run перед отправкой.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

HOST = "livijewelry.kz"
INDEXNOW_KEY = "df378900d7f85042edfa58195d4ff5c3"
INDEXNOW_ENDPOINT = "https://api.indexnow.org/indexnow"
KEY_LOCATION = f"https://{HOST}/{INDEXNOW_KEY}.txt"
SITEMAP_FILE = "sitemap.xml"


def load_sitemap_urls(sitemap_path: str = SITEMAP_FILE) -> list[str]:
    if not os.path.exists(sitemap_path):
        raise FileNotFoundError(f"Sitemap file not found: {sitemap_path}")
    tree = ET.parse(sitemap_path)
    root = tree.getroot()
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    urls = [
        loc.text.strip()
        for loc in root.findall("sm:url/sm:loc", ns)
        if loc.text and loc.text.strip().startswith(f"https://{HOST}/")
    ]
    return urls


def submit_indexnow(urls: list[str], dry_run: bool = False) -> int:
    key_file = f"{INDEXNOW_KEY}.txt"
    if not os.path.exists(key_file):
        raise FileNotFoundError(f"IndexNow key file missing: {key_file}")

    payload = {
        "host": HOST,
        "key": INDEXNOW_KEY,
        "keyLocation": KEY_LOCATION,
        "urlList": urls,
    }
    if dry_run:
        print(f"[DRY-RUN] Ready to submit {len(urls)} URLs to {INDEXNOW_ENDPOINT} (keyLocation={KEY_LOCATION})")
        print(f"[DRY-RUN] Sample: {urls[:5]}")
        return 0

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        INDEXNOW_ENDPOINT,
        data=data,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            print(f"[OK] IndexNow accepted {len(urls)} URLs (HTTP {resp.status}).")
            return 0
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"[FAIL] IndexNow HTTP {exc.code}: {body}", file=sys.stderr)
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Submit Livi Jewelry URLs to IndexNow.")
    parser.add_argument("urls", nargs="*", help="Specific URLs to submit (defaults to all URLs in sitemap.xml)")
    parser.add_argument("--dry-run", action="store_true", help="Print payload summary without sending HTTP request")
    args = parser.parse_args()

    urls = args.urls or load_sitemap_urls()
    if not urls:
        print("No URLs to submit.", file=sys.stderr)
        return 1
    return submit_indexnow(urls, dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
