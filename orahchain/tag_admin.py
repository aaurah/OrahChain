"""Truthful Tag Stats and owner-only admin UI for the OrahChain testnet.

Tags are derived only from confirmed prototype transactions. Built-in tags
describe the transaction type (faucet, wallet transfer, contract deploy/call).
A transaction may also carry a self-declared ``data.tag``; that is shown as
unverified and can never claim to be a built-in OrahChain tag. Genesis
allocations are not transactions and are not counted. Mempool transactions
are reported separately, never mixed into confirmed totals.

The admin panel is read-only. It contains no seeds/private keys and performs
no chain mutations. Access is configured in ``server.py`` with a token hash
held in the server environment; this module only renders pages.
"""
import html
import math
import re
import time
from collections import Counter, defaultdict
from urllib.parse import quote

from .core import COIN, MAX_SUPPLY
from .explorer_ui import layout

RANGES = {
    "24h": ("24H", 24 * 3600, 24),
    "1w": ("1W", 7 * 24 * 3600, 28),
    "1m": ("1M", 30 * 24 * 3600, 30),
    "3m": ("3M", 90 * 24 * 3600, 30),
    "1y": ("1Y", 365 * 24 * 3600, 52),
    "3y": ("3Y", 3 * 365 * 24 * 3600, 36),
    "all": ("All", None, 30),
}
METRICS = {"tx": "Tx Count", "volume": "Volume (ORAH)", "fees": "Fees (ORAH)"}
CATEGORIES = {
    "transfer", "faucet", "smart contract", "finance", "social media",
    "gaming", "wallet", "protocol", "enterprise", "other",
}
COLORS = ["#38bdf8", "#f59e0b", "#00ffa3", "#a78bfa", "#fb7185",
          "#facc15", "#22d3ee", "#4ade80", "#f472b6", "#94a3b8"]
_TAG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,39}$")
_METHOD_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,39}$")


def _clean_text(value, limit=40):
    text = "".join(ch for ch in str(value or "") if ch.isprintable()).strip()
    return text[:limit]


def classify_tx(tx, faucet_address="", contracts=None):
    """Return one truthful tag classification for a confirmed tx dict."""
    contracts = contracts or {}
    data = tx.get("data") if isinstance(tx.get("data"), dict) else {}

    declared = str(data.get("tag", "")).strip().lower()
    if _TAG_RE.fullmatch(declared):
        category = str(data.get("category", "other")).strip().lower()
        if category not in CATEGORIES:
            category = "other"
        app = _clean_text(data.get("app")) or declared
        return {"tag": f"app:{declared}", "app": app,
                "category": category.title(), "verified": False,
                "source": "self-declared in tx data (unverified)"}

    deploy = str(data.get("deploy", "")).strip().lower()
    if deploy in ("counter", "token", "vault"):
        names = {"counter": "Counter Contract", "token": "Token Contract",
                 "vault": "Vault Contract"}
        return {"tag": f"deploy:{deploy}", "app": names[deploy],
                "category": "Smart Contract", "verified": True,
                "source": "built-in contract deploy"}

    method = str(data.get("method", "")).strip()
    if method and _METHOD_RE.fullmatch(method):
        kind = str((contracts.get(tx.get("to")) or {}).get("kind", "")).lower()
        names = {"counter": "Counter Contract", "token": "Token Contract",
                 "vault": "Vault Contract"}
        return {"tag": f"call:{method.lower()}",
                "app": names.get(kind, "Contract Call"),
                "category": "Smart Contract", "verified": True,
                "source": "built-in contract call"}

    if faucet_address and str(tx.get("sender", "")).lower() == faucet_address.lower():
        return {"tag": "faucet", "app": "OrahChain Faucet",
                "category": "Faucet", "verified": True,
                "source": "testnet faucet source wallet"}

    return {"tag": "transfer", "app": "Wallet Transfer",
            "category": "Transfer", "verified": True,
            "source": "plain wallet-to-wallet transfer"}


