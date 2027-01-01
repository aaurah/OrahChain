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

    def test_bulk_offline_86_public_export_only(self):
        page = offline_wallet_html()
        for needle in ("Create many offline wallets together",
                       'id="bulkCount" value="86"', 'id="bulkStart" value="3"',
                       "bulkOfflineAck", "createBulk", "Generate offline wallets",
                       "Reveal seed for Wallet", "paper/metal", "tick",
                       "Copy public addresses only",
                       "Download public addresses CSV only",
                       "Download public addresses text only",
                       "No seed Excel for mainnet",
                       "seed/private-key Excel file is DEMO/TESTNET ONLY",
                       "public addresses only", "generateOfflineBulkWallets",
                       "publicAddressesCsv", "publicAddressesText"):
            self.assertIn(needle, page, needle)
        self.assertIn('id="createBulk" disabled', page)
        self.assertIn('id="copyBulkPublic" class="secondary" disabled', page)
        # bulk export path must not call the demo seed-Excel exporter
        bulk_js = page.split("Bulk offline:", 1)[1]
        self.assertNotIn("demoWalletsExcel(", bulk_js)
        self.assertNotIn("privateKey", bulk_js)

    def test_bulk_generation_and_public_exports_no_seeds(self):
        script = f"""
const w = require({json.dumps(ROOT + "/wallet/wallet.js")});
(async () => {{
  const bulk = await w.generateOfflineBulkWallets();
  const csv = w.publicAddressesCsv(bulk);
  const text = w.publicAddressesText(bulk);
  let bad = 0;
  for (const args of [[0,3],[201,3],[2.5,3],[86,0],[86,"x"]]) {{
    try {{ await w.generateOfflineBulkWallets(args[0], args[1]); }} catch (e) {{ bad++; }}
  }}
  const seedLeak = bulk.some(x => csv.includes(x.phrase) || text.includes(x.phrase));
  console.log(JSON.stringify({{count: bulk.length,
    first: bulk[0].number, last: bulk[bulk.length-1].number,
    unique: new Set(bulk.map(x=>x.address)).size,
    phrases12: bulk.every(x=>x.phrase.split(" ").length===12),
    noPriv: bulk.every(x=>!("privateKey" in x)),
    csvLines: csv.trim().split("\\n").length,
    csvHeader: csv.startsWith("number,public_address\\n3,0x"),
    textFirst: text.startsWith("3. 0x"), textLast: text.includes("\\n88. 0x"),
    seedLeak, bad}}));
}})();"""
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        r = json.loads(out.stdout)
        self.assertEqual(r, {"count": 86, "first": 3, "last": 88,
                             "unique": 86, "phrases12": True, "noPriv": True,
                             "csvLines": 87, "csvHeader": True,
                             "textFirst": True, "textLast": True,
                             "seedLeak": False, "bad": 5})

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
