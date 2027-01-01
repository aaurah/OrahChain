import json, os, re, subprocess, sys, unittest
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

    def test_bulk_86_pdf_option_removed_single_create_import_only(self):
        page = offline_wallet_html()
        for forbidden in ("Single click: 86 wallets PDF", "Create 86 wallets",
                          "Create many offline wallets", "oneClick", "bulkCount",
                          "bulkStart", "createBulk", "generateOfflineBulkWallets",
                          "offlineBulkPaperWalletsHtml",
                          "offlineBulkPaperWalletsPdf", "publicAddressesCsv",
                          "publicAddressesText", "Print / Save PDF paper wallets",
                          "labels 3"):
            self.assertNotIn(forbidden, page, forbidden)
        for needle in ("2. Create offline wallet", "3. Import offline wallet",
                       "importOfflineAck", "importSeed", "importOffline",
                       "Import seed — show public address", "importAddr",
                       "copyImportAddr", "privateKeyFromMnemonic",
                       "never paste a mainnet seed into an online website",
                       "Seed box cleared"):
            self.assertIn(needle, page, needle)
        self.assertIn('id="importOffline" disabled', page)
        # import clears the seed box before deriving the address
        handler = page.split('$("importOffline").onclick', 1)[1]
        self.assertLess(handler.index('$("importSeed").value = "";'),
                        handler.index("privateKeyFromMnemonic(phrase)"))

    def test_single_import_derives_same_address_no_network(self):
        script = f"""
const w = require({json.dumps(ROOT + "/wallet/wallet.js")});
(async () => {{
  const made = await w.createWalletWithSeed();
  const priv = await w.privateKeyFromMnemonic(made.phrase);
  console.log(JSON.stringify({{
    same: (await w.addressOf(priv)) === (await w.addressOf(made.priv)),
    words12: made.phrase.split(" ").length === 12,
    bulkGone: !("generateOfflineBulkWallets" in w) &&
      !("offlineBulkPaperWalletsPdf" in w)
  }}));
}})();"""
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout),
                         {"same": True, "words12": True, "bulkGone": True})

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