def _confirmed_tagged(chain, faucet_address=""):
    rows = []
    for block in chain.blocks:
        for tx in block.txs:
            tag = classify_tx(tx, faucet_address, chain.contracts)
            rows.append({**tag, "height": block.height,
                         "timestamp": block.timestamp,
                         "amount_orah": int(tx.get("amount", 0)) / COIN,
                         "fee_orah": int(tx.get("fee", 0)) / COIN})
    return rows


def tag_stats(chain, faucet_address="", range_key="24h", category="all",
              now=None, tag=""):
    """Aggregate confirmed tagged txs for one range/category filter."""
    if range_key not in RANGES:
        range_key = "24h"
    label, seconds, bucket_count = RANGES[range_key]
    now = float(now or time.time())
    all_rows = _confirmed_tagged(chain, faucet_address)
    categories = sorted({r["category"] for r in all_rows})
    selected_category = category if category in categories else "all"
    if seconds is None:
        start = min((r["timestamp"] for r in all_rows), default=now)
        if start >= now:
            start = now - 3600
    else:
        start = now - seconds
    rows = [r for r in all_rows if start <= r["timestamp"] <= now + 300]
    selected_tag = _clean_text(tag, 60).lower()
    if selected_tag:
        rows = [r for r in rows if r["tag"].lower() == selected_tag
                or selected_tag in r["app"].lower()]
    if selected_category != "all":
        rows = [r for r in rows if r["category"] == selected_category]

    span = max(1.0, now - start)
    buckets = []
    for i in range(bucket_count):
        b_start = start + span * i / bucket_count
        b_end = start + span * (i + 1) / bucket_count
        buckets.append({"start": b_start, "end": b_end, "tx": 0,
                        "volume": 0.0, "fees": 0.0})
    for r in rows:
        idx = min(bucket_count - 1,
                  max(0, int((r["timestamp"] - start) / span * bucket_count)))
        buckets[idx]["tx"] += 1
        buckets[idx]["volume"] += r["amount_orah"]
        buckets[idx]["fees"] += r["fee_orah"]

    apps = {}
    cats = {}
    for r in rows:
        key = (r["tag"], r["app"], r["category"], r["verified"], r["source"])
        a = apps.setdefault(key, {"tag": r["tag"], "app": r["app"],
                                  "category": r["category"],
                                  "verified": r["verified"],
                                  "source": r["source"], "tx_count": 0,
                                  "tagged_actions": 0, "volume_orah": 0.0,
                                  "fees_orah": 0.0})
        a["tx_count"] += 1
        a["tagged_actions"] += 1  # account model: one action per tx
        a["volume_orah"] += r["amount_orah"]
        a["fees_orah"] += r["fee_orah"]
        c = cats.setdefault(r["category"], {"category": r["category"],
                                             "tx_count": 0,
                                             "volume_orah": 0.0})
        c["tx_count"] += 1
        c["volume_orah"] += r["amount_orah"]

    leaderboard = sorted(apps.values(),
                         key=lambda x: (-x["tx_count"], x["app"].lower()))
    category_rows = sorted(cats.values(),
                           key=lambda x: (-x["tx_count"], x["category"]))
    return {
        "network": "testnet-demo",
        "warning": "TESTNET DEMO ONLY - confirmed txs only, no real value, not mainnet",
        "range": range_key, "range_label": label,
        "category": selected_category, "categories": categories, "tag": selected_tag,
        "generated_at": now, "start": start,
        "confirmed_txs_all_time": len(all_rows),
        "tx_count": len(rows),
        "volume_orah": sum(r["amount_orah"] for r in rows),
        "fees_orah": sum(r["fee_orah"] for r in rows),
        "mempool_txs_excluded": len(chain.mempool),
        "series": buckets, "leaderboard": leaderboard,
        "category_rows": category_rows,
        "method": ("One tag per confirmed tx. Built-in tags come from tx type; "
                   "app: tags are self-declared in tx data and unverified. "
                   "Genesis allocations and mempool txs are excluded."),
    }


