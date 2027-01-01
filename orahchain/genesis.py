"""Transparent 88-wallet founder genesis allocation. Public addresses only.

Founder allocation = 30% of 21,000,000 ORAH = 6,300,000 ORAH, split across
88 labelled Founder/Treasury wallets, locked/vested 4 years, 1-year cliff.
NEVER put private keys/seeds in this repo. Mainnet genesis requires 88 public
addresses generated offline/hardware by the founder; only public addresses
are shared. Demo addresses are TESTNET DEMO only - keys known/public.
"""
import hashlib, json, re
from .core import COIN, MAX_SUPPLY, Wallet, canon

FOUNDER_WALLETS = 88
FOUNDER_TOTAL_ORAH = 6_300_000            # 30% of 21M
FOUNDER_TOTAL = FOUNDER_TOTAL_ORAH * COIN  # base units
VESTING = {"lock_years": 4, "cliff_years": 1, "schedule": "linear after cliff"}
ADDR_RE = re.compile(r"^0x[0-9a-f]{40}$")

def split_allocation(addresses):
    """Validate 88 unique public addresses; split exactly, remainder
    1 base unit to first wallets so the total sums exactly."""
    if len(addresses) != FOUNDER_WALLETS:
        raise ValueError(f"need exactly {FOUNDER_WALLETS} addresses, got {len(addresses)}")
    norm = [a.strip().lower() for a in addresses]
    for a in norm:
        if not ADDR_RE.match(a) or a == "0x" + "0" * 40:
            raise ValueError(f"invalid public address: {a!r} (want non-zero 0x + 40 hex)")
    if len(set(norm)) != FOUNDER_WALLETS:
        raise ValueError("duplicate addresses not allowed")
    base, rem = divmod(FOUNDER_TOTAL, FOUNDER_WALLETS)
    rows = []
    for i, a in enumerate(norm):
        amt = base + (1 if i < rem else 0)
        rows.append({"index": i + 1, "label": f"Founder/Treasury {i+1:02d}/88",
                     "address": a, "amount_base_units": amt,
                     "amount_orah": amt / COIN, "vesting": dict(VESTING)})
    assert sum(r["amount_base_units"] for r in rows) == FOUNDER_TOTAL
    assert FOUNDER_TOTAL * 10 == MAX_SUPPLY * 3  # exactly 30%
    return rows

def demo_addresses():
    """TESTNET DEMO ONLY - deterministic, keys known/public. Never mainnet."""
    return [Wallet.from_seed(f"founder-testnet-{i}").address
            for i in range(1, FOUNDER_WALLETS + 1)]

SECRET_FIELD_RE = re.compile(
    r"(private|seed|mnemonic|password|secret|keystore)", re.I)

def extract_public_addresses(data):
    """Accept [addr,...] or {addresses:[...]}. Reject any secret-like
    field anywhere in the input: genesis input is public addresses only."""
    def scan(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if SECRET_FIELD_RE.search(str(k)):
                    raise ValueError(
                        f"secret-like field {k!r} forbidden: public addresses only")
                scan(v)
        elif isinstance(obj, list):
            for v in obj:
                scan(v)
    scan(data)
    addrs = data["addresses"] if isinstance(data, dict) else data
    if not isinstance(addrs, list) or not all(isinstance(a, str) for a in addrs):
        raise ValueError("input must be a list of public address strings")
    return addrs

def genesis_checksum(doc):
    """SHA-256 over canonical genesis content (checksum field excluded).
    Publish this hash before launch so anyone can verify the exact file."""
    body = {k: v for k, v in doc.items() if k != "checksum_sha256"}
    return hashlib.sha256(canon(body)).hexdigest()

def genesis_document(addresses, network):
    rows = split_allocation(addresses)
    warnings = {
        "mainnet": "Mainnet genesis: public addresses only, keys held offline by founder",
        "mainnet-candidate": ("MAINNET CANDIDATE ONLY - not a mainnet launch, "
                              "no original coins allocated yet; public addresses only"),
    }
    doc = {"network": network,
            "warning": warnings.get(
                network,
                "TESTNET DEMO - keys known/public, never mainnet, no real value"),
            "max_supply_orah": MAX_SUPPLY // COIN,
            "founder_wallets": FOUNDER_WALLETS,
            "founder_total_orah": FOUNDER_TOTAL_ORAH,
            "founder_percent": 30, "vesting": VESTING,
            "allocations": rows,
            "total_base_units": sum(r["amount_base_units"] for r in rows)}
    doc["checksum_sha256"] = genesis_checksum(doc)
    return doc

def verify_genesis_document(doc):
    """Re-derive allocations from addresses and check totals + checksum.
    Returns (ok, reason). Never trusts amounts written in the file."""
    try:
        addrs = [r["address"] for r in doc["allocations"]]
        expected = genesis_document(addrs, doc["network"])
        if doc.get("checksum_sha256") != genesis_checksum(doc):
            return False, "checksum mismatch: file changed after generation"
        if doc["allocations"] != expected["allocations"]:
            return False, "allocations do not match exact 88-way split"
        if doc.get("total_base_units") != FOUNDER_TOTAL:
            return False, "total is not exactly 6,300,000 ORAH"
        return True, "ok"
    except Exception as e:
        return False, f"invalid genesis: {e}"
