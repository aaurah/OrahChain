"""Local testnet RPC + explorer. Stdlib http.server. Localhost only by default.

Persistent testnet: genesis loads the 88 demo Founder allocations as spendable
testnet balances plus faucet/validator demo allocations; state is saved
atomically after every tx/block and reloaded on restart. TESTNET ONLY -
demo keys known/public, no real value, never mainnet.
"""
import csv, html, json, os, re, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from .core import Chain, Tx, Wallet, COIN, MAX_SUPPLY, TARGET_BLOCK_MS
from .genesis import demo_addresses, genesis_document, split_allocation
from .node import NodeConfig, ContributionAccount
from .rpc import handle_rpc
from .validators import quorum
from .store import load_into, save_chain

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


HOME_HTML = """<!doctype html><html><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>OrahChain</title>
<style>body{background:#000;color:#eee;font-family:system-ui;margin:0;padding:24px;text-align:center}
h1{font-size:38px;margin:24px 0 8px}.sub{color:#aaa;font-size:18px}
.warn{background:#3a2a00;color:#ffd27d;padding:14px;border-radius:14px;font-size:17px;max-width:640px;margin:20px auto}
a.btn{display:block;max-width:520px;margin:14px auto;padding:20px;border-radius:16px;
background:#0af;color:#000;font-size:22px;font-weight:800;text-decoration:none}
a.btn.alt{background:#161616;color:#0af;border:2px solid #0af}</style></head><body>
<h1>∞ OrahChain</h1>
<p class=sub>Hybrid ETH / BTC / SOL-inspired chain · wallet-as-node</p>
<p class=warn>TESTNET LIVE — demo coins only, no real value. Mainnet not launched yet.</p>
<a class=btn href=/wallet>👛 Wallet</a>
<a class="btn alt" href=/wallet/offline>📴 Offline Wallet</a>
<a class=btn href=/explorer>🔍 Explorer</a>
<a class="btn alt" href=/top-wallets>🏆 Top Wallets (88)</a>
<a class=btn href=/genesis>🌱 Genesis 88</a>
<a class="btn alt" href=/health>❤️ Health</a>
</body></html>"""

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
    trs="".join(f"<tr><td>{r['rank']}</td><td>{html.escape(r['label'])}</td>"
      f"<td class=a>{html.escape(r['address'])}</td><td class=n>{r['coins_orah']:,.8f} ORAH</td></tr>" for r in d["rows"])
    return f"""<!doctype html><html><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>OrahChain Top Wallets (mainnet candidate)</title>
<style>body{{background:#000;color:#eee;font-family:system-ui;margin:0;padding:20px}}
h1{{font-size:30px}}.warn{{background:#3a2a00;color:#ffd27d;padding:14px;border-radius:12px;font-size:18px}}
.total{{font-size:24px;font-weight:800;color:#0f9}}a{{color:#0af;font-size:18px}}
.wrap{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;min-width:720px}}
th,td{{padding:12px;border-bottom:1px solid #333;text-align:left}}th{{color:#0af}}
.a{{font-family:monospace;word-break:break-all}}.n{{white-space:nowrap;font-weight:700}}</style></head><body>
<h1>∞ OrahChain Top Wallets</h1>
<p class=warn>⚠️ MAINNET CANDIDATE ONLY — mainnet not launched, no original coins yet. Planned allocation only, vesting 4 years / 1-year cliff label.</p>
<p class=total>88 wallets · Total {d['total_orah']:,.0f} ORAH</p>
<p><a href=/wallet>Wallet</a> · <a href=/explorer>Explorer</a> · <a href=/genesis>Genesis</a> · <a href=/health>Health</a></p>
<div class=wrap><table><thead><tr><th>Rank</th><th>Wallet</th><th>Public address</th><th>Coins planned</th></tr></thead>
<tbody>{trs}</tbody></table></div></body></html>"""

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

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _json(self, obj, code=200):
            body = json.dumps(obj, indent=2).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers(); self.wfile.write(body)
        def _html(self, text):
            body = text.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers(); self.wfile.write(body)
        def do_GET(self):
            p = urlparse(self.path).path.rstrip("/") or "/"
            with node.lock:
                if p == "/":
                    return self._html(HOME_HTML)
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
                                      "/wallet/offline", "/genesis", "/top-wallets", "/api/top-wallets", "/validators", "POST /rpc",
                                      "POST /tx", "POST /demo/transfer"]})
                if p == "/explorer":
                    return self._html(EXPLORER_HTML)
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
                data = json.loads(self.rfile.read(length) or b"{}")
                with node.lock:
                    if self.path == "/rpc":
                        def _submit(tx):
                            h = chain.submit(tx); node.persist(); return h
                        return self._json(handle_rpc(chain, data, _submit))
                    if self.path == "/node/config":
                        if PUBLIC: return self._json({"error": "node config disabled on public testnet"}, 403)
                        cfg = NodeConfig(**{k: v for k, v in data.items()
                                            if k in NodeConfig.__dataclass_fields__})
                        contribution.config = cfg.validate()
                        return self._json(contribution.status())
                    if self.path == "/tx":
                        tx = Tx(**data)
                        h = chain.submit(tx); node.persist()
                        return self._json({"tx": h})
                    if self.path == "/demo/transfer":  # testnet faucet/demo only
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