def _fmt(value, places=0):
    return f"{value:,.{places}f}"


def _chart_svg(stats, metric):
    series = stats["series"]
    values = [float(b[metric]) for b in series]
    peak = max(values) if values else 0
    width, height, pad = 720, 230, 24
    points = []
    for i, value in enumerate(values):
        x = pad + (width - 2 * pad) * (i / max(1, len(values) - 1))
        y = height - pad - ((height - 2 * pad) * (value / peak) if peak else 0)
        points.append((x, y))
    point_text = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    area = (f"{pad},{height-pad} " + point_text +
            f" {width-pad},{height-pad}")
    peak_label = _fmt(peak, 0 if metric == "tx" else 5)
    start = time.strftime("%d %b %H:%M", time.localtime(stats["start"]))
    end = time.strftime("%d %b %H:%M", time.localtime(stats["generated_at"]))
    return f"""<svg class=tagchart viewBox="0 0 {width} {height}" role=img
aria-label="{html.escape(METRICS[metric])} chart">
<defs><linearGradient id=tagfill x1=0 y1=0 x2=0 y2=1>
<stop offset=0 stop-color=#38bdf8 stop-opacity=.38/>
<stop offset=1 stop-color=#38bdf8 stop-opacity=.02/></linearGradient></defs>
<line x1={pad} y1={height-pad} x2={width-pad} y2={height-pad} stroke=rgba(255,255,255,.18)/>
<polygon points="{area}" fill=url(#tagfill)/>
<polyline points="{point_text}" fill=none stroke=#38bdf8 stroke-width=3
stroke-linejoin=round stroke-linecap=round/>
<text x={pad} y=16 fill=#a9b6c8 font-size=13>Peak {peak_label}</text>
<text x={pad} y={height-4} fill=#71839a font-size=12>{start}</text>
<text x={width-pad} y={height-4} fill=#71839a font-size=12 text-anchor=end>{end}</text>
</svg>"""


def _donut(rows, key, title):
    total = sum(r["tx_count"] for r in rows)
    radius, circumference = 70, 2 * math.pi * 70
    segments, offset = [], 0.0
    if total:
        for i, row in enumerate(rows):
            length = circumference * row["tx_count"] / total
            segments.append(
                f'<circle cx=90 cy=90 r={radius} fill=none '
                f'stroke={COLORS[i % len(COLORS)]} stroke-width=25 '
                f'stroke-dasharray="{max(0,length-2):.2f} {circumference:.2f}" '
                f'stroke-dashoffset="{-offset:.2f}" transform="rotate(-90 90 90)"/>')
            offset += length
    else:
        segments.append(f'<circle cx=90 cy=90 r={radius} fill=none '
                        'stroke=rgba(255,255,255,.14) stroke-width=25/>')
    legend = "".join(
        f'<div class=legendrow><span class=dot style="background:{COLORS[i % len(COLORS)]}"></span>'
        f'<span>{html.escape(str(row[key]))}</span><b>{row["tx_count"]:,}</b></div>'
        for i, row in enumerate(rows[:8])) or '<p class=sub>No confirmed tagged txs in this range.</p>'
    return f"""<div class=card donutcard><h3>{html.escape(title)}</h3>
<svg class=donut viewBox="0 0 180 180" role=img aria-label="{html.escape(title)}">
{''.join(segments)}<text x=90 y=88 text-anchor=middle fill=#fff font-size=27 font-weight=900>{total:,}</text>
<text x=90 y=110 text-anchor=middle fill=#93a7bd font-size=12>tagged txs</text></svg>
{legend}</div>"""


