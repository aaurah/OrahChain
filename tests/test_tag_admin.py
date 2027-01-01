import hashlib
import http.client
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.parse
from unittest.mock import patch

from orahchain.core import COIN, Tx
from orahchain.server import (_admin_authorized, _admin_session_value,
                              make_demo_chain)
from orahchain.tag_admin import (admin_html, admin_locked_html, classify_tx,
                                 tag_stats, tag_stats_html)


class TagStats(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chain, cls.wallets = make_demo_chain()
        alice, bob = cls.wallets["alice"], cls.wallets["bob"]

        def send(sender, to, amount, data=None):
            tx = Tx(sender=sender.address, to=to, amount=amount,
                    nonce=cls.chain.nonce(sender.address) + sum(
                        1 for t in cls.chain.mempool
                        if t.sender == sender.address),
                    data=data or {}).sign_with(sender)
            cls.chain.submit(tx)
            return tx

        send(alice, bob.address, 100 * COIN)                 # faucet
        send(bob, alice.address, 2 * COIN)                   # transfer
        send(alice, "", 0, {"deploy": "token"})              # deploy
        cls.chain.produce_block()
        contract = next(iter(cls.chain.contracts))
        send(alice, contract, 0,
             {"method": "mint", "args": {"to": alice.address, "amount": 10}})
        send(bob, alice.address, COIN,
             {"tag": "my-game", "app": "My Game", "category": "Gaming"})
        cls.chain.produce_block()
        # Mempool tx must be excluded from confirmed stats.
        send(bob, alice.address, COIN)

    def test_truthful_classification_and_totals(self):
        stats = tag_stats(self.chain, self.wallets["alice"].address, "all")
        self.assertEqual(stats["confirmed_txs_all_time"], 5)
        self.assertEqual(stats["tx_count"], 5)
        self.assertEqual(stats["mempool_txs_excluded"], 1)
        by_tag = {r["tag"]: r for r in stats["leaderboard"]}
        self.assertEqual(by_tag["faucet"]["tx_count"], 1)
        self.assertEqual(by_tag["transfer"]["tx_count"], 1)
        self.assertEqual(by_tag["deploy:token"]["category"], "Smart Contract")
        self.assertEqual(by_tag["call:mint"]["app"], "Token Contract")
        self.assertFalse(by_tag["app:my-game"]["verified"])
        self.assertEqual(sum(b["tx"] for b in stats["series"]), 5)

    def test_range_category_and_tag_filters(self):
        faucet = self.wallets["alice"].address
        self.assertEqual(tag_stats(self.chain, faucet, "24h")["tx_count"], 5)
        gaming = tag_stats(self.chain, faucet, "all", "Gaming")
        self.assertEqual(gaming["tx_count"], 1)
        tagged = tag_stats(self.chain, faucet, "all", tag="app:my-game")
        self.assertEqual(tagged["leaderboard"][0]["app"], "My Game")
        bad = tag_stats(self.chain, faucet, "nonsense", "Nope")
        self.assertEqual((bad["range"], bad["category"]), ("24h", "all"))

    def test_declared_tag_cannot_impersonate_builtin(self):
        tx = {"sender": self.wallets["alice"].address, "to": "0x" + "1" * 40,
              "data": {"tag": "faucet", "app": "<script>x</script>",
                       "category": "Faucet"}}
        tag = classify_tx(tx, self.wallets["alice"].address)
        self.assertEqual(tag["tag"], "app:faucet")
        self.assertFalse(tag["verified"])

    def test_tag_page_charts_leaderboard_preview(self):
        page = tag_stats_html(self.chain, self.wallets["alice"].address, "all")
        for text in ["Tag", "Stats", "Leaderboard", "Tags categories",
                     "OrahChain Faucet", "Wallet Transfer", "My Game",
                     "unverified self-declared", "Tag My App",
                     "not submitted, registered or verified",
                     "genesis allocations not counted", "24H", "3Y"]:
            self.assertIn(text, page)
        for bad in ["WhatsOnChain", "BSV", "OP_RETURN", "bitcom"]:
            self.assertNotIn(bad, page)
        self.assertIn("<svg", page)
        self.assertIn("grid-template-columns:repeat(3,minmax(0,1fr))", page)


class AdminPanel(unittest.TestCase):
    def test_locked_pages_show_no_stats_or_secrets(self):
        locked = admin_locked_html(False)
        self.assertIn("locked and not configured", locked)
        self.assertIn("ORAHCHAIN_ADMIN_TOKEN_SHA256", locked)
        self.assertNotIn("Faucet healthy", locked)
        login = admin_locked_html(True)
        self.assertIn("Admin token", login)
        self.assertIn("Never enter a seed phrase", login)
        self.assertNotIn("Demo validator 0", login)

    def test_bearer_and_session_auth(self):
        token = "test-only-admin-token-123456"
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        with patch.dict(os.environ,
                        {"ORAHCHAIN_ADMIN_TOKEN_SHA256": token_hash}):
            self.assertTrue(_admin_authorized(
                {"Authorization": f"Bearer {token}"}))
            self.assertFalse(_admin_authorized(
                {"Authorization": "Bearer wrong-token-value"}))
            cookie = _admin_session_value(int(time.time()) + 600, token_hash)
            self.assertTrue(_admin_authorized(
                {"Cookie": f"orahchain_admin={cookie}"}))
            expired = _admin_session_value(int(time.time()) - 1, token_hash)
            self.assertFalse(_admin_authorized(
                {"Cookie": f"orahchain_admin={expired}"}))
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(_admin_authorized(
                {"Authorization": f"Bearer {token}"}))

    def test_dashboard_read_only_sections(self):
        data = {
            "stats": {"height": 2, "total_txs": 2, "mempool": 0,
                      "issued_orah": 7_840_100, "founder_live_orah": 6_300_000,
                      "finalized": True, "proposer": "0x" + "a" * 40,
                      "votes": 4},
            "alerts": [("warn2", "Mainnet not launched", "Gates remain.")],
            "validators": [{"address": "0x" + "b" * 40, "stake": 100,
                            "share": 25}],
            "faucet": {"address": "0x" + "c" * 40, "balance_orah": 999_800,
                       "tx_count": 2, "volume_orah": 200, "max_orah": 100,
                       "cooldown_s": 60, "rate_limit_entries": 2},
            "state": {"exists": True, "size_bytes": 123,
                      "updated": "2027-01-01 20:00:00"},
            "public": True, "tag_total": 2,
        }
        page = admin_html(data)
        for text in ["OWNER ONLY", "Admin", "Alerts", "Validators", "Faucet",
                     "Mainnet not launched", "No seeds or private keys"]:
            self.assertIn(text, page)


class ServerRoutes(unittest.TestCase):
    def test_tag_and_admin_routes_over_http(self):
        token = "test-only-admin-token-123456"
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ,
                   "ORAHCHAIN_STATE": os.path.join(tmp, "state.json"),
                   "ORAHCHAIN_ADMIN_TOKEN_SHA256":
                       hashlib.sha256(token.encode()).hexdigest()}
            proc = subprocess.Popen(
                [sys.executable, "-m", "orahchain.cli", "serve", "18746"],
                cwd=os.path.join(os.path.dirname(__file__), ".."),
                env=env, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL)
            try:
                def request(method, path, body=None, headers=None):
                    conn = http.client.HTTPConnection("127.0.0.1", 18746,
                                                      timeout=5)
                    conn.request(method, path, body=body, headers=headers or {})
                    response = conn.getresponse()
                    payload = response.read().decode()
                    result = (response.status, dict(response.getheaders()),
                              payload)
                    conn.close()
                    return result

                for _ in range(50):
                    try:
                        if request("GET", "/health")[0] == 200:
                            break
                    except OSError:
                        time.sleep(0.1)
                else:
                    self.fail("test server did not start")

                status, _, page = request("GET", "/tag-stats?range=all")
                self.assertEqual(status, 200)
                self.assertIn("Leaderboard", page)
                status, _, payload = request("GET", "/api/tag-stats?range=all")
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(payload)["network"], "testnet-demo")

                status, headers, page = request("GET", "/admin")
                self.assertEqual(status, 401)
                self.assertIn("noindex", headers["X-Robots-Tag"])
                self.assertNotIn("Faucet healthy", page)

                body = urllib.parse.urlencode({"token": token})
                status, headers, _ = request(
                    "POST", "/admin/login", body,
                    {"Content-Type": "application/x-www-form-urlencoded"})
                self.assertEqual(status, 303)
                cookie = headers["Set-Cookie"].split(";", 1)[0]
                self.assertIn("HttpOnly", headers["Set-Cookie"])
                self.assertIn("SameSite=Strict", headers["Set-Cookie"])

                status, _, page = request("GET", "/admin",
                                          headers={"Cookie": cookie})
                self.assertEqual(status, 200)
                self.assertIn("Admin", page)
                self.assertIn("Validators", page)
                self.assertIn("Faucet", page)
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()


if __name__ == "__main__":
    unittest.main()
