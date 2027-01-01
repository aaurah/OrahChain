#!/usr/bin/env python3
"""Validate a public validator registry. Public data only, never keys.

Usage: python3 scripts/validate_validators.py config/validators.example.json
"""
import json, sys
sys.path.insert(0, __file__.rsplit("/scripts/", 1)[0])
from orahchain.validators import load_validator_set, quorum

def main():
    if len(sys.argv) < 2:
        print(__doc__); return 2
    rows = load_validator_set(sys.argv[1])
    print(json.dumps({"validators": rows, "quorum": quorum(rows)}, indent=2))
    print(f"OK: {len(rows)} independent validators, quorum >2/3 stake, "
          "no single validator >1/3")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
