"""Local testnet RPC + explorer. Stdlib http.server. Localhost only by default.

Persistent testnet: genesis loads the 88 demo Founder allocations as spendable
testnet balances plus faucet/validator demo allocations; state is saved
atomically after every tx/block and reloaded on restart. TESTNET ONLY -
demo keys known/public, no real value, never mainnet.
"""
import csv, hashlib, hmac, html, json, os, re, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie
from urllib.parse import parse_qs, urlparse
from .core import Chain, Tx, Wallet, COIN, MAX_SUPPLY, TARGET_BLOCK_MS
from .genesis import demo_addresses, genesis_document, split_allocation
from .node import NodeConfig, ContributionAccount
from .rpc import handle_rpc
from .validators import quorum
from .store import load_into, save_chain
from .explorer_ui import (explorer_html, blocks_html, api_docs_html,
                          signin_html, tools_html, settings_html)
from .tag_admin import (admin_html, admin_locked_html, tag_stats,
                        tag_stats_html)

STATE_PATH = os.environ.get(
    "ORAHCHAIN_STATE",
    os.path.join(os.path.dirname(__file__), "..", "data", "state.json"))

def genesis_allocations(wallets):
    """88 demo Founder wallets (spendable testnet) + faucet/validators."""
    alloc = {r["address"]: r["amount_base_units"]
             for r in split_allocation(demo_addresses())}
    alloc[wallets["alice"].address] = 1_000_000 * COIN   # faucet source
    alloc[wallets["bob"].address] = 500_000 * COIN
    for k, w in wallets.items():
        if k.startswith("validator-"):
            alloc[w.address] = 10_000 * COIN
    return alloc

def make_demo_chain(state_path=None):
    validators = [(Wallet.from_seed(f"validator-{i}"), 100) for i in range(4)]
    alice, bob = Wallet.from_seed("alice"), Wallet.from_seed("bob")
    wallets = {"alice": alice, "bob": bob,
               **{f"validator-{i}": w for i, (w, _) in enumerate(validators)}}
    chain = Chain(validators, genesis_allocations(wallets))
    if state_path:
        if os.path.exists(state_path):
            load_into(chain, state_path)   # restart: restore, fail closed if corrupt
        else:
            save_chain(chain, state_path)  # first boot: persist genesis
    return chain, wallets

class Node:
    """Produces a block every TARGET_BLOCK_MS when mempool non-empty."""
    def __init__(self, chain, state_path=None):
        self.chain, self.lock, self.stop = chain, threading.Lock(), threading.Event()
        self.state_path = state_path
    def persist(self):
        if self.state_path:
            save_chain(self.chain, self.state_path)
    def run(self):
        while not self.stop.wait(TARGET_BLOCK_MS / 1000):
            with self.lock:
                if self.chain.mempool:
                    self.chain.produce_block()
                    self.persist()

PUBLIC = os.environ.get("ORAHCHAIN_PUBLIC") == "1"
FAUCET_MAX_ORAH = 100
FAUCET_COOLDOWN_S = 60
_faucet_seen = {}
_admin_login_seen = {}
ADMIN_COOKIE = "orahchain_admin"
ADMIN_SESSION_S = 8 * 3600

def _admin_token_hash():
    value = os.environ.get("ORAHCHAIN_ADMIN_TOKEN_SHA256", "").strip().lower()
    return value if re.fullmatch(r"[0-9a-f]{64}", value) else ""

def _admin_session_value(expires, token_hash=None):
    token_hash = token_hash or _admin_token_hash()
    sig = hmac.new(token_hash.encode(), f"orahchain-admin:{expires}".encode(),
                   hashlib.sha256).hexdigest()
    return f"{expires}.{sig}"

def _admin_authorized(headers):
    """Owner-only read access: bearer token or signed HttpOnly session."""
    token_hash = _admin_token_hash()
    if not token_hash:
        return False
    auth = headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        supplied = hashlib.sha256(auth[7:].encode()).hexdigest()
        return hmac.compare_digest(supplied, token_hash)
    try:
        cookie = SimpleCookie(headers.get("Cookie", ""))
        value = cookie[ADMIN_COOKIE].value
        expires_text, sig = value.split(".", 1)
        expires = int(expires_text)
        if expires < time.time():
            return False
        expected = _admin_session_value(expires, token_hash).split(".", 1)[1]
        return hmac.compare_digest(sig, expected)
    except Exception:
        return False

