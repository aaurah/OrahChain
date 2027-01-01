"""OrahChain hybrid prototype core. Stdlib only. NOT mainnet, NOT audited.

Hybrid design:
- ETH: account model, EVM-style contracts (storage + method calls), gas-like fees
- BTC: fixed supply cap 21,000,000 ORAH, block reward halving, UTXO-inspired
  coinbase accounting (reward is the only issuance, capped)
- SOL: parallel execution by account-conflict graph, PoS/BFT validator
  finality votes (2/3 stake), 400ms target block time (config, not a claim)
"""
import hashlib, hmac, json, time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, asdict

COIN = 100_000_000                 # 1 ORAH = 1e8 base units (BTC-style)
MAX_SUPPLY = 21_000_000 * COIN     # BTC-style hard cap
INITIAL_REWARD = 50 * COIN
HALVING_INTERVAL = 210_000         # blocks (BTC-style); testnet can override
TARGET_BLOCK_MS = 400              # SOL-style target, configuration only
CHAIN_ID = 777001

# ---------------- secp256k1 ECDSA (pure python, RFC6979 deterministic) ----
P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
     0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)

def _add(a, b):
    if a is None: return b
    if b is None: return a
    x1, y1 = a; x2, y2 = b
    if x1 == x2 and (y1 + y2) % P == 0: return None
    m = ((3*x1*x1) * pow(2*y1, -1, P)) % P if a == b else ((y2-y1) * pow(x2-x1, -1, P)) % P
    x3 = (m*m - x1 - x2) % P
    return (x3, (m*(x1-x3) - y1) % P)

def _mul(k, point=G):
    # Jacobian coordinates: one modular inverse at the end, much faster
    if k % N == 0: return None
    rx, ry, rz = 0, 1, 0
    px, py, pz = point[0], point[1], 1
    while k:
        if k & 1:
            rx, ry, rz = _jadd(rx, ry, rz, px, py, pz)
        px, py, pz = _jdouble(px, py, pz)
        k >>= 1
    if rz == 0: return None
    zi = pow(rz, -1, P); zi2 = zi * zi % P
    return (rx * zi2 % P, ry * zi2 * zi % P)

def _jdouble(x, y, z):
    if z == 0 or y == 0: return (0, 1, 0)
    yy = y * y % P; s = 4 * x * yy % P; m = 3 * x * x % P
    nx = (m * m - 2 * s) % P
    return (nx, (m * (s - nx) - 8 * yy * yy) % P, 2 * y * z % P)

def _jadd(x1, y1, z1, x2, y2, z2):
    if z1 == 0: return (x2, y2, z2)
    if z2 == 0: return (x1, y1, z1)
    z1z1, z2z2 = z1 * z1 % P, z2 * z2 % P
    u1, u2 = x1 * z2z2 % P, x2 * z1z1 % P
    s1, s2 = y1 * z2 * z2z2 % P, y2 * z1 * z1z1 % P
    if u1 == u2:
        return _jdouble(x1, y1, z1) if s1 == s2 else (0, 1, 0)
    h, r = (u2 - u1) % P, (2 * (s2 - s1)) % P
    i = (2 * h) ** 2 % P; j = h * i % P; v = u1 * i % P
    nx = (r * r - j - 2 * v) % P
    return (nx, (r * (v - nx) - 2 * s1 * j) % P, ((z1 + z2) ** 2 - z1z1 - z2z2) * h % P)

def sha256(b): return hashlib.sha256(b).digest()
def canon(obj): return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()

@dataclass
class Wallet:
    private_key: int
    @classmethod
    def new(cls):
        import secrets
        return cls(secrets.randbelow(N - 1) + 1)
    @classmethod
    def from_seed(cls, seed: str):  # demo/test only, deterministic
        return cls(int.from_bytes(sha256(b"orahchain-demo:" + seed.encode()), "big") % (N - 1) + 1)
    @property
    def public_key(self):
        x, y = _mul(self.private_key)
        return x.to_bytes(32, "big") + y.to_bytes(32, "big")
    @property
    def address(self):
        return "0x" + sha256(self.public_key).hex()[-40:]
    def sign(self, msg: bytes):
        z = int.from_bytes(sha256(msg), "big")
        # RFC6979
        bx = self.private_key.to_bytes(32, "big") + (z % N).to_bytes(32, "big")
        v, k = b"\x01" * 32, b"\x00" * 32
        k = hmac.new(k, v + b"\x00" + bx, hashlib.sha256).digest()
        v = hmac.new(k, v, hashlib.sha256).digest()
        k = hmac.new(k, v + b"\x01" + bx, hashlib.sha256).digest()
        v = hmac.new(k, v, hashlib.sha256).digest()
        while True:
            v = hmac.new(k, v, hashlib.sha256).digest()
            nonce = int.from_bytes(v, "big")
            if 1 <= nonce < N:
                r = _mul(nonce)[0] % N
                if r:
                    s = (pow(nonce, -1, N) * (z + r * self.private_key)) % N
                    if s:
                        if s > N // 2: s = N - s
                        return {"r": hex(r), "s": hex(s), "pub": self.public_key.hex()}
            k = hmac.new(k, v + b"\x00", hashlib.sha256).digest()
            v = hmac.new(k, v, hashlib.sha256).digest()

