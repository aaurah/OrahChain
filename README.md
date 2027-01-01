# OrahChain — Hybrid Blockchain Prototype (ETH + BTC + SOL)

**Prototype only. Local testnet. No mainnet, no coin sale, no real value,
not audited, no "fastest in the world" claim.** Speed numbers below are
measured locally on one machine with a single-process Python prototype;
real chains run distributed consensus over a network with audited clients.

## Hybrid design
| From | Taken |
|---|---|
| Ethereum | Account model, smart contracts (storage + method calls), fees to proposer, revert-keeps-fee, secp256k1 wallets/signatures |
| Bitcoin | Fixed supply cap **21,000,000 ORAH**, block reward 50 ORAH halving every 210,000 blocks, 8 decimals, coinbase is the only issuance |
| Solana | Parallel transaction execution by account-conflict graph, PoS/BFT validator finality (≥2/3 stake votes), 400ms target block time (config) |

Contracts in prototype are built-in templates (`counter`, ERC-20-like
`token`, time-lock `vault`) — no arbitrary code execution. A real chain
needs a real EVM (fork go-ethereum) or Cosmos SDK / Substrate.

## Run
```bash
cd ~/workspace/projects/orahchain
python3 -m orahchain.cli demo          # transfer + token contract demo
python3 -m orahchain.cli serve 8546    # RPC/explorer http://127.0.0.1:8546/
python3 -m orahchain.cli bench         # local TPS benchmark
python3 -m unittest discover -s tests -v
```
RPC: `GET /` `/explorer` `/api/explorer` `/api/address/<address>` `/api/tx/<hash>` `/chain` `/block/<height>` `/balance/<address>` `/genesis` `/validators`, `POST /rpc` (JSON-RPC 2.0 read methods + `orah_submitSignedTx`; prototype signing, not MetaMask-compatible yet - see PHASE2.md)
`/wallet` (web wallet, below),
`POST /tx` (signed tx JSON), `POST /demo/transfer`
`{"from":"alice","to":"bob","amount_orah":5}` (testnet demo wallets only,
deterministic seeds — never use for real funds).

Offline wallet: **https://chain.orahdex.site/wallet/offline** — save the
page first, airplane mode ON, reopen saved page, then create or import
**one wallet** locally (12 words + public address). Write the seed on
paper/metal, share the **public address only**, never photo/share the
seed. The bulk 86-wallet create/PDF option was removed after the 86
wallets were created. No seed/private-key Excel for mainnet/original
coins — a seed Excel is demo/testnet only. The offline page makes no
network calls (`connect-src 'none'`).


## Explorer (WhatsOnChain-inspired layout, original Aura branding)
Homepage `/` and `/explorer`: search block height / transaction hash / 0x
address, latest-block cards, **Testnet Summary** with live truthful stats
(height, mempool, total txs, finality, issued/max supply, founder wallets;
exchange rate shown as —, no price/hashrate/difficulty invented), latest
blocks list, API section and FAQ. Menu drawer: APIs / Blocks / Tag Stats / Tools /
Settings / Search / Wallet / Top Wallets + Network selector (Testnet LIVE;
Mainnet — not launched, selecting it stays on testnet). `/blocks` latest
blocks, `/tools` wallet/offline/search/top-wallets/genesis + unit converter
+ address-format check, `/settings` display-only. `/api-docs` (also `/apis`,
`/plans`): Blockchain Data / Record Anchor (preview, not live) / Broadcaster
APIs, plan tiers are **preview only — no payment, no card, no keys taken**,
live testnet endpoints listed. `/signin`: **preview UI only — accounts not
live, no email/password collected, no fake auth**; wallet is local/no-account.
`/tag-stats` (API `/api/tag-stats`): original OrahChain Tag Stats with
24H/1W/1M/3M/1Y/3Y/All ranges, Tx/Volume/Fees chart, category + tag donuts and
leaderboard. Tags are truthful: one per **confirmed** tx, built-in
Faucet/Wallet Transfer/Smart Contract from tx type; `app:…` tags declared in
tx data are shown **unverified self-declared**; genesis allocations and
mempool txs are excluded. **Tag My App is browser preview only** — not
submitted, registered or verified, no account/payment.
`/admin`: **private owner-only, read-only** stats/validators/faucet/alerts
panel (no seeds/private keys, no chain-changing controls). It stays locked
until the server environment contains
`ORAHCHAIN_ADMIN_TOKEN_SHA256=<sha256-hash-of-a-long-random-token>`; keep the
token in a password manager, never in chat/GitHub, never reuse a wallet
seed/key. Login sets an 8-hour HttpOnly/Secure/SameSite=Strict session;
unauthenticated requests see no stats.

