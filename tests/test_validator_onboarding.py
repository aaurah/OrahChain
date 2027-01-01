"""Validator onboarding pack + multi-signer devnet script tests."""
import importlib.util, json, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "validate_onboarding", ROOT / "geth/scripts/validate_onboarding.py")
vo = importlib.util.module_from_spec(spec); spec.loader.exec_module(vo)

REAL = {
    "operator": "sydney-operator-a",
    "signer_address": "0x" + "ab" * 20,
    "enode": "enode://" + "cd" * 64 + "@node.example.com:30303",
    "region": "au-sydney", "endpoint": "https://node.example.com",
    "commission_bps": 500, "independence_attestation": True,
}


class Onboarding(unittest.TestCase):
    def test_pack_and_template_exist(self):
        pack = (ROOT / "geth/validators/ONBOARDING.md").read_text()
        for needle in ["testnet only", "Mainnet is", "ever ask",
                       ">=7 independent", "30303", "rpc_health.py",
                       "devnet_up_all.sh", "no rewards"]:
            self.assertIn(needle, pack)
        self.assertTrue((ROOT / "geth/validators/application.example.json").exists())

    def test_example_shape_ok_but_placeholder_rejected(self):
        doc = json.loads((ROOT / "geth/validators/application.example.json").read_text())
        vo.validate_application(doc, allow_example=True)
        with self.assertRaises(ValueError):
            vo.validate_application(doc)  # real applications: no placeholders

    def test_real_application_ok(self):
        row = vo.validate_application(dict(REAL))
        self.assertEqual(row["operator"], "sydney-operator-a")

    def test_secret_fields_rejected(self):
        for field in ["private_key", "seed_phrase", "password", "keystore"]:
            doc = dict(REAL); doc[field] = "x"
            with self.assertRaises(ValueError, msg=field):
                vo.validate_application(doc)

    def test_bad_enode_attestation_commission_rejected(self):
        for patch in [{"enode": "enode://short@host:30303"},
                      {"independence_attestation": False},
                      {"commission_bps": 5000},
                      {"endpoint": "http://node.example.com"},
                      {"signer_address": "0x1234"}]:
            doc = dict(REAL); doc.update(patch)
            with self.assertRaises(ValueError, msg=str(patch)):
                vo.validate_application(doc)

    def test_multi_signer_scripts(self):
        up_all = (ROOT / "geth/scripts/devnet_up_all.sh").read_text()
        for needle in ["bootnodes", "signers.json", "rpc_health.py",
                       "for i in 2 3 4 5 6 7"]:
            self.assertIn(needle, up_all)
        self.assertNotIn("change-me", up_all)
        down = (ROOT / "geth/scripts/devnet_down.sh").read_text()
        self.assertIn("for i in 1 2 3 4 5 6 7", down)


if __name__ == "__main__":
    unittest.main()
