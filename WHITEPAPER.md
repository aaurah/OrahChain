# OrahChain Whitepaper
## The Living Chain: Where Every Wallet Can Become the Network

**Version 0.1 — Prototype Draft**
**Date: 1 January 2027**
**Founder: Parminder, Aura Group**
**Coin: ORAH · Maximum supply: 21,000,000**

> Prototype only. Local testnet. No mainnet, no coin sale, no real value,
> not audited. Nothing in this paper is a promise of profit, price,
> return, listing, or speed record. Read the Legal Disclaimer (§13).

---

## Abstract

Most blockchains ask ordinary people to be spectators. A small set of
miners or validators runs the network somewhere far away, while everyone
else installs a wallet that only watches.

OrahChain reverses that picture.

OrahChain is a hybrid blockchain design that joins three proven ideas —
Ethereum-style smart contracts, Bitcoin-style fixed supply with halving,
and Solana-style parallel execution with fast BFT finality — and adds one
idea of its own: **the wallet is the node, but only when its owner says
so.** Every installed OrahChain wallet can optionally contribute a
custom, capped slice of its device's processing power, memory, and
storage to the network, in Off, Light, or Full mode, and can switch that
contribution off instantly at any time. Off is the default. Consent is
the consensus layer beneath the consensus layer.

We call this architecture the **Triad Core** wrapped in a **Consent
Mesh**: a hard, scarce, programmable core, carried by a voluntary mesh
of everyday devices.

A working local prototype exists today. It implements signed transfers,
contract templates, parallel execution by account-conflict graph,
validator finality voting, fixed-supply issuance, and the wallet-as-node
controls. Its test suite passes **16/16**, and a local benchmark measured
**131 transactions per second** for parallel execution plus finality on a
single machine. That is an honest prototype number, not a world record,
and this paper will never claim otherwise. The road from prototype to a
real, audited, distributed chain is laid out plainly in §11.

OrahChain is built to serve a living ecosystem that already exists:
**OrahDEX**, a decentralised wallet-to-wallet exchange; **Aura** digital
art and media; and, in the future and strictly separated, the planned
Aura Bank of the People. ORAH is designed as gas and fee utility inside
that ecosystem — never as a claim on bank deposits, never as a promise.

```
                    ┌─────────────────────────────────┐
                    │           ORAHCHAIN             │
                    │        The Living Chain         │
                    └─────────────────────────────────┘
              ┌──────────────┬──────────────┬──────────────┐
              │  ETHEREUM    │   BITCOIN    │   SOLANA     │
              │  Contracts   │  21M cap +   │  Parallel +  │
              │  Accounts    │  Halving     │  BFT finality│
              └──────────────┴──────────────┴──────────────┘
              ┌─────────────────────────────────────────────┐
              │   CONSENT MESH — Wallet-as-Node             │
              │   Off (default) · Light · Full              │
              │   Custom CPU / RAM / Storage caps           │
              └─────────────────────────────────────────────┘
              ┌──────────────┬──────────────┬──────────────┐
              │   OrahDEX    │  Aura Art &  │  Aura Bank*  │
              │   Exchange   │    Media     │  *separate   │
              └──────────────┴──────────────┴──────────────┘
```

---

## 1. The Problem: Spectator Chains

Three frustrations repeat across every generation of blockchain:

1. **Scarcity without programmability.** Bitcoin proved that a fixed
   supply schedule can create durable digital scarcity. But a coin that
   cannot run contracts cannot power an exchange, a game, or a bank
   application by itself.
2. **Programmability without speed.** Ethereum proved that smart
   contracts change everything. But sequential execution means every
   transaction queues behind every other, and fees spike when the world
   arrives at once.
3. **Speed without participation.** Fast chains proved parallel
   execution and sub-second finality are possible. But their validator
   hardware requirements quietly exclude the phone in your pocket. The
   network belongs to data centres; users merely visit.

Underneath all three sits a fourth, quieter problem: **trust.** New
coins launch with hidden allocations, unlocked founder wallets, fake
engagement, and profit promises. Communities have learned — correctly —
to assume the worst.