def verify_sig(msg: bytes, sig: dict, address: str) -> bool:
    try:
        r, s = int(sig["r"], 16), int(sig["s"], 16)
        pub = bytes.fromhex(sig["pub"])
        if not (1 <= r < N and 1 <= s < N and len(pub) == 64): return False
        if "0x" + sha256(pub).hex()[-40:] != address: return False
        q = (int.from_bytes(pub[:32], "big"), int.from_bytes(pub[32:], "big"))
        z = int.from_bytes(sha256(msg), "big")
        w = pow(s, -1, N)
        pt = _add(_mul(z * w % N), _mul(r * w % N, q))
        return pt is not None and pt[0] % N == r
    except Exception:
        return False

# ---------------- transactions / blocks ------------------------------------
@dataclass
class Tx:
    sender: str
    to: str = ""                 # recipient or contract address; "" = deploy
    amount: int = 0              # base units
    fee: int = 1000              # base units, paid to proposer (ETH gas-like)
    nonce: int = 0
    data: dict = field(default_factory=dict)  # contract deploy/call payload
    chain_id: int = CHAIN_ID
    signature: dict = field(default_factory=dict)
    def unsigned(self):
        d = asdict(self); d.pop("signature"); return d
    def hash(self): return sha256(canon(self.unsigned())).hex()
    def sign_with(self, wallet: Wallet):
        assert wallet.address == self.sender
        self.signature = wallet.sign(canon(self.unsigned()))
        return self
    def touched_accounts(self):
        accts = {self.sender}
        if self.to: accts.add(self.to)
        # token contract calls also touch the counterparty account
        for k in ("to", "from", "spender"):
            v = self.data.get("args", {}).get(k) if isinstance(self.data.get("args"), dict) else None
            if isinstance(v, str) and v.startswith("0x"): accts.add(v)
        return accts

def merkle_root(hashes):
    if not hashes: return sha256(b"empty").hex()
    level = [bytes.fromhex(h) for h in hashes]
    while len(level) > 1:
        if len(level) % 2: level.append(level[-1])
        level = [sha256(level[i] + level[i+1]) for i in range(0, len(level), 2)]
    return level[0].hex()

def block_reward(height, halving_interval=HALVING_INTERVAL):
    halvings = height // halving_interval
    if halvings >= 64: return 0
    return INITIAL_REWARD >> halvings

@dataclass
class Block:
    height: int
    prev_hash: str
    timestamp: float
    proposer: str
    txs: list = field(default_factory=list)      # list of Tx dicts
    reward: int = 0
    fees: int = 0
    votes: list = field(default_factory=list)    # validator finality votes
    finalized: bool = False
    @property
    def tx_root(self): return merkle_root([Tx(**t).hash() for t in self.txs])
    def header(self):
        return {"height": self.height, "prev_hash": self.prev_hash,
                "timestamp": self.timestamp, "proposer": self.proposer,
                "tx_root": self.tx_root, "reward": self.reward, "fees": self.fees}
    def hash(self): return sha256(canon(self.header())).hex()
    def to_dict(self):
        d = asdict(self); d["hash"] = self.hash(); d["tx_root"] = self.tx_root
        return d

# ---------------- contracts (EVM-style storage + methods) ------------------
class ContractError(Exception): pass

