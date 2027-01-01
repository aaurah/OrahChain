"""Persistent testnet state. Atomic JSON snapshot, stdlib only.

TESTNET DEMO ONLY. State file holds public chain data (balances, blocks,
signed txs) - never private keys/seeds. Atomic write (tmp + fsync + replace)
so a crash/restart cannot leave a half-written state file.
"""
import json, os, time
from dataclasses import asdict
from .core import Block, Tx

STATE_VERSION = 1

def chain_to_dict(chain):
    return {
        "version": STATE_VERSION,
        "network": "testnet-demo",
        "saved_at": time.time(),
        "balances": chain.balances,
        "nonces": chain.nonces,
        "contracts": chain.contracts,
        "total_issued": chain.total_issued,
        "blocks": [asdict(b) for b in chain.blocks],
        "mempool": [asdict(t) for t in chain.mempool],
    }

def save_chain(chain, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(chain_to_dict(chain), f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)

def load_into(chain, path):
    """Load persisted state into a freshly constructed chain. Validates
    block linkage/finality votes; raises on corrupt state (fail closed,
    never silently reset balances)."""
    with open(path) as f:
        d = json.load(f)
    if d.get("version") != STATE_VERSION:
        raise ValueError(f"unsupported state version {d.get('version')!r}")
    if d.get("network") != "testnet-demo":
        raise ValueError("state file is not testnet-demo")
    chain.balances = {k: int(v) for k, v in d["balances"].items()}
    chain.nonces = {k: int(v) for k, v in d["nonces"].items()}
    chain.contracts = d.get("contracts", {})
    chain.total_issued = int(d["total_issued"])
    chain.blocks = [Block(**b) for b in d["blocks"]]
    chain.mempool = [Tx(**t) for t in d.get("mempool", [])]
    if not chain.blocks:
        raise ValueError("state file has no blocks")
    ok, why = chain.validate_chain()
    if not ok:
        raise ValueError(f"persisted chain invalid: {why}")
    return chain
