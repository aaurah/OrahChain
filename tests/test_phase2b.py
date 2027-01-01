import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class Phase2b(unittest.TestCase):
    def test_params(self):
        p = json.loads((ROOT/"geth/config/chain-params.json").read_text())
        self.assertEqual(p["chain_id"], 777001)
        self.assertEqual(p["native_coin"]["decimals"], 18)
        self.assertIn("testnet", p["status"])
    def test_genesis_builder_exact(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)/"genesis.json"
            r = subprocess.run([sys.executable, str(ROOT/"geth/scripts/build_geth_genesis.py"),
                "--alloc", str(ROOT/"genesis/genesis.json"),
                "--signers", str(ROOT/"geth/validators/validators.example.json"),
                "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            g = json.loads(out.read_text())
            self.assertEqual(g["config"]["chainId"], 777001)
            self.assertEqual(len(g["alloc"]), 88)
            total = sum(int(v["balance"]) for v in g["alloc"].values())
            self.assertEqual(total, 6_300_000 * 10**18)
            # Clique extradata: 32 vanity + 7*20 signers + 65 seal
            self.assertEqual((len(g["extraData"]) - 2)//2, 32 + 7*20 + 65)
    def test_secret_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d)/"bad.json"; bad.write_text(json.dumps({"validators":[{"signer_address":"0x"+"0"*40,"private_key":"x"}]}))
            r = subprocess.run([sys.executable, str(ROOT/"geth/scripts/build_geth_genesis.py"),
                "--alloc", str(ROOT/"genesis/genesis.json"), "--signers", str(bad),
                "--out", str(Path(d)/"o.json")], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
if __name__ == "__main__":
    unittest.main()