OrahChain is designed against all four problems at once.

---

## 2. The OrahChain Idea: Triad Core, Consent Mesh

### 2.1 The Triad Core

| Pillar | Borrowed from | What OrahChain takes | Why |
|---|---|---|---|
| Programmability | Ethereum | Account model, smart contracts with storage and method calls, fees to the block proposer, revert-keeps-fee, secp256k1 wallets and signatures | OrahDEX contracts and familiar wallet tooling can be reused |
| Scarcity | Bitcoin | Hard cap of **21,000,000 ORAH**, 50 ORAH block reward halving every 210,000 blocks, 8 decimal places, coinbase as the only issuance | A supply schedule anyone can verify and no one can inflate |
| Velocity | Solana | Parallel transaction execution by account-conflict graph, proof-of-stake BFT validator finality (≥2/3 of stake voting), 400ms target block time | Independent transactions should never queue behind each other |

No pillar is copied blindly. Each is reduced to the part that proved
itself in production, then recombined. The prototype already runs all
three together in one codebase — that combination, not any single
borrowed piece, is the design.

### 2.2 The Consent Mesh

The Consent Mesh is OrahChain's original layer: a voluntary network of
wallet devices that help carry the chain, under hard user-set limits.

```
   ┌─────────┐        ┌─────────┐        ┌─────────┐
   │ Phone   │◄──────►│ Laptop  │◄──────►│  PC     │
   │  Light  │        │  Light  │        │  Full   │
   └────┬────┘        └────┬────┘        └────┬────┘
        │                  │                  │
        └──────────┬───────┴───────┬──────────┘
                   ▼               ▼
            ┌────────────┐  ┌────────────┐
            │ Validator  │  │ Validator  │
            │   (BFT)    │  │   (BFT)    │
            └────────────┘  └────────────┘
   Every device: Off by default · custom caps · off always wins
```

A wallet in **Light** mode relays transactions and verifies block
headers. A wallet in **Full** mode validates blocks and stores chain
data. A wallet in **Off** mode — the default — contributes nothing and
loses nothing. The mesh does not replace professional validators at
launch; it grows around them, so that over time the network's centre of
gravity moves from data centres toward the community that uses it.

This is the sentence the whole design hangs on:

> **Your device, your limits, your switch.**

---

## 3. Consensus and Finality

OrahChain uses proof-of-stake Byzantine Fault Tolerant (BFT) finality.
Validators stake ORAH, propose blocks in turn, and sign votes on each
block. A block is **finalized** when validators representing at least
two-thirds of staked ORAH have signed it:

```
  Proposer ──► Block N ──► Validators verify ──► Signed votes
                                                      │
                                          ≥ 2/3 stake │ signed
                                                      ▼
                                              Block N FINAL
                                     (cannot be reverted honestly)
```

Finality is a property users can feel: once a block is finalized, a
payment inside it does not need to wait for a long tail of confirmations
to be trusted. The prototype implements this voting rule locally with
demo validators; a production network requires real BFT networking,
slashing for double-signing and downtime, and a validator set of
independent operators — never one phone, never one company alone.

The target block time is **400 milliseconds**, set in configuration.
Targets are not guarantees: real block times depend on network latency,
validator hardware, and load, and will be reported from measured testnet
data, not marketing copy.

---

## 4. Parallel Execution: The Conflict-Graph Engine

Sequential chains process transactions like a single checkout lane.
OrahChain processes them like a city: everyone moves at once, and only
those who would collide need to take turns.

For each block, the engine builds an **account-conflict graph**:
transactions are nodes, and an edge joins two transactions that touch the
same account. Connected components of this graph can run in parallel,
because by construction they cannot interfere with each other. Inside a
component, transactions run in order.

