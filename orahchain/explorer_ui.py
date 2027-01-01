"""OrahChain explorer UI (original Aura branding, WhatsOnChain-inspired layout).

Truthful testnet only: every stat comes from the live prototype chain passed
in; no price, hashrate or difficulty is invented (PoS/BFT prototype, no
market). API plans and sign-in are preview UI only - no payment, no auth,
no password/email collection.
"""
import html, time
from .core import COIN, MAX_SUPPLY, TARGET_BLOCK_MS, CHAIN_ID

CSS = """
*{box-sizing:border-box}html,body{overflow-x:hidden}html{-webkit-text-size-adjust:100%;text-size-adjust:100%}
body{margin:0;min-height:100vh;background:#050b14;color:#f4f8ff;
font-family:Inter,system-ui,-apple-system,sans-serif}
body::before{content:"";position:fixed;inset:0;z-index:-1;
background:radial-gradient(760px 480px at 8% -6%,rgba(0,229,255,.20),transparent 62%),
radial-gradient(680px 540px at 96% 2%,rgba(139,92,255,.20),transparent 64%),
radial-gradient(560px 520px at 50% 112%,rgba(0,255,163,.10),transparent 65%),#050b14}
a{color:#6ee7ff}.wrap{max-width:980px;margin:0 auto;padding:18px 16px 64px}
header{position:sticky;top:0;z-index:20;display:flex;justify-content:space-between;align-items:center;
gap:8px;padding:10px 12px;flex-wrap:nowrap;background:rgba(4,10,18,.88);backdrop-filter:blur(18px);
border-bottom:1px solid rgba(130,220,255,.16)}
.logo{font-size:21px;white-space:nowrap;display:flex;align-items:center;gap:6px;min-width:0;font-weight:950;letter-spacing:-.03em;color:#fff;text-decoration:none}
.logo .inf{color:#00ffa3}.net{font-size:12px;font-weight:900;color:#00ffa3;border:1px solid rgba(0,255,163,.4);
padding:4px 8px;border-radius:999px;white-space:nowrap}
.hbtns{display:flex;gap:7px;align-items:center;flex:0 0 auto}
.signin{color:#00131f;background:linear-gradient(92deg,#00e5ff,#00ffa3);font-weight:900;
text-decoration:none;padding:9px 13px;border-radius:999px;white-space:nowrap;font-size:15px;line-height:1}
.burger{background:rgba(255,255,255,.07);color:#fff;border:1px solid rgba(130,220,255,.25);
font-size:19px;width:40px;height:40px;flex:0 0 auto;border-radius:14px;cursor:pointer}
#drawer{display:none;background:rgba(6,14,24,.97);border-bottom:1px solid rgba(130,220,255,.18);
padding:8px 18px 20px}#drawer.open{display:block}
#drawer a{display:flex;justify-content:space-between;color:#fff;text-decoration:none;font-size:21px;
font-weight:800;padding:16px 2px;border-bottom:1px solid rgba(255,255,255,.08)}
#drawer .badge{font-size:11px;color:#00131f;background:#8affd1;border-radius:999px;padding:3px 9px;font-weight:950}
.netrow{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:16px}
.netrow label{color:#93a7bd;font-size:13px;font-weight:800}
.netrow select{width:100%;margin-top:7px;padding:13px;border-radius:13px;background:#0b1624;color:#fff;
border:1px solid rgba(130,220,255,.25);font-size:16px}
h1{font-size:clamp(38px,9vw,62px);letter-spacing:-.05em;line-height:1.02;text-align:center;margin:36px 0 18px}
h1 .accent{background:linear-gradient(92deg,#6ee7ff,#00ffa3);-webkit-background-clip:text;background-clip:text;color:transparent}
h2{font-size:clamp(27px,6vw,38px);letter-spacing:-.035em;margin:42px 0 8px}
h2 .accent{color:#6ee7ff}.sub{color:#a9b6c8;font-size:17px;line-height:1.5}
.center{text-align:center}.warn{background:linear-gradient(135deg,rgba(255,170,0,.17),rgba(255,92,0,.06));
border:1px solid rgba(255,196,107,.42);color:#ffe0a3;padding:14px 17px;border-radius:18px;
font-weight:750;margin:18px 0;text-align:center}
.search{display:flex;gap:0;max-width:760px;margin:22px auto 6px;background:#0b1624;
border:1px solid rgba(130,220,255,.28);border-radius:18px;overflow:hidden}
.search input{flex:1;min-width:0;background:transparent;border:0;color:#fff;font-size:18px;padding:19px}
.search button{border:0;cursor:pointer;font-size:22px;padding:0 26px;color:#00131f;font-weight:950;
background:linear-gradient(135deg,#ffb347,#ff7a59)}
.blockcards{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:26px 0 4px}
.bcard{position:relative;padding:17px;border-radius:19px;background:rgba(255,255,255,.05);
border:1px solid rgba(130,220,255,.2);color:#fff;text-decoration:none}
.bcard.latest{border-color:rgba(255,179,71,.75);box-shadow:0 0 0 1px rgba(255,179,71,.35),0 16px 40px rgba(0,0,0,.4)}
.bcard .tag{position:absolute;top:-11px;right:14px;background:linear-gradient(92deg,#ffb347,#ff7a59);
color:#241100;font-size:11px;font-weight:950;padding:3px 10px;border-radius:999px}
.bcard b{font-size:21px;color:#6ee7ff}.bcard small{display:block;color:#93a7bd;margin-top:6px;word-break:break-all}
.live{color:#00ffa3;font-size:15px;font-weight:900}.live::before{content:"● "}
.stat{padding:19px 21px;border-radius:21px;background:linear-gradient(155deg,rgba(255,255,255,.07),rgba(255,255,255,.025));
border:1px solid rgba(130,220,255,.16);margin:12px 0}
.stat .k{font-weight:850;font-size:17px}.stat .d{color:#93a7bd;font-size:14px;margin:3px 0 9px}
.stat .v{font-size:31px;font-weight:950;letter-spacing:-.03em}.stat .v small{font-size:16px;color:#a9b6c8}
.fee{display:grid;grid-template-columns:1fr 1fr;gap:0;padding:0;overflow:hidden}
.fee>div{padding:19px 21px}.fee>div:first-child{border-right:1px solid rgba(255,255,255,.1)}
.blockrow{padding:20px 4px;border-bottom:1px solid rgba(255,255,255,.09)}
.blockrow .cols{display:grid;grid-template-columns:1fr 1fr;gap:8px 22px;margin-top:10px}
.blockrow .lab{color:#93a7bd;font-size:13px;font-weight:800;text-transform:uppercase;letter-spacing:.07em}
.blockrow .val{font-size:17px;font-weight:750;word-break:break-all;margin-bottom:8px}
.height{font-size:22px;font-weight:950;color:#6ee7ff;text-decoration:none}
.btn{display:inline-block;padding:15px 24px;border-radius:16px;font-weight:950;text-decoration:none;
color:#00131f;background:linear-gradient(92deg,#9df4ff,#00ffa3);border:0;font-size:17px;cursor:pointer}
.btn.alt{color:#fff;background:rgba(255,255,255,.07);border:1px solid rgba(130,220,255,.25)}
.btn[disabled]{opacity:.45;cursor:not-allowed}
.card{padding:24px;border-radius:25px;background:linear-gradient(155deg,rgba(255,255,255,.075),rgba(255,255,255,.025));
border:1px solid rgba(130,220,255,.18);margin:15px 0}
.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:14px}
.plan{display:flex;justify-content:space-between;gap:14px;align-items:center;padding:19px 21px;
border-radius:20px;background:rgba(255,255,255,.05);border:1px solid rgba(130,220,255,.16);margin:11px 0}
.plan.pop{border-color:rgba(0,255,163,.55)}.price{font-size:25px;font-weight:950;white-space:nowrap}
.price small{font-size:14px;color:#93a7bd}
code,.mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:14px;word-break:break-all}
pre{white-space:pre-wrap;word-break:break-all;background:#081120;border:1px solid rgba(130,220,255,.18);
padding:16px;border-radius:17px;color:#cfeaff}
details{border-bottom:1px solid rgba(255,255,255,.09);padding:17px 2px}
summary{font-size:19px;font-weight:850;cursor:pointer}
.foot{color:#71839a;text-align:center;margin-top:46px;line-height:1.6}
.signcard{max-width:520px;margin:44px auto;padding:34px 28px;border-radius:29px;text-align:center;
background:linear-gradient(160deg,rgba(255,255,255,.09),rgba(255,255,255,.03));
border:1px solid rgba(130,220,255,.22);box-shadow:0 30px 80px rgba(0,0,0,.55)}
.signcard input{width:100%;padding:17px;border-radius:15px;background:#050b14;color:#8fa3ba;
border:1px solid rgba(130,220,255,.25);font-size:17px;margin:8px 0}
.sbtn{width:100%;padding:16px;border-radius:15px;margin:7px 0;font-size:17px;font-weight:900;
background:#0b1624;color:#fff;border:1px solid rgba(130,220,255,.25);cursor:not-allowed;opacity:.65}
.half{display:grid;grid-template-columns:1fr 1fr;gap:11px}
@media(max-width:640px){
body{font-size:15px;line-height:1.45}.wrap{padding:12px 12px 44px}
header{padding:9px 10px;gap:7px}.logo{font-size:19px;gap:5px}.net{font-size:11px;padding:3px 7px}
.signin{font-size:14px;padding:8px 11px;white-space:nowrap}.burger{width:38px;height:38px;font-size:18px;border-radius:11px}
#drawer{padding:4px 14px 16px}#drawer a{font-size:17px;padding:13px 2px}
.netrow{gap:9px}.netrow select{padding:10px;font-size:16px}
h1{font-size:31px;line-height:1.08;letter-spacing:-.035em;margin:20px 0 12px}
h2{font-size:23px;line-height:1.15;margin:28px 0 6px}h3{font-size:17px;margin:4px 0 7px}
.sub{font-size:14.5px;line-height:1.45}.warn{font-size:14px;line-height:1.4;padding:11px 12px;border-radius:15px;margin:12px 0}
.search{margin:14px auto 4px;border-radius:15px}.search input{font-size:16px;padding:13px 12px}
.search button{font-size:18px;padding:0 18px;flex:0 0 auto}
.blockcards{grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:20px 0 2px}
.bcard{padding:11px 9px;border-radius:15px;min-width:0}.bcard b{font-size:16px}
.bcard small{font-size:11px;line-height:1.35;margin-top:4px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;word-break:normal}
.bcard .tag{top:-9px;right:8px;font-size:10px;padding:2px 7px}
.live{font-size:13px}.stat{padding:14px 15px;border-radius:17px;margin:9px 0}
.stat .k{font-size:15px}.stat .d{font-size:12.5px}.stat .v{font-size:24px}.stat .v small{font-size:13px}
.fee{grid-template-columns:1fr 1fr}.fee>div{padding:14px 15px}
.blockrow{padding:15px 2px}.blockrow .cols{gap:6px 14px}.blockrow .lab{font-size:11px}
.blockrow .val{font-size:14.5px;margin-bottom:6px}.height{font-size:18px}
.btn{padding:12px 17px;border-radius:14px;font-size:15px}
.card{padding:16px;border-radius:19px;margin:11px 0}.grid{grid-template-columns:1fr;gap:10px}
.plan{padding:15px;border-radius:17px}.price{font-size:21px}
code,.mono{font-size:12.5px}pre{padding:12px;border-radius:14px;font-size:12.5px}
details{padding:13px 2px}summary{font-size:16px}
.signcard{margin:22px auto;padding:24px 18px;border-radius:22px}
.signcard h1{font-size:27px!important}.signcard input{padding:13px;font-size:16px}
.sbtn{padding:13px;font-size:15px}.foot{font-size:13px;margin-top:32px}
}
@media(max-width:380px){.logo{font-size:17px}.net{display:none}h1{font-size:28px}.search input{padding:12px 10px}}
"""