EXPLORER_HTML = """<!doctype html><html><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>OrahChain Explorer (testnet)</title>
<style>body{background:#000;color:#eee;font-family:system-ui;margin:0;padding:20px}
h1{font-size:28px}.warn{background:#3a2a00;color:#ffd27d;padding:12px;border-radius:12px}
input,button{font-size:18px;padding:14px;border-radius:12px;border:1px solid #444}
input{width:70%;background:#111;color:#fff}button{background:#0af;color:#000;font-weight:700}
pre{white-space:pre-wrap;word-break:break-all;background:#111;padding:14px;border-radius:12px}
a{color:#0af}</style></head><body>
<h1>∞ OrahChain Explorer</h1>
<p class=warn>TESTNET DEMO ONLY — no real value, not mainnet. 88 demo Founder wallets loaded at genesis.</p>
<p><a href=/wallet>Wallet</a> · <a href=/top-wallets>Top Wallets</a> · <a href=/genesis>Genesis 88</a> · <a href=/health>Health</a></p>
<input id=q placeholder="Address 0x… / block height / tx hash">
<button onclick=go()>Search</button>
<pre id=out>Loading…</pre>
<script>
async function show(url){const r=await fetch(url);document.getElementById('out').textContent=
 JSON.stringify(await r.json(),null,2)}
function go(){const q=document.getElementById('q').value.trim();
 if(/^0x[0-9a-fA-F]{40}$/.test(q))show('/api/address/'+q);
 else if(/^[0-9]+$/.test(q))show('/block/'+q);
 else if(/^[0-9a-fA-F]{64}$/.test(q))show('/api/tx/'+q);
 else document.getElementById('out').textContent='Enter address, block height, or tx hash';}
show('/api/explorer');
</script></body></html>"""


HOME_HTML = """<!doctype html><html lang=en><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>OrahChain — Wallet, Explorer, Top Wallets</title>
<style>
*{box-sizing:border-box}html,body{overflow-x:hidden}body{margin:0;min-height:100vh;background:#000;color:#f7fbff;font-family:Inter,system-ui,-apple-system,sans-serif;padding:22px 16px 54px}
body::before{content:"";position:fixed;inset:0;z-index:-2;background:radial-gradient(700px 460px at 8% -5%,rgba(0,229,255,.26),transparent 62%),radial-gradient(640px 520px at 96% 4%,rgba(139,92,255,.25),transparent 64%),radial-gradient(560px 520px at 50% 112%,rgba(0,255,163,.14),transparent 65%),#000}
body::after{content:"";position:fixed;inset:0;z-index:-1;opacity:.32;background-image:linear-gradient(rgba(255,255,255,.025) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.025) 1px,transparent 1px);background-size:44px 44px;mask-image:linear-gradient(to bottom,#000,transparent 74%)}
.wrap{max-width:920px;margin:0 auto}.hero{text-align:center;padding:38px 18px 24px}.orb{width:96px;height:96px;margin:0 auto 20px;display:grid;place-items:center;font-size:58px;border-radius:32px;color:#8affd1;background:radial-gradient(circle at 30% 20%,rgba(255,255,255,.28),transparent 38%),linear-gradient(145deg,rgba(0,229,255,.22),rgba(139,92,255,.2));border:1px solid rgba(0,229,255,.36);box-shadow:0 24px 70px rgba(0,229,255,.18),inset 0 1px 0 rgba(255,255,255,.18)}
.kicker{color:#00ffa3;font-size:12px;font-weight:900;letter-spacing:.24em;text-transform:uppercase}h1{font-size:clamp(52px,13vw,88px);line-height:.96;letter-spacing:-.06em;margin:12px 0;background:linear-gradient(92deg,#fff,#9df4ff 52%,#8affd1);-webkit-background-clip:text;background-clip:text;color:transparent}
.sub{color:#a9b6c8;font-size:clamp(18px,4vw,22px);margin:0 auto;max-width:680px}.warn{background:linear-gradient(135deg,rgba(255,170,0,.18),rgba(255,92,0,.07));border:1px solid rgba(255,196,107,.42);color:#ffe0a3;padding:15px 18px;border-radius:20px;font-size:17px;font-weight:750;max-width:720px;margin:24px auto;text-align:center}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:18px 0}.stat{padding:18px;border-radius:22px;background:rgba(255,255,255,.055);border:1px solid rgba(130,220,255,.17);backdrop-filter:blur(16px);text-align:center}.stat b{display:block;font-size:clamp(25px,6vw,38px);letter-spacing:-.03em}.stat span{color:#93a7bd;font-size:13px;font-weight:800;text-transform:uppercase;letter-spacing:.1em}
.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:14px;margin-top:16px}a.btn{display:block;padding:24px;border-radius:26px;background:linear-gradient(155deg,rgba(255,255,255,.09),rgba(255,255,255,.03));border:1px solid rgba(130,220,255,.2);color:#fff;text-decoration:none;box-shadow:0 22px 55px rgba(0,0,0,.42);backdrop-filter:blur(18px);transition:transform .16s ease,border-color .16s ease}a.btn:hover{transform:translateY(-2px);border-color:rgba(0,255,163,.48)}a.btn.primary{background:radial-gradient(420px 220px at 100% 0%,rgba(0,255,163,.2),transparent 64%),linear-gradient(145deg,rgba(0,229,255,.18),rgba(139,92,255,.12))}
.icon{font-size:34px;display:block;margin-bottom:12px}.btn b{font-size:25px;letter-spacing:-.02em}.btn small{display:block;color:#a9b6c8;font-size:16px;line-height:1.45;margin-top:7px}.foot{text-align:center;color:#71839a;margin-top:28px}
@media(max-width:640px){body{padding:14px 12px 42px;font-size:15px}.grid{grid-template-columns:1fr;gap:10px}.stats{grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}.stat{padding:12px 7px;border-radius:16px}.stat b{font-size:20px}.stat span{font-size:10px}.hero{padding:18px 4px 14px}.orb{width:68px;height:68px;font-size:40px;border-radius:23px;margin-bottom:13px}h1{font-size:42px}.sub{font-size:15.5px}.warn{font-size:14px;padding:11px 12px;border-radius:15px;margin:16px auto}a.btn{padding:16px;border-radius:20px}.icon{font-size:25px;margin-bottom:7px}.btn b{font-size:19px}.btn small{font-size:14px}}
</style></head><body><main class=wrap>
<section class=hero><div class=orb>∞</div><div class=kicker>Aura · Living Chain</div>
<h1>OrahChain</h1><p class=sub>Hybrid ETH / BTC / SOL-inspired chain · wallet-as-node · beautiful, simple, yours.</p>
<p class=warn>TESTNET LIVE — demo coins only, no real value. Mainnet not launched yet.</p>
<div class=stats><div class=stat><b>88</b><span>Founder wallets</span></div><div class=stat><b>6.3M</b><span>ORAH planned</span></div><div class=stat><b>21M</b><span>Max supply design</span></div></div></section>
<nav class=grid>
<a class="btn primary" href=/wallet><span class=icon>👛</span><b>Wallet</b><small>Create or import, big balance, get free testnet coins, send to friend.</small></a>
<a class=btn href=/wallet/offline><span class=icon>📴</span><b>Offline Wallet</b><small>Airplane-mode single wallet create/import, public address only.</small></a>
<a class=btn href=/explorer><span class=icon>🔍</span><b>Explorer</b><small>Search address, block height or transaction hash.</small></a>
<a class=btn href=/top-wallets><span class=icon>🏆</span><b>Top Wallets (88)</b><small>Ranked public addresses and planned coins. Candidate only.</small></a>
<a class=btn href=/genesis><span class=icon>🌱</span><b>Genesis 88</b><small>Testnet genesis allocations and live founder balances.</small></a>
<a class=btn href=/health><span class=icon>❤️</span><b>Health</b><small>Chain height, persistence, issued supply and endpoints.</small></a>
</nav><p class=foot>Testnet prototype · no coin sale · mainnet requires validators, audit and legal.</p>
</main></body></html>"""