## Web wallet (non-custodial, testnet only)
Premium AMOLED UI: sticky glass header, hero balance/address/actions first,
create/import next, lock + guided friend flow collapsed to reduce clutter;
homepage and Top Wallets use matching glass cards/stats and mobile card rows.
All wallet functions and testnet/mainnet safety warnings remain.
Public testnet: **https://chain.orahdex.site/wallet** (Termux supervised service `orahchain`, Cloudflare Tunnel; **persistent testnet** — genesis loads the 88 demo Founder balances as spendable testnet coins and state survives restart via atomic `data/state.json`, override with `ORAHCHAIN_STATE`; explorer at https://chain.orahdex.site/explorer, top wallets (88 mainnet-candidate public addresses, planned 6,300,000 ORAH, mainnet not launched) at https://chain.orahdex.site/top-wallets). Locally run the server, open **http://127.0.0.1:8546/wallet** — or open
`wallet/index.html` directly. Easy 4 steps like the explainer video:
**1 Create My Wallet → 2 Get free 100 testnet coins → 3 Save 12 words
(mandatory confirm) → 4 Send 1 coin to Friend Wallet** (create Friend
Wallet in-wizard with its own 12 words, mandatory save confirm,
address/amount prefilled, success shows both balances; My/Friend
multi-wallet switcher with balances after). Wallet also lists all
88 founder **public addresses** (label/amount/copy/check-balance/
Send-to-this-address prefill); 88 private keys/seeds are never shown
in UI/chat/repo — only the user's own My/Friend 12 words appear once
in their browser. Creating a wallet generates a standard **BIP39 12-word
seed phrase** locally in the browser (English wordlist + checksum);
Step 4 shows it **one time** — write it on paper offline, never photo
or share it, tick the saved checkbox and it hides. Restore via
Settings/Advanced → Import seed phrase. Derivation (documented,
testnet prototype only, not BIP32): seed = PBKDF2-HMAC-SHA512(mnemonic,
"mnemonic", 2048, 64 bytes) per BIP39; private key = first 32 seed
bytes mod (N-1) + 1. The private key is derived inside the browser —
users never need to see/copy it. Send screen explains friend address
(friend creates wallet → Copy my address → sends address to you →
paste it), with Copy/Share address buttons and a labelled demo friend
address button for practice. Also: demo faucet (public: max 100 ORAH,
60s rate-limit per IP/address), send signed locally (secp256k1, same
signing as `core.py`, no external CDN/dependencies), encrypted backup
export/import (PBKDF2 + AES-GCM). **Seed phrase and private key never
leave the browser / are never sent to a server.** Testnet only, no
real funds, not audited; backup is your responsibility — lose the
12 words, lose the (testnet) coins. Never reuse this seed/key for
real money.

## Tokenomics (plan — Parminder holds a large part, done safely)
Founder holding a large share is normal early, but **>50% unlocked in one
wallet kills trust, exchange listings and price** (one sell crashes it,
everyone assumes rug). Large but locked/vested + public is the safe way:

| Allocation | % of 21M | Lock / vesting |
|---|---:|---|
| Founder (Parminder) | 30% = 6,300,000 ORAH | Split across **88 labelled Founder/Treasury wallets** (~71,590.90909091 ORAH each), locked, 4-year vest, 1-year cliff, all 88 public addresses published |
| Treasury / ecosystem | 20% | Multisig, public, governance-approved spends only |
| Community + airdrop + quests | 20% | Testnet users, no purchase needed |
| Liquidity (DEX pools) | 10% | Locked LP, public |
| Validators / mining rewards | 15% | Earned via block rewards over time (halving) |
| Marketing / partnerships | 5% | Public wallet, monthly report |

88-wallet circulation: `genesis/circulation.csv` + `genesis/genesis.json`
list all 88 labelled Founder/Treasury wallets and amounts (total sums
exactly to 6,300,000 ORAH). Current file is **TESTNET DEMO** addresses
(keys known/public — never mainnet, no real value). Mainnet genesis
requires Parminder's own 88 **public** addresses generated offline/on
hardware; only public addresses are ever shared — private keys/seeds are
never generated, stored or committed by this project. Build from public
addresses: `python3 scripts/build_genesis.py addresses.json` (validates
exactly 88 unique addresses, exact split, rejects secret-like fields,
`--verify` re-derives amounts and checks checksum). Transparent and labelled —
not hidden wallets.

Rules: every allocation address public from genesis, no hidden mint
(code cap enforces 21M), vesting contract on-chain, founder sells only
after cliff and disclosed. Get Australian legal advice before any sale,
airdrop marketing or listing — financial product / DCE / AML rules apply.
Never promise profit, price or returns.

## Viral launch plan (no fake engagement, no profit promises)
1. **Testnet first**: public faucet, explorer, "send your first ORAH" quest.
2. **Content everywhere**: Instagram @aaurahgroup, Facebook Pages, Zora
   artwork drops, X, Telegram, Discord — daily build-in-public posts,
   400ms block demos, panther/tiger/dragon mascot art (existing rotation).
