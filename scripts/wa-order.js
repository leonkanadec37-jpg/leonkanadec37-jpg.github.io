/*!
 * Livi Jewelry — заказ в WhatsApp: единый трекинг конверсий (Google Ads + GA4 + Meta Pixel + OpenAI Ads Pixel).
 *
 * Корзины на сайте нет. Единственная Primary-конверсия Google Ads — клик по ЛЮБОЙ ссылке
 * WhatsApp (кнопка в карточке, sticky-бар, плавающий виджет, шапка, футер, быстрый просмотр).
 *
 * Подключение на всех страницах (после gtag-сниппета в <head>):
 *   <script src="/scripts/wa-order.js" defer></script>
 *
 * Ценность конверсии (value, KZT) берётся по приоритету:
 *   1) data-wa-value на самой ссылке;
 *   2) window.LIVI_WA_CONTEXT.getValue() — текущая цена товара на странице карточки
 *      (учитывает выбранную комплектацию);
 *   3) ближайший родитель с data-wa-value / data-price (карточки каталога);
 *   4) иначе value не передаётся → Google Ads подставит «ценность по умолчанию»
 *      из настроек конверсии.
 *
 * Потерь при переходе в мессенджер нет: ссылка всегда открывается в новой вкладке
 * (target="_blank"), текущая страница не выгружается, а хиты уходят через sendBeacon
 * (transport_type: 'beacon'). Никаких preventDefault/setTimeout.
 */
