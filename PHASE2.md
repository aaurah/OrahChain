# OrahChain Phase 2 — Production Build Plan + Prototype Hardening

**Status: PHASE 2 STARTED 2027-01-01. Testnet only. NOT mainnet, NOT
original coins, no coin sale, no keys generated/stored by this project.**
Parminder has created 2 offline wallets (public addresses shown, seeds on
paper + metal, hidden) — those public addresses can join a future genesis
candidate list; seeds never leave his paper/metal.

## What Phase 2 built in this repo (prototype hardening)
1. **Validator registry** (`orahchain/validators.py`,
   `config/validators.example.json`, `scripts/validate_validators.py`):
   public data only, secret-like fields rejected, ≥7 independent
   operators, unique addresses/operators, commission cap 20%, no single
   validator >1/3 stake (BFT safety), quorum calculation. Live demo
   endpoint `GET /validators` honestly labels 4 demo validators, one
   operator, NOT independent.
2. **P2P gossip rules** (`orahchain/p2p.py`): signed announcements
   (tx/block/vote/peer), size cap, secret-field rejection, replay dedup,
   peer scoring + ban. In-memory rules prototype — production transport
   comes from the production client (below), not hand-rolled sockets.
3. **Persistence hardening** (`orahchain/store.py` v2): SHA-256 checksum
   over canonical state, fail-closed on tamper/corruption, one-generation
   backup `state.json.bak`, negative-balance / supply sanity checks,
   v1 snapshots still loadable.
4. **Genesis builder from public addresses only**
   (`scripts/build_genesis.py`): `--demo`, `addresses.json`,
   `--network`, `--out-dir`, `--verify`; secret-like input fields
   rejected; exact 88-way split re-derived on verify (file amounts never
   trusted); publishable `checksum_sha256` over canonical genesis.
5. **JSON-RPC 2.0 compatibility** (`POST /rpc`, `orahchain/rpc.py`):
   `eth_chainId`, `net_version`, `web3_clientVersion`, `eth_blockNumber`,
   `eth_getBalance`, `eth_getTransactionCount`, `eth_getBlockByNumber`,
   `eth_getTransactionByHash`, `orah_health`, `orah_submitSignedTx`
   (prototype signed-tx format). Security headers on JSON/HTML.
   **Honest limit:** prototype addresses are sha256(pubkey) truncated and
   signing is canonical-JSON RFC6979 — not Ethereum keccak/EIP-155, so
   MetaMask/Rabby/Trust cannot sign yet. That is a production-client
   feature, not a config switch.
6. Tests: `tests/test_phase2.py` (validators, gossip, store checksum/
   backup/tamper, genesis verify/secret rejection, RPC read/submit/errors).

## Production client decision (recommendation, Parminder tap to confirm)
| Option | Pros | Cons | Verdict |
|---|---|---|---|
| **Fork go-ethereum (geth)** | Real EVM, OrahDEX contracts reuse, MetaMask/Rabby/Trust compatible, devp2p P2P, LevelDB/Pebble persistence, huge tooling/auditor pool | Go expertise, Clique/QBFT-style PoA/PoS choice needed, upstream merge burden | **Recommended** |
| Cosmos SDK | BFT (CometBFT), IBC, staking/slashing built in | Not EVM-native (Ethermint adds complexity), wallet tooling weaker | Strong second |
| Substrate | Flexible runtime, Polkadot ecosystem | Rust learning curve, smaller AU auditor pool | Later |
| Keep Python prototype | Already built | No real P2P/DB/EVM, slow ECDSA, GIL — **never mainnet** | Testnet demo only |

Production parameters to finalise before code: chain ID (register, avoid
collision; prototype 777001 is unregistered), native coin name/ticker
(trademark check — $ORA is another project), decimals (8 prototype vs
18 EVM convention), block time measured not claimed, gas/fee model,
supply schedule enforcement in client, validator selection/staking/
slashing, upgrade governance, state pruning/archive policy.

## Validator set + operations (Phase 2 testnet → mainnet candidate)
- ≥7 independent testnet validators first (separate machines, operators,
  regions); mainnet candidate needs materially more + no operator >1/3.
- Validator signing keys: hardware/KMS per operator, never in repo/chat/
  cloud drive; double-sign protection; key rotation runbook.
- Public registry (this repo format), commission caps, downtime/slashing
  rules tested on testnet before mainnet, monitoring/alerts, incident
  runbook + kill-switch/pause drill, upgrade governance with timelock.
- Wallet-as-node stays opt-in Light contribution; phones are not
  validator security.

## P2P + persistence (production)
- Transport/discovery/sync from production client (devp2p or libp2p),
  encrypted peer connections, peer scoring/banning (rules prototyped in
  `p2p.py`), tx/block gossip with dedup + size/rate limits, snap/state
  sync for new nodes, archive vs pruned node policy.
- DB: client-native (Pebble/LevelDB) with backups, snapshot/restore
  drill, corrupt-state fail-closed (prototype store v2 models this),
  reproducible builds + signed releases.

## Genesis from public addresses only
1. Parminder creates fresh offline/hardware wallets (2 done, paper+metal;
   continue to agreed count — 88 founder wallets is the current plan).
2. Only **public addresses** are shared; builder validates exactly 88
   unique, exact 6,300,000 ORAH split, checksum published.
3. Dry-run genesis ceremony on testnet candidate; vesting contract
   (4yr/1yr cliff) enforced on-chain, multisig treasury, all allocation
   addresses public. Demo Excel/paper/online seeds never reused.
4. Mainnet genesis only after every gate below + explicit launch tap.

## Explorer / wallet / RPC compatibility
- Explorer: production client RPC + indexer, address/block/tx search,
  validator list, verified contracts, supply/vesting dashboards.
- Wallet: EVM-compatible signing (MetaMask/Rabby/Trust + OrahChain web
  wallet), mainnet/testnet switch stays locked until launch, passkey/PIN
  local lock kept, seed never pasted into website for mainnet.
- RPC: public rate-limited endpoint + own-node option, archive access
  policy, status page.

## Mainnet NO-GO blockers (unchanged until evidence closes each)
1. Production client not built/audited (Python prototype never mainnet).
2. No independent validators yet (demo = 4, one operator).
3. Fresh offline/hardware public addresses incomplete (2 of planned 88).
4. No security audit / bug bounty / incident drill evidence.
5. No AU legal advice (financial product, DCE/AML, marketing, tax);
   no sale/airdrop/listing approval; never promise profit/price.
6. Name/ticker/trademark + chain-ID registration checks pending.
7. Tokenomics/vesting not final; vesting not contract-enforced.
8. Explorer/indexer, monitoring, upgrade governance incomplete.
9. Liquidity/OrahDEX listing only after audit + legal; separate from
   Aura Bank deposits always.

## Sequence
Phase 2a (this build): hardening above + public testnet continues.
Phase 2b: Parminder confirms production client (geth fork recommended) →
scaffold fork, chain params, genesis candidate from public addresses,
7-validator testnet, explorer/indexer, wallet EVM signing.
Phase 3: audit + bug bounty + legal + drills → mainnet candidate.
Mainnet: only on Parminder's explicit launch tap after all gates pass.
Costs/timeline: quote-only until client/validator/audit scope is chosen;
no invented figures.
