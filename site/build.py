"""Build docs/index.html (GitHub Pages): max leverage and maintenance margin of every
Binance USD-M contract, from PerpGuard's public API (Binance's own brackets).

Standard library only. Run daily by .github/workflows/site.yml.
"""
from __future__ import annotations

import html
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://perpguard.com/api/binance/contrats"
SITE = "https://perpguard.com"
PAGE = "https://axeautomate1-ui.github.io/binance-liquidation-price/"
DOCS = Path(__file__).resolve().parent.parent / "docs"
UA = {"User-Agent": "binance-liquidation-price-site/1.0 (+https://github.com)"}


def usdt(x: float) -> str:
    for unit, div in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if x >= div:
            v = x / div
            return f"{v:,.0f}{unit}" if v == int(v) else f"{v:,.2f}".rstrip("0").rstrip(".") + unit
    return f"{x:,.0f}"


def pages_par_contrat() -> dict[str, set[str]]:
    """The per-contract data pages that exist, read from the site's sitemap."""
    import re
    trouve: dict[str, set[str]] = {"funding-rate": set(), "long-short-ratio": set()}
    try:
        def lire(u):
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        racine = lire(SITE + "/sitemap.xml")
        cartes = [u for u in re.findall(r"<loc>([^<]+)</loc>", racine) if u.endswith(".xml")] or [None]
        for u in cartes:
            texte = racine if u is None else lire(u)
            for genre, sym in re.findall(r"<loc>https://perpguard\.com/binance-(funding-rate|long-short-ratio)/([A-Z0-9]+)</loc>", texte):
                trouve[genre].add(sym)
    except OSError:
        pass
    return trouve


def main() -> None:
    with urllib.request.urlopen(urllib.request.Request(API, headers=UA), timeout=60) as r:
        data = json.load(r)
    rows = []
    for c in data["contrats"]:
        s, b, lev = c["s"], c["b"], c.get("l")
        if not s.endswith("USDT") or not b or not lev:
            continue
        rows.append((s, lev[0], b[0][1], b[0][2], c.get("f") or 0, len(b)))
    rows.sort(key=lambda r: (-r[1], r[0]))
    e = html.escape
    pages = pages_par_contrat()

    def plus(s: str) -> str:
        liens = [f'<a href="{SITE}/binance-{g}/{urllib.parse.quote(s)}">{t}</a>'
                 for g, t in (("funding-rate", "funding"), ("long-short-ratio", "long/short")) if s in pages[g]]
        return f'<span class="more"> · {" · ".join(liens)}</span>' if liens else ""

    body = "".join(
        f'<tr><td><a href="{SITE}/binance-liquidation-calculator/{urllib.parse.quote(s)}">{e(s)}</a>{plus(s)}</td>'
        f"<td>{lv}×</td><td>{usdt(cap)}</td><td>{mmr * 100:.2f}%</td><td>{fee * 100:.2f}%</td><td>{n}</td></tr>"
        for s, lv, cap, mmr, fee, n in rows)
    top = sum(1 for r in rows if r[1] == rows[0][1])
    quand = time.strftime("%Y-%m-%d", time.gmtime(data.get("releve_a") or time.time()))
    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Binance Futures Max Leverage and Maintenance Margin, Every Contract</title>
<meta name="description" content="Maximum leverage, maintenance margin rate and liquidation fee of all {len(rows)} Binance USDⓈ-M USDT perpetuals, from Binance's own brackets. Updated {quand}.">
<link rel="canonical" href="{PAGE}">
<style>
:root{{--ink:#1b1f24;--soft:#5d6570;--line:#e0e3e8;--bg:#fbfbfc;--accent:#8a5a00}}
@media (prefers-color-scheme:dark){{:root{{--ink:#e7e9ec;--soft:#a0a8b3;--line:#2d333b;--bg:#14171b;--accent:#f0b545}}}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 system-ui,-apple-system,Segoe UI,sans-serif}}
main{{max-width:900px;margin:0 auto;padding:28px 18px 60px}}
h1{{font-size:28px;line-height:1.2;margin:0 0 10px}} h2{{font-size:20px;margin:32px 0 8px}}
a{{color:var(--accent)}} .soft{{color:var(--soft);font-size:14px}} .more{{color:var(--soft);font-size:13px}}
input{{font:inherit;padding:8px 10px;width:100%;max-width:320px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--ink)}}
.wrap{{overflow-x:auto}} table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;margin-top:12px}}
th,td{{padding:6px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}}
th:first-child,td:first-child{{text-align:left}} th{{font-size:13px;color:var(--soft);font-weight:600}}
</style>
</head>
<body>
<main>
<h1>Binance futures max leverage and maintenance margin</h1>
<p>Maximum leverage, maintenance margin rate and liquidation fee of all {len(rows)} Binance USDⓈ-M USDT perpetuals, as Binance
publishes them in its leverage brackets ({quand}). {top} contracts allow up to {rows[0][1]}×. The maximum only applies to small
positions: above the size shown, a position moves into the next bracket, with a lower maximum and a higher maintenance margin,
so it liquidates sooner. Each contract links to its liquidation price calculator with every bracket.</p>
<p><label for="q" class="soft">Find a contract</label><br><input id="q" type="search" placeholder="e.g. SOL" autocomplete="off"></p>
<div class="wrap"><table>
<thead><tr><th>Contract</th><th>Max leverage</th><th>Up to (USDT)</th><th>Maintenance margin</th><th>Liquidation fee</th><th>Brackets</th></tr></thead>
<tbody id="t">{body}</tbody></table></div>

<h2>How the liquidation price follows from it</h2>
<p>Binance liquidates an isolated position when its margin plus unrealized profit falls to the maintenance margin of its
bracket, on the mark price, then keeps what is left as the liquidation fee. The exact formula, checked against live positions,
is in <a href="https://github.com/axeautomate1-ui/binance-liquidation-price">binance-liquidation-price</a> (Python, no API key),
and online in the <a href="{SITE}/binance-liquidation-calculator">liquidation calculator</a>.</p>

<h2>Before Binance gets there</h2>
<p><a href="{SITE}/binance-auto-add-margin">PerpGuard</a> watches your Binance Futures positions and, close to liquidation, moves
free margin from your Futures wallet into the position, or closes part of it, before Binance liquidates it. The API key can
never withdraw. 7 days free, on Telegram (<a href="{SITE}/go/binance">@PerpGuard_Bot</a>) or
<a href="{SITE}/account">in the browser, no Telegram needed</a>. Free warnings at 10%, 5% and 2% from your liquidation price:
<a href="{SITE}/binance-liquidation-alert">liquidation alert</a>.</p>
<p class="soft">Data: Binance leverage brackets via <a href="{SITE}/binance-maintenance-margin">PerpGuard</a>, updated {quand}. Not affiliated with Binance.</p>
</main>
<script>
document.getElementById('q').addEventListener('input',function(){{var v=this.value.trim().toUpperCase();
document.querySelectorAll('#t tr').forEach(function(r){{r.hidden=v&&r.firstChild.textContent.indexOf(v)<0}})}});
</script>
</body>
</html>
"""
    DOCS.mkdir(exist_ok=True)
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")
    (DOCS / "index.html").write_text(page, encoding="utf-8")
    print(f"{len(rows)} contracts")


if __name__ == "__main__":
    main()
