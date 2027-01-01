"""Persistent testnet state. Atomic JSON snapshot, stdlib only.

TESTNET DEMO ONLY. State file holds public chain data (balances, blocks,
signed txs) - never private keys/seeds. Atomic write (tmp + fsync + replace)
so a crash/restart cannot leave a half-written state file.

Phase 2 hardening: SHA-256 checksum over canonical state (tamper/corrupt
detection, fail closed), one-generation backup (state.json.bak) kept on
every save, balance/issued sanity checks on load. Production client will
use a real DB (LevelDB/Pebble in geth fork) - see PHASE2.md.
"""
import hashlib, json, os, shutil, time
from dataclasses import asdict
from .core import Block, Tx, MAX_SUPPLY, canon

STATE_VERSION = 2
SUPPORTED_VERSIONS = (1, 2)   # v1 = pre-checksum snapshots, still loadable


def _checksum(d):
    body = {k: v for k, v in d.items() if k != "checksum_sha256"}
    return hashlib.sha256(canon(body)).hexdigest()


def chain_to_dict(chain):
    d = {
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
    d["checksum_sha256"] = _checksum(d)
    return d


def save_chain(chain, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    if os.path.exists(path):
        shutil.copyfile(path, path + ".bak")   # last known-good generation
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(chain_to_dict(chain), f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def load_into(chain, path):
    """Load persisted state into a freshly constructed chain. Validates
    checksum (v2), block linkage/finality votes and supply sanity; raises
    on corrupt state (fail closed, never silently reset balances)."""
    with open(path) as f:
        d = json.load(f)
    if d.get("version") not in SUPPORTED_VERSIONS:
        raise ValueError(f"unsupported state version {d.get('version')!r}")
    if d.get("network") != "testnet-demo":
        raise ValueError("state file is not testnet-demo")
    if d.get("version") == 2 and d.get("checksum_sha256") != _checksum(d):
        raise ValueError("state checksum mismatch: corrupt or tampered, "
                         "restore from state.json.bak after inspection")
    balances = {k: int(v) for k, v in d["balances"].items()}
    if any(v < 0 for v in balances.values()):
        raise ValueError("negative balance in state")
    total_issued = int(d["total_issued"])
    if total_issued > MAX_SUPPLY:
        raise ValueError("total_issued exceeds supply cap")
    if sum(balances.values()) > total_issued:
        raise ValueError("balances exceed total issued")
    chain.balances = balances
    chain.nonces = {k: int(v) for k, v in d["nonces"].items()}
    chain.contracts = d.get("contracts", {})
    chain.total_issued = total_issued
    chain.blocks = [Block(**b) for b in d["blocks"]]
    chain.mempool = [Tx(**t) for t in d.get("mempool", [])]
    if not chain.blocks:
        raise ValueError("state file has no blocks")
    ok, why = chain.validate_chain()
    if not ok:
        raise ValueError(f"persisted chain invalid: {why}")
    return chain
