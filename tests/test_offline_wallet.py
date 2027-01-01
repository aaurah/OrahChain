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

    def test_bulk_print_save_pdf_password_gate_and_warnings(self):
        page = offline_wallet_html()
        for needle in ("Print / Save PDF paper wallets",
                       "one page per wallet", "public address + 12-word seed",
                       "Printer/PDF steals", "printer memory can steal",
                       "Own printer only", "Save to Files → On My iPhone",
                       "Fresh offline only for mainnet/original coins",
                       "online-generated seeds are DEMO/TESTNET ONLY",
                       "Optional password gate", "bulkPdfPassword",
                       "bulkPdfPassword2", "setBulkPdfGate",
                       "bulkPdfUnlockPassword", "unlockBulkPdf", "lockBulkPdf",
                       "does <b>not</b> encrypt the paper or PDF",
                       "paperPasswordHash", "paperPasswordMatches",
                       "bulkPdfAck", 'id="printBulkPdf" class="secondary" disabled',
                       "offlineBulkPaperWalletsHtml", "window.print()",
                       "afterprint", "bulkPrintArea", "printing-bulk",
                       "page-break-after:always",
                       "bulkPdfSavedAck", "clearBulkSeeds",
                       "Clear all seeds + unlock public addresses export",
                       "Public addresses export below is separate"):
            self.assertIn(needle, page, needle)
        bulk_js = page.split("Bulk offline:", 1)[1]
        self.assertNotIn("demoWalletsExcel(", bulk_js)
        self.assertNotIn("privateKey", bulk_js)

    def test_bulk_pdf_html_pages_and_cleared_seed_rejected(self):
        script = f"""
const w = require({json.dumps(ROOT + "/wallet/wallet.js")});
(async () => {{
  const bulk = await w.generateOfflineBulkWallets(3, 3);
  const html = w.offlineBulkPaperWalletsHtml(bulk);
  let clearedRejected = false;
  try {{
    w.offlineBulkPaperWalletsHtml([{{...bulk[0], phrase: null}}]);
  }} catch (e) {{ clearedRejected = /already hidden/.test(e.message); }}
  const gate = await w.paperPasswordHash("correct horse battery");
  console.log(JSON.stringify({{
    pages: (html.match(/paper-page/g) || []).length,
    labels: [3,4,5].every(n => html.includes("Paper Wallet " + n)),
    addresses: bulk.every(x => html.includes(x.address)),
    seeds: bulk.every(x => x.phrase.split(" ").every((word,i) =>
      html.includes((i+1) + ". " + word))),
    warnings: html.includes("printer memory can steal") &&
      html.includes("Fresh offline only for mainnet") &&
      html.includes("DEMO/TESTNET ONLY"),
    noPrivateKeyField: !html.includes("Private key (SECRET)"),
    clearedRejected,
    gateOk: await w.paperPasswordMatches("correct horse battery", gate),
    gateBad: await w.paperPasswordMatches("wrong password", gate)
  }}));
}})();"""
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout),
                         {"pages": 3, "labels": True, "addresses": True,
                          "seeds": True, "warnings": True,
                          "noPrivateKeyField": True, "clearedRejected": True,
                          "gateOk": True, "gateBad": False})

    def test_single_click_86_pdf_top_button(self):
        page = offline_wallet_html()
        for needle in ("Single click: 86 wallets PDF",
                       "oneClickOfflineAck", "oneClickPdfAck",
                       'id="oneClick86Pdf" class="one-click" disabled',
                       "Create 86 wallets + PDF", "labels 3–88",
                       "No extra steps", "generateBulkWallets(86, 3)",
                       "printBulkPdfNow()", "oneClickExport",
                       "Copy 86 public addresses only",
                       "Download 86 public addresses CSV only",
                       "Download 86 public addresses text only",
                       "oneClickPdfSavedAck", "oneClickClearSeeds",
                       "anyone with the paper/PDF/printer copy can steal",
                       "no network calls"):
            self.assertIn(needle, page, needle)
        # top card comes before the save-page and single-wallet cards
        self.assertLess(page.index("Single click: 86 wallets PDF"),
                        page.index("1. Save this page before offline"))
        self.assertLess(page.index("Single click: 86 wallets PDF"),
                        page.index("2. Create offline wallet"))
        bulk_js = page.split("/* Single click:", 1)[1]
        self.assertNotIn("demoWalletsExcel(", bulk_js)
        self.assertNotIn("privateKey", bulk_js)

    def test_actual_pdf_file_ios_save_flow(self):
        page = offline_wallet_html()
        for needle in ("offlineBulkPaperWalletsPdf", "saveBulkPdfFile",
                       "application/pdf", "orahchain-86-paper-wallets-3-88-SECRET.pdf",
                       "oneClickSavePdf", "Save PDF file (86 wallets)",
                       "oneClickPrintFallback", "Print fallback",
                       "downloadBulkPdfFile", "Save to Files → On My iPhone",
                       "not iCloud", "Save cancelled", "do not close page",
                       "PDF download blocked", "navigator.share",
                       "canShare", "AbortError"):
            self.assertIn(needle, page, needle)
        script = f"""
const w = require({json.dumps(ROOT + "/wallet/wallet.js")});
(async () => {{
  const bulk = await w.generateOfflineBulkWallets();
  const pdf = Buffer.from(w.offlineBulkPaperWalletsPdf(bulk)).toString("latin1");
  let clearedRejected = false;
  try {{ w.offlineBulkPaperWalletsPdf([{{...bulk[0], phrase: null}}]); }}
  catch (e) {{ clearedRejected = /cannot make PDF/.test(e.message); }}
  console.log(JSON.stringify({{
    header: pdf.startsWith("%PDF-1.4"), eof: pdf.trimEnd().endsWith("%%EOF"),
    count86: pdf.includes("/Count 86"),
    pages: (pdf.match(/\/Type \/Page[^s]/g) || []).length,
    labels: pdf.includes("Paper Wallet 3") && pdf.includes("Paper Wallet 88"),
    addresses: bulk.every(x => pdf.includes(x.address)),
    seeds: bulk.every(x => x.phrase.split(" ").every(word => pdf.includes(word))),
    warnings: pdf.includes("anyone with this PDF can steal") &&
      pdf.includes("DEMO/TESTNET ONLY"),
    noPrivateKey: !pdf.includes("Private key"),
    sizeOk: pdf.length > 50000, clearedRejected
  }}));
}})();"""
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout),
                         {"header": True, "eof": True, "count86": True,
                          "pages": 86, "labels": True, "addresses": True,
                          "seeds": True, "warnings": True,
                          "noPrivateKey": True, "sizeOk": True,
                          "clearedRejected": True})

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
