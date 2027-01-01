"""Validator set config validation. Public data only - never keys/seeds.

Phase 2 testnet target: >=7 independent validators. This module validates
a public validator registry (operator label, public address, stake,
commission, endpoint) and computes BFT quorum. It does NOT hold validator
signing keys; production keys stay in hardware/KMS on each operator's
machine and are never committed or sent to this project.
"""
import json, re

ADDR_RE = re.compile(r"^0x[0-9a-f]{40}$")
SECRET_FIELD_RE = re.compile(
    r"(private|seed|mnemonic|password|secret|keystore|api[_-]?key|token)", re.I)
MIN_PHASE2_VALIDATORS = 7
MAX_COMMISSION_BPS = 2000          # 20% cap, plan value
MAX_SINGLE_STAKE_BPS = 3333        # no validator >1/3 stake (BFT safety)


def _reject_secrets(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if SECRET_FIELD_RE.search(str(k)):
                raise ValueError(
                    f"secret-like field {path + str(k)!r} forbidden: "
                    "public validator data only, never keys/seeds")
            _reject_secrets(v, path + str(k) + ".")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _reject_secrets(v, f"{path}{i}.")


def validate_validator_set(doc, min_validators=MIN_PHASE2_VALIDATORS):
    """Validate registry doc -> normalised list. Raises ValueError."""
    _reject_secrets(doc)
    rows = doc.get("validators") if isinstance(doc, dict) else doc
    if not isinstance(rows, list):
        raise ValueError("validator registry must be a list or {validators: [...]}")
    if len(rows) < min_validators:
        raise ValueError(
            f"need at least {min_validators} independent validators, got {len(rows)}")
    seen_addr, seen_op, out = set(), set(), []
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            raise ValueError(f"validator {i} must be an object")
        addr = str(r.get("address", "")).strip().lower()
        if not ADDR_RE.match(addr):
            raise ValueError(f"validator {i}: invalid public address {addr!r}")
        if addr in seen_addr:
            raise ValueError(f"duplicate validator address {addr}")
        seen_addr.add(addr)
        operator = str(r.get("operator", "")).strip()
        if not operator:
            raise ValueError(f"validator {i}: operator label required (public)")
        if operator.lower() in seen_op:
            raise ValueError(f"duplicate operator {operator!r}: validators must be independent")
        seen_op.add(operator.lower())
        stake = r.get("stake_orah")
        if not isinstance(stake, (int, float)) or isinstance(stake, bool) or stake <= 0:
            raise ValueError(f"validator {i}: stake_orah must be > 0")
        commission = r.get("commission_bps", 500)
        if not isinstance(commission, int) or not (0 <= commission <= MAX_COMMISSION_BPS):
            raise ValueError(f"validator {i}: commission_bps 0..{MAX_COMMISSION_BPS}")
        endpoint = str(r.get("endpoint", "")).strip()
        if endpoint and not endpoint.startswith(("https://", "wss://")):
            raise ValueError(f"validator {i}: endpoint must be https:// or wss://")
        out.append({"operator": operator, "address": addr,
                    "stake_orah": stake, "commission_bps": commission,
                    "endpoint": endpoint,
                    "region": str(r.get("region", "")).strip()})
    total = sum(r["stake_orah"] for r in out)
    for r in out:
        if r["stake_orah"] * 10000 > total * MAX_SINGLE_STAKE_BPS:
            raise ValueError(
                f"validator {r['operator']!r} holds >1/3 stake: BFT unsafe, "
                "rebalance before launch")
    return out


def quorum(validators):
    """BFT finality quorum: >2/3 stake. Returns dict for status pages."""
    total = sum(r["stake_orah"] for r in validators)
    return {"validators": len(validators), "total_stake_orah": total,
            "quorum_stake_orah": total * 2 / 3,
            "max_single_stake_bps": max(
                int(r["stake_orah"] * 10000 / total) for r in validators)}


def load_validator_set(path, min_validators=MIN_PHASE2_VALIDATORS):
    with open(path) as f:
        return validate_validator_set(json.load(f), min_validators)