TAG_CSS = """
<style>
.taghead{text-align:center}.tagbadge{display:inline-block;background:#facc15;color:#231a00;
font-weight:950;border-radius:8px;padding:3px 9px;font-size:13px;vertical-align:middle}
.controls{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:16px 0}
.controls .spacer{flex:1}.pill{display:inline-block;padding:9px 13px;border-radius:999px;
border:1px solid rgba(130,220,255,.25);color:#dbeafe;text-decoration:none;font-weight:850;font-size:14px}
.pill.on{background:linear-gradient(92deg,#38bdf8,#00ffa3);color:#00131f;border-color:transparent}
select,input[type=text]{background:#0b1624;color:#fff;border:1px solid rgba(130,220,255,.28);
border-radius:13px;padding:12px;font-size:16px;max-width:100%}
.tagchart{width:100%;height:auto;display:block}.donut{width:180px;max-width:70%;height:auto;display:block;margin:8px auto}
.donutcard{text-align:left}.legendrow{display:flex;align-items:center;gap:8px;padding:6px 0;border-bottom:1px solid rgba(255,255,255,.06)}
.legendrow b{margin-left:auto}.dot{width:11px;height:11px;border-radius:50%;flex:0 0 auto}
.tagtable{width:100%;border-collapse:collapse}.tagtable th,.tagtable td{padding:12px 8px;
border-bottom:1px solid rgba(255,255,255,.08);text-align:left;vertical-align:middle}
.tagtable th{color:#8affd1;font-size:12px;text-transform:uppercase;letter-spacing:.08em}
.tagtable .num{text-align:right;font-weight:900;white-space:nowrap}.appname{font-weight:900}
.cat{display:inline-block;margin-top:3px;color:#a9b6c8;background:rgba(255,255,255,.07);
border-radius:999px;padding:2px 8px;font-size:12px;font-weight:800}
.unverified{color:#ffd27d}.mini{color:#93a7bd;font-size:13px;line-height:1.45}
.formgrid{display:grid;grid-template-columns:1fr 1fr;gap:12px}.formgrid label{font-weight:850}
.formgrid input,.formgrid select{width:100%;margin-top:6px}.full{grid-column:1/-1}
.alert{padding:14px 16px;border-radius:17px;margin:10px 0;border:1px solid}
.alert.warn2{background:rgba(255,170,0,.13);border-color:rgba(255,196,107,.4);color:#ffe0a3}
.alert.info{background:rgba(56,189,248,.1);border-color:rgba(56,189,248,.35);color:#dbeafe}
.alert.good{background:rgba(0,255,163,.09);border-color:rgba(0,255,163,.32);color:#d1fae5}
.adminstats{display:grid;grid-template-columns:repeat(3,1fr);gap:11px}
.adminstat{padding:16px;border-radius:19px;background:rgba(255,255,255,.055);
border:1px solid rgba(130,220,255,.17)}.adminstat b{display:block;font-size:26px;overflow-wrap:anywhere}
.adminstat span{color:#93a7bd;font-size:12px;font-weight:850;text-transform:uppercase;letter-spacing:.08em}
@media(max-width:640px){.formgrid{grid-template-columns:1fr}.adminstats{grid-template-columns:repeat(2,minmax(0,1fr))}
.adminstat{padding:13px}.adminstat b{font-size:20px}.tagtable th:nth-child(4),.tagtable td:nth-child(4){display:none}
.tagtable th,.tagtable td{padding:10px 5px;font-size:14px}.controls{gap:6px}.pill{padding:8px 10px;font-size:13px}}
</style>"""