def _age(ts, now=None):
    s = max(0, int((now or time.time()) - ts))
    if s < 60: return f"{s}s ago"
    if s < 3600: return f"{s//60}m {s%60}s ago"
    if s < 86400: return f"{s//3600}h {(s%3600)//60}m ago"
    return f"{s//86400}d ago"

def layout(title, body):
    return f"""<!doctype html><html lang=en><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>{html.escape(title)} — OrahChain</title><style>{CSS}</style></head><body>
<header><a class=logo href=/><span class=inf>∞</span> OrahChain<span class=net>Testnet</span></a>
<div class=hbtns><a class=signin href=/signin>Sign in</a>
<button class=burger aria-label=Menu onclick="document.getElementById('drawer').classList.toggle('open')">☰</button></div></header>
<nav id=drawer>
<a href=/api-docs>APIs <span class=badge>PREVIEW</span></a>
<a href=/blocks>Blocks <span>›</span></a>
<a href=/tag-stats>Tag Stats <span>›</span></a>
<a href=/tools>Tools <span>›</span></a>
<a href=/settings>Settings <span>ORAH ›</span></a>
<a href=/explorer>Search <span>⌕</span></a>
<a href=/wallet>Wallet <span>›</span></a>
<a href=/top-wallets>Top Wallets (88) <span>›</span></a>
<div class=netrow><div><label>Network</label><select id=netSel onchange="netChange(this)">
<option value=testnet selected>● Testnet LIVE</option>
<option value=mainnet>Mainnet — not launched</option></select></div>
<div><label>Language</label><select disabled><option>English</option></select></div></div>
<p class=sub id=netMsg>Testnet demo coins only — no real value.</p>
</nav>
<main class=wrap>{body}
<p class=foot>∞ OrahChain testnet prototype · demo coins, no real value · mainnet not launched<br>
<a href=/wallet>Wallet</a> · <a href=/explorer>Explorer</a> · <a href=/blocks>Blocks</a> ·
<a href=/tag-stats>Tag Stats</a> · <a href=/top-wallets>Top Wallets</a> ·
<a href=/api-docs>API Docs</a> · <a href=/health>Health</a></p>
</main><script>
function netChange(s){{const m=document.getElementById('netMsg');
 if(s.value==='mainnet'){{m.textContent='Mainnet not launched yet — staying on Testnet. No original coins exist yet.';s.value='testnet';}}
 else m.textContent='Testnet demo coins only — no real value.';}}
</script></body></html>"""

