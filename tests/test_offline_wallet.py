import os, re, sys, unittest
sys.path.insert(0, __file__.rsplit("/tests/", 1)[0])
from orahchain.server import offline_wallet_html

ROOT = __file__.rsplit("/tests/", 1)[0]

class TestOfflineWallet(unittest.TestCase):
    def test_standalone_no_network_calls(self):
        page = offline_wallet_html()
        # wallet.js is inlined; no placeholder, no external resources
        self.assertNotIn("__ORAHCHAIN_WALLET_JS__", page)
        self.assertIn("createWalletWithSeed", page)
        self.assertIn("BIP39_WORDS", page)
        for forbidden in ("fetch(", "XMLHttpRequest", "WebSocket",
                          "sendBeacon", "<script src", "<link",
                          "http://", "https://"):
            self.assertNotIn(forbidden, page, forbidden)
        self.assertIn("connect-src 'none'", page)
        self.assertIn("default-src 'none'", page)

    def test_easy_offline_flow_and_warnings(self):
        page = offline_wallet_html()
        for needle in ("Create offline wallet", "Download offline page",
                       "Save to Files", "airplane mode ON",
                       "Online-generated seed is NOT mainnet",
                       "Fresh offline only", "Never share seed",
                       "offlineAck", "createOffline", "paperSaved",
                       "I wrote the 12 words on paper",
                       "Copy public address", "offlineAddr",
                       "public address only", "does not create original coins"):
            self.assertIn(needle, page, needle)
        # generate gated by offline acknowledgement; hide gated by paper tick
        self.assertIn('id="createOffline" disabled', page)
        self.assertIn('id="hideSeed" disabled', page)
        # download disabled after seed exists so seed is not saved into file
        self.assertIn('$("downloadPage").disabled = true', page)

    def test_server_route_and_wallet_link(self):
        server = open(f"{ROOT}/orahchain/server.py").read()
        self.assertIn('"/wallet/offline"', server)
        self.assertIn("offline_wallet_html()", server)
        wallet = open(f"{ROOT}/wallet/index.html").read()
        self.assertIn("Create offline wallet", wallet)
        self.assertIn('href="/wallet/offline"', wallet)
        self.assertTrue(os.path.exists(f"{ROOT}/wallet/offline.html"))

if __name__ == "__main__":
    unittest.main()