```
  Block transactions:   T1  T2  T3  T4  T5  T6
  Accounts touched:    A,B  C   A   D,E  C   F

  Conflict graph:      T1──T3        T2──T5        T4        T6
                       (share A)     (share C)     (alone)   (alone)

  Parallel lanes:      Lane 1: T1→T3   Lane 2: T2→T5
                       Lane 3: T4      Lane 4: T6
                       All four lanes run at the same time.
```

This is the same family of idea that makes Solana fast, expressed in a
form simple enough to test exhaustively — and the prototype does test
it, including a 100-transaction parallel batch. In the local benchmark,
500 disjoint-account transactions executed and finalized in 3.82
seconds: **131 TPS** in a single Python process, where pure-Python
signature checking (58 tx/s) is the bottleneck, not the parallel engine.
A production client in a compiled language with native cryptography is
expected to be far faster — but OrahChain will publish measured numbers
only, each with its method, hardware, and date.

**No "fastest blockchain in the world" claim is made in this paper, and
none should be made by anyone marketing OrahChain until independent,
reproducible benchmarks on a live distributed network justify it.**

---

## 5. Smart Contracts

OrahChain contracts follow the Ethereum account model: contracts hold
storage, expose methods, charge fees to the block proposer, and keep the
fee even when a call reverts — so spam is never free.

The prototype ships three contract templates, with no arbitrary code
execution:

| Template | Purpose |
|---|---|
| `counter` | Minimal stateful contract; proves storage + method calls |
| `token` | ERC-20-like fungible token: deploy, mint, transfer |
| `vault` | Time-locked custody; proves conditional release |

Templates are a deliberate prototype boundary. The production path is a
real EVM — most likely by forking go-ethereum so OrahDEX contracts and
existing Ethereum tooling carry over — or Cosmos SDK / Substrate if
their trade-offs win at audit time. That decision is an engineering and
security decision, not a branding one, and §11 sequences it before any
mainnet.

---

## 6. The ORAH Coin: Scarcity by Schedule

ORAH is the native coin of OrahChain: it pays gas, secures validators
through staking, and is designed for fee utility across the Aura
ecosystem.

| Property | Value |
|---|---|
| Maximum supply | **21,000,000 ORAH** (hard cap in code) |
| Decimals | 8 |
| Initial block reward | 50 ORAH |
| Halving interval | Every 210,000 blocks |
| Issuance | Coinbase only — no hidden mint, ever |

```
  Block reward
   50 │████
      │    ████
   25 │        ████
      │            ████
 12.5 │                ████
      │                    ████  ···  → approaches 21,000,000 total
      └──────────────────────────────────────────────► blocks
        0      210k     420k     630k     840k
```

The cap is enforced by code, not by promise: issuance logic rejects any
coinbase that would push total supply past 21,000,000, and the test
suite verifies both the cap and the halving schedule.

---

## 7. Tokenomics: A Large Founder Share, Done in Daylight

The founder holds a large part of ORAH. This paper states that plainly,
because the alternative — hiding it — is how communities get hurt.

A large founder share is normal at a network's birth. What kills trust,
exchange listings, and price is a large **unlocked** share in one wallet:
one sale crashes the market, and every holder assumes a rug. OrahChain
therefore pairs size with daylight: public addresses from genesis,
on-chain vesting, a cliff before any founder coin moves, and disclosed
sales thereafter.

| Allocation | % of 21M | Lock / vesting |
|---|---:|---|
| Founder (Parminder) | 30% = 6,300,000 ORAH | Split across **88 labelled Founder/Treasury wallets** (~71,590.90909091 ORAH each), locked, 4-year vest, 1-year cliff, all 88 public addresses published from genesis |
| Treasury / ecosystem | 20% | Multisig, public, governance-approved spends only |
| Community + airdrop + quests | 20% | Testnet users; no purchase needed |
| Liquidity (DEX pools) | 10% | Locked LP, public |
| Validators / rewards | 15% | Earned via block rewards over time (halving) |
| Marketing / partnerships | 5% | Public wallet, monthly report |