def _block_cards(chain):
    cards = []
    for i, b in enumerate(reversed(chain.blocks[-3:])):
        tag = "<span class=tag>Latest</span>" if i == 0 else ""
        cards.append(f"""<a class="bcard{' latest' if i==0 else ''}" href=/blocks>{tag}
<b>#{b.height}</b><small>{html.escape(b.proposer[:18])}…</small>
<small>{len(b.txs)} tx · {_age(b.timestamp)}</small></a>""")
    return "".join(cards)

def _block_rows(chain, limit=10):
    rows = []
    for b in reversed(chain.blocks[-limit:]):
        when = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(b.timestamp))
        rows.append(f"""<div class=blockrow><a class=height href=/block/{b.height}>{b.height}</a>
<span class=live>{'Finalized' if b.finalized else 'Pending'}</span>
<div class=cols>
<div><div class=lab>Timestamp</div><div class=val>{when}</div>
<div class=lab>Reward</div><div class=val>{b.reward/COIN:,.8f} ORAH</div>
<div class=lab>Total fees</div><div class=val>{b.fees/COIN:,.8f} ORAH</div>
<div class=lab>Hash</div><div class=val mono>{b.hash()[:24]}…</div></div>
<div><div class=lab>Proposer (validator)</div><div class=val mono>{html.escape(b.proposer[:22])}…</div>
<div class=lab>Age</div><div class=val>{_age(b.timestamp)}</div>
<div class=lab>Transactions</div><div class=val>{len(b.txs)}</div>
<div class=lab>Votes</div><div class=val>{len(b.votes)} validator votes</div></div>
</div></div>""")
    return "".join(rows) or "<p class=sub>No blocks yet.</p>"

