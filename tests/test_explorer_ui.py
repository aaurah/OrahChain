import unittest
from orahchain.server import make_demo_chain
from orahchain.explorer_ui import (explorer_html, blocks_html, api_docs_html,
                                   signin_html, tools_html, settings_html)

class ExplorerUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chain, _ = make_demo_chain()
        cls.home = explorer_html(cls.chain, 6_300_000)

    def test_explorer_home_search_summary_blocks(self):
        for x in ["Explore the", "OrahChain", "Block, transaction, address or tag",
                  "Testnet Summary", "Latest Blocks", "Unconfirmed Tx",
                  "Circulating Supply", "Exchange Rate", "—",
                  "TESTNET LIVE", "Mainnet not launched",
                  "/api/address/", "/block/", "/api/tx/"]:
            self.assertIn(x, self.home)
        # truthful: no invented price/hashrate/difficulty, original branding
        for bad in ["WhatsOnChain", "Hashrate", "Difficulty", "BSV", "$0."]:
            self.assertNotIn(bad, self.home)

    def test_menu_network(self):
        for x in ["APIs", "Blocks", "Tools", "Settings", "Search",
                  "Testnet LIVE", "Mainnet — not launched", "Sign in"]:
            self.assertIn(x, self.home)

    def test_blocks_page(self):
        h = blocks_html(self.chain)
        self.assertIn("Latest", h); self.assertIn("Finalized", h)

    def test_api_docs_plans_preview_no_payment(self):
        h = api_docs_html()
        for x in ["Blockchain Data API", "Record Anchor API", "Broadcaster API",
                  "Free, always", "Professional", "Preview — no payment",
                  "No payment, no card", "/api/explorer", "curl"]:
            self.assertIn(x, h)
        self.assertNotIn("Stripe", h)

    def test_signin_preview_no_fake_auth(self):
        h = signin_html()
        for x in ["Sign in to OrahChain", "PREVIEW ONLY", "no password or email is collected",
                  "GitHub", "Google", "Open Wallet"]:
            self.assertIn(x, h)
        self.assertIn("disabled", h)
        self.assertNotIn("<form", h)

    def test_mobile_compact_alignment(self):
        for x in ["-webkit-text-size-adjust:100%","flex-wrap:nowrap",
                  ".signin{font-size:14px","white-space:nowrap",
                  "h1{font-size:31px",".search input{font-size:16px",
                  "grid-template-columns:repeat(3,minmax(0,1fr))",
                  ".bcard{padding:11px 9px"]:
            self.assertIn(x,self.home)
        self.assertIn("<span class=net>Testnet</span>",self.home)

    def test_tools_settings(self):
        self.assertIn("unit converter", tools_html())
        self.assertIn("Address format check", tools_html())
        self.assertIn("Mainnet — not launched", settings_html())

if __name__ == "__main__":
    unittest.main()
