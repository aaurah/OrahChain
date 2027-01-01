import json, os, subprocess, sys, tempfile, time, unittest, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from orahchain.core import COIN, Tx, Wallet
from orahchain.genesis import demo_addresses, split_allocation
from orahchain.server import make_demo_chain
from orahchain.store import load_into, save_chain

ROOT = os.path.join(os.path.dirname(__file__), "..")

class TestPersistentGenesis(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.state = os.path.join(self.dir, "state.json")

    def test_genesis_88_spendable_and_persists(self):
        chain, w = make_demo_chain(self.state)
        rows = split_allocation(demo_addresses())
        self.assertEqual(len(rows), 88)
        self.assertEqual(sum(chain.balance(r["address"]) for r in rows),
                         6_300_000 * COIN)
        # founder demo wallet 1 can actually spend its genesis balance
        founder = Wallet.from_seed("founder-testnet-1")
        self.assertEqual(founder.address, rows[0]["address"])
        tx = Tx(sender=founder.address, to=w["bob"].address, amount=7 * COIN,
                nonce=0).sign_with(founder)
        chain.submit(tx); chain.produce_block(); save_chain(chain, self.state)
        height, bob_bal = chain.height, chain.balance(w["bob"].address)
        # restart: fresh chain object loads persisted state
        chain2, w2 = make_demo_chain(self.state)
        self.assertEqual(chain2.height, height)
        self.assertEqual(chain2.balance(w2["bob"].address), bob_bal)
        self.assertEqual(chain2.balance(founder.address),
                         rows[0]["amount_base_units"] - 7 * COIN - 1000)
        ok, _ = chain2.validate_chain(); self.assertTrue(ok)

    def test_corrupt_state_fails_closed(self):
        chain, _ = make_demo_chain(self.state)
        with open(self.state, "w") as f: f.write("{not json")
        with self.assertRaises(Exception):
            make_demo_chain(self.state)

    def test_state_has_no_keys(self):
        make_demo_chain(self.state)
        text = open(self.state).read().lower()
        for bad in ("private_key", "seed_phrase", "mnemonic"):
            self.assertNotIn(bad, text)

class TestExplorerHttp(unittest.TestCase):
    def _serve(self, port):
        env = {**os.environ, "ORAHCHAIN_STATE": self.state,
               "ORAHCHAIN_PUBLIC": "1", "PYTHONPATH": ROOT}
        proc = subprocess.Popen(
            [sys.executable, "-m", "orahchain.cli", "serve", str(port)],
            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try:
                return proc, self._get(port, "/health")
            except Exception:
                time.sleep(0.2)
        proc.kill(); raise RuntimeError("server did not start")

    def _get(self, port, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as r:
            body = r.read().decode()
            return json.loads(body) if body.startswith("{") else body

    def _post(self, port, path, obj):
        req = urllib.request.Request(f"http://127.0.0.1:{port}{path}",
            data=json.dumps(obj).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read())

    def test_explorer_faucet_send_restart_persistence(self):
        self.state = os.path.join(tempfile.mkdtemp(), "state.json")
        port = 18746
        proc, health = self._serve(port)
        try:
            self.assertTrue(health["persistent"])
            self.assertTrue(health["genesis_loaded"])
            self.assertEqual(health["founder_wallets"], 88)
            self.assertEqual(health["founder_live_orah"], 6_300_000)
            explorer = self._get(port, "/explorer")
            self.assertIn("OrahChain Explorer", explorer)
            api = self._get(port, "/api/explorer")
            self.assertEqual(len(api["founder_balances"]), 88)
            genesis = self._get(port, "/genesis")
            self.assertTrue(genesis["genesis_loaded"])
            self.assertEqual(genesis["founder_live_orah"], 6_300_000)
            # faucet to a fresh wallet, then signed send from it
            user = Wallet.from_seed("explorer-test-user")
            friend = Wallet.from_seed("explorer-test-friend")
            self._post(port, "/demo/transfer",
                       {"to": user.address, "amount_orah": 100})
            for _ in range(50):
                if self._get(port, f"/balance/{user.address}")["balance_orah"] == 100:
                    break
                time.sleep(0.2)
            tx = Tx(sender=user.address, to=friend.address, amount=1 * COIN,
                    nonce=0).sign_with(user)
            from dataclasses import asdict
            sent = self._post(port, "/tx", asdict(tx))
            for _ in range(50):
                if self._get(port, f"/balance/{friend.address}")["balance_orah"] == 1:
                    break
                time.sleep(0.2)
            addr = self._get(port, f"/api/address/{friend.address}")
            self.assertEqual(addr["balance_orah"], 1)
            self.assertEqual(len(addr["txs"]), 1)
            txview = self._get(port, f"/api/tx/{sent['tx']}")
            self.assertEqual(txview["amount_orah"], 1)
            height_before = self._get(port, "/health")["height"]
            self.assertGreaterEqual(height_before, 2)
        finally:
            proc.terminate(); proc.wait(timeout=10)
        # restart on same state file: balances + height survive
        proc, health = self._serve(port)
        try:
            self.assertEqual(health["height"], height_before)
            self.assertEqual(
                self._get(port, f"/balance/{friend.address}")["balance_orah"], 1)
            self.assertEqual(health["founder_live_orah"], 6_300_000)
        finally:
            proc.terminate(); proc.wait(timeout=10)

if __name__ == "__main__":
    unittest.main()
