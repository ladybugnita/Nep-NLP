"""Generate an HTML page that checks the Preeti key map against the REAL Preeti font.

For every key in ``nepnorm.legacy.KEYMAP`` (and a set of test words) the page shows the
key rendered in the Preeti font next to our Unicode output rendered in a normal Devanagari
font. If the two columns look different, the map is wrong for that key. This is an
independent check: the glyphs come from the font file, not from our code.

The font is embedded in the page (base64), so the page works offline from file://.
It is written to a git-ignored path because fonts are not ours to redistribute.

    python scripts/preeti_font_check.py --font "C:/path/to/preeti.ttf"
    # then open tools/preeti_font_check.html in a browser

The page also has a box to type in Preeti and see our live-converted output next to it.
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from nepnorm.legacy import CORE, EXTENDED, SEQUENCES, preeti_to_unicode  # noqa: E402

DEFAULT_OUT = ROOT / "tools" / "preeti_font_check.html"
TEST_WORDS = ["g]kfn", "ljBfno", "sd{", "sLlt{", "cf}ifwL", "d]/f]", "O{Zj/", "k|b]z",
              "lj1fg", "km'n", "em/gf", "Pp6f", ';"o{', "@)*@ ;fn ."]


def row(key: str, table: str) -> str:
    uni = preeti_to_unicode(key)
    return (f"<tr class='{table}'><td class='code'>{html.escape(repr(key))}</td>"
            f"<td class='preeti'>{html.escape(key)}</td><td class='uni'>{html.escape(uni)}</td>"
            f"<td><input type='checkbox' aria-label='mismatch'></td><td class='tbl'>{table}</td></tr>")


def build(font: Path) -> str:
    b64 = base64.b64encode(font.read_bytes()).decode()
    rows = ([row(k, "core") for k in CORE if k != "{"]
            + [row(k, "sequence") for k in SEQUENCES]
            + [row(k, "extended") for k in EXTENDED]
            + [row(w, "word") for w in TEST_WORDS])
    keymap = json.dumps({**CORE, **EXTENDED, **SEQUENCES}, ensure_ascii=False)
    return f"""<!doctype html><html lang="ne"><head><meta charset="utf-8">
<title>Preeti font check</title>
<style>
@font-face {{ font-family: PreetiCheck; src: url(data:font/ttf;base64,{b64}); }}
body {{ font-family: system-ui, sans-serif; margin: 24px; background:#fff; color:#111 }}
table {{ border-collapse: collapse }} td, th {{ border: 1px solid #ccc; padding: 4px 10px }}
.preeti, #typed {{ font-family: PreetiCheck; font-size: 28px }}
.uni, #out {{ font-family: 'Nirmala UI', Mangal, 'Noto Sans Devanagari', sans-serif; font-size: 28px }}
.code, .tbl {{ font-family: monospace; color:#555 }}
tr.extended {{ background:#fff8e6 }} tr.word {{ background:#eef6ff }}
textarea {{ width: 100%; height: 70px }}
</style></head><body>
<h1>Preeti key-map check</h1>
<p>Compare the two big columns. Tick <b>mismatch</b> where they differ and note the key.
Yellow rows = lower-confidence Alt-code keys. Blue rows = whole test words.
(The reph key <code>{{</code> is only meaningful after a syllable, see the word rows.)</p>
<h2>Type in Preeti</h2>
<textarea id="typed" placeholder="type here with Preeti keys…"></textarea>
<div id="out"></div>
<p><small>Live output uses a simplified JS port of the key map (no reordering rules) —
the Python table rows are authoritative.</small></p>
<table><tr><th>key</th><th>Preeti font</th><th>our Unicode</th><th>mismatch</th><th>table</th></tr>
{''.join(rows)}
</table>
<script>
const MAP = {keymap};
const KEYS = Object.keys(MAP).sort((a,b)=>b.length-a.length);
document.getElementById('typed').addEventListener('input', e => {{
  let s = e.target.value, out = '';
  outer: for (let i = 0; i < s.length;) {{
    for (const k of KEYS) if (s.startsWith(k, i)) {{ out += MAP[k] === '\\ue000' ? 'र्' : MAP[k]; i += k.length; continue outer; }}
    out += s[i++];
  }}
  document.getElementById('out').textContent = out;
}});
</script></body></html>"""


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--font", type=Path, required=True, help="path to a Preeti .ttf file")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    if not args.font.exists():
        ap.error(f"font not found: {args.font}")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(build(args.font), encoding="utf-8")
    print(f"wrote {args.out} — open it in a browser")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
