# OrahChain Phase 1 — Testnet Genesis Launch Pack

**Status: TESTNET GENESIS PREP STARTED. NOT mainnet. NOT original coins. No sale.**

Date checked: 2027-01-01 AEDT

## Verified genesis
- Network: `testnet-demo`
- Founder/Treasury demo wallets: **88 unique addresses**
- Founder allocation: **6,300,000 ORAH = 30% of 21,000,000 max supply**
- Per wallet: about **71,590.90909091 ORAH**
- Exact base-unit total: **630,000,000,000,000** (8 decimals)
- Vesting label: 4 years, 1-year cliff, linear after cliff (testnet label; not yet enforced by a vesting contract)
- Genesis SHA-256: `28e8053ce9f29221df87dcd51aed1479e9d003a5e11515b72abf560c2a9ed487`
- No seed/private-key/password fields in genesis.json
- Validation file: `genesis/launch-validation.json` in the OrahChain project
- Tests: 32/32 at Phase 1; Phase 2 adds tests/test_phase2.py (see PHASE2.md)

## Proposed total allocation (not final mainnet decision)
| Bucket | % | ORAH |
|---|---:|---:|
| Founder 88 wallets | 30 | 6,300,000 |
| Treasury multisig | 20 | 4,200,000 |
| Community/airdrop | 20 | 4,200,000 |
| Liquidity locked | 10 | 2,100,000 |
| Validators | 15 | 3,150,000 |
| Marketing | 5 | 1,050,000 |
| **Total** | **100** | **21,000,000** |

Only the founder 88 testnet-demo allocation exists in genesis.json today. Other buckets are proposed, not allocated to addresses yet.

## Chain parameters (prototype)
- Chain ID: 777001
- Decimals: 8
- Max supply: 21,000,000 ORAH
- Initial block reward: 50 ORAH
- Halving: every 210,000 blocks
- Target block time: 400ms configuration only, not a fastest-chain claim
- Finality: prototype BFT votes, at least 2/3 stake
- Live demo validators: 4, all controlled by the prototype service (not independent)

## Live testnet status
- Wallet: https://chain.orahdex.site/wallet — HTTP 200
- Genesis endpoint: https://chain.orahdex.site/genesis — HTTP 200, serves the 88 allocations
- Health: https://chain.orahdex.site/health — HTTP 200
- Chain: https://chain.orahdex.site/chain — HTTP 200
- Faucet: in wallet, 100 testnet ORAH, rate-limited
- Explorer: basic `/chain` and `/block/<height>` endpoints only; no full explorer UI yet

Update 2027-01-01: live chain now loads the 88 demo Founder allocations at genesis as spendable testnet balances (plus faucet/validator demo allocations), persists atomically across restart, and explorer shows live balances/blocks/txs. Still testnet demo only; vesting label not contract-enforced.

## Validator plan
1. Phase 1: 4 demo validators, one operator, testnet only.
2. Phase 2: at least 7 independent testnet validators, separate machines/keys, public validator list, slashing/downtime rules tested.
3. Phase 3: mainnet candidate only with independent operators, hardware-backed validator keys, monitoring, incident runbook, upgrade governance.
4. Wallet-as-node remains opt-in with CPU/RAM/storage caps and Off switch; phone nodes are light contributors, not mainnet validator security by themselves.

## Launch checklist / go-no-go
### Testnet genesis GO criteria
- [x] 88 unique demo addresses validated
- [x] Exact 6.3M total validated
- [x] Genesis endpoint live
- [x] Wallet + faucet live
- [x] Tests pass
- [x] Load genesis allocations into persistent chain state (88 spendable demo balances)
- [x] Persistence across restart (atomic `data/state.json`, fail-closed on corrupt state)
- [x] Explorer UI (`/explorer` + `/api/explorer` + address/tx views)
- [ ] Independent testnet validators
- [ ] Public testnet reset policy + faucet abuse limits documented

### Mainnet NO-GO blockers (exact)
1. Current 88 demo keys/Excel/paper seeds were generated online — never reuse for mainnet.
2. Fresh mainnet public addresses: **88/88 supplied** 2027-01-01 in `genesis/mainnet-candidate-addresses.json` (public only; wallets 1–2 copied from phone pictures, seed hidden paper+metal; wallets 3–88 from Parminder's uploaded public-address list, verified labels 3–88 sequential, format/unique/no seed or private-key text). Exact candidate allocation in `genesis/mainnet-candidate/genesis.json` + `circulation.csv`: **6,300,000 ORAH exactly** (8-decimal prototype base units 630,000,000,000,000; first 80 wallets 71,590.90909091, last 8 wallets 71,590.90909090). Addresses SHA-256 `a5c7859eab05920b25ed90b5124ff3e959f799ecaea96a6b1b3554743ed5737c`; genesis checksum `a017f348a8a20ee58db968fb4bbc6ed2bc6828f4f6f5e2b10b1b2b0ada7da7c5`. Candidate only — no mainnet launch/original coins yet. Still required: Parminder confirms wallets 1–2 character-for-character (lowercase = no EIP-55 checksum) and 3–88 labels match his offline PDF/paper, and confirms fresh-offline generation/safe seed storage (not independently verifiable from public list).
3. Prototype is in-memory Python; no production P2P, persistence, or battle-tested client (geth/Cosmos/Substrate decision pending).
4. No independent validators.
5. No security audit / bug bounty.
6. No AU legal advice; no coin sale/airdrop/listing approval.
7. Name/ticker/trademark final check pending; $ORA is another project.
8. Tokenomics/allocation/vesting not final; vesting not contract-enforced.
9. ~~GitHub repo not visible~~ RESOLVED 2027-01-01: https://github.com/aaurah/OrahChain synced.
10. Explorer, monitoring, incident/kill-switch, upgrade governance incomplete.

## Next step
Phase 2 started 2027-01-01 (PHASE2.md): validator registry, gossip rules, persistence v2, genesis checksum/verify, JSON-RPC. Next: Parminder confirms production client (geth fork recommended), independent testnet validators, public reset/faucet-abuse policy. Still testnet/demo only; mainnet NO-GO blockers above unchanged except GitHub.
