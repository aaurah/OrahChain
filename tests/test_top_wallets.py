import unittest
from orahchain.server import HOME_HTML, top_wallets, top_wallets_html

class TopWallets(unittest.TestCase):
    def test_88_ranked_total(self):
        d=top_wallets()
        self.assertEqual(d["wallets"],88)
        self.assertEqual(d["total_orah"],6300000)
        self.assertFalse(d["launched"])
        self.assertEqual([r["rank"] for r in d["rows"]],list(range(1,89)))
        amounts=[r["amount_base_units"] for r in d["rows"]]
        self.assertEqual(amounts,sorted(amounts,reverse=True))
        self.assertEqual(len({r["address"] for r in d["rows"]}),88)
    def test_html_warning_links(self):
        h=top_wallets_html()
        for x in ["MAINNET CANDIDATE ONLY","mainnet not launched","6,300,000 ORAH",
                  "href=/wallet","href=/explorer","71,590.90909091 ORAH"]:
            self.assertIn(x,h)
        self.assertNotIn("seed phrase",h.lower().replace("no original",""))
    def test_home_links(self):
        for x in ["href=/wallet","href=/wallet/offline","href=/explorer",
                  "href=/top-wallets","href=/genesis","href=/health",
                  "TESTNET LIVE","Mainnet not launched"]:
            self.assertIn(x,HOME_HTML)
if __name__=="__main__": unittest.main()