def explorer_html(chain, founder_live_orah, founder_wallets=88):
    total_txs = sum(len(b.txs) for b in chain.blocks)
    issued = chain.total_issued / COIN
    body = f"""
<h1>Explore the <span class=accent>OrahChain</span> Blockchain</h1>
<p class=warn>TESTNET LIVE — demo coins only, no real value. Mainnet not launched yet.</p>
<form class=search onsubmit="return goSearch(event)">
<input id=q placeholder="Block, transaction, address or tag" autocomplete=off>
<button aria-label=Search>⌕</button></form>
<p class="sub center">Try a block height, a 0x address, or a transaction hash.</p>
<pre id=out style="display:none"></pre>
<div class=blockcards>{_block_cards(chain)}</div>
<h2>Testnet Summary <span class=live style="float:right">Live</span></h2>
<p class=sub>Live statistics from this OrahChain testnet prototype. Nothing here is a price or a promise.</p>
<div class=stat><div class=k>Block height</div><div class=d>Latest block on the testnet</div>
<div class=v>{chain.height:,}</div></div>
<div class=stat><div class=k>Unconfirmed Tx</div><div class=d>Transactions waiting in the mempool</div>
<div class=v>{len(chain.mempool):,} <small>tx</small></div></div>
<div class=stat><div class=k>Total transactions</div><div class=d>Confirmed in blocks since genesis</div>
<div class=v>{total_txs:,} <small>tx</small></div></div>
<div class=stat><div class=k>Finality</div><div class=d>PoS/BFT validator votes (≥2/3 stake) · target block time {TARGET_BLOCK_MS}ms is configuration, blocks are produced when transactions arrive</div>
<div class=v>{'Finalized' if chain.blocks[-1].finalized else 'Pending'} <small>· {len(chain.validators)} demo validators, one operator</small></div></div>
<div class=stat><div class=k>Exchange Rate</div><div class=d>No market, no listing, no price — testnet coins have no value</div>
<div class=v>—</div></div>
<div class=stat><div class=k>Circulating Supply (testnet issued)</div><div class=d>Issued on this testnet, including demo genesis allocations</div>
<div class=v>{issued:,.3f} <small>ORAH</small></div></div>
<div class=stat><div class=k>Max Supply (design cap)</div><div class=d>Fixed cap in code · chain ID {CHAIN_ID} candidate, unregistered</div>
<div class=v>{MAX_SUPPLY/COIN:,.0f} <small>ORAH</small></div></div>
<div class=stat><div class=k>Founder Wallets</div><div class=d>{founder_wallets} demo founder wallets loaded at testnet genesis</div>
<div class=v>{founder_live_orah:,.0f} <small>ORAH testnet</small></div></div>
<div class="stat fee"><div><div class=k>Recommended fee</div>
<div class=d>Prototype fee is set by the sender; wallet default shown</div>
<div class=v>0.00001 <small>ORAH / tx</small></div></div>
<div><div class=k>Mempool</div><div class=d>Waiting transactions right now</div>
<div class=v>{len(chain.mempool):,} <small>tx</small></div>
<p><a class="btn alt" href=/api-docs>APIs</a> <a class="btn alt" href=/tag-stats>Tag Stats</a></p></div></div>
<h2>Dive into the <span class=accent>Latest Blocks</span></h2>
<p class=sub>Explore the details of the most recently produced blocks.</p>
{_block_rows(chain, 10)}
<p class=center><a class=btn href=/blocks>All Blocks</a></p>
<h2>Connect To Our <span class=accent>APIs</span></h2>
<p class=sub>Read OrahChain testnet blocks, transactions and addresses with a simple REST API.
Free on testnet while we build — plans are a preview only, no payment is taken.</p>
<div class=grid>
<div class=card><h3>⬢ Blockchain Data API</h3><p class=sub>Blocks, transactions, address balances and live stats.</p></div>
<div class=card><h3>⚓ Record Anchor API</h3><p class=sub>Preview: prove a record existed at a point in time. Not live yet.</p></div>
<div class=card><h3>◎ Broadcaster API</h3><p class=sub>Broadcast transactions you signed yourself on testnet.</p></div>
<div class=card><h3>⬡ Real-time Data</h3><p class=sub>Poll the live explorer API today; websockets are planned, not live.</p></div>
</div>
<p><a class=btn href=/api-docs>Learn More</a> <a class="btn alt" href=/api-docs>API Docs ↗</a></p>
<h2>Questions</h2>
<details open><summary>What is OrahChain Explorer?</summary>
<p class=sub>It shows every block, transaction and address on the OrahChain testnet,
what is waiting in the mempool, and live network statistics.</p></details>
<details><summary>How do I look up a transaction, address or block?</summary>
<p class=sub>Paste a block height, 0x address or transaction hash into the search box above.</p></details>
<details><summary>Is mainnet live?</summary>
<p class=sub>No. Mainnet is not launched and no original coins exist yet. It needs independent
validators, audit, legal checks and a genesis ceremony first.</p></details>
<details><summary>Does OrahChain have an API?</summary>
<p class=sub>Yes — free testnet REST API. See <a href=/api-docs>API Docs</a>. Paid plans are preview only.</p></details>
<script>
async function show(url){{const o=document.getElementById('out');o.style.display='block';
 o.textContent='Searching…';try{{const r=await fetch(url);const j=await r.json();
 o.textContent=JSON.stringify(j,null,2);}}catch(e){{o.textContent='Search failed — try again.';}}}}
function goSearch(e){{e.preventDefault();const q=document.getElementById('q').value.trim();
 if(/^0x[0-9a-fA-F]{{40}}$/.test(q))show('/api/address/'+q);
 else if(/^[0-9]+$/.test(q))show('/block/'+q);
 else if(/^[0-9a-fA-F]{{64}}$/.test(q))show('/api/tx/'+q);
 else if(/^[a-zA-Z][a-zA-Z0-9._:-]{{1,59}}$/.test(q))
  location.href='/tag-stats?range=all&tag='+encodeURIComponent(q.toLowerCase());
 else{{const o=document.getElementById('out');o.style.display='block';
  o.textContent='Enter a block height, 0x address, transaction hash, or tag.';}}
 return false;}}
</script>"""
    return layout("Explore the OrahChain Blockchain (testnet)", body)