The founder allocation is circulated across **88 transparent, labelled
Founder/Treasury wallets** — not one wallet, and not hidden wallets.
Every address and amount is published in the genesis circulation table
(`genesis/circulation.csv`), summing exactly to 6,300,000 ORAH, each
wallet under the same 4-year vesting / 1-year cliff. The prototype ships
testnet-demo addresses only (keys known/public, no real value); a
mainnet genesis requires the founder's own 88 public addresses
generated offline/on hardware, with private keys never shared,
generated or stored by the project. A non-custodial web wallet
(`wallet/`, testnet only) lets anyone create a wallet locally in the
browser, hold testnet coins and sign transactions locally — keys never
leave the device.

```
  Founder      ██████████████████████████████░░░░░░░░░░  30% vested
  Treasury     ████████████████████░░░░░░░░░░░░░░░░░░░░  20% multisig
  Community    ████████████████████░░░░░░░░░░░░░░░░░░░░  20% quests
  Validators   ███████████████░░░░░░░░░░░░░░░░░░░░░░░░░  15% earned
  Liquidity    ██████████░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░  10% locked
  Marketing    █████░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░   5% reported
```

Rules that bind every allocation: every address public from genesis; no
hidden mint (the 21M cap is in code); vesting enforced by contract, not
by goodwill; founder sales only after the cliff and disclosed in
advance. Australian legal advice is required before any sale, airdrop
marketing, or listing — financial product, digital currency exchange,
and AML rules may apply. **No profit, price, or return is promised to
anyone, ever.**

---

## 8. Wallet-as-Node: The Consent Mesh in Detail

Installing the OrahChain wallet offers — never imposes — participation
in the network. Contribution is **off by default**, and turning it on is
a deliberate act with custom limits:

| Mode | What the device does | Hard ceilings |
|---|---|---|
| **Off** (default) | Wallet only, zero contribution | 0% CPU / 0 MB RAM / 0 GB storage |
| **Light** | Relay transactions, verify headers | ≤10% CPU, ≤256 MB RAM, ≤2 GB storage |
| **Full** | Validate blocks, store chain, relay | ≤50% CPU, ≤2 GB RAM, ≤100 GB storage |

Within a mode, the user sets their own caps: CPU percentage, RAM
megabytes, storage gigabytes, a battery floor below which contribution
auto-pauses, WiFi-only, and charging-only. Pause, resume, and off are
available at any moment — **off always wins**, instantly, over every
other setting. These controls are implemented and tested in the
prototype (`orahchain/node.py`, exposed via `GET /node` and
`POST /node/config`), including simulated contribution accounting and
testnet reward rates (Light 0.1, Full 1.0 ORAH/hour at full utilisation
of caps — prototype accounting only, not real coins or money; real
rewards require validator economics and a legal check).

Three safety principles govern the mesh:

1. **Keys never participate.** Node contribution handles public chain
   data only. It must never expose keys, seed phrases, files, location,
   or anything beyond what the chain itself publishes.
2. **The device owner is sovereign.** Caps are ceilings, not targets.
   The operating system's battery and thermal protections outrank the
   network, always.
3. **Honesty about phones.** Phones thermal-throttle and mobile
   operating systems kill background apps. Light mode is the realistic
   phone mode; Full belongs on plugged-in devices and PCs. OrahChain
   will never market "earn while you sleep" profit promises.

---

## 9. The Aura Ecosystem

OrahChain does not launch into a vacuum. It is the settlement and gas
layer for products that already exist or are already being built:

- **OrahDEX** — a decentralised, non-custodial, wallet-to-wallet
  peer-to-peer orderbook exchange. ORAH is designed for gas and fee
  utility there once the chain is audited. OrahDEX today runs a
  restricted, capped pilot on Ethereum; OrahChain is its long-term home,
  not a shortcut around its safety gates.
- **Aura art and media** — daily unique digital artwork across Zora,
  Instagram, and Facebook, with an existing audience (Instagram
  @aaurahgroup, roughly 46,000 followers; Zora @auragroup). The panther,
  tiger, lion, serpent, infinity, and crypto dragon rotation becomes
  OrahChain's visual language: creatures of speed, patience, and guard.
