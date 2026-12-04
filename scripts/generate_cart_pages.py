#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Корзина на сайте отключена: заказы принимаются только в WhatsApp.

Скрипт генерирует служебные страницы cart.html, kz/cart.html и uz/cart.html, чтобы старые
закладки, ссылки и сохранённые корзины не вели на 404:
  * если в localStorage остались товары из старой корзины — показывает их списком и одну
    кнопку «Отправить список в WhatsApp» (с суммой как ценностью конверсии);
  * если корзина пуста — сразу перенаправляет в каталог.
Страницы закрыты noindex и не попадают в sitemap.xml.
"""

import html
import json
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT_DIR)

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

SITE_URL = "https://livijewelry.kz"
GA_ID = "G-YFF2TR0N36"
AW_ID = "AW-16793974126"
FB_PIXEL_ID = "199604456030882"
WA_PHONE = "77054510584"

PAGES = {
    "ru": {
        "path": "cart.html",
        "html_lang": "ru",
        "home": "/",
        "shop": "/shop.html",
        "title": "Заказ в WhatsApp | Livi Jewelry",
        "h1": "Заказы — в WhatsApp",
        "lead": "Корзины на сайте больше нет: менеджер подтвердит наличие, размер и доставку по Казахстану прямо в WhatsApp.",
        "saved": "Украшения, которые вы откладывали:",
        "send": "Отправить список в WhatsApp",
        "catalog": "Перейти в каталог",
        "msg_head": "Здравствуйте! Хочу заказать:",
        "msg_sku": "Артикул",
        "msg_total": "Итого",
        "msg_generic": "Здравствуйте! Хочу выбрать украшение в Livi Jewelry",
    },
    "kk": {
        "path": "kz/cart.html",
        "html_lang": "kk",
        "home": "/kz/",
        "shop": "/kz/shop.html",
        "title": "WhatsApp арқылы тапсырыс | Livi Jewelry",
        "h1": "Тапсырыс — WhatsApp арқылы",
        "lead": "Сайтта себет енді жоқ: менеджер бұйымның бар-жоғын, өлшемін және Қазақстан бойынша жеткізуді WhatsApp-та растайды.",
        "saved": "Сіз таңдап қойған әшекейлер:",
        "send": "Тізімді WhatsApp-қа жіберу",
        "catalog": "Каталогқа өту",
        "msg_head": "Сәлеметсіз бе! Келесі әшекейлерге тапсырыс бергім келеді:",
        "msg_sku": "Артикул",
        "msg_total": "Барлығы",
        "msg_generic": "Сәлеметсіз бе! Livi Jewelry әшекейлері бойынша кеңес алғым келеді.",
    },
    "uz": {
        "path": "uz/cart.html",
        "html_lang": "uz",
        "home": "/uz/",
        "shop": "/uz/shop.html",
        "title": "WhatsApp orqali buyurtma | Livi Jewelry",
        "h1": "Buyurtma — WhatsApp orqali",
        "lead": "Saytda savatcha endi yo‘q: menejer mavjudlik, o‘lcham va yetkazib berishni WhatsApp’da tasdiqlaydi.",
        "saved": "Siz tanlab qo‘ygan taqinchoqlar:",
        "send": "Ro‘yxatni WhatsApp’ga yuborish",
        "catalog": "Katalogga o‘tish",
        "msg_head": "Salom! Quyidagi taqinchoqlarga buyurtma bermoqchiman:",
        "msg_sku": "Artikul",
        "msg_total": "Jami",
        "msg_generic": "Salom! Livi Jewelry taqinchoqlari bo‘yicha maslahat olmoqchiman.",
    },
}


def render_page(cfg: dict) -> str:
    e = html.escape
    i18n = json.dumps({
        "head": cfg["msg_head"],
        "sku": cfg["msg_sku"],
        "total": cfg["msg_total"],
        "shop": cfg["shop"],
        "phone": WA_PHONE,
    }, ensure_ascii=False)
    generic_href = f"https://wa.me/{WA_PHONE}?text=" + cfg["msg_generic"].replace(" ", "%20")
    return f"""<!doctype html>
