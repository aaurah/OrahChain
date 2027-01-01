"""Transparent 88-wallet founder genesis allocation. Public addresses only.

Founder allocation = 30% of 21,000,000 ORAH = 6,300,000 ORAH, split across
88 labelled Founder/Treasury wallets, locked/vested 4 years, 1-year cliff.
NEVER put private keys/seeds in this repo. Mainnet genesis requires 88 public
addresses generated offline/hardware by the founder; only public addresses
are shared. Demo addresses are TESTNET DEMO only - keys known/public.
"""
import re
from .core import COIN, MAX_SUPPLY, Wallet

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
        if not ADDR_RE.match(a):
            raise ValueError(f"invalid public address: {a!r} (want 0x + 40 hex)")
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

def genesis_document(addresses, network):
    rows = split_allocation(addresses)
    return {"network": network,
            "warning": ("TESTNET DEMO - keys known/public, never mainnet, no real value"
                        if network != "mainnet" else
                        "Mainnet genesis: public addresses only, keys held offline by founder"),
            "max_supply_orah": MAX_SUPPLY // COIN,
            "founder_wallets": FOUNDER_WALLETS,
            "founder_total_orah": FOUNDER_TOTAL_ORAH,
            "founder_percent": 30, "vesting": VESTING,
            "allocations": rows,
            "total_base_units": sum(r["amount_base_units"] for r in rows)}