3. **Quests**: testnet transfer, deploy a token, run a validator node,
   bug bounty — rewards from community allocation, leaderboard public.
4. **Proof over hype**: publish benchmark method + numbers honestly,
   open-source repo, audit before mainnet, validator map.
5. **OrahDEX tie-in**: ORAH gas + fee discounts on OrahDEX once audited;
   keep separate from Aura Bank deposits.
6. No bought followers/likes, no guaranteed-return posts, no fake volume.

## Wallet app = node (user-controlled, OFF by default)
Installing the wallet can optionally contribute device processing, RAM
and storage to the network — **only if the user turns it on**, with a
custom OFF option always available:

| Mode | Does | Hard ceilings |
|---|---|---|
| **Off** (default) | Wallet only, zero contribution | 0% CPU / 0 MB / 0 GB |
| **Light** | Relay txs, verify headers | ≤10% CPU, ≤256 MB RAM, ≤2 GB storage |
| **Full** | Validate blocks, store chain, relay | ≤50% CPU, ≤2 GB RAM, ≤100 GB storage |

User controls (implemented in `orahchain/node.py`, tested):
CPU % cap, RAM MB cap, storage GB cap, battery floor (auto-pause below),
WiFi-only, charging-only, pause/resume/off anytime — off always wins.
Contribution accounting + simulated testnet rewards (Light 0.1, Full
1.0 ORAH/hour at full utilisation of caps — prototype accounting only,
not real coins/money; real rewards need validator economics + legal check).

Privacy/safety: node contribution must never expose keys/seed, wallet
balances beyond public chain data, files, or location; contribution is
public chain data only, sandboxed, and stops instantly on off/pause.
Mobile limits: phones thermal-throttle, OS kills background apps
(Android/iOS), battery/data cost real — Light mode is the realistic
phone mode; Full belongs on plugged-in devices/PCs. Never market
"earn while you sleep" profit promises.

## CI / devnet (no workflow permission needed locally)
`bash scripts/ci_local.sh` mirrors CI locally: 67 unit tests, genesis
verify (demo + 88 mainnet-candidate public addresses), geth genesis
conversion (88 allocs, exactly 6,300,000 ORAH, chainId 777001), syntax,
CI template parse, secret scan — no network/secrets/spend. GitHub Actions
templates + activation steps (workflow-permission blocker): `geth/ci/README.md`.
Local 7-signer Clique devnet: `geth/devnet/README.md` (needs geth built
from the fork on an operator machine; node1-only is not a 7-signer test).

## Phase 2 (started 2027-01-01)
Production plan + prototype hardening: `PHASE2.md` - validator registry
validation (>=7 independent, public data only), P2P gossip rules prototype,
persistence v2 (checksum + backup, fail-closed), genesis builder from
public addresses only with publishable checksum + `--verify`, JSON-RPC 2.0
compatibility layer. Production client recommendation: fork go-ethereum.
Still testnet only; mainnet NO-GO blockers listed in PHASE2.md.

## Phase 2b (started 2027-01-01)
go-ethereum fork scaffold: `PHASE2B.md` + `geth/` (chain params, Clique
genesis template + builder from public addresses only, 7-signer validator
plan, build instructions, wallet/explorer/RPC compatibility, audit/legal
gates). Testnet only; no geth source/keys in this repo.

## Limits of this prototype
- Single process, persistent testnet state, gossip rules only (no real P2P transport)
- Pure-Python ECDSA (slow signing; benchmark shows it)
- Validators are local demo wallets; no slashing, no real BFT networking
- Contract templates only, not EVM bytecode
- Parallel execution is thread-based; Python GIL limits true parallelism

## Next steps to a real chain
Safe original mainnet plan (phases/gates, security ceremony, multisig/
vesting, validators, audit, AU legal, genesis, liquidity, costs/timeline,
kill/no-go criteria): `~/workspace/your_files/OrahChain-safe-mainnet-plan.md`
(+ PDF). Plan only — no mainnet launch, no coin sale, no keys generated/
stored. Demo/testnet Excel keys can never become mainnet keys.
1. Phase 0: name/ticker trademark, final tokenomics, AU legal first check.
2. Pick base: fork go-ethereum (EVM, reuse OrahDEX contracts) — recommended;
   or Cosmos SDK (BFT + IBC) / Substrate. Persistence/P2P, reproducible builds.
3. Fresh 88 offline/hardware wallets, public addresses only, multisig +
   vesting, genesis ceremony dry-run.
4. Public testnet, independent validators, explorer/wallet, measured results.
5. Security audit + bug bounty + incident/kill-switch drill; legal clearance.
6. Mainnet only after every gate passes and Parminder gives explicit launch tap.