- **Aura Bank of the People** — a planned Australian digital-only bank,
  currently a simulated prototype only. **Strict separation:** bank
  deposits, if a partner ADI or APRA licence ever makes them real, must
  never fund OrahChain, OrahDEX, or any crypto activity, and ORAH must
  never be marketed as a bank product. The bank and the chain share a
  founder and a name root — nothing else.

```
        ┌────────────┐   gas + fees    ┌────────────┐
        │  OrahDEX   │◄───────────────►│ OrahChain  │
        └────────────┘                 │   (ORAH)   │
        ┌────────────┐   art + quests  └─────┬──────┘
        │ Aura Media │◄──────────────────────┘
        └────────────┘
        ┌────────────┐   NO connection to deposits
        │ Aura Bank* │✕  (separate, simulated, licensed-or-nothing)
        └────────────┘
```

---

## 10. Community and Viral Growth — Proof Over Hype

OrahChain's growth plan uses the audience Aura already has, and refuses
the tactics that poison new networks: no bought followers or likes, no
fake volume, no guaranteed-return posts.

1. **Testnet first.** Public faucet, block explorer, and a "send your
   first ORAH" quest. Testnet coins are free and worthless by design;
   learning is the reward.
2. **Build in public, everywhere.** Daily posts across Instagram
   @aaurahgroup, @orahdex, @aaurahentertainment; five Facebook Pages;
   Zora artwork drops; X, Telegram, and Discord. Live demos of 400ms
   target blocks and the conflict-graph engine, with measured numbers.
3. **Quests with public leaderboards.** Testnet transfer, deploy a
   token, run a Light node, report a bug. Rewards come from the 20%
   community allocation; no purchase is ever required to participate.
4. **Proof artefacts.** Open-source repository, published benchmark
   methods, validator map, audit reports. Every claim in this paper is
   either already testable in the prototype or labelled as future work.
5. **Mascot mythology.** Panther for speed, dragon for guard, infinity
   for the supply schedule that ends. Art is not decoration here; it is
   how a technical network becomes a culture people can join.

Virality, in this design, is a by-product of participation: every quest
runner is a node, every node is a broadcaster, every broadcaster is
proof the Consent Mesh works.

---

## 11. Roadmap

| Phase | Milestones | Gate to next phase |
|---|---|---|
| **0. Prototype (now)** | Local chain, contracts, parallel engine, BFT voting, wallet-as-node controls; 16/16 tests; 131 TPS local benchmark | This whitepaper; open-source publication |
| **1. Real client** | Fork go-ethereum (recommended) or Cosmos SDK / Substrate; P2P networking, persistence, native cryptography | Independent code review |
| **2. Public testnet** | Chain ID registration, genesis ceremony, seed nodes, explorer, faucet, Light/Full wallet apps | Distinct validator operators; measured TPS/finality published |
| **3. Security** | Professional audit, bug bounty, 51%/collusion plan, slashing, vesting + multisig contracts | Audit findings closed; legal (AU) advice obtained |
| **4. Mainnet** | Genesis with public allocations, locked liquidity, OrahDEX integration | Only after Phases 1–3 gates pass |
| **5. Growth** | Quests at scale, developer grants, hardware-wallet support, cautious bridge research | Bridge only with dedicated audit; bridges are the highest-risk component |

No phase has a promised date. Dates announced before audits finish are
how networks launch broken. Progress will be reported as it is proven.
The binding phase/gate checklist — trademark, final tokenomics, fresh
88 offline/hardware public addresses only (never Excel/chat/cloud keys),
multisig/vesting, client choice, validators, persistence/P2P,
explorer/wallet, public testnet, audit/bug bounty, AU legal, genesis
ceremony, liquidity/OrahDEX, honest community growth, quote-only costs,
planning timeline and kill/no-go criteria — is the Safe Original
Mainnet Plan (`OrahChain-safe-mainnet-plan.md` + PDF). Demo/testnet
keys can never become mainnet keys; mainnet requires every gate passed
and Parminder's explicit launch approval. No coin sale is authorised
by this roadmap.

