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
    def test_alloc_devnet_matches_demo_and_candidate_is_separate(self):
        demo = {r["address"].lower() for r in json.loads((ROOT/"genesis/genesis.json").read_text())["allocations"]}
        alloc = {r["address"].lower() for r in json.loads((ROOT/"geth/config/alloc.devnet.json").read_text())["allocations"]}
        cand_doc = json.loads((ROOT/"genesis/mainnet-candidate/genesis.json").read_text())
        cand = {r["address"].lower() for r in cand_doc["allocations"]}
        self.assertEqual(alloc, demo)
        self.assertEqual(len(cand), 88)
        self.assertFalse(cand & demo)
        self.assertEqual(sum(r["amount_base_units"] for r in cand_doc["allocations"]), 630_000_000_000_000)
    def test_local_ci_and_templates(self):
        self.assertTrue((ROOT/"scripts/ci_local.sh").exists())
        for n in ["orahchain-ci.yml", "orahchain-repo-ci.yml", "README.md"]:
            self.assertTrue((ROOT/"geth/ci"/n).exists(), n)
        up = (ROOT/"geth/scripts/devnet_up.sh").read_text()
        self.assertNotIn("change-me", up)  # random local password, never known value
        self.assertIn("ORAHCHAIN_DEVNET_ALLOC", up)
        self.assertIn("alloc.devnet.json", (ROOT/"geth/ci/orahchain-ci.yml").read_text())
        self.assertIn("ci_local.sh", (ROOT/"geth/ci/orahchain-repo-ci.yml").read_text())
if __name__ == "__main__":
    unittest.main()