def tag_stats_html(chain, faucet_address="", range_key="24h",
                   category="all", metric="tx", tag=""):
    if metric not in METRICS:
        metric = "tx"
    stats = tag_stats(chain, faucet_address, range_key, category, tag=tag)
    range_key, category = stats["range"], stats["category"]

    def url(r=None, c=None, m=None):
        base = (f"/tag-stats?range={quote(r or range_key)}"
                f"&category={quote(c if c is not None else category)}"
                f"&metric={quote(m or metric)}")
        return base + (f"&tag={quote(stats['tag'])}" if stats["tag"] else "")

    range_links = "".join(
        f'<a class="pill{" on" if key == range_key else ""}" href="{url(r=key)}">{label}</a>'
        for key, (label, _, _) in RANGES.items())
    metric_links = "".join(
        f'<a class="pill{" on" if key == metric else ""}" href="{url(m=key)}">{label}</a>'
        for key, label in METRICS.items())
    category_links = [f'<a class="pill{" on" if category == "all" else ""}" href="{url(c="all")}">All tags</a>']
    category_links += [
        f'<a class="pill{" on" if category == c else ""}" href="{url(c=c)}">{html.escape(c)}</a>'
        for c in stats["categories"]]

    rows = []
    for i, r in enumerate(stats["leaderboard"]):
        trust = "✓ built-in" if r["verified"] else '<span class=unverified>unverified self-declared</span>'
        rows.append(f"""<tr><td><span class=dot style="display:inline-block;background:{COLORS[i % len(COLORS)]}"></span>
<a class=appname href="/tag-stats?range=all&tag={quote(r['tag'])}">{html.escape(r['app'])}</a><br><span class=cat>{html.escape(r['category'])}</span>
<div class=mini><code>{html.escape(r['tag'])}</code> · {trust}</div></td>
<td class=num>{r['tx_count']:,}</td><td class=num>{r['tagged_actions']:,}</td>
<td class=num>{r['volume_orah']:,.5f}</td></tr>""")
    leaderboard = "".join(rows) or """<tr><td colspan=4 class=sub>No confirmed tagged
transactions in this range yet. Try All, or send a testnet transaction first.</td></tr>"""

    body = f"""{TAG_CSS}
<div class=taghead><span class=tagbadge>TESTNET</span>
<h1 style="margin-top:14px">Tag <span class=accent>Stats</span></h1>
<p class=sub>OrahChain tags each confirmed transaction by type, so apps and
protocols are easy to see. Built-in tags are automatic; app tags inside tx
data are labelled unverified.</p>
<p><a class=btn href=#tag-my-app>🏷️ Tag My App</a>
<a class="btn alt" href=/api/tag-stats?range={range_key}>API JSON</a></p></div>
<p class=warn>TESTNET LIVE — {stats['confirmed_txs_all_time']:,} confirmed txs all-time ·
{stats['mempool_txs_excluded']:,} mempool txs excluded · genesis allocations not counted ·
demo coins only, mainnet not launched.</p>
{f'<p class="alert info">Showing tag <code>{html.escape(stats["tag"])}</code> · <a href=/tag-stats>Clear filter</a></p>' if stats['tag'] else ''}
<div class=controls><b>{html.escape(METRICS[metric])}</b><span class=spacer></span>{range_links}</div>
<div class=controls>{metric_links}</div>
<div class=controls>{''.join(category_links)}</div>
<div class=card>{_chart_svg(stats, metric)}
<p class=mini>{stats['tx_count']:,} tagged txs · {stats['volume_orah']:,.5f} ORAH volume ·
{stats['fees_orah']:,.8f} ORAH fees in {html.escape(stats['range_label'])}.
One tag per confirmed tx; account-model tagged actions = tx count.</p></div>
<div class=grid>
{_donut(stats['category_rows'], 'category', 'Tags categories')}
{_donut(stats['leaderboard'], 'app', 'Tags')}
</div>
<h2>Tags <span class=accent>Leaderboard</span></h2>
<p class=sub>Protocol / application activity from confirmed testnet transactions only.</p>
<div class=card style="padding:8px 14px"><table class=tagtable>
<thead><tr><th>Protocol / Application</th><th class=num>Tx Count</th>
<th class=num>Tagged Actions</th><th class=num>Volume ORAH</th></tr></thead>
<tbody>{leaderboard}</tbody></table></div>
<div class=card id=tag-my-app><h2 style="margin-top:4px">Tag My App <span class=accent>Preview</span></h2>
<p class=sub>Make a tag snippet for your app. This preview stays in your
browser — it is <b>not submitted, registered or verified</b>, and needs no
account or payment.</p>
<div class=formgrid>
<label>App name<input id=tagApp type=text maxlength=40 placeholder="My App"></label>
<label>Category<select id=tagCat><option>Other</option><option>Finance</option>
<option>Social Media</option><option>Gaming</option><option>Wallet</option>
<option>Protocol</option><option>Enterprise</option></select></label>
<label>Tag ID<input id=tagId type=text maxlength=40 placeholder="my-app"></label>
<label>Contract / app address (optional)<input id=tagAddr type=text maxlength=42 placeholder="0x…"></label>
<div class=full><button class=btn type=button onclick=previewTag()>Preview tag snippet</button></div>
</div><pre id=tagOut>Fill the form, then tap Preview.</pre>
<p class=mini>When your signed tx includes this data, Tag Stats will show it as
<code>app:your-tag</code> · unverified self-declared. Never put a seed phrase,
private key or password in tx data.</p></div>
<div class=card><h3>How tagging works</h3>
<p class=sub>✓ <b>Faucet</b> = sent by the testnet faucet wallet.<br>
✓ <b>Wallet Transfer</b> = plain wallet-to-wallet transfer.<br>
✓ <b>Smart Contract</b> = built-in counter / token / vault deploy or call.<br>
⚠️ <b>app:…</b> = self-declared by the sender, not verified by OrahChain.</p></div>
<script>
function previewTag(){{
 const app=document.getElementById('tagApp').value.trim().slice(0,40)||'My App';
 let tag=document.getElementById('tagId').value.trim().toLowerCase()
   .replace(/[^a-z0-9._-]/g,'-').replace(/^-+/,'').slice(0,40)||'my-app';
 const cat=document.getElementById('tagCat').value;
 const addr=document.getElementById('tagAddr').value.trim();
 const data={{tag:tag,app:app,category:cat}};
 const out={{preview_only:true,registered:false,verified:false,
   app_address:/^0x[0-9a-fA-F]{{40}}$/.test(addr)?addr:null,
   tx_data:data,shown_as:'app:'+tag+' · unverified self-declared'}};
 document.getElementById('tagOut').textContent=JSON.stringify(out,null,2);
}}
</script>"""
    return layout("Tag Stats (testnet)", body)


