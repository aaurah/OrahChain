#!/usr/bin/env bash
# Local CI mirror: everything GitHub Actions would check, without needing
# workflow permission. Testnet/candidate only. No mainnet, no secrets,
# no network, no spend. Run from anywhere: bash scripts/ci_local.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
echo "== unit tests =="
python3 -m unittest discover -s tests
echo "== genesis verify (demo + 88 candidate, public addresses only) =="
python3 scripts/build_genesis.py --verify genesis/genesis.json
python3 scripts/build_genesis.py --verify genesis/mainnet-candidate/genesis.json
echo "== geth genesis conversion smoke (devnet alloc + candidate alloc) =="
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
python3 geth/scripts/build_geth_genesis.py \
  --alloc geth/config/alloc.devnet.json \
  --signers geth/validators/validators.example.json \
  --out "$TMP/genesis.devnet.json"
python3 geth/scripts/build_geth_genesis.py \
  --alloc genesis/mainnet-candidate/genesis.json \
  --signers geth/validators/validators.example.json \
  --out "$TMP/genesis.candidate.json"
python3 - "$TMP" <<'PY'
import json, sys
for name in ("genesis.devnet.json", "genesis.candidate.json"):
    g = json.load(open(f"{sys.argv[1]}/{name}"))
    assert g["config"]["chainId"] == 777001, name
    assert len(g["alloc"]) == 88, name
    total = sum(int(v["balance"]) for v in g["alloc"].values())
    assert total == 6_300_000 * 10**18, (name, total)
    assert (len(g["extraData"]) - 2) // 2 == 32 + 7 * 20 + 65, name
    print(f"{name}: 88 allocs, 6,300,000 ORAH exact, chainId 777001, 7 signers OK")
# candidate must not overlap the public demo keys
demo = {r["address"].lower() for r in json.load(open("genesis/genesis.json"))["allocations"]}
cand = {r["address"].lower() for r in json.load(open("genesis/mainnet-candidate/genesis.json"))["allocations"]}
alloc = {r["address"].lower() for r in json.load(open("geth/config/alloc.devnet.json"))["allocations"]}
assert alloc == demo, "alloc.devnet.json must equal the demo genesis"
assert len(cand) == 88 and not (cand & demo), "candidate overlaps demo or not 88 unique"
print("alloc.devnet == demo genesis; candidate 88 unique, zero demo overlap OK")
PY
echo "== shell + python syntax =="
python3 geth/scripts/validate_onboarding.py \
  geth/validators/application.example.json --allow-example >/dev/null
echo "validator onboarding template OK (placeholder rejected for real use)"
for f in geth/scripts/devnet_up.sh geth/scripts/devnet_up_all.sh geth/scripts/devnet_down.sh scripts/ci_local.sh; do
  bash -n "$f"; echo "bash -n $f OK"
done
python3 -m compileall -q orahchain geth/scripts scripts tests
echo "compileall OK"
echo "== CI workflow templates parse (activation still needs workflow permission) =="
python3 - <<'PY'
try:
    import yaml
except ImportError:
    print("pyyaml not installed - template parse skipped (not a failure)")
else:
    for p in ("geth/ci/orahchain-ci.yml", "geth/ci/orahchain-repo-ci.yml"):
        d = yaml.safe_load(open(p))
        assert d["name"] and d["jobs"], p
        print(p, "parses OK")
PY
echo "== secret scan (tracked text, public addresses only) =="
# Fail on key material / seed fields. Public 0x addresses are expected.
# tests/ excluded: fixtures intentionally use dummy secret-like fields to
# prove rejection; they contain no real keys/seeds.
if grep -RInE "BEGIN (RSA |EC )?PRIVATE KEY|\"(private_key|seed_phrase|mnemonic)\"[[:space:]]*:" \
     --exclude-dir=__pycache__ --exclude-dir=.devnet --exclude-dir=data \
     genesis geth orahchain scripts wallet config *.md 2>/dev/null; then
  echo "SECRET-LIKE CONTENT FOUND - stop, do not commit/push" >&2; exit 1
fi
echo "secret scan clean"
echo "LOCAL CI PASS (testnet/candidate only - not a mainnet launch)"