---

## 12. Security Model and Honest Limits

**What the prototype proves:** signature verification (secp256k1,
RFC6979 deterministic nonces), nonce replay protection, supply-cap and
halving enforcement, contract revert semantics, conflict-graph
correctness, BFT vote counting, and node-cap enforcement — 16/16 tests.

**What it does not prove:** anything about a distributed network. The
prototype is a single in-memory process with no P2P networking, no
persistence, demo validators, no slashing, contract templates instead
of EVM bytecode, thread-based parallelism under Python's GIL, and slow
pure-Python ECDSA. Demo wallet seeds are deterministic and must never
hold real funds.

**Threats the production design must answer:**

- **Validator collusion / 51% attacks** — independent operators,
  slashing, public stake distribution, checkpointing research.
- **Founder concentration** — vesting, cliff, public addresses (§7).
- **Bridge exploits** — no bridge at launch; any future bridge gets its
  own audit or does not ship.
- **Copycat coins** — official contract/chain identifiers published
  through Aura channels only; verify before trusting any "ORAH".
- **Device harm** — hard caps, battery floor, thermal respect, instant
  off (§8). A network that cooks its users' phones deserves to die.
- **Legal/regulatory** — Australian advice before sale, airdrop
  marketing, or listing; no profit promises anywhere (§13).

---

## 13. Legal Disclaimer

This whitepaper is a technical and community design document. It is not
financial advice, not an offer or solicitation to buy any asset, and not
a prospectus. ORAH does not exist on any mainnet; the prototype coin has
no value and cannot be bought. No statement in this paper promises or
implies profit, price appreciation, returns, exchange listing, or
regulatory approval. Cryptocurrency is volatile and can go to zero.
Australian financial product, digital currency exchange, AML/CTF, tax,
and consumer law may apply to any future launch, and qualified
Australian legal advice will be obtained before any sale, airdrop
marketing, or listing. Aura Bank of the People is a simulated prototype,
not a bank; it takes no deposits. If any part of this paper conflicts
with law, the law wins and that part is void.

---

## 14. Conclusion: The Living Chain

Bitcoin taught scarcity. Ethereum taught programmability. Solana taught
velocity. OrahChain's wager is that the next lesson is **consent**: a
network carried voluntarily by the devices of the people who use it,
each contributing exactly as much as they choose — including nothing.

A fixed 21 million coins. Contracts for a real exchange. Parallel
execution with fast finality. A founder share held in daylight. And a
wallet that asks permission before it helps.

That is the Living Chain. The prototype runs. The tests pass. The rest
is work — audited, measured, and built in public.

*— Parminder, Aura Group, 1 January 2027*

---

## Appendix A: Prototype Facts (Measured, Not Marketed)

| Fact | Value |
|---|---|
| Tests | 16/16 pass (10 chain + 6 node) |
| Local benchmark | 131 TPS parallel execution + finality (500 tx, 3.82s, single machine, single Python process) |
| Signing bottleneck | 58 tx/s pure-Python ECDSA |
| Demo | Transfer, token deploy/mint/transfer, height 3, finalized, chain valid |
| Run it | `python3 -m orahchain.cli demo` · `serve 8546` · `bench` |
| Status | Local testnet prototype; no mainnet, no sale, no audit, no speed record claimed |

## Appendix B: Glossary

- **Triad Core** — OrahChain's combination of Ethereum contracts,
  Bitcoin scarcity, and Solana velocity.
- **Consent Mesh** — the voluntary wallet-as-node network; Off by
  default, custom caps, off always wins.
- **Conflict graph** — map of which transactions touch the same
  accounts; disconnected parts run in parallel.
- **Finality** — the point where a block, signed by ≥2/3 of stake,
  cannot honestly be reverted.
- **Halving** — scheduled cutting of the block reward, every 210,000
  blocks, enforcing the 21,000,000 cap.
- **Vesting / cliff** — locked allocation released gradually over time,
  with nothing released before the cliff date.
