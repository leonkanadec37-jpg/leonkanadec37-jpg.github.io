"""Правила цен лежат в одном файле scripts/pricing_rules.json и одинаково применяются в Python и JS."""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import catalog_pricing as cp  # noqa: E402


def test_js_embeds_the_same_rules_as_json():
    assert cp.embedded_js_rules() == cp.load_rules()


def test_python_reads_rules_from_json():
    rules = cp.load_rules()
    assert cp.PLACEHOLDER_OPTION_NAMES == frozenset(rules["placeholder_option_names"])
    bundle = {
        "price": 61000,
        "bundle_options": [
            {"name": "Колье", "price": 45000, "is_full": False},
            {"name": "Серьги", "price": 16000, "is_full": False},
            {"name": "Комплект", "price": 61000, "is_full": True},
        ],
    }
    assert cp.price_html(bundle, "ru") == '<span class="price-from">от</span> 45 000 ₸'
    assert cp.price_html(bundle, "kz") == '45 000 ₸ <span class="price-from">бастап</span>'
    assert cp.format_from_price(45000, "uz") == "45 000 ₸ dan"
    placeholder = dict(bundle, bundle_options=[{"name": n, "price": 1, "is_full": False} for n in rules["placeholder_option_names"]])
    assert not cp.has_from_price(placeholder)


def test_js_gives_the_same_prices_as_python():
    products = json.load(open(os.path.join(ROOT, "products.json"), encoding="utf-8"))
    products = products if isinstance(products, list) else products.get("products", [])
    script = (
        "const fs=require('fs'),vm=require('vm');const ctx={window:{}};vm.createContext(ctx);"
        "vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),ctx);const P=ctx.window.LiviPricing;"
        "const ps=JSON.parse(fs.readFileSync(0,'utf8'));"
        "console.log(JSON.stringify(ps.map(p=>['ru','kz','uz'].map(l=>P.priceHtml(p,l)))));"
    )
    try:
        out = subprocess.run(
            ["node", "-e", script, os.path.join(ROOT, "scripts", "catalog-pricing.js")],
            input=json.dumps(products), capture_output=True, text=True, check=True,
        ).stdout
    except FileNotFoundError:
        return  # node не установлен — сравнение JS пропускаем
    js = json.loads(out)
    py = [[cp.price_html(p, lang) for lang in ("ru", "kz", "uz")] for p in products]
    assert js == py


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