<html lang="{cfg['html_lang']}">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover" />
  <title>{e(cfg['title'])}</title>
  <meta name="robots" content="noindex, follow">
  <link rel="canonical" href="{SITE_URL}{cfg['shop']}">
  <link rel="stylesheet" href="/styles.css?v=6">
  <link rel="icon" type="image/png" sizes="48x48" href="/assets/icons/favicon-48.png">
  <link rel="icon" href="/favicon.ico" sizes="any">

  <!-- Google tag (gtag.js) -->
  <script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('consent', 'default', {{
      'ad_storage': 'granted',
      'analytics_storage': 'granted',
      'ad_user_data': 'granted',
      'ad_personalization': 'granted',
      'wait_for_update': 500
    }});
    gtag('set', 'url_passthrough', true);
    gtag('js', new Date());
    gtag('config', '{GA_ID}', {{ 'linker': {{ 'domains': ['livijewelry.kz'] }} }});
    gtag('config', '{AW_ID}', {{ 'allow_enhanced_conversions': true, 'linker': {{ 'domains': ['livijewelry.kz'] }} }});
  </script>
  <script>
    !function(f,b,e,v,n,t,s)
    {{if(f.fbq)return;n=f.fbq=function(){{n.callMethod?
    n.callMethod.apply(n,arguments):n.queue.push(arguments)}};
    if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';
    n.queue=[];t=b.createElement(e);t.async=!0;
    t.src=v;s=b.getElementsByTagName(e)[0];
    s.parentNode.insertBefore(t,s)}}(window, document,'script',
    'https://connect.facebook.net/en_US/fbevents.js');
    fbq('init', '{FB_PIXEL_ID}');
    fbq('track', 'PageView');
  </script>
  <script>
    /* Старая корзина пуста — сразу в каталог, без промежуточного экрана. */
    (function () {{
      try {{
        var keys = ['livi_cart_v3', 'livi_cart_v2', 'livi_cart'];
        for (var i = 0; i < keys.length; i++) {{
          var arr = JSON.parse(localStorage.getItem(keys[i]) || '[]');
          if (Array.isArray(arr) && arr.length) return;
        }}
      }} catch (e) {{}}
      window.location.replace('{cfg['shop']}');
    }})();
  </script>
  <style>
    .wa-cart-retired {{ max-width: 640px; margin: 0 auto; padding: 48px 20px 64px; text-align: center; }}
    .wa-cart-retired h1 {{ font-family: 'Cormorant Garamond', serif; font-size: 34px; margin: 0 0 12px; }}
    .wa-cart-retired p {{ color: var(--muted, #6b6560); line-height: 1.6; margin: 0 0 24px; }}
    .wa-cart-list {{ list-style: none; padding: 0; margin: 0 0 24px; text-align: left; border-top: 1px solid #e8e2d8; }}
    .wa-cart-list li {{ display: flex; justify-content: space-between; gap: 12px; padding: 12px 0; border-bottom: 1px solid #e8e2d8; font-size: 14px; }}
    .wa-cart-actions {{ display: flex; flex-direction: column; gap: 12px; align-items: center; }}
    .wa-cart-list li span:last-child {{ white-space: nowrap; font-weight: 600; }}
    .wa-cart-actions .btn {{ min-width: 280px; }}
    .wa-cart-catalog-link {{ font-size: 13px; letter-spacing: .08em; text-transform: uppercase; color: var(--fg, #141312); text-decoration: underline; text-underline-offset: 4px; }}
  </style>
</head>
<body>
  <main class="wa-cart-retired">
    <a class="brand" href="{cfg['home']}" aria-label="Livi Jewelry">LIVI JEWELRY</a>
    <h1>{e(cfg['h1'])}</h1>
    <p>{e(cfg['lead'])}</p>
    <div id="savedBlock" hidden>
      <p><strong>{e(cfg['saved'])}</strong></p>
      <ul id="savedList" class="wa-cart-list"></ul>
    </div>
    <div class="wa-cart-actions">
      <a id="waSendList" class="btn primary btn-wa-order" href="{e(generic_href)}" target="_blank" rel="noopener" data-wa-source="legacy_cart">{e(cfg['send'])}</a>
      <a class="wa-cart-catalog-link" href="{cfg['shop']}">{e(cfg['catalog'])}</a>
    </div>
  </main>
  <script>
    (function () {{
      var T = {i18n};
      function read() {{
        var keys = ['livi_cart_v3', 'livi_cart_v2', 'livi_cart'];
        for (var i = 0; i < keys.length; i++) {{
          try {{
            var arr = JSON.parse(localStorage.getItem(keys[i]) || '[]');
            if (Array.isArray(arr) && arr.length) return arr.filter(function (it) {{ return it && (it.id || it.title); }});
          }} catch (e) {{}}
        }}
        return [];
      }}
      function unit(it) {{
        var n = Number(it.unit);
        if (!n) n = Number(String(it.price || '').replace(/[^\\d]/g, ''));
        return n || 0;
      }}
      function fmt(n) {{ return Number(n || 0).toLocaleString('ru-RU'); }}
      var items = read();
      if (!items.length) return;
      var list = document.getElementById('savedList');
      var lines = [T.head];
      var total = 0;
      items.forEach(function (it, idx) {{
        var qty = Math.max(1, Number(it.qty || 1));
        var price = unit(it);
        var sku = it.sku || String(it.productId || it.id || '').replace('prod_', 'LIVI-').split('-').slice(0, 2).join('-');
        var title = it.customBundle || it.title || '';
        total += price * qty;
        lines.push((idx + 1) + ') ' + title + (sku ? ' (' + T.sku + ': ' + sku + ')' : '') + (price ? ' — ' + fmt(price) + ' ₸' : '') + (qty > 1 ? ' × ' + qty : ''));
        var li = document.createElement('li');
        var name = document.createElement('span');
        name.textContent = title + (qty > 1 ? ' × ' + qty : '');
        var sum = document.createElement('span');
        sum.textContent = price ? fmt(price * qty) + ' ₸' : '';
        li.appendChild(name);
        li.appendChild(sum);
        list.appendChild(li);
      }});
      if (total) lines.push(T.total + ': ' + fmt(total) + ' ₸');
      var btn = document.getElementById('waSendList');
      btn.href = 'https://wa.me/' + T.phone + '?text=' + encodeURIComponent(lines.join('\\n'));
      if (total) btn.setAttribute('data-wa-value', String(total));
      document.getElementById('savedBlock').hidden = false;
      btn.addEventListener('click', function () {{
        setTimeout(function () {{
          try {{ ['livi_cart_v3', 'livi_cart_v2', 'livi_cart'].forEach(function (k) {{ localStorage.removeItem(k); }}); }} catch (e) {{}}
        }}, 0);
      }});
    }})();
  </script>
  <script src="/scripts/wa-order.js" defer></script>
</body>
</html>
"""


def main():
    for code, cfg in PAGES.items():
        out_path = os.path.join(ROOT_DIR, cfg["path"])
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(render_page(cfg))
        print(f"[OK] {cfg['path']}: корзина отключена, заказ через WhatsApp")


if __name__ == "__main__":
    main()