def blocks_html(chain):
    return layout("Blocks", f"""
<h1>Latest <span class=accent>Blocks</span></h1>
<p class=warn>TESTNET LIVE — demo coins only. Height {chain.height}, mempool {len(chain.mempool)} tx.</p>
{_block_rows(chain, 20)}
<p class=center><a class=btn href=/explorer>← Explorer</a></p>""")

def api_docs_html():
    plans = [("Free, always", "$0", "Testnet · fair-use rate limit · no card, no key needed today", False),
             ("Starter", "$10", "Preview only — higher limits when mainnet APIs launch", False),
             ("Boost", "$45", "Preview only", False),
             ("Professional", "$95", "Preview only · popular tier shape", True),
             ("Pro Plus", "$249", "Preview only", False),
             ("Enterprise", "Custom", "Preview only · talk to us later", False)]
    plan_rows = "".join(f"""<div class="plan{' pop' if pop else ''}"><div><b>{n}</b>
{' <span class=badge style="background:#8affd1;color:#00131f;border-radius:999px;padding:3px 9px;font-size:11px;font-weight:950">POPULAR</span>' if pop else ''}
<div class=sub>{d}</div></div><div style="text-align:right"><div class=price>{p} <small>/ month</small></div>
<button class="btn alt" disabled>Preview — no payment</button></div></div>""" for n, p, d, pop in plans)
    return layout("API Docs & Plans (preview)", f"""
<h1>OrahChain <span class=accent>APIs</span></h1>
<p class=warn>PREVIEW — testnet API is free today. No payment, no card, no keys are taken on this page.</p>
<div class=card><div class=kicker style="color:#93a7bd;font-weight:900;letter-spacing:.18em">ADD A PLAN</div>
<h2 style="margin-top:8px">Pick a plan. Keys come later, when mainnet APIs are real.</h2>
<p class=sub>Cancel anytime is the goal — today there is nothing to buy and nothing to cancel.</p>
<div class=card><h3>⬢ Blockchain Data API</h3><p class=sub>Read blockchain data from OrahChain testnet and broadcast transactions you've signed yourself. <b>Live on testnet.</b></p></div>
<div class=card><h3>⚓ Record Anchor API</h3><p class=sub>Prove a record existed at a point in time, without revealing it. <b>Preview — not live yet.</b></p></div>
<div class=card><h3>◎ Broadcaster API</h3><p class=sub>Send signed testnet transactions to the network and track them into a block. <b>Live on testnet via POST /tx.</b></p></div></div>
<h2>Blockchain Data API</h2>
<p class=sub>Free on testnet now. Paid tiers below are a preview of shape only — prices are not an offer.</p>
{plan_rows}
<h2>API Docs</h2>
<div class=card><h3>Live testnet endpoints</h3>
<pre>GET  /health                  chain height, supply, endpoints
GET  /api/explorer            live summary + recent blocks
GET  /api/tag-stats           confirmed tagged tx stats (?range=24h|1w|1m|3m|1y|3y|all)
GET  /api/address/0x…         balance, nonce, transactions
GET  /api/tx/&lt;hash&gt;           transaction lookup
GET  /block/&lt;height&gt;          block by height
GET  /chain                   recent blocks
GET  /genesis                 testnet genesis allocations
GET  /top-wallets             88 mainnet-candidate public addresses
GET  /validators              demo validators (one operator)
POST /rpc                     JSON-RPC 2.0 (prototype, not MetaMask-compatible yet)
POST /tx                      broadcast a transaction you signed yourself
POST /demo/transfer           testnet faucet (max 100 ORAH, rate-limited)</pre>
<p class=sub>Example:</p><pre>curl https://chain.orahdex.site/api/explorer</pre>
<p><a class=btn href=/api/explorer>Try live API</a> <a class="btn alt" href=/health>Health</a></p></div>
<h2>Questions before you buy</h2>
<details><summary>Can I pay for a plan today?</summary><p class=sub>No. Plans are preview only — no payment is taken and no API key is issued yet.</p></details>
<details><summary>Is testnet free?</summary><p class=sub>Yes. The testnet API and faucet are free, with rate limits to stop abuse.</p></details>
<details><summary>What happens when I reach my limit?</summary><p class=sub>Requests are rate-limited (faucet: 60s cooldown). Paid higher limits come with mainnet APIs, later.</p></details>
<details><summary>How do I pay?</summary><p class=sub>You don't — not yet. When plans go live we will say so here first.</p></details>""")