(function () {
  'use strict';

  if (window.__liviWaOrderInit) return;
  window.__liviWaOrderInit = true;

  var CFG = {
    PHONE: '77054510584',
    // Google Ads → Цели → Конверсии → «WhatsApp — клик (Primary)». Метку меняют только здесь.
    AW_SEND_TO: 'AW-16793974126/dLz3CKyagbAdEO7q_sc-',
    // false — если конверсию Google Ads отправляет GTM-тег по событию livi_whatsapp_click
    // (иначе будет двойной учёт).
    SEND_GTAG_CONVERSION: true,
    GA4_EVENT: 'generate_lead',
    OAI_PIXEL_ID: 'SPKj319NoppqgNKDiKSDEr',
    OAI_SDK_URL: 'https://bzrcdn.openai.com/sdk/oaiq.min.js',
    OAI_EVENT: 'lead_created',
    CURRENCY: 'KZT',
    DEDUP_MS: 1500
  };

  // Инициализация OpenAI Ads Measurement Pixel на всех страницах сайта (единая точка подключения).
  (function initOpenAIPixel() {
    if (!CFG.OAI_PIXEL_ID) return;
    try {
      if (!window.oaiq) {
        var q = function () { q.q.push(arguments); };
        q.q = [];
        window.oaiq = q;
        var j = document.createElement('script');
        j.async = true;
        j.src = CFG.OAI_SDK_URL;
        var f = document.getElementsByTagName('script')[0];
        if (f && f.parentNode) f.parentNode.insertBefore(j, f);
        else (document.head || document.documentElement).appendChild(j);
      }
      if (!window.__liviOaiPixelInited) {
        window.__liviOaiPixelInited = true;
        window.oaiq('init', { pixelId: CFG.OAI_PIXEL_ID });

        // Передаём описание реально открытой страницы, а не пустой контейнер.
        // Для карточки товара дополнительно фиксируем стандартный contents_viewed.
        var pagePath = window.location.pathname || '/';
        window.oaiq('measure', 'page_viewed', {
          type: 'contents',
          contents: [{
            id: pagePath,
            name: document.title || 'Livi Jewelry',
            content_type: 'page'
          }]
        });

        var productContext = window.LIVI_WA_CONTEXT;
        if (productContext && typeof productContext.getItem === 'function') {
          var viewedItem = productContext.getItem() || {};
          if (viewedItem.id) {
            window.oaiq('measure', 'contents_viewed', {
              type: 'contents',
              contents: [{
                id: viewedItem.id,
                name: viewedItem.name || viewedItem.id,
                content_type: 'product'
              }]
            });
          }
        }
      }
    } catch (e) {}
  })();

  // ---- Код источника трафика (ref) для текста сообщения WhatsApp ----
  var REF_KEY = 'livi_wa_ref';
  var REF_TTL_MS = 30 * 24 * 3600 * 1000;
  var REF_BY_SOURCE = {
    google: 'gads', googleads: 'gads', adwords: 'gads', gads: 'gads',
    meta: 'meta', facebook: 'meta', fb: 'meta', instagram: 'meta', ig: 'meta',
    openai: 'oai', chatgpt: 'oai', oai: 'oai',
    tiktok: 'tt', tt: 'tt'
  };

  function detectRef(search) {
    var p;
    try { p = new URLSearchParams(search); } catch (e) { return ''; }
    var src = String(p.get('utm_source') || '').toLowerCase().replace(/[^a-z]/g, '');
    if (src && REF_BY_SOURCE[src]) return REF_BY_SOURCE[src];
    if (p.get('gclid') || p.get('gbraid') || p.get('wbraid')) return 'gads';
    if (p.get('fbclid')) return 'meta';
    if (src) return src.slice(0, 12); // неизвестный источник — как есть, коротко
    return '';
  }

  var memRef = '';
  function storeGet() {
    try {
      var raw = window.localStorage.getItem(REF_KEY) || window.sessionStorage.getItem(REF_KEY);
      if (raw) {
        var o = JSON.parse(raw);
        if (o && o.ref && Date.now() - o.ts < REF_TTL_MS) return o.ref;
      }
    } catch (e) {}
    return memRef;
  }
  function storeSet(ref) {
    memRef = ref;
    var v = JSON.stringify({ ref: ref, ts: Date.now() });
    try { window.localStorage.setItem(REF_KEY, v); } catch (e) {}
    try { window.sessionStorage.setItem(REF_KEY, v); } catch (e) {}
  }

  // Платный заход перезаписывает сохранённый код; заход без меток (органика) его не стирает.
  (function captureRef() {
    var r = detectRef(window.location.search);
    if (r) storeSet(r);
  })();

  function currentRef() { return storeGet(); }

  function withRef(href) {
    var ref = currentRef();
    if (!ref || /ref%3A/i.test(href)) return href;
    var tag = encodeURIComponent('ref: ' + ref);
    var nl = '%0A%0A';
    var m = href.match(/^([^#]*?[?&]text=)([^&#]*)(.*)$/);
    if (m) return m[1] + m[2] + nl + tag + m[3];
    var hash = '';
    var h = href.indexOf('#');
    if (h >= 0) { hash = href.slice(h); href = href.slice(0, h); }
    return href + (href.indexOf('?') >= 0 ? '&' : '?') + 'text=' + tag + hash;
  }

  function applyRef(a) {
    try {
      var cur = a.getAttribute('href');
      if (!cur || /^whatsapp:/i.test(cur)) return;
      var next = withRef(cur);
      if (next !== cur) a.setAttribute('href', next);
    } catch (e) {}
  }

  var WA_SELECTOR ='a[href*="wa.me/"], a[href*="api.whatsapp.com/"], a[href*="web.whatsapp.com/"], a[href^="whatsapp:"]';
  var IG_SELECTOR = 'a[href*="instagram.com"]';

  function toAmount(v) {
    if (v === null || v === undefined || v === '') return null;
    var n = Number(String(v).replace(/[^\d.]/g, ''));
    return isFinite(n) && n > 0 ? Math.round(n) : null;
  }

  function context() {
    return window.LIVI_WA_CONTEXT || null;
  }

  function resolveValue(a) {
    var v = toAmount(a.getAttribute('data-wa-value'));
    if (v) return v;
    var ctx = context();
    if (ctx && typeof ctx.getValue === 'function') {
      try { v = toAmount(ctx.getValue(a)); } catch (e) { v = null; }
      if (v) return v;
    }
    var holder = a.closest('[data-wa-value], [data-price]');
    if (holder) {
      v = toAmount(holder.getAttribute('data-wa-value') || holder.getAttribute('data-price'));
      if (v) return v;
    }
    return null;
  }

  function resolveItem(a) {
    var ctx = context();
    var it = {};
    if (ctx && typeof ctx.getItem === 'function') {
      try { it = ctx.getItem(a) || {}; } catch (e) { it = {}; }
    }
    return {
      id: a.getAttribute('data-wa-item-id') || it.id || '',
      name: a.getAttribute('data-wa-item-name') || it.name || '',
      sku: it.sku || '',
      category: it.category || ''
    };
  }

  function resolveSource(a) {
    var s = a.getAttribute('data-wa-source');
    if (s) return s;
    if (a.classList.contains('floating-wa') || a.closest('.floating-wa')) return 'floating_widget';
    if (a.closest('.mobile-sticky-bar')) return 'product_sticky';
    if (a.closest('.product-cta-group, .product-actions-box')) return 'product_cta';
    if (a.closest('#modal, .modal')) return 'quick_view';
    if (a.closest('.storefront-header, .storefront-mobile-menu, .storefront-menu, header')) return 'header_menu';
    if (a.closest('.site-footer, footer')) return 'footer';
    return 'content_link';
  }

  function ensureNewTab(a) {
    if (!a.getAttribute('target')) a.setAttribute('target', '_blank');
    var rel = (a.getAttribute('rel') || '').split(/\s+/).filter(Boolean);
    if (rel.indexOf('noopener') < 0) {
      rel.push('noopener');
      a.setAttribute('rel', rel.join(' '));
    }
  }

  function newTransactionId() {
    return 'WA-' + Date.now().toString(36).toUpperCase() + '-' + Math.random().toString(36).slice(2, 6).toUpperCase();
  }

  function trackWhatsApp(a) {
    var now = Date.now();
    // Защита от двойного срабатывания (двойной тап, клик + auxclick, повторный вызов API).
    if (a.__liviWaTs && now - a.__liviWaTs < CFG.DEDUP_MS) return;
    if (window.__liviWaLastTs && now - window.__liviWaLastTs < 300) return;
    a.__liviWaTs = now;
    window.__liviWaLastTs = now;

    var value = resolveValue(a);
    var item = resolveItem(a);
    var source = resolveSource(a);
    var txId = newTransactionId();
    var g = typeof window.gtag === 'function' ? window.gtag : null;

    // 1) Google Ads — единственная Primary-конверсия «WhatsApp — клик».
    try {
      if (g && CFG.SEND_GTAG_CONVERSION) {
        var conv = {
          send_to: CFG.AW_SEND_TO,
          currency: CFG.CURRENCY,
          transaction_id: txId,
          transport_type: 'beacon'
        };
        if (value) conv.value = value;
        g('event', 'conversion', conv);
      }
    } catch (e) {}

    // 2) GA4 — одно событие на клик (в Google Ads импортировать НЕ нужно или держать Secondary).
    try {
      if (g) {
        var ga = {
          method: 'whatsapp',
          lead_source: source,
          wa_ref: currentRef() || 'org',
          currency: CFG.CURRENCY,
          transport_type: 'beacon'
        };
        if (value) ga.value = value;
        if (item.id) {
          ga.item_id = item.id;
          ga.items = [{
            item_id: item.id,
            item_name: item.name,
            item_category: item.category,
            price: value || 0,
            quantity: 1
          }];
        }
        g('event', CFG.GA4_EVENT, ga);
      }
    } catch (e) {}

    // 3) dataLayer — для GTM (триггер «Пользовательское событие» livi_whatsapp_click).
    try {
      (window.dataLayer = window.dataLayer || []).push({
        event: 'livi_whatsapp_click',
        wa_value: value || 0,
        wa_currency: CFG.CURRENCY,
        wa_source: source,
        wa_ref: currentRef() || 'org',
        wa_item_id: item.id,
        wa_item_name: item.name,
        wa_item_sku: item.sku,
        wa_transaction_id: txId,
        wa_link_url: a.href
      });
    } catch (e) {}

    // 4) Meta Pixel.
    try {
      if (typeof window.fbq === 'function') {
        window.fbq('track', 'Contact');
        var lead = { currency: CFG.CURRENCY, content_name: item.name || document.title };
        if (value) lead.value = value;
        if (item.id) {
          lead.content_ids = [item.id];
          lead.content_type = 'product';
        }
        window.fbq('track', 'Lead', lead, { eventID: txId });
      }
    } catch (e) {}

    // 5) OpenAI Ads Measurement Pixel («WhatsApp клик (заказ)» → lead_created).
    try {
      if (typeof window.oaiq === 'function' && CFG.OAI_EVENT) {
        var oaiProps = { type: 'customer_action' };
        if (value) {
          // OpenAI Pixel API expects integer monetary amount in ISO 4217 minor units (KZT * 100).
          oaiProps.amount = Math.round(value * 100);
          oaiProps.currency = CFG.CURRENCY;
        }
        window.oaiq('measure', CFG.OAI_EVENT, oaiProps, { event_id: txId });
      }
    } catch (e) {}
  }

  function trackInstagram(a) {
    try {
      if (typeof window.gtag === 'function') {
        window.gtag('event', 'contact', { method: 'instagram', link_url: a.href, transport_type: 'beacon' });
      }
    } catch (e) {}
    try {
      if (typeof window.fbq === 'function') window.fbq('track', 'Contact');
    } catch (e) {}
  }

  function onClick(e) {
    if (e.type === 'auxclick' && e.button !== 1) return;
    var t = e.target;
    if (!t || !t.closest) return;
    var a = t.closest(WA_SELECTOR);
    if (a) {
      ensureNewTab(a);
      applyRef(a);
      trackWhatsApp(a);
      return;
    }
    var ig = t.closest(IG_SELECTOR);
    if (ig) trackInstagram(ig);
  }

  // Фаза перехвата: срабатывает раньше любых других обработчиков и до перехода по ссылке.
  document.addEventListener('click', onClick, true);
  document.addEventListener('auxclick', onClick, true);

  function normalizeAll() {
    var links = document.querySelectorAll(WA_SELECTOR);
    for (var i = 0; i < links.length; i++) { ensureNewTab(links[i]); applyRef(links[i]); }
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', normalizeAll);
  } else {
    normalizeAll();
  }

  window.LiviWA = {
    config: CFG,
    href: function (text) {
      return withRef('https://wa.me/' + CFG.PHONE + (text ? '?text=' + encodeURIComponent(text) : ''));
    },
    ref: currentRef,
    withRef: withRef,
    detectRef: detectRef,
    track: trackWhatsApp
  };
})();