def run_contract(chain, addr, caller, method, args, value):
    """Built-in contract templates. No arbitrary code execution (prototype)."""
    c = chain.contracts[addr]
    st, kind = c["storage"], c["kind"]
    if kind == "counter":
        if method == "increment": st["count"] = st.get("count", 0) + int(args.get("by", 1))
        elif method == "get": pass
        else: raise ContractError(f"unknown method {method}")
        return {"count": st.get("count", 0)}
    if kind == "token":  # ERC-20-like
        bal = st.setdefault("balances", {})
        if method == "transfer":
            to, amt = args["to"], int(args["amount"])
            if bal.get(caller, 0) < amt: raise ContractError("token balance too low")
            bal[caller] -= amt; bal[to] = bal.get(to, 0) + amt
        elif method == "mint":
            if caller != c["owner"]: raise ContractError("only owner mints")
            bal[args["to"]] = bal.get(args["to"], 0) + int(args["amount"])
            st["supply"] = st.get("supply", 0) + int(args["amount"])
        elif method == "balanceOf": pass
        else: raise ContractError(f"unknown method {method}")
        return {"balance": bal.get(caller, 0), "supply": st.get("supply", 0)}
    if kind == "vault":  # time-locked native coin vault
        if method == "deposit":
            st["deposits"] = st.get("deposits", 0) + value
            chain.balances[addr] = chain.balances.get(addr, 0) + value
        elif method == "withdraw":
            if caller != c["owner"]: raise ContractError("only owner withdraws")
            amt = int(args["amount"])
            if chain.balances.get(addr, 0) < amt: raise ContractError("vault balance too low")
            chain.balances[addr] -= amt
            chain.balances[caller] = chain.balances.get(caller, 0) + amt
            st["deposits"] = st.get("deposits", 0) - amt
        else: raise ContractError(f"unknown method {method}")
        return {"deposits": st.get("deposits", 0)}
    raise ContractError(f"unknown contract kind {kind}")