def admin_locked_html(configured=False, error=""):
    if configured:
        inner = f"""
<h1>Owner <span class=accent>Admin</span></h1>
<p class=warn>🔒 Private owner panel. Read-only stats — no seeds, no private
keys, no chain-changing controls.</p>
{f'<p class="alert warn2">{html.escape(error)}</p>' if error else ''}
<div class=card><form method=post action=/admin/login>
<label style="font-weight:900">Admin token
<input type=password name=token autocomplete=current-password required
placeholder="Paste admin token" style="width:100%;margin:8px 0 14px;padding:15px;
border-radius:14px;background:#050b14;color:#fff;border:1px solid rgba(130,220,255,.3);font-size:17px"></label>
<button class=btn type=submit style="width:100%">Unlock admin panel</button></form>
<p class=mini>Never enter a seed phrase or wallet private key here. This token
only unlocks read-only testnet statistics for 8 hours.</p></div>"""
    else:
        inner = """
<h1>Owner <span class=accent>Admin</span></h1>
<p class=warn>🔒 Admin panel is locked and not configured yet. No stats are
shown publicly.</p>
<div class=card><h3>One-time owner setup</h3>
<p class=sub>On the Termux server only, set the SHA-256 hash of a long random
admin token in the service environment:</p>
<pre>ORAHCHAIN_ADMIN_TOKEN_SHA256=&lt;sha256-hash-of-your-token&gt;</pre>
<p class=sub>Keep the token itself in your password manager. Never send it in
chat, commit it to GitHub, or reuse a wallet seed/private key. Restart the
OrahChain service after setting it, then refresh this page to sign in.</p>
<p class=mini>Until then this page stays locked for everyone.</p></div>"""
    return layout("Owner Admin", TAG_CSS + inner)


