import json, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
class Devnet(unittest.TestCase):
    def test_genesis(self):
        g = json.loads((ROOT/"geth/devnet/genesis.devnet.json").read_text())
        self.assertEqual(g["config"]["chainId"], 777001)
        self.assertEqual(len(g["alloc"]), 88)
        self.assertEqual(sum(int(v["balance"]) for v in g["alloc"].values()), 6_300_000*10**18)
        self.assertEqual((len(g["extraData"])-2)//2, 32+7*20+65)
    def test_wallet_params(self):
        w = json.loads((ROOT/"geth/wallet/add-network.json").read_text())
        self.assertEqual(int(w["params"][0]["chainId"], 16), 777001)
    def test_no_secrets_and_gitignore(self):
        self.assertIn(".devnet/", (ROOT/".gitignore").read_text())
        for p in (ROOT/"geth").rglob("*"):
            if p.is_file():
                t = p.read_text(errors="ignore")
                self.assertNotIn("BEGIN PRIVATE KEY", t, str(p))
    def test_scripts_exist(self):
        for n in ["devnet_up.sh","devnet_down.sh","rpc_health.py","make_devnet_signers.py"]:
            self.assertTrue((ROOT/"geth/scripts"/n).exists(), n)
if __name__ == "__main__":
    unittest.main()