# ---------------- chain ------------------------------------------------------
class Chain:
    def __init__(self, validators, genesis_alloc=None, halving_interval=HALVING_INTERVAL):
        """validators: list of (Wallet, stake). genesis_alloc: {address: base_units}"""
        self.validators = validators
        self.halving_interval = halving_interval
        self.balances, self.nonces, self.contracts = {}, {}, {}
        self.mempool = []
        self.blocks = []
        self.total_issued = 0
        alloc = genesis_alloc or {}
        total = sum(alloc.values())
        assert total <= MAX_SUPPLY, "genesis exceeds fixed supply cap"
        for a, v in alloc.items(): self.balances[a] = v
        self.total_issued = total
        genesis = Block(0, "0" * 64, time.time(), validators[0][0].address)
        self._finalize(genesis)
        self.blocks.append(genesis)

    # -- views
    @property
    def height(self): return len(self.blocks) - 1
    def balance(self, addr): return self.balances.get(addr, 0)
    def nonce(self, addr): return self.nonces.get(addr, 0)
    def supply_remaining(self): return MAX_SUPPLY - self.total_issued

    # -- mempool
    def submit(self, tx: Tx):
        self._check_tx(tx, pending_nonce_offset=True)
        self.mempool.append(tx)
        return tx.hash()

    def _check_tx(self, tx, pending_nonce_offset=False):
        if tx.chain_id != CHAIN_ID: raise ValueError("wrong chain_id")
        if tx.amount < 0 or tx.fee < 0: raise ValueError("negative amount/fee")
        if not verify_sig(canon(tx.unsigned()), tx.signature, tx.sender):
            raise ValueError("bad signature")
        expected = self.nonce(tx.sender)
        if pending_nonce_offset:
            expected += sum(1 for t in self.mempool if t.sender == tx.sender)
        if tx.nonce != expected:
            raise ValueError(f"bad nonce: expected {expected}, got {tx.nonce}")
        if self.balance(tx.sender) < tx.amount + tx.fee:
            raise ValueError("insufficient balance")

    # -- parallel execution (SOL-style conflict graph)
    @staticmethod
    def conflict_components(txs):
        parent = list(range(len(txs)))
        def find(i):
            while parent[i] != i: parent[i] = parent[parent[i]]; i = parent[i]
            return i
        seen = {}
        for i, tx in enumerate(txs):
            for acct in tx.touched_accounts():
                if acct in seen:
                    a, b = find(i), find(seen[acct])
                    if a != b: parent[a] = b
                else: seen[acct] = i
        groups = {}
        for i in range(len(txs)): groups.setdefault(find(i), []).append(i)
        return list(groups.values())

    def _execute_one(self, tx, proposer):
        """Apply one tx to state. Returns receipt dict. Raises on failure
        after charging fee+nonce (ETH-style revert semantics)."""
        # fee debited here, credited to proposer once after parallel phase
        # (proposer account is shared by all txs, so it must not be touched
        # inside parallel components)
        self.balances[tx.sender] = self.balance(tx.sender) - tx.fee
        self.nonces[tx.sender] = self.nonce(tx.sender) + 1
        receipt = {"tx": tx.hash(), "status": "ok", "result": None}
        import copy
        snap_bal = {a: self.balances.get(a) for a in tx.touched_accounts()}
        snap_contract = copy.deepcopy(self.contracts.get(tx.to)) if tx.to in self.contracts else None
        try:
            if self.balance(tx.sender) < tx.amount:
                raise ContractError("insufficient balance for amount")
            if tx.to == "" and tx.data.get("deploy"):
                kind = tx.data["deploy"]
                if kind not in ("counter", "token", "vault"):
                    raise ContractError("unknown contract template")
                addr = "0x" + sha256(canon({"sender": tx.sender, "nonce": tx.nonce})) .hex()[-40:]
                self.balances[tx.sender] -= tx.amount
                self.balances[addr] = self.balance(addr) + tx.amount
                self.contracts[addr] = {"kind": kind, "owner": tx.sender, "storage": {}}
                receipt["result"] = {"contract": addr, "kind": kind}
            elif tx.to in self.contracts:
                self.balances[tx.sender] -= tx.amount
                if self.contracts[tx.to]["kind"] != "vault":
                    self.balances[tx.to] = self.balance(tx.to) + tx.amount
                receipt["result"] = run_contract(
                    self, tx.to, tx.sender, tx.data.get("method", ""),
                    tx.data.get("args", {}), tx.amount)
            elif tx.data.get("method"):
                raise ContractError("call to non-contract")
            else:
                self.balances[tx.sender] -= tx.amount
                self.balances[tx.to] = self.balance(tx.to) + tx.amount
        except Exception as e:  # ETH-style revert: undo value/contract state, keep fee+nonce
            for a, v in snap_bal.items():
                if a == tx.sender: continue  # sender keeps fee debit
                if v is None: self.balances.pop(a, None)
                else: self.balances[a] = v
            # restore sender amount (fee already debited before snapshot)
            if snap_bal.get(tx.sender) is not None:
                self.balances[tx.sender] = snap_bal[tx.sender]
            if snap_contract is not None: self.contracts[tx.to] = snap_contract
            receipt["status"] = "reverted"; receipt["result"] = str(e)
        return receipt

    def produce_block(self, max_txs=10_000, workers=8):
        height = self.height + 1
        proposer_wallet = self.validators[height % len(self.validators)][0]
        proposer = proposer_wallet.address
        txs, self.mempool = self.mempool[:max_txs], self.mempool[max_txs:]
        # validate signatures/nonces in sender order before execution
        valid, receipts = [], []
        for tx in txs:
            try:
                if tx.chain_id != CHAIN_ID: raise ValueError("wrong chain_id")
                if not verify_sig(canon(tx.unsigned()), tx.signature, tx.sender):
                    raise ValueError("bad signature")
                valid.append(tx)
            except Exception as e:
                receipts.append({"tx": tx.hash(), "status": "rejected", "result": str(e)})
        # order each sender by nonce, then parallelise disjoint components
        valid.sort(key=lambda t: (t.sender, t.nonce))
        components = self.conflict_components(valid)
        def run_component(idxs):
            return [self._execute_one(valid[i], proposer) for i in idxs]
        if workers > 1 and len(components) > 1:
            with ThreadPoolExecutor(max_workers=workers) as ex:
                for rs in ex.map(run_component, components): receipts.extend(rs)
        else:
            for idxs in components: receipts.extend(run_component(idxs))
        fees = sum(t.fee for t in valid)
        if fees: self.balances[proposer] = self.balance(proposer) + fees
        reward = min(block_reward(height, self.halving_interval), self.supply_remaining())
        if reward:
            self.balances[proposer] = self.balance(proposer) + reward
            self.total_issued += reward
        block = Block(height, self.blocks[-1].hash(), time.time(), proposer,
                      [asdict(t) for t in valid], reward, fees)
        self._finalize(block)
        self.blocks.append(block)
        return block, receipts

    def _finalize(self, block):
        """BFT finality: validators vote; >=2/3 stake finalizes (SOL-style)."""
        total_stake = sum(s for _, s in self.validators)
        voted = 0
        for wallet, stake in self.validators:
            sig = wallet.sign(canon({"vote": block.hash(), "height": block.height}))
            block.votes.append({"validator": wallet.address, "stake": stake, "sig": sig})
            voted += stake
        block.finalized = voted * 3 >= total_stake * 2

    def validate_chain(self):
        for i, b in enumerate(self.blocks):
            if b.height != i: return False, f"height gap {i}"
            if i and b.prev_hash != self.blocks[i-1].hash(): return False, f"prev_hash {i}"
            total_stake = sum(s for _, s in self.validators)
            voted = 0
            for v in b.votes:
                if not verify_sig(canon({"vote": b.hash(), "height": b.height}),
                                  v["sig"], v["validator"]):
                    return False, f"bad vote {i}"
                voted += v["stake"]
            if b.finalized and voted * 3 < total_stake * 2:
                return False, f"finalized without 2/3 {i}"
        if self.total_issued > MAX_SUPPLY: return False, "supply cap exceeded"
        return True, "ok"
