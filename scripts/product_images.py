#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Shared product image helpers for Livi Jewelry static generators.
Normalizes single (`image`) and multi-photo (`images`) product schemas and
renders the product page swipe gallery + catalog card multi-photo indicator.
"""

from __future__ import annotations

import html
import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

GALLERY_I18N = {
    "ru": {
        "gallery_aria": "Галерея фотографий украшения",
        "prev_aria": "Предыдущее фото",
        "next_aria": "Следующее фото",
        "thumbs_aria": "Выбор фотографии",
        "thumb_n": "Фото {n}",
        "photo_n": "{alt} — фото {n}",
    },
    "kk": {
        "gallery_aria": "Әшекей фотосуреттер галереясы",
        "prev_aria": "Алдыңғы фото",
        "next_aria": "Келесі фото",
        "thumbs_aria": "Фотосуретті таңдау",
        "thumb_n": "Фото {n}",
        "photo_n": "{alt} — {n}-фото",
    },
    "uz": {
        "gallery_aria": "Taqinchoq rasmlari galereyasi",
        "prev_aria": "Oldingi rasm",
        "next_aria": "Keyingi rasm",
        "thumbs_aria": "Rasmni tanlash",
        "thumb_n": "Rasm {n}",
        "photo_n": "{alt} — {n}-rasm",
    },
}


def get_product_images(product: dict) -> list[str]:
    """Return deduplicated relative image paths (no leading slash), primary first."""
    seen: list[str] = []
    primary = (product.get("image") or "").strip().lstrip("/")
    if primary:
        seen.append(primary)
    for raw in product.get("images") or []:
        if not isinstance(raw, str):
            continue
        rel = raw.strip().lstrip("/")
        if rel and rel not in seen:
            seen.append(rel)
    return seen


def image_variants(img_rel: str) -> tuple[str, str, str]:
    """Return (thumb_400w, mob_750w, full_1440w) relative paths without leading slash."""
    clean = img_rel.lstrip("/")
    base, _ = os.path.splitext(clean)
    return f"{base}-400w.webp", f"{base}-750w.webp", clean


def build_srcset_attr(
    img_rel: str,
    sizes: str = "(max-width: 768px) calc(50vw - 22px), 300px",
    leading_slash: bool = True,
) -> str:
    """Build srcset attribute string using existing 320w / 400w / 750w variants on disk."""
    thumb_rel, mob_rel, full_rel = image_variants(img_rel)
    base, _ = os.path.splitext(full_rel)
    small_rel = f"{base}-320w.webp"
    prefix = "/" if leading_slash else ""
    parts: list[str] = []
    if os.path.exists(os.path.join(ROOT_DIR, small_rel)):
        parts.append(f"{prefix}{small_rel} 320w")
    if os.path.exists(os.path.join(ROOT_DIR, thumb_rel)):
        parts.append(f"{prefix}{thumb_rel} 400w")
    if os.path.exists(os.path.join(ROOT_DIR, mob_rel)):
        parts.append(f"{prefix}{mob_rel} 750w")
    if not parts:
        return ""
    parts.append(f"{prefix}{full_rel} 1440w")
    return f' srcset="{", ".join(parts)}" sizes="{sizes}"'


def render_card_multi_badge(product: dict) -> str:
    """Return a subtle photo-count badge for catalog cards when product has >1 photo."""
    imgs = get_product_images(product)
    if len(imgs) <= 1:
        return ""
    return (
        '<span class="card-photo-count" aria-hidden="true">'
        '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="5" width="14" height="14" rx="2"></rect>'
        '<path d="M7 3h12a2 2 0 0 1 2 2v12"></path>'
        '</svg>'
        f"<span>{len(imgs)}</span>"
        "</span>"
    )


def render_product_gallery_html(
    product: dict,
    *,
    alt_text: str,
    instagram_url: str,
    ig_aria: str,
    ig_label: str,
    lang: str = "ru",
    extra_wrap_for_single: bool = False,
) -> str:
    """Render .product-gallery markup for 1 photo (classic) or 2+ photos (swipe + thumbs)."""
    pid = product.get("id", "")
    imgs = get_product_images(product)
    if not imgs:
        imgs = ["assets/placeholder.webp"]

    ig_btn_html = f"""        <a href="{instagram_url}" class="product-ig-btn" id="igModelBtn" target="_blank" rel="noopener" data-item-id="{pid}" aria-label="{html.escape(ig_aria)}">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <rect x="2" y="2" width="20" height="20" rx="5" ry="5"></rect>
            <path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z"></path>
            <line x1="17.5" y1="6.5" x2="17.51" y2="6.5"></line>
          </svg>
          <span>{html.escape(ig_label)}</span>
        </a>"""

    if len(imgs) == 1:
        img_rel = imgs[0]
        srcset = build_srcset_attr(img_rel, sizes="(max-width: 640px) 100vw, 50vw", leading_slash=True)
        img_tag = (
            f'<img src="/{img_rel}"{srcset} alt="{html.escape(alt_text)}" '
            f'width="900" height="1200" fetchpriority="high" decoding="async" />'
        )
        if extra_wrap_for_single:
            inner = f'        <div class="product-main-img-wrap">\n          {img_tag}\n        </div>'
        else:
            inner = f"        {img_tag}"
        return f"""      <div class="product-gallery" data-gallery-count="1">
{inner}
{ig_btn_html}
      </div>"""

    tr = GALLERY_I18N.get(lang, GALLERY_I18N["ru"])
    total = len(imgs)
    slides_html: list[str] = []
    thumbs_html: list[str] = []

    for idx, img_rel in enumerate(imgs):
        srcset = build_srcset_attr(img_rel, sizes="(max-width: 640px) 100vw, 50vw", leading_slash=True)
        slide_alt = alt_text if idx == 0 else tr["photo_n"].format(alt=alt_text, n=idx + 1)
        load_attr = 'fetchpriority="high" loading="eager"' if idx == 0 else 'loading="lazy"'
        slides_html.append(
            f'            <div class="pg-slide" data-slide-idx="{idx}">\n'
            f'              <img src="/{img_rel}"{srcset} alt="{html.escape(slide_alt)}" '
            f'width="900" height="1200" {load_attr} decoding="async" />\n'
            f"            </div>"
        )

        thumb_rel, _, full_rel = image_variants(img_rel)
        thumb_src = thumb_rel if os.path.exists(os.path.join(ROOT_DIR, thumb_rel)) else full_rel
        active_cls = " is-active" if idx == 0 else ""
        selected_attr = "true" if idx == 0 else "false"
        thumbs_html.append(
            f'          <button type="button" class="pg-thumb{active_cls}" data-index="{idx}" '
            f'role="tab" aria-selected="{selected_attr}" '
            f'aria-label="{html.escape(tr["thumb_n"].format(n=idx + 1))}">\n'
            f'            <img src="/{thumb_src}" alt="" width="80" height="107" loading="lazy" decoding="async" />\n'
            f"          </button>"
        )

    slides_block = "\n".join(slides_html)
    thumbs_block = "\n".join(thumbs_html)

    return f"""      <div class="product-gallery product-gallery--multi" data-gallery-count="{total}">
        <div class="pg-stage">
          <div class="pg-track" role="region" aria-roledescription="carousel" aria-label="{html.escape(tr['gallery_aria'])}">
{slides_block}
          </div>
          <button type="button" class="pg-arrow pg-prev" aria-label="{html.escape(tr['prev_aria'])}" disabled>
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="15 18 9 12 15 6"></polyline></svg>
          </button>
          <button type="button" class="pg-arrow pg-next" aria-label="{html.escape(tr['next_aria'])}">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="9 18 15 12 9 6"></polyline></svg>
          </button>
          <div class="pg-counter" aria-live="polite"><span class="pg-counter-cur">1</span> / {total}</div>
        </div>
        <div class="pg-thumbs" role="tablist" aria-label="{html.escape(tr['thumbs_aria'])}">
{thumbs_block}
        </div>
{ig_btn_html}
      </div>"""