def signin_html():
    return layout("Sign in", """
<div class=signcard><div style="font-size:52px;color:#00ffa3">∞</div>
<h1 style="font-size:38px;margin:10px 0">Sign in to OrahChain</h1>
<p class=sub>Accounts are not live yet. This page is a preview — nothing you type here is sent or stored.</p>
<p class=warn>PREVIEW ONLY — no sign-in, no password or email is collected.</p>
<label style="display:block;text-align:left;font-weight:800">Email address</label>
<input type=email placeholder="Enter your email address" disabled>
<button class=sbtn disabled>Continue → (not live yet)</button>
<p class=sub>— or —</p>
<div class=half><button class=sbtn disabled>GitHub</button>
<button class=sbtn disabled>Google</button></div>
<a class=btn href=/wallet style="display:block;margin-top:10px">👛 Open Wallet (local, no account)</a>
<p class=sub>New to OrahChain? <a href=/wallet>Create a testnet wallet</a> — it lives in your browser, no account needed.</p>
<p class=sub>By continuing you agree to our Terms &amp; Privacy Policy (draft — accounts not live).</p>
</div>""")

def tools_html():
    return layout("Tools", """
<h1>OrahChain <span class=accent>Tools</span></h1>
<p class=warn>TESTNET tools — demo coins only, mainnet not launched.</p>
<div class=grid>
<a class=card href=/wallet style="text-decoration:none;color:#fff"><h3>👛 Wallet</h3><p class=sub>Create/import, get free testnet coins, send to friend.</p></a>
<a class=card href=/wallet/offline style="text-decoration:none;color:#fff"><h3>📴 Offline Wallet</h3><p class=sub>Airplane-mode single wallet create/import.</p></a>
<a class=card href=/explorer style="text-decoration:none;color:#fff"><h3>⌕ Search</h3><p class=sub>Block, transaction or address lookup.</p></a>
<a class=card href=/top-wallets style="text-decoration:none;color:#fff"><h3>🏆 Top Wallets</h3><p class=sub>88 mainnet-candidate public addresses, planned coins.</p></a>
<a class=card href=/genesis style="text-decoration:none;color:#fff"><h3>🌱 Genesis</h3><p class=sub>Testnet genesis allocations and live balances (JSON).</p></a>
<a class=card href=/api-docs style="text-decoration:none;color:#fff"><h3>⬢ API Docs</h3><p class=sub>Free testnet REST API, plans preview.</p></a>
</div>
<div class=card><h3>ORAH unit converter</h3>
<p class=sub>1 ORAH = 100,000,000 base units (8 decimals, prototype).</p>
<input id=amt type=number value=1 min=0 step=any style="width:100%;padding:16px;border-radius:14px;background:#050b14;color:#fff;border:1px solid rgba(130,220,255,.3);font-size:18px"
oninput="document.getElementById('conv').textContent=(Number(this.value||0)*100000000).toLocaleString()+' base units'">
<p class=sub id=conv>100,000,000 base units</p></div>
<div class=card><h3>Address format check</h3>
<p class=sub>Checks shape only (0x + 40 hex) in your browser — it does not prove ownership.</p>
<input id=addr placeholder="0x…" style="width:100%;padding:16px;border-radius:14px;background:#050b14;color:#fff;border:1px solid rgba(130,220,255,.3);font-size:17px"
oninput="document.getElementById('chk').textContent=/^0x[0-9a-fA-F]{40}$/.test(this.value.trim())?'✓ Valid address format':'✗ Not a valid address format'">
<p class=sub id=chk></p></div>""")

def settings_html():
    return layout("Settings", """
<h1><span class=accent>Settings</span></h1>
<p class=warn>Display settings only — nothing here changes the chain or your wallet keys.</p>
<div class=card><h3>Network</h3><p class=sub>● Testnet LIVE — demo coins, no real value.<br>
Mainnet — not launched yet (validators, audit, legal and genesis ceremony first).</p></div>
<div class=card><h3>Currency</h3><p class=sub>ORAH (testnet). No exchange rate — there is no market or listing.</p></div>
<div class=card><h3>Language</h3><p class=sub>English. More languages later.</p></div>
<div class=card><h3>Wallet lock</h3><p class=sub>Password / PIN / passkey lock lives inside the
<a href=/wallet>Wallet</a> on your device. Seeds never leave your browser.</p></div>
<p><a class=btn href=/explorer>← Explorer</a></p>""")
