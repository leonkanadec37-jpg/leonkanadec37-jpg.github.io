window.LiviPricing = (() => {
  'use strict';

  // Правила цен — копия scripts/pricing_rules.json, встраивается командой `python scripts/catalog_pricing.py`
  // (шаг 0 в build_all.py). Не правьте блок руками: меняйте pricing_rules.json.
  const RULES = /* pricing_rules.json:begin */ {
  "placeholder_option_names": [
    "Основное украшение комплекта",
    "Дополнительный элемент сета"
  ],
  "currency_symbol": "₸",
  "thousands_separator": " ",
  "from_price_labels": {
    "ru": {
      "word": "от",
      "position": "prefix"
    },
    "kz": {
      "word": "бастап",
      "position": "suffix"
    },
    "kk": {
      "word": "бастап",
      "position": "suffix"
    },
    "uz": {
      "word": "dan",
      "position": "suffix"
    }
  },
  "default_lang": "ru"
} /* pricing_rules.json:end */;

  const PLACEHOLDER_OPTION_NAMES = new Set(RULES.placeholder_option_names);
  const CURRENCY = RULES.currency_symbol;

  function fromLabel(lang) {
    return RULES.from_price_labels[lang] || RULES.from_price_labels[RULES.default_lang];
  }

  function validIntPrice(value) {
    if (typeof value !== 'number' || !Number.isFinite(value)) return null;
    const iv = Math.trunc(value);
    return iv > 0 ? iv : null;
  }

  function realBundleOptions(product) {
    if (!product || !Array.isArray(product.bundle_options) || product.bundle_options.length === 0) {
      return [];
    }
    let hasNonFull = false;
    for (const opt of product.bundle_options) {
      if (!opt || typeof opt !== 'object') return [];
      const name = String(opt.name || '').trim();
      if (PLACEHOLDER_OPTION_NAMES.has(name)) return [];
      if (!opt.is_full && validIntPrice(opt.price) !== null) {
        hasNonFull = true;
      }
    }
    return hasNonFull ? product.bundle_options : [];
  }

  function hasFromPrice(product) {
    return realBundleOptions(product).length > 0;
  }

  function mainBundleOption(product) {
    const opts = realBundleOptions(product);
    if (!opts.length) return null;
    let bestIdx = -1;
    let bestOpt = null;
    let bestPrice = -1;
    for (let i = 0; i < opts.length; i++) {
      const opt = opts[i];
      if (!opt || opt.is_full) continue;
      const p = validIntPrice(opt.price);
      if (p === null) continue;
      if (p > bestPrice) {
        bestPrice = p;
        bestIdx = i;
        bestOpt = opt;
      }
    }
    return bestIdx >= 0 ? { index: bestIdx, opt: bestOpt } : null;
  }

  function catalogPrice(product) {
    const main = mainBundleOption(product);
    if (main) return Number(main.opt.price) || 0;
    return Number((product && product.price) || 0);
  }

  function formatPriceNum(amount) {
    const num = Math.round(Number(amount) || 0);
    return num.toString().replace(/\B(?=(\d{3})+(?!\d))/g, RULES.thousands_separator);
  }

  function formatFromPrice(amount, lang) {
    const amt = `${formatPriceNum(amount)} ${CURRENCY}`;
    const label = fromLabel(lang);
    return label.position === 'prefix' ? `${label.word} ${amt}` : `${amt} ${label.word}`;
  }

  function priceHtml(product, lang) {
    const amt = `${formatPriceNum(catalogPrice(product))} ${CURRENCY}`;
    if (!hasFromPrice(product)) return amt;
    const label = fromLabel(lang);
    const word = `<span class="price-from">${label.word}</span>`;
    return label.position === 'prefix' ? `${word} ${amt}` : `${amt} ${word}`;
  }

  return Object.freeze({
    RULES,
    PLACEHOLDER_OPTION_NAMES,
    realBundleOptions,
    hasFromPrice,
    mainBundleOption,
    catalogPrice,
    formatPriceNum,
    formatFromPrice,
    priceHtml
  });
})();