def admin_html(data):
    stats = data["stats"]
    alerts = "".join(
        f'<div class="alert {kind}"><b>{html.escape(title)}</b><br>{html.escape(text)}</div>'
        for kind, title, text in data["alerts"])
    validators = "".join(f"""<tr><td><span class=appname>Demo validator {i}</span>
<div class=mini mono>{html.escape(v['address'])}</div></td>
<td class=num>{v['stake']:,}</td><td class=num>{v['share']:.0f}%</td></tr>"""
        for i, v in enumerate(data["validators"]))
    faucet = data["faucet"]
    body = f"""{TAG_CSS}
<div style="display:flex;justify-content:space-between;gap:12px;align-items:center;flex-wrap:wrap">
<div><span class=tagbadge>OWNER ONLY</span><h1 style="text-align:left;margin:12px 0 4px">
Admin <span class=accent>Panel</span></h1>
<p class=sub>Read-only testnet control room. No seeds or private keys.</p></div>
<form method=post action=/admin/logout><button class="btn alt" type=submit>Lock</button></form></div>
<p class=warn>TESTNET ONLY — mainnet not launched, demo validators are one
operator, no original coins yet.</p>
<div class=adminstats>
<div class=adminstat><b>{stats['height']:,}</b><span>Block height</span></div>
<div class=adminstat><b>{stats['total_txs']:,}</b><span>Confirmed txs</span></div>
<div class=adminstat><b>{stats['mempool']:,}</b><span>Mempool txs</span></div>
<div class=adminstat><b>{stats['issued_orah']:,.0f}</b><span>Issued ORAH</span></div>
<div class=adminstat><b>{stats['founder_live_orah']:,.0f}</b><span>Founder testnet ORAH</span></div>
<div class=adminstat><b>{'Finalized' if stats['finalized'] else 'Pending'}</b><span>Latest block</span></div>
</div>
<h2>Alerts</h2>{alerts}
<h2>Validators</h2>
<p class=sub>{len(data['validators'])} demo validators · one operator ·
latest proposer <span class=mono>{html.escape(stats['proposer'])}</span> ·
{stats['votes']} votes on latest block.</p>
<div class=card style="padding:8px 14px"><table class=tagtable>
<thead><tr><th>Validator</th><th class=num>Stake</th><th class=num>Share</th></tr></thead>
<tbody>{validators}</tbody></table></div>
<h2>Faucet</h2>
<div class=card><div class=adminstats>
<div class=adminstat><b>{faucet['balance_orah']:,.0f}</b><span>Balance ORAH</span></div>
<div class=adminstat><b>{faucet['tx_count']:,}</b><span>Faucet txs</span></div>
<div class=adminstat><b>{faucet['volume_orah']:,.2f}</b><span>Sent ORAH</span></div>
<div class=adminstat><b>{faucet['max_orah']}</b><span>Max / claim</span></div>
<div class=adminstat><b>{faucet['cooldown_s']}s</b><span>Cooldown</span></div>
<div class=adminstat><b>{faucet['rate_limit_entries']}</b><span>Rate-limit entries</span></div>
</div><p class=mini>Public faucet source: <span class=mono>{html.escape(faucet['address'])}</span><br>
Rate-limit IPs/addresses are counted only — never shown here.</p></div>
<h2>System</h2>
<div class=card><p class=sub>
Persistent state: <b>{'saved' if data['state']['exists'] else 'missing'}</b>
{f"· {data['state']['size_bytes']:,} bytes · updated {html.escape(data['state']['updated'])}" if data['state']['exists'] else ''}<br>
Max supply design: {MAX_SUPPLY // COIN:,} ORAH · Public mode: {'on' if data['public'] else 'off'}<br>
Tag Stats: {data['tag_total']:,} confirmed tagged txs all-time.</p>
<p><a class=btn href=/tag-stats>🏷️ Tag Stats</a>
<a class="btn alt" href=/explorer>Explorer</a>
<a class="btn alt" href=/health>Health</a>
<a class="btn alt" href=/top-wallets>Top Wallets</a></p></div>"""
    return layout("Owner Admin Panel", body)