def top_wallets():
    """88 mainnet-candidate public addresses, ranked by planned coins.

    Candidate only: mainnet not launched, no original coins allocated yet.
    Public addresses only - never seeds/keys.
    """
    path=os.path.join(os.path.dirname(__file__),"..","genesis","mainnet-candidate","circulation.csv")
    with open(path,newline="") as f: rows=list(csv.DictReader(f))
    out=[{"rank":0,"index":int(r["index"]),"label":r["label"],"address":r["address"],
          "coins_orah":float(r["amount_orah"]),"amount_base_units":int(r["amount_base_units"]),
          "lock_years":int(r["lock_years"]),"cliff_years":int(r["cliff_years"])} for r in rows]
    out.sort(key=lambda r:(-r["amount_base_units"],r["index"]))
    for i,r in enumerate(out,1): r["rank"]=i
    total=sum(r["amount_base_units"] for r in out)
    return {"network":"mainnet-candidate","launched":False,
      "warning":"MAINNET CANDIDATE ONLY - mainnet not launched, no original coins yet. Planned allocation only.",
      "wallets":len(out),"total_orah":total/COIN,"total_base_units":total,"rows":out}

def top_wallets_html():
    d=top_wallets()
    trs="".join(f"<tr><td><span class=rank>{r['rank']}</span></td><td class=wallet>{html.escape(r['label'])}</td>"
      f"<td class=a>{html.escape(r['address'])}</td><td class=n>{r['coins_orah']:,.8f} ORAH</td></tr>" for r in d["rows"])
    return f"""<!doctype html><html lang=en><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>OrahChain Top Wallets — 88 mainnet candidate</title>
<style>
*{{box-sizing:border-box}}html,body{{overflow-x:hidden}}body{{margin:0;min-height:100vh;background:#000;color:#f7fbff;font-family:Inter,system-ui,-apple-system,sans-serif;padding:22px 16px 56px}}
body::before{{content:"";position:fixed;inset:0;z-index:-2;background:radial-gradient(700px 460px at 8% -5%,rgba(0,229,255,.24),transparent 62%),radial-gradient(640px 520px at 96% 4%,rgba(139,92,255,.23),transparent 64%),radial-gradient(560px 520px at 50% 112%,rgba(0,255,163,.12),transparent 65%),#000}}
.wrap{{max-width:1080px;margin:0 auto}}.top{{display:flex;justify-content:space-between;gap:16px;align-items:flex-start;flex-wrap:wrap}}
.kicker{{color:#00ffa3;font-size:12px;font-weight:900;letter-spacing:.24em;text-transform:uppercase}}h1{{font-size:clamp(42px,10vw,72px);line-height:.98;letter-spacing:-.055em;margin:10px 0;background:linear-gradient(92deg,#fff,#9df4ff 52%,#8affd1);-webkit-background-clip:text;background-clip:text;color:transparent}}
.sub{{color:#a9b6c8;font-size:19px;max-width:720px}}.nav{{display:flex;gap:9px;flex-wrap:wrap;margin-top:8px}}.nav a{{color:#00131f;background:linear-gradient(92deg,#00e5ff,#00ffa3);font-weight:900;text-decoration:none;padding:11px 16px;border-radius:999px}}.nav a.alt{{color:#fff;background:rgba(255,255,255,.07);border:1px solid rgba(130,220,255,.22)}}
.warn{{background:linear-gradient(135deg,rgba(255,170,0,.18),rgba(255,92,0,.07));border:1px solid rgba(255,196,107,.42);color:#ffe0a3;padding:16px 18px;border-radius:20px;font-size:17px;font-weight:750;margin:22px 0}}
.stats{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:16px 0}}.stat{{padding:19px;border-radius:23px;background:rgba(255,255,255,.055);border:1px solid rgba(130,220,255,.17);backdrop-filter:blur(16px)}}.stat b{{display:block;font-size:clamp(27px,6vw,40px);letter-spacing:-.035em}}.stat span{{color:#93a7bd;font-size:13px;font-weight:850;text-transform:uppercase;letter-spacing:.1em}}
.card{{border:1px solid rgba(130,220,255,.18);border-radius:27px;background:linear-gradient(155deg,rgba(255,255,255,.075),rgba(255,255,255,.025));box-shadow:0 24px 70px rgba(0,0,0,.55);overflow:hidden;backdrop-filter:blur(18px)}}
.wrap-table{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;min-width:760px}}th,td{{padding:15px 16px;border-bottom:1px solid rgba(255,255,255,.08);text-align:left;vertical-align:middle}}th{{position:sticky;top:0;background:rgba(3,10,18,.94);color:#8affd1;font-size:13px;text-transform:uppercase;letter-spacing:.12em;z-index:2}}tbody tr{{transition:background .15s ease}}tbody tr:hover{{background:rgba(0,229,255,.055)}}
.rank{{display:inline-grid;place-items:center;min-width:42px;height:42px;padding:0 8px;border-radius:14px;font-weight:950;color:#00131f;background:linear-gradient(135deg,#00e5ff,#00ffa3);box-shadow:0 10px 26px rgba(0,229,255,.18)}}.wallet{{font-weight:800;white-space:nowrap}}.a{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:14px;word-break:break-all;color:#cfeaff}}.n{{white-space:nowrap;font-weight:900;color:#8affd1}}
@media(max-width:700px){{body{{padding:14px 11px 42px;font-size:15px}}h1{{font-size:34px}}.sub{{font-size:15px}}.nav a{{font-size:14px;padding:9px 12px;white-space:nowrap}}.warn{{font-size:14px;padding:12px;border-radius:16px;margin:15px 0}}.stats{{grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}}.stat{{padding:12px 8px;border-radius:16px}}.stat b{{font-size:18px;overflow-wrap:anywhere}}.stat span{{font-size:10px}}.card{{border-radius:19px}}table{{min-width:0}}thead{{display:none}}tbody,tr,td{{display:block;width:100%}}tr{{padding:12px 13px;border-bottom:1px solid rgba(255,255,255,.1)}}td{{border:0;padding:3px 0}}.rank{{min-width:34px;height:34px;border-radius:11px;font-size:14px}}.wallet{{white-space:normal;font-size:15px}}.a{{font-size:12px}}.n{{font-size:16px;white-space:normal}}}}
</style></head><body><main class=wrap>
<div class=top><div><div class=kicker>Aura · OrahChain</div><h1>∞ Top Wallets</h1><p class=sub>88 founder public addresses, ranked by planned allocation.</p></div>
<nav class=nav><a href=/wallet>👛 Wallet</a><a class=alt href=/explorer>Explorer</a><a class=alt href=/genesis>Genesis</a><a class=alt href=/health>Health</a></nav></div>
<p class=warn>⚠️ MAINNET CANDIDATE ONLY — mainnet not launched, no original coins yet. Planned allocation only, vesting 4 years / 1-year cliff label.</p>
<div class=stats><div class=stat><b>88</b><span>Wallets</span></div><div class=stat><b>{d['total_orah']:,.0f} ORAH</b><span>Total planned</span></div><div class=stat><b>71,590.909</b><span>ORAH each approx.</span></div></div>
<div class=card><div class=wrap-table><table><thead><tr><th>Rank</th><th>Wallet</th><th>Public address</th><th>Coins planned</th></tr></thead>
<tbody>{trs}</tbody></table></div></div></main></body></html>"""

