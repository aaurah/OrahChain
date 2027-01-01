# OrahChain Phase 2b — go-ethereum Fork Scaffold

**Status: STARTED 2027-01-01 (Parminder: “Do best as good for future”).**
**Testnet only. NOT mainnet, NOT original coins, no coin sale, no keys
generated/stored/committed by this project.**

## Decision (best for future)
Fork **go-ethereum (geth)** as the production EVM client base:
real EVM + OrahDEX contract reuse, MetaMask/Rabby/Trust compatibility
(keccak addresses, EIP-155 signing), devp2p P2P, Pebble/LevelDB
persistence, largest auditor/tooling pool. Python prototype stays the
public demo/testnet until the geth testnet proves itself; it is never
mainnet.

Consensus path, honestly staged:
1. **Testnet v1: Clique PoA** (built into geth) with 7 signer validators,
   2s block period. Simple, proven, lets wallet/explorer/RPC/OrahDEX
   integration proceed now. Clique finality is probabilistic and signers
   are permissioned — acceptable for testnet, **not** the mainnet story.
2. **Mainnet candidate: BFT finality** — evaluate QBFT (Besu-style) or a
   PoS fork (op-geth/Bor lineage) with staking/slashing, chosen with the
   auditor before any mainnet genesis. Do not hand-roll consensus.

## Chain parameters (testnet candidate — finalise before public launch)
| Param | Testnet candidate | Notes |
|---|---|---|
| Chain ID | `777001` | Unregistered prototype value; check chainid.network for collision + register before public testnet; mainnet gets a different, registered ID |
| Native coin | ORAH (name/ticker pending trademark check; $ORA is another project) | No sale, no value, testnet only |
| Decimals | 18 (EVM convention) | Prototype used 8; genesis builder converts exactly |
| Max supply design | 21,000,000 | Enforced by genesis alloc + reward schedule in client params; audit must verify no hidden mint |
| Founder allocation | 6,300,000 (30%) across 88 public addresses | Vesting contract 4yr/1yr cliff enforced on-chain before mainnet; label-only in prototype |
| Block period | 2s Clique (testnet) | Measure, never claim “fastest” |
| Gas limit | 30,000,000 genesis | Tune from load tests |
| Fork blocks | All EVM forks active at genesis (Shanghai/Cancun-era geth) | Pin exact geth release tag in fork repo; record in `geth/UPSTREAM.md` |

Machine-readable params: `geth/config/chain-params.json`.
Genesis template: `geth/config/genesis.template.json` (placeholders only —
no real signer/founder addresses baked in).
Demo genesis builder: `geth/scripts/build_geth_genesis.py` converts the
public demo `genesis/genesis.json` alloc + a public signer list into a
geth Clique genesis; rejects secret-like fields; exact wei conversion.

## Validator testnet plan (7 signers)
- 7 independent operators/machines/regions minimum; no operator >1 signer
  in the public testnet set; Parminder's phone is never a validator.
- Each operator generates their signer key **on their own machine**
  (`geth account new` / Clef), shares only the public signer address +
  enode URL. Keys never in repo/chat/cloud.
- Registry format: `geth/validators/validators.example.json` (public data
  only, secret fields rejected by existing validator tooling).
- Clique signer voting (`clique.propose`) runbook, downtime alerts,
  double-sign = removal vote, key rotation drill, incident/kill-switch
  drill, upgrade governance with timelock — all rehearsed on testnet.
- Bootnodes: 2+ public bootnodes, `geth/config/bootnodes.example.txt`
  (enode URLs are public; fill after operators exist).

## Build instructions
See `geth/README.md`: clone upstream geth at a pinned release tag into a
separate fork repo (do not vendor geth source into this repo), apply the
minimal OrahChain params patch list, `make geth`, init genesis, run
signer + RPC nodes, reproducible/signed releases before public testnet.
This scaffold repo intentionally contains **no geth source and no keys** —
only params, templates, scripts and runbooks. (This machine has no Go
toolchain installed, so no geth binary was built/verified here.)

## Wallet / explorer / RPC compatibility
- RPC: standard `eth_*`/`net_*`/`web3_*` from geth; public endpoint
  rate-limited, archive policy decided before launch, status page.
- Wallet: MetaMask/Rabby/Trust add-network (chain ID, RPC, symbol,
  explorer URL) + OrahChain web wallet EVM signing; mainnet switch stays
  locked until launch; mainnet seed never pasted into a website.
- Explorer: Blockscout (EVM-standard) against geth RPC + indexer;
  address/block/tx, verified contracts, validator/signer list,
  supply/vesting dashboards. Prototype explorer remains until then.
- Faucet: testnet-only, rate-limited, no value, anti-abuse caps.

## Security / audit / legal gates (all must pass before mainnet)
1. Pinned upstream + minimal, reviewed params diff; reproducible builds,
   signed releases, dependency CVE process.
2. Independent security audit of fork diff + genesis/vesting/multisig
   contracts; public bug bounty; incident + kill-switch drills evidenced.
3. ≥7 independent validators live on public testnet with uptime record;
   mainnet set materially larger, no operator >1/3.
4. Fresh offline/hardware public addresses for all allocations (2 of 88
   founder wallets created, paper+metal); demo Excel/paper/online seeds
   never reused; genesis ceremony dry-run + published checksum.
5. AU legal advice: financial product/DCE/AML, marketing, tax; no sale/
   airdrop/listing without clearance; never promise profit/price.
6. Name/ticker trademark + chain-ID registration checks closed.
7. Tokenomics final + vesting/multisig enforced on-chain, all allocation
   addresses public.
8. Liquidity/OrahDEX listing only after audit + legal; always separate
   from Aura Bank deposits.

## Sequence
2b-1 (this scaffold): params/genesis template/validator plan/build docs.
2b-2: create fork repo from pinned geth tag, params patch, local 7-signer
Clique devnet, wallet/explorer integration tests.
2b-3: public testnet with independent operators, faucet, Blockscout.
Phase 3: BFT/PoS decision with auditor, audit, bug bounty, legal, drills.
Mainnet: only on Parminder's explicit launch tap after every gate passes.
Costs/timeline: quote-only; no invented figures.
