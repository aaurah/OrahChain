import os, unittest
from orahchain.server import HOME_HTML, top_wallets_html
ROOT=os.path.join(os.path.dirname(__file__),"..")
class PremiumUI(unittest.TestCase):
    def test_wallet_hero_clean_and_functions_kept(self):
        h=open(f"{ROOT}/wallet/index.html").read()
        for x in ["hero-balance","Beautiful. Simple. Yours.","backdrop-filter",
                  "lock-details","guided-details",'id="topBalance"','id="topCreate"',
                  'id="topRestore"','id="topGetFree"','id="topSend"',
                  "TESTNET ONLY","MAINNET NOT LAUNCHED — locked",
                  "never sent to a server"]:
            self.assertIn(x,h)
        self.assertLess(h.index("hero-balance"),h.index('id="topCreate"'))
        self.assertLess(h.index("easyTopCard"),h.index("Create offline wallet"))
    def test_wallet_mobile_compact(self):
        h=open(f"{ROOT}/wallet/index.html").read()
        for x in ["-webkit-text-size-adjust:100%","body{padding:11px 11px 40px;font-size:15.5px",
                  ".balance{font-size:38px}","button{font-size:16px;padding:14px 12px",
                  "input,textarea{font-size:16px;padding:13px 12px"]:
            self.assertIn(x,h)
    def test_home_premium_cards(self):
        for x in ["orb","stats","grid","beautiful, simple, yours","Wallet","Top Wallets (88)",
                  "TESTNET LIVE","Mainnet not launched"]:
            self.assertIn(x,HOME_HTML)
    def test_top_wallets_premium_mobile_cards(self):
        h=top_wallets_html()
        for x in ["rank","stats","MAINNET CANDIDATE ONLY","6,300,000 ORAH",
                  "@media(max-width:700px)","thead{display:none}","h1{font-size:34px}"]:
            self.assertIn(x,h)
if __name__=="__main__": unittest.main()
