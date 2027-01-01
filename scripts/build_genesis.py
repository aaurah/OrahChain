#!/usr/bin/env python3
"""Build 88-wallet founder genesis from PUBLIC addresses only.

Usage:
  python3 scripts/build_genesis.py --demo            # testnet demo addresses
  python3 scripts/build_genesis.py addresses.json    # your 88 public addresses
Input JSON: ["0x...", ...] or {"addresses": [...]}. Exactly 88, unique.
Writes genesis/genesis.json + genesis/circulation.csv. Never input private
keys/seeds - public addresses only.
"""
import csv, io, json, sys
sys.path.insert(0, __file__.rsplit("/scripts/", 1)[0])
from orahchain.genesis import demo_addresses, genesis_document

def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--demo":
        doc = genesis_document(demo_addresses(), "testnet-demo")
    elif len(sys.argv) > 1:
        data = json.load(open(sys.argv[1]))
        addrs = data["addresses"] if isinstance(data, dict) else data
        doc = genesis_document(addrs, "mainnet-candidate")
    else:
        print(__doc__); return 2
    root = __file__.rsplit("/scripts/", 1)[0]
    with open(f"{root}/genesis/genesis.json", "w") as f:
        json.dump(doc, f, indent=2)
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["index", "label", "address", "amount_orah", "amount_base_units",
                "lock_years", "cliff_years", "network"])
    for r in doc["allocations"]:
        w.writerow([r["index"], r["label"], r["address"], f"{r['amount_orah']:.8f}",
                    r["amount_base_units"], 4, 1, doc["network"]])
    open(f"{root}/genesis/circulation.csv", "w").write(buf.getvalue())
    print(f"{doc['network']}: 88 wallets, total {doc['founder_total_orah']:,} ORAH "
          f"(30% of 21M), sums verified")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
