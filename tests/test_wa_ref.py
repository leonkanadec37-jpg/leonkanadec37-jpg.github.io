"""Тест кода источника (ref) в ссылках WhatsApp: scripts/wa-order.js. Требуется node."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "scripts" / "wa-order.js"

HARNESS = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
function run(search, stored) {
  const store = {};
  if (stored) store.livi_wa_ref = JSON.stringify(stored);
  const ls = { getItem: k => store[k] || null, setItem: (k, v) => { store[k] = v; } };
  const win = { location: { search }, localStorage: ls, sessionStorage: ls, dataLayer: [] };
  const doc = { readyState: 'complete', addEventListener() {}, querySelectorAll: () => [],
    getElementsByTagName: () => [], createElement: () => ({}), head: { appendChild() {} } };
  new Function('window', 'document', src)(win, doc);
  return win.LiviWA;
}
const base = 'https://wa.me/77054510584?text=Hello%20world';
const out = {};
let w = run('?gclid=abc');          out.gclid = w.withRef(base);
w = run('?utm_source=openai');       out.oai = w.withRef(base);
w = run('?utm_source=Facebook');     out.meta = w.withRef(base);
w = run('?fbclid=x');                out.fbclid = w.ref();
w = run('');                         out.organic = w.withRef(base);
w = run('', { ref: 'gads', ts: Date.now() });   out.kept = w.withRef(base);
w = run('', { ref: 'gads', ts: Date.now() - 40 * 864e5 }); out.expired = w.withRef(base);
w = run('?gclid=a');                 out.noText = w.withRef('https://wa.me/77054510584');
w = run('?gclid=a');                 out.twice = w.withRef(w.withRef(base));
console.log(JSON.stringify(out));
"""


def main():
    node = shutil.which("node")
    if not node:
        print("SKIP: node не найден")
        return 0
    with tempfile.TemporaryDirectory() as d:
        h = Path(d) / "h.js"
        h.write_text(HARNESS, encoding="utf-8")
        r = subprocess.run([node, str(h), str(JS)], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(r.stderr)
        return 1
    o = json.loads(r.stdout)
    base = "https://wa.me/77054510584?text=Hello%20world"
    tag = lambda c: base + "%0A%0Aref%3A%20" + c
    checks = {
        "gclid": o["gclid"] == tag("gads"),
        "oai": o["oai"] == tag("oai"),
        "meta": o["meta"] == tag("meta"),
        "fbclid": o["fbclid"] == "meta",
        "organic": o["organic"] == base,
        "kept": o["kept"] == tag("gads"),
        "expired": o["expired"] == base,
        "noText": o["noText"] == "https://wa.me/77054510584?text=ref%3A%20gads",
        "twice": o["twice"] == tag("gads"),
    }
    bad = [k for k, v in checks.items() if not v]
    for k in bad:
        print("FAIL", k, o[k])
    print("OK" if not bad else "FAILED")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