def offline_wallet_html():
    """Standalone offline-create page: wallet.js inlined, no network calls.

    The saved/bookmarked page works in airplane mode. It generates a
    12-word seed + public address locally only; online-generated seeds are
    labelled not mainnet-safe in the page itself.
    """
    root = os.path.join(os.path.dirname(__file__), "..", "wallet")
    template = open(os.path.join(root, "offline.html")).read()
    wallet_js = open(os.path.join(root, "wallet.js")).read()
    if "/*__ORAHCHAIN_WALLET_JS__*/" not in template:
        raise RuntimeError("offline wallet template placeholder missing")
    return template.replace("/*__ORAHCHAIN_WALLET_JS__*/", wallet_js)

def tx_index(chain):
    """hash -> (height, tx dict) across all blocks."""
    idx = {}
    for b in chain.blocks:
        for t in b.txs:
            idx[Tx(**t).hash()] = (b.height, t)
    return idx

def serve(host="127.0.0.1", port=8546):
    chain, wallets = make_demo_chain(STATE_PATH)
    contribution = ContributionAccount()  # OFF by default
    node = Node(chain, STATE_PATH)
    threading.Thread(target=node.run, daemon=True).start()

    def founder_live():
        rows = split_allocation(demo_addresses())
        return rows, sum(chain.balance(r["address"]) for r in rows)

    def admin_dashboard():
        rows, live = founder_live()
        tags = tag_stats(chain, wallets["alice"].address, "all")
        faucet_row = next((r for r in tags["leaderboard"]
                           if r["tag"] == "faucet"), {})
        total_stake = sum(stake for _, stake in chain.validators) or 1
        latest = chain.blocks[-1]
        state = {"exists": bool(STATE_PATH and os.path.exists(STATE_PATH)),
                 "size_bytes": 0, "updated": ""}
        if state["exists"]:
            info = os.stat(STATE_PATH)
            state["size_bytes"] = info.st_size
            state["updated"] = time.strftime(
                "%Y-%m-%d %H:%M:%S", time.localtime(info.st_mtime))
        faucet_balance = chain.balance(wallets["alice"].address) / COIN
        alerts = [
            ("warn2", "Mainnet not launched",
             "Original coins do not exist yet. Validators, audit, legal, vesting/multisig and genesis ceremony still required."),
            ("warn2", "Demo validators — one operator",
             "The 4 testnet validators are not independent. Mainnet target is at least 7 independent operators."),
        ]
        if chain.mempool:
            alerts.append(("info", "Mempool waiting",
                           f"{len(chain.mempool)} transaction(s) waiting for the next block."))
        else:
            alerts.append(("good", "Mempool clear", "No transactions are waiting right now."))
        if faucet_balance < 10_000:
            alerts.append(("warn2", "Faucet balance low",
                           f"Faucet source has {faucet_balance:,.0f} testnet ORAH left."))
        else:
            alerts.append(("good", "Faucet healthy",
                           f"Faucet source has {faucet_balance:,.0f} testnet ORAH; max {FAUCET_MAX_ORAH} per claim, {FAUCET_COOLDOWN_S}s cooldown."))
        if not state["exists"]:
            alerts.append(("warn2", "Persistent state missing",
                           "The testnet state file was not found. Check the Termux service before restarting."))
        else:
            alerts.append(("good", "Persistent state saved",
                           f"State file is present ({state['size_bytes']:,} bytes)."))
        return {
            "stats": {"height": chain.height,
                      "total_txs": sum(len(b.txs) for b in chain.blocks),
                      "mempool": len(chain.mempool),
                      "issued_orah": chain.total_issued / COIN,
                      "founder_live_orah": live / COIN,
                      "finalized": latest.finalized,
                      "proposer": latest.proposer,
                      "votes": len(latest.votes)},
            "alerts": alerts,
            "validators": [{"address": w.address, "stake": stake,
                            "share": stake * 100 / total_stake}
                           for w, stake in chain.validators],
            "faucet": {"address": wallets["alice"].address,
                       "balance_orah": faucet_balance,
                       "tx_count": faucet_row.get("tx_count", 0),
                       "volume_orah": faucet_row.get("volume_orah", 0.0),
                       "max_orah": FAUCET_MAX_ORAH,
                       "cooldown_s": FAUCET_COOLDOWN_S,
                       "rate_limit_entries": len(_faucet_seen)},
            "state": state, "public": PUBLIC,
            "tag_total": tags["confirmed_txs_all_time"],
        }

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _json(self, obj, code=200, extra=None):
            body = json.dumps(obj, indent=2).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            for k, v in (extra or {}).items(): self.send_header(k, v)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers(); self.wfile.write(body)
        def _html(self, text, code=200, extra=None):
            body = text.encode()
            self.send_response(code)
            self.send_header("Content-Type", "text/html")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items(): self.send_header(k, v)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers(); self.wfile.write(body)
        def _redirect(self, location, extra=None):
            self.send_response(303)
            self.send_header("Location", location)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            for k, v in (extra or {}).items(): self.send_header(k, v)
            self.send_header("Content-Length", "0")
            self.end_headers()
        def do_GET(self):
            parsed = urlparse(self.path)
            p = parsed.path.rstrip("/") or "/"
            query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
            with node.lock:
                if p in ("/", "/explorer"):
                    rows, live = founder_live()
                    return self._html(explorer_html(chain, live / COIN, len(rows)))
                if p == "/blocks":
                    return self._html(blocks_html(chain))
                if p in ("/tag-stats", "/tags", "/stats/tags"):
                    return self._html(tag_stats_html(
                        chain, wallets["alice"].address,
                        query.get("range", "24h"), query.get("category", "all"),
                        query.get("metric", "tx"), query.get("tag", "")))
                if p == "/api/tag-stats":
                    return self._json(tag_stats(
                        chain, wallets["alice"].address,
                        query.get("range", "24h"), query.get("category", "all"),
                        tag=query.get("tag", "")))
                if p == "/admin":
                    private = {"X-Robots-Tag": "noindex, nofollow",
                               "Content-Security-Policy": "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"}
                    if _admin_authorized(self.headers):
                        return self._html(admin_html(admin_dashboard()),
                                          extra=private)
                    return self._html(
                        admin_locked_html(bool(_admin_token_hash())),
                        code=401 if _admin_token_hash() else 503,
                        extra=private)
                if p == "/api/admin":
                    if not _admin_authorized(self.headers):
                        return self._json({"error": "owner admin locked"}, 401,
                                          {"X-Robots-Tag": "noindex, nofollow",
                                           "Cache-Control": "no-store"})
                    data = admin_dashboard()
                    return self._json(data, extra={
                        "X-Robots-Tag": "noindex, nofollow",
                        "Cache-Control": "no-store"})
                if p in ("/api-docs", "/apis", "/plans"):
                    return self._html(api_docs_html())
                if p in ("/signin", "/sign-in", "/login"):
                    return self._html(signin_html())
                if p == "/tools":
                    return self._html(tools_html())
                if p == "/settings":
                    return self._html(settings_html())
                if p == "/health":
                    rows, live = founder_live()
                    return self._json({"chain": "OrahChain testnet prototype",
                        "network": "testnet-demo", "persistent": True,
                        "genesis_loaded": True, "founder_wallets": len(rows),
                        "founder_live_orah": live / COIN,
                        "height": chain.height, "finalized": chain.blocks[-1].finalized,
                        "mempool": len(chain.mempool), "issued_orah": chain.total_issued / COIN,
                        "max_supply_orah": MAX_SUPPLY / COIN,
                        "demo_wallets": {k: {"address": w.address,
                            "balance_orah": chain.balance(w.address) / COIN}
                            for k, w in wallets.items()},
                        "endpoints": ["/explorer", "/api/explorer", "/api/address/<address>",
                                      "/api/tx/<hash>", "/chain", "/block/<height>",
                                      "/balance/<address>", "/wallet",
                                      "/wallet/offline", "/genesis", "/top-wallets", "/api/top-wallets", "/validators",
                                      "/blocks", "/tag-stats", "/api/tag-stats",
                                      "/api-docs", "/signin", "/tools", "/settings", "POST /rpc",
                                      "POST /tx", "POST /demo/transfer"]})
                if p == "/top-wallets":
                    return self._html(top_wallets_html())
                if p == "/api/top-wallets":
                    return self._json(top_wallets())
                if p == "/api/explorer":
                    rows, live = founder_live()
                    return self._json({"network": "testnet-demo",
                        "warning": "TESTNET DEMO ONLY - no real value, not mainnet",
                        "height": chain.height, "finalized": chain.blocks[-1].finalized,
                        "issued_orah": chain.total_issued / COIN,
                        "max_supply_orah": MAX_SUPPLY / COIN,
                        "founder_wallets": len(rows), "founder_live_orah": live / COIN,
                        "recent_blocks": [{"height": b.height, "hash": b.hash(),
                            "txs": len(b.txs), "finalized": b.finalized,
                            "proposer": b.proposer} for b in chain.blocks[-10:]],
                        "founder_balances": [{"label": r["label"], "address": r["address"],
                            "balance_orah": chain.balance(r["address"]) / COIN}
                            for r in rows]})
                if p.startswith("/api/address/"):
                    a = p.split("/")[-1].lower()
                    if not re.fullmatch(r"0x[0-9a-f]{40}", a):
                        return self._json({"error": "bad address"}, 400)
                    txs = [{"height": b.height, "tx": Tx(**t).hash(),
                            "from": t["sender"], "to": t["to"],
                            "amount_orah": t["amount"] / COIN, "nonce": t["nonce"]}
                           for b in chain.blocks for t in b.txs
                           if t["sender"] == a or t["to"] == a]
                    return self._json({"address": a, "balance": chain.balance(a),
                        "balance_orah": chain.balance(a) / COIN,
                        "nonce": chain.nonce(a), "txs": txs[-50:]})
                if p.startswith("/api/tx/"):
                    h = p.split("/")[-1].lower()
                    hit = tx_index(chain).get(h)
                    if not hit: return self._json({"error": "no such tx"}, 404)
                    height, t = hit
                    return self._json({"tx": h, "height": height, "finalized": True,
                        "from": t["sender"], "to": t["to"],
                        "amount_orah": t["amount"] / COIN,
                        "fee_orah": t["fee"] / COIN, "nonce": t["nonce"]})
                if p in ("/wallet/offline", "/offline"):
                    return self._html(offline_wallet_html())
                if p in ("/wallet", "/wallet/wallet.js", "/wallet.js"):
                    root = os.path.join(os.path.dirname(__file__), "..", "wallet")
                    name = "index.html" if p == "/wallet" else "wallet.js"
                    body = open(os.path.join(root, name), "rb").read()
                    self.send_response(200)
                    self.send_header("Content-Type",
                        "text/html" if name.endswith(".html") else "text/javascript")
                    # Wallet code must never be served stale from a cache:
                    # old JS with new HTML breaks save buttons on iPhone.
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers(); self.wfile.write(body); return
                if p == "/genesis":
                    doc = genesis_document(demo_addresses(), "testnet-demo")
                    doc["genesis_checksum_sha256"] = doc.pop("checksum_sha256")
                    doc["genesis_loaded"] = True
                    doc["persistent"] = True
                    for r in doc["allocations"]:
                        r["live_balance_orah"] = chain.balance(r["address"]) / COIN
                    doc["founder_live_orah"] = sum(
                        r["live_balance_orah"] for r in doc["allocations"])
                    return self._json(doc)
                if p == "/validators":
                    rows = [{"operator": f"demo-validator-{i} (one operator, testnet)",
                             "address": w.address, "stake_orah": stake}
                            for i, (w, stake) in enumerate(chain.validators)]
                    return self._json({"network": "testnet-demo",
                        "warning": "Demo validators, one operator - NOT independent, not mainnet",
                        "phase2_target": ">=7 independent operators, public registry, "
                                         "hardware/KMS keys, slashing tested",
                        "validators": rows, "quorum": quorum(rows)})
                if p == "/node":
                    return self._json(contribution.status())
                if p == "/chain":
                    return self._json({"height": chain.height,
                        "blocks": [b.to_dict() for b in chain.blocks[-20:]]})
                if p.startswith("/block/"):
                    try:
                        b = chain.blocks[int(p.split("/")[-1])]
                        return self._json(b.to_dict())
                    except Exception: return self._json({"error": "no such block"}, 404)
                if p.startswith("/balance/"):
                    a = p.split("/")[-1]
                    return self._json({"address": a, "balance": chain.balance(a),
                                       "balance_orah": chain.balance(a) / COIN,
                                       "nonce": chain.nonce(a)})
                return self._json({"error": "not found"}, 404)
        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", 0))
                if length > 65536: return self._json({"error": "body too large"}, 413)
                raw = self.rfile.read(length)
                post_path = urlparse(self.path).path.rstrip("/") or "/"
                if post_path in ("/admin/login", "/admin/logout"):
                    private = {"X-Robots-Tag": "noindex, nofollow"}
                    if post_path == "/admin/logout":
                        return self._redirect("/admin", {**private,
                            "Set-Cookie": f"{ADMIN_COOKIE}=; Path=/admin; Max-Age=0; HttpOnly; Secure; SameSite=Strict"})
                    token_hash = _admin_token_hash()
                    if not token_hash:
                        return self._html(admin_locked_html(False), code=503,
                                          extra=private)
                    ip = self.headers.get("CF-Connecting-IP") or self.client_address[0]
                    now = time.time()
                    attempts = [t for t in _admin_login_seen.get(ip, [])
                                if now - t < 300]
                    if len(attempts) >= 5:
                        _admin_login_seen[ip] = attempts
                        return self._html(admin_locked_html(
                            True, "Too many tries. Wait 5 minutes, then try again."),
                            code=429, extra=private)
                    form = parse_qs(raw.decode("utf-8", "replace"))
                    token = (form.get("token") or [""])[0]
                    supplied = hashlib.sha256(token.encode()).hexdigest() \
                        if 16 <= len(token) <= 512 else ""
                    if not supplied or not hmac.compare_digest(supplied, token_hash):
                        attempts.append(now); _admin_login_seen[ip] = attempts
                        return self._html(admin_locked_html(
                            True, "Wrong admin token. Nothing was unlocked."),
                            code=401, extra=private)
                    _admin_login_seen.pop(ip, None)
                    expires = int(now) + ADMIN_SESSION_S
                    cookie = _admin_session_value(expires, token_hash)
                    return self._redirect("/admin", {**private,
                        "Set-Cookie": f"{ADMIN_COOKIE}={cookie}; Path=/admin; Max-Age={ADMIN_SESSION_S}; HttpOnly; Secure; SameSite=Strict"})
                data = json.loads(raw or b"{}")
                with node.lock:
                    if post_path == "/rpc":
                        def _submit(tx):
                            h = chain.submit(tx); node.persist(); return h
                        return self._json(handle_rpc(chain, data, _submit))
                    if post_path == "/node/config":
                        if PUBLIC: return self._json({"error": "node config disabled on public testnet"}, 403)
                        cfg = NodeConfig(**{k: v for k, v in data.items()
                                            if k in NodeConfig.__dataclass_fields__})
                        contribution.config = cfg.validate()
                        return self._json(contribution.status())
                    if post_path == "/tx":
                        tx = Tx(**data)
                        h = chain.submit(tx); node.persist()
                        return self._json({"tx": h})
                    if post_path == "/demo/transfer":  # testnet faucet/demo only
                        amount_orah = float(data.get("amount_orah", 1))
                        if not (0 < amount_orah <= FAUCET_MAX_ORAH):
                            return self._json({"error": f"faucet amount must be >0 and <={FAUCET_MAX_ORAH} ORAH"}, 400)
                        dst_raw = str(data.get("to", "bob"))
                        if PUBLIC and not re.fullmatch(r"0x[0-9a-fA-F]{40}", dst_raw):
                            return self._json({"error": "faucet requires a wallet address"}, 400)
                        if PUBLIC:
                            ip = self.headers.get("CF-Connecting-IP") or self.client_address[0]
                            now = time.time()
                            for key in (f"ip:{ip}", f"addr:{dst_raw.lower()}"):
                                if now - _faucet_seen.get(key, 0) < FAUCET_COOLDOWN_S:
                                    return self._json({"error": "faucet rate limited, wait 60s", "retry_after_s": FAUCET_COOLDOWN_S}, 429)
                            _faucet_seen[f"ip:{ip}"] = now
                            _faucet_seen[f"addr:{dst_raw.lower()}"] = now
                        src = wallets["alice"] if PUBLIC else wallets[data.get("from", "alice")]
                        dst = wallets[data.get("to", "bob")].address \
                            if data.get("to", "bob") in wallets else data["to"]
                        tx = Tx(sender=src.address, to=dst,
                                amount=int(amount_orah * COIN),
                                nonce=chain.nonce(src.address) +
                                      sum(1 for t in chain.mempool if t.sender == src.address))
                        tx.sign_with(src)
                        h = chain.submit(tx); node.persist()
                        return self._json({"tx": h, "from": src.address, "to": dst})
                    return self._json({"error": "not found"}, 404)
            except Exception as e:
                return self._json({"error": str(e)}, 400)

    print(f"OrahChain testnet RPC/explorer http://{host}:{port}/  (Ctrl+C stop)")
    ThreadingHTTPServer((host, port), H).serve_forever()

if __name__ == "__main__":
    serve()
