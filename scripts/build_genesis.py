#!/usr/bin/env python3
"""Build 88-wallet founder genesis from PUBLIC addresses only.

Usage:
  python3 scripts/build_genesis.py --demo            # testnet demo addresses
  python3 scripts/build_genesis.py addresses.json    # 88 public addresses
  python3 scripts/build_genesis.py addresses.json --network mainnet-candidate --out-dir /tmp/genesis
  python3 scripts/build_genesis.py --verify genesis/genesis.json
Input JSON: ["0x...", ...] or {"addresses": [...]}. Exactly 88, unique.
Any secret-like field (private/seed/mnemonic/password) is rejected.
Writes genesis.json + circulation.csv with SHA-256 checksum to publish.
Never input private keys/seeds - public addresses only. A mainnet-candidate
file is NOT a mainnet launch: audit/legal/validators/genesis ceremony and
Parminder's explicit launch tap are still required (PHASE2.md).
"""
import csv, io, json, os, sys
sys.path.insert(0, __file__.rsplit("/scripts/", 1)[0])
from orahchain.genesis import (demo_addresses, extract_public_addresses,
                               genesis_document, verify_genesis_document)

def main(argv):
    root = __file__.rsplit("/scripts/", 1)[0]
    network, out_dir, args = None, f"{root}/genesis", []
    i = 0
    while i < len(argv):
        if argv[i] == "--network":
            network = argv[i + 1]; i += 2
        elif argv[i] == "--out-dir":
            out_dir = argv[i + 1]; i += 2
        else:
            args.append(argv[i]); i += 1
    if args and args[0] == "--verify":
        doc = json.load(open(args[1]))
        ok, why = verify_genesis_document(doc)
        print(f"{'OK' if ok else 'FAIL'}: {why} "
              f"network={doc.get('network')} checksum={doc.get('checksum_sha256')}")
        return 0 if ok else 1
    if args and args[0] == "--demo":
        doc = genesis_document(demo_addresses(), network or "testnet-demo")
    elif args:
        addrs = extract_public_addresses(json.load(open(args[0])))
        doc = genesis_document(addrs, network or "mainnet-candidate")
    else:
        print(__doc__); return 2
    os.makedirs(out_dir, exist_ok=True)
    with open(f"{out_dir}/genesis.json", "w") as f:
        json.dump(doc, f, indent=2)
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["index", "label", "address", "amount_orah", "amount_base_units",
                "lock_years", "cliff_years", "network"])
    for r in doc["allocations"]:
        w.writerow([r["index"], r["label"], r["address"], f"{r['amount_orah']:.8f}",
                    r["amount_base_units"], 4, 1, doc["network"]])
    open(f"{out_dir}/circulation.csv", "w").write(buf.getvalue())
    ok, why = verify_genesis_document(doc)
    assert ok, why
    print(f"{doc['network']}: 88 wallets, total {doc['founder_total_orah']:,} ORAH "
          f"(30% of 21M), sums verified, checksum_sha256={doc['checksum_sha256']}")
    print(f"wrote {out_dir}/genesis.json + circulation.csv")
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
