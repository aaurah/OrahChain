import json, os, subprocess, sys, unittest
sys.path.insert(0, __file__.rsplit("/tests/", 1)[0])
from orahchain.core import COIN, verify_sig, canon
from orahchain.genesis import (demo_addresses, genesis_document,
                               split_allocation, FOUNDER_TOTAL)

ROOT = __file__.rsplit("/tests/", 1)[0]

class TestGenesis88(unittest.TestCase):
    def test_88_split_exact_total(self):
        rows = split_allocation(demo_addresses())
        self.assertEqual(len(rows), 88)
        self.assertEqual(sum(r["amount_base_units"] for r in rows), FOUNDER_TOTAL)
        self.assertEqual(FOUNDER_TOTAL, 6_300_000 * COIN)  # 30% of 21M
        for r in rows:
            self.assertEqual(r["vesting"]["lock_years"], 4)
            self.assertEqual(r["vesting"]["cliff_years"], 1)
            self.assertTrue(r["label"].startswith("Founder/Treasury"))

    def test_rejects_wrong_count_dupes_bad(self):
        with self.assertRaises(ValueError): split_allocation(demo_addresses()[:87])
        dup = demo_addresses(); dup[1] = dup[0]
        with self.assertRaises(ValueError): split_allocation(dup)
        bad = demo_addresses(); bad[0] = "not-an-address"
        with self.assertRaises(ValueError): split_allocation(bad)

    def test_demo_labelled_testnet_no_keys(self):
        doc = genesis_document(demo_addresses(), "testnet-demo")
        self.assertIn("TESTNET DEMO", doc["warning"])
        blob = json.dumps(doc).lower()
        self.assertNotIn("private", blob); self.assertNotIn("seed", blob)

    def test_mainnet_candidate_labelled_not_launch(self):
        doc = genesis_document(demo_addresses(), "mainnet-candidate")
        self.assertIn("MAINNET CANDIDATE ONLY", doc["warning"])
        self.assertIn("not a mainnet launch", doc["warning"])
        zero = demo_addresses(); zero[0] = "0x" + "0" * 40
        with self.assertRaises(ValueError): split_allocation(zero)

class TestWebWallet(unittest.TestCase):
    def test_no_cdn_no_key_upload(self):
        html = open(f"{ROOT}/wallet/index.html").read()
        js = open(f"{ROOT}/wallet/wallet.js").read()
        for blob in (html, js):
            self.assertNotIn("http://cdn", blob); self.assertNotIn("https://cdn", blob)
            self.assertNotIn("unpkg", blob); self.assertNotIn("jsdelivr", blob)
        self.assertIn("TESTNET ONLY", html)
        self.assertIn("never sent to a server", html)
        # only signed tx / faucet address leave the browser
        self.assertNotIn("priv", html.split('fetch(rpc() + "/tx"')[1].split("})")[0])

    def test_js_signing_matches_python(self):
        script = f"""
const w = require({json.dumps(ROOT + "/wallet/wallet.js")});
(async () => {{
  const priv = 123456789n;
  const addr = await w.addressOf(priv);
  const tx = {{sender: addr, to: "0x" + "1".repeat(40), amount: 150000000,
    fee: 1000, nonce: 0, data: {{}}, chain_id: w.CHAIN_ID}};
  const sig = await w.sign(priv, new TextEncoder().encode(w.canon(tx)));
  const backup = await w.exportEncrypted(priv, "test-password");
  const back = await w.importEncrypted(backup, "test-password");
  console.log(JSON.stringify({{addr, tx, sig, roundtrip: back === priv,
    parsed: String(w.parseOrah("1.5"))}}));
}})();"""
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        d = json.loads(out.stdout)
        self.assertTrue(verify_sig(canon(d["tx"]), d["sig"], d["addr"]))
        self.assertTrue(d["roundtrip"]); self.assertEqual(d["parsed"], "150000000")

if __name__ == "__main__":
    unittest.main()

class TestSeedPhrase(unittest.TestCase):
    def test_bip39_seed_deterministic_import(self):
        script = f"""
const w = require({json.dumps(ROOT + "/wallet/wallet.js")});
(async () => {{
  // Official BIP39 test vector: 16 zero bytes entropy
  const phrase = await w.entropyToMnemonic(new Uint8Array(16));
  const priv1 = await w.privateKeyFromMnemonic(phrase);
  const priv2 = await w.privateKeyFromMnemonic(phrase.toUpperCase());
  const addr = await w.addressOf(priv1);
  const made = await w.createWalletWithSeed();
  const reimported = await w.privateKeyFromMnemonic(made.phrase);
  let badRejected = false;
  try {{ await w.privateKeyFromMnemonic(phrase.replace(/about$/, "zoo")); }}
  catch (e) {{ badRejected = true; }}
  let wordRejected = false;
  try {{ await w.privateKeyFromMnemonic("notaword " + phrase.split(" ").slice(1).join(" ")); }}
  catch (e) {{ wordRejected = true; }}
  console.log(JSON.stringify({{phrase, same: priv1 === priv2, addr,
    words: made.phrase.split(" ").length, reimported: reimported === made.priv,
    wordlist: w.BIP39_WORDS.length, first: w.BIP39_WORDS[0], last: w.BIP39_WORDS[2047],
    badRejected, wordRejected}}));
}})();"""
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        d = json.loads(out.stdout)
        self.assertEqual(d["phrase"], "abandon " * 11 + "about")
        self.assertTrue(d["same"]); self.assertTrue(d["reimported"])
        self.assertEqual(d["words"], 12); self.assertEqual(d["wordlist"], 2048)
        self.assertEqual((d["first"], d["last"]), ("abandon", "zoo"))
        self.assertTrue(d["badRejected"]); self.assertTrue(d["wordRejected"])
        self.assertRegex(d["addr"], r"^0x[0-9a-f]{40}$")

    def test_easy_ui_steps_friend_demo_seed_warning(self):
        html = open(f"{ROOT}/wallet/index.html").read()
        for needle in ("STEP 1 of 4", "STEP 2 of 4", "STEP 3 of 4", "STEP 4 of 4",
                       "Create Friend Wallet", "demo friend address",
                       "Copy address", "Share address", "12 words on PAPER",
                       "Never photo", "Import seed phrase",
                       "I wrote My Wallet 12 words on paper",
                       "I wrote Friend Wallet 12 words on paper",
                       "Send 1 coin My Wallet", "My wallets",
                       "next2", "next3", "savedMe", "savedFriend"):
            self.assertIn(needle, html)
        # seed never in any fetch body
        for line in html.splitlines():
            if "body:" in line or "JSON.stringify" in line:
                self.assertNotIn("phrase", line.lower()); self.assertNotIn("seed", line.lower())

class TestManyDemoWallets(unittest.TestCase):
    def test_generate_many_encrypted_csv(self):
        script = f"""
const w = require({json.dumps(ROOT + "/wallet/wallet.js")});
(async () => {{
  const many = await w.generateManyDemoWallets(88);
  const addrs = new Set(many.map(x => x.address));
  const phrases = new Set(many.map(x => x.phrase));
  let derivedOk = true;
  for (const x of many.slice(0, 5)) {{
    const priv = await w.privateKeyFromMnemonic(x.phrase);
    if ("0x" + priv.toString(16).padStart(64, "0") !== x.privateKey) derivedOk = false;
    if (await w.addressOf(priv) !== x.address) derivedOk = false;
  }}
  let bad = 0;
  for (const n of [0, 201, 2.5, "x"]) {{
    try {{ await w.generateManyDemoWallets(n); }} catch (e) {{ bad++; }}
  }}
  const csv = w.demoAddressesCsv(many);
  const xls = w.demoWalletsExcel(many);
  const enc = await w.exportManyEncrypted(many, "test-password-123");
  const back = await w.importManyEncrypted(enc, "test-password-123");
  let wrongPw = false;
  try {{ await w.importManyEncrypted(enc, "wrong"); }} catch (e) {{ wrongPw = true; }}
  let noPw = false;
  try {{ await w.exportManyEncrypted(many, ""); }} catch (e) {{ noPw = true; }}
  console.log(JSON.stringify({{count: many.length, uniqueAddr: addrs.size,
    uniquePhrase: phrases.size, derivedOk, bad,
    alloc: many[0].demoAllocationOrah,
    csvLines: csv.trim().split("\\n").length,
    csvHasKey: /private|seed|0x[0-9a-f]{{64}}/.test(csv),
    xlsRows: (xls.match(/<tr>/g) || []).length,
    xlsHeader: xls.includes("<th>#</th><th>Address</th><th>DemoCoins</th><th>SeedPhrase</th><th>PrivateKey</th>"),
    xlsFirst: xls.includes(many[0].address) && xls.includes(many[0].phrase) && xls.includes(many[0].privateKey),
    xlsLast: xls.includes(many[87].address) && xls.includes(many[87].privateKey),
    xlsWarn: xls.includes("DEMO/TESTNET ONLY") && xls.includes("Anyone with this file can steal"),
    encHasPlain: enc.includes(many[0].phrase) || enc.includes(many[0].privateKey),
    backCount: back.wallets.length,
    backFirst: back.wallets[0].address === many[0].address &&
      back.wallets[0].seed_phrase === many[0].phrase,
    wrongPw, noPw}}));
}})();"""
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        d = json.loads(out.stdout)
        self.assertEqual((d["count"], d["uniqueAddr"], d["uniquePhrase"]), (88, 88, 88))
        self.assertTrue(d["derivedOk"]); self.assertEqual(d["bad"], 4)
        self.assertEqual(d["alloc"], "71590.90909091")
        self.assertEqual(d["csvLines"], 89); self.assertFalse(d["csvHasKey"])
        self.assertEqual(d["xlsRows"], 89); self.assertTrue(d["xlsHeader"])
        self.assertTrue(d["xlsFirst"]); self.assertTrue(d["xlsLast"]); self.assertTrue(d["xlsWarn"])
        self.assertFalse(d["encHasPlain"])
        self.assertEqual(d["backCount"], 88); self.assertTrue(d["backFirst"])
        self.assertTrue(d["wrongPw"]); self.assertTrue(d["noPw"])

    def test_many_download_ui_removed(self):
        html = open(f"{ROOT}/wallet/index.html").read()
        for gone in ("Create many demo wallets", "Generate demo wallets",
                     "Save Excel to Files", "Save encrypted backup to Files",
                     "Save CSV addresses to Files", 'id="manyCard"',
                     'id="genMany"', 'id="dlExcel"'):
            self.assertNotIn(gone, html)

    def test_easy_excel_download_ui_removed(self):
        html = open(f"{ROOT}/wallet/index.html").read()
        for gone in ("Easy Excel wallets", 'id="easyExcelCard"',
                     'id="easyCount"', 'id="easyExcelBtn"',
                     "Download Excel with coins + seed + keys"):
            self.assertNotIn(gone, html)
        self.assertIn("/wallet/wallet.js?v=clean-wallet-1", html)
        server = open(f"{ROOT}/orahchain/server.py").read()
        self.assertIn("urlparse(self.path).path", server)
        self.assertIn('"Cache-Control", "no-store"', server)

    def test_save_text_file_ios_share_and_fallback(self):
        script = f"""
const w = require({json.dumps(ROOT + "/wallet/wallet.js")});
(async () => {{
  // iOS path: navigator.share with a real File.
  let shared = null;
  const shareEnv = {{ navigator: {{
    canShare: d => Array.isArray(d.files) && d.files.length === 1,
    share: async d => {{ shared = d; }} }} }};
  const r1 = await w.saveTextFile("a-PRIVATE.xls", "demo-content",
    "application/vnd.ms-excel", shareEnv);
  // User cancels share sheet: no blob fallback, clear retry instruction.
  let fallbackClicks = 0;
  const mkDoc = () => ({{ body: {{ appendChild() {{}} }},
    createElement: () => ({{ click() {{ fallbackClicks++; }}, remove() {{}} }}) }});
  const urlApi = {{ createObjectURL: () => "blob:demo", revokeObjectURL() {{}} }};
  const abort = new Error("cancelled"); abort.name = "AbortError";
  const r2 = await w.saveTextFile("a.csv", "x", "text/csv",
    {{ navigator: {{ canShare: () => true, share: async () => {{ throw abort; }} }},
       document: mkDoc(), URL: urlApi, setTimeout: () => {{}} }});
  // No file-share support: blob download fallback + Share -> Save to Files hint.
  const r3 = await w.saveTextFile("a.json", "{{}}", "application/json",
    {{ navigator: {{ canShare: () => false, share: async () => {{}} }},
       document: mkDoc(), URL: urlApi, setTimeout: () => {{}} }});
  // Share fails for another reason: still falls back to blob download.
  const r4 = await w.saveTextFile("a.csv", "x", "text/csv",
    {{ navigator: {{ canShare: () => true,
       share: async () => {{ throw new Error("not allowed"); }} }},
       document: mkDoc(), URL: urlApi, setTimeout: () => {{}} }});
  console.log(JSON.stringify({{ r1: r1.method, r2: r2.method, r3: r3.method,
    r4: r4.method, fallbackClicks,
    sharedName: shared.files[0].name, sharedType: shared.files[0].type,
    sharedSize: shared.files[0].size,
    shareHint: r1.instruction.includes("Save to Files"),
    cancelHint: r2.instruction.includes("Save to Files"),
    fallbackHint: r3.instruction.includes("Share icon") &&
      r3.instruction.includes("Save to Files") }}));
}})();"""
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        d = json.loads(out.stdout)
        self.assertEqual((d["r1"], d["r2"], d["r3"], d["r4"]),
                         ("share", "cancelled", "download", "download"))
        self.assertEqual(d["fallbackClicks"], 2)  # not on cancel
        self.assertEqual(d["sharedName"], "a-PRIVATE.xls")
        self.assertEqual(d["sharedType"], "application/vnd.ms-excel")
        self.assertEqual(d["sharedSize"], len("demo-content"))
        self.assertTrue(d["shareHint"]); self.assertTrue(d["cancelHint"])
        self.assertTrue(d["fallbackHint"])

class TestViewMyCoins(unittest.TestCase):
    def test_input_derivation_and_file_parse(self):
        script = f"""
const w = require({json.dumps(ROOT + "/wallet/wallet.js")});
(async () => {{
  const many = await w.generateManyDemoWallets(88);
  const first = many[0];
  const byPhrase = await w.privateKeyFromInput(first.phrase);
  const byKey = await w.privateKeyFromInput(first.privateKey);
  const byKeyNoPrefix = await w.privateKeyFromInput(first.privateKey.slice(2).toUpperCase());
  const addr = await w.addressOf(byPhrase);
  let bad = 0;
  for (const badInput of ["", "hello", "abandon abandon", "0x" + "0".repeat(64),
                          "0x" + "f".repeat(64), first.phrase + " zoo"]) {{
    try {{ await w.privateKeyFromInput(badInput); }} catch (e) {{ bad++; }}
  }}
  const fromExcel = w.parseWalletFileAddresses(w.demoWalletsExcel(many));
  const fromCsv = w.parseWalletFileAddresses(w.demoAddressesCsv(many));
  const dupes = w.parseWalletFileAddresses(
    first.address + " " + first.address.toUpperCase() + " " + first.privateKey);
  console.log(JSON.stringify({{ addr, firstAddr: first.address,
    samePhraseKey: byPhrase === byKey && byKey === byKeyNoPrefix, bad,
    excelCount: fromExcel.length, csvCount: fromCsv.length,
    excelFirst: fromExcel[0] === first.address,
    excelLast: fromExcel[87] === many[87].address,
    keysLeaked: fromExcel.some(a => a.length !== 42),
    dupes }}));
}})();"""
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        d = json.loads(out.stdout)
        self.assertEqual(d["addr"], d["firstAddr"])
        self.assertTrue(d["samePhraseKey"]); self.assertEqual(d["bad"], 6)
        self.assertEqual((d["excelCount"], d["csvCount"]), (88, 88))
        self.assertTrue(d["excelFirst"]); self.assertTrue(d["excelLast"])
        self.assertFalse(d["keysLeaked"])
        self.assertEqual(d["dupes"], [d["firstAddr"]])  # private key not an address

    def test_duplicate_view_and_88_sections_removed(self):
        html = open(f"{ROOT}/wallet/index.html").read()
        for gone in ("View my coins", 'id="viewCoinsCard"', 'id="viewSecret"',
                     'id="viewCoinsBtn"', 'id="viewFile"', "Or open your Excel/CSV file",
                     "88 Founder Wallets", "Show 88 addresses", "Genesis 88",
                     'id="load88"', 'id="list88"'):
            self.assertNotIn(gone, html)
        # One Create/Import top flow remains, before wizard.
        self.assertLess(html.index("easyTopCard"), html.index("screen1"))
        self.assertEqual(html.count('id="topSeed"'), 1)
        for needle in ('id="topCreate"', 'id="topRestore"', 'id="topBalance"',
                       'id="topGetFree"', 'id="topSend"', 'id="lockPw"',
                       'id="lockPin"', 'id="passkeyEnable"',
                       "network-switch", 'href="/explorer"'):
            self.assertIn(needle, html)
        for line in html.splitlines():
            if "body:" in line or "JSON.stringify" in line:
                self.assertNotIn("topseed", line.lower())
                self.assertNotIn("phrase", line.lower())

    def test_balance_cards_stack_full_width_mobile_no_overflow(self):
        html = open(f"{ROOT}/wallet/index.html").read()
        for needle in ("html,body{overflow-x:hidden}",
                       "grid-template-columns:minmax(0,1fr) minmax(0,1fr)",
                       ".both .mini{", "min-width:0;overflow-wrap:anywhere",
                       ".mini .amt{font-size:clamp(28px,9vw,34px)",
                       "overflow-wrap:anywhere;word-break:break-word",
                       "@media (max-width:600px)",
                       ".both{grid-template-columns:minmax(0,1fr)}",
                       ".both .mini{width:100%}"):
            self.assertIn(needle, html)

class TestPaperWallets(unittest.TestCase):
    def test_paper_pages_and_password_gate(self):
        script = f"""
const w = require({json.dumps(ROOT + "/wallet/wallet.js")});
(async () => {{
  const many = await w.generateManyDemoWallets(88);
  const html = w.paperWalletsHtml(many);
  const gate = await w.paperPasswordHash("correct horse battery");
  const ok = await w.paperPasswordMatches("correct horse battery", gate);
  const wrong = await w.paperPasswordMatches("wrong password", gate);
  const empty = await w.paperPasswordMatches("", gate);
  let shortRejected = false;
  try {{ await w.paperPasswordHash("short"); }} catch (e) {{ shortRejected = true; }}
  let emptyRejected = false;
  try {{ w.paperWalletsHtml([]); }} catch (e) {{ emptyRejected = true; }}
  console.log(JSON.stringify({{
    pages: (html.match(/paper-page/g) || []).length,
    first: html.includes(many[0].address) && html.includes(many[0].privateKey) &&
      html.includes(many[0].phrase.split(" ")[0]),
    last: html.includes(many[87].address) && html.includes(many[87].privateKey),
    alloc: html.includes("71590.90909091"),
    warn: html.includes("DEMO / TESTNET ONLY") &&
      html.includes("Anyone who sees this paper can steal") &&
      html.includes("Never reuse"),
    gateHasPlain: JSON.stringify(gate).includes("correct horse"),
    ok, wrong, empty, shortRejected, emptyRejected }}));
}})();"""
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        d = json.loads(out.stdout)
        self.assertEqual(d["pages"], 88)
        self.assertTrue(d["first"]); self.assertTrue(d["last"])
        self.assertTrue(d["alloc"]); self.assertTrue(d["warn"])
        self.assertFalse(d["gateHasPlain"])
        self.assertTrue(d["ok"]); self.assertFalse(d["wrong"]); self.assertFalse(d["empty"])
        self.assertTrue(d["shortRejected"]); self.assertTrue(d["emptyRejected"])

    def test_paper_download_ui_removed(self):
        html = open(f"{ROOT}/wallet/index.html").read()
        for gone in ("Create paper wallets", 'id="paperCard"',
                     'id="paperCount"', 'id="paperGen"',
                     "Print / Save PDF paper wallets", "window.print()",
                     'id="paperPrint"'):
            self.assertNotIn(gone, html)
        self.assertIn("/wallet/wallet.js?v=clean-wallet-1", html)

class TestNetworkLockPasskeyTop(unittest.TestCase):
    def test_password_pin_hash_and_passkey_support(self):
        script = f"""
const w = require({json.dumps(ROOT + "/wallet/wallet.js")});
(async () => {{
  const pw = await w.walletCredentialHash("correct horse battery");
  const pin = await w.walletCredentialHash("123456");
  let badPw = false, badPin = false, badPin2 = false;
  try {{ w.validateWalletPassword("short"); }} catch (e) {{ badPw = true; }}
  try {{ w.validateWalletPin("12a4"); }} catch (e) {{ badPin = true; }}
  try {{ w.validateWalletPin("1234567"); }} catch (e) {{ badPin2 = true; }}
  console.log(JSON.stringify({{
    pwOk: await w.walletCredentialMatches("correct horse battery", pw),
    pwWrong: await w.walletCredentialMatches("wrong password", pw),
    pinOk: await w.walletCredentialMatches("123456", pin),
    pinWrong: await w.walletCredentialMatches("000000", pin),
    plainLeaked: JSON.stringify(pw).includes("correct horse") ||
      JSON.stringify(pin).includes("123456"),
    badPw, badPin, badPin2,
    passkeyNode: w.passkeySupported(),
    passkeyFake: w.passkeySupported({{ navigator: {{ credentials: {{
      create() {{}}, get() {{}} }} }}, window: {{ PublicKeyCredential: function() {{}} }} }}),
    passkeyMissing: w.passkeySupported({{ navigator: {{}}, window: {{}} }})
  }}));
}})();"""
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        d = json.loads(out.stdout)
        self.assertTrue(d["pwOk"]); self.assertFalse(d["pwWrong"])
        self.assertTrue(d["pinOk"]); self.assertFalse(d["pinWrong"])
        self.assertFalse(d["plainLeaked"])
        self.assertTrue(d["badPw"]); self.assertTrue(d["badPin"]); self.assertTrue(d["badPin2"])
        self.assertFalse(d["passkeyNode"]); self.assertTrue(d["passkeyFake"])
        self.assertFalse(d["passkeyMissing"])

    def test_easy_top_network_seed_lock_passkey_ui(self):
        html = open(f"{ROOT}/wallet/index.html").read()
        js = open(f"{ROOT}/wallet/wallet.js").read()
        # Network switch is top-right header, before wallet cards.
        self.assertLess(html.index("network-switch"), html.index("easyTopCard"))
        for needle in ("topbar", "network-switch", 'aria-label="Choose network"',
                       'href="/explorer"'):
            self.assertIn(needle, html)
        for needle in ("🧪 Testnet", "🔒 Mainnet", "not launched",
                       "MAINNET NOT LAUNCHED — locked",
                       "No original/mainnet coins yet, no mainnet send",
                       "Send mainnet coins — locked",
                       "Generate mainnet coins — locked",
                       "paste a mainnet seed phrase/private key into this website",
                       'id="topCreate"', 'id="topSeed"', 'id="topView"',
                       'id="topRestore"', "View coins only",
                       "Generate / get free 100 testnet coins",
                       'id="topFriend"', "Send coins to friend",
                       'id="lockPw"', "Create / change password",
                       'id="lockPin"', "Set / change PIN",
                       'id="passkeyEnable"', "Enable passkey login",
                       'id="passkeyLogin"', "Login / unlock with passkey",
                       "navigator.credentials.create",
                       "navigator.credentials.get",
                       "WebAuthn",
                       "Passkey not supported in this browser",
                       "use password or PIN",
                       "cannot recover your seed phrase",
                       "Only a salted hash stays in this browser",
                       "never sent to a server/chat",
                       "Create Wallet — testnet", "Import Wallet",
                       "Import seed — show my coins", "Get free 100", "Send to friend",
                       'id="mainnetCreate"', "Create Wallet — mainnet (local only)",
                       'id="mainnetImportBtn"', "Import Wallet — mainnet watch-only",
                       'id="mainnetSeedDisabled"', "Seed phrase import disabled on mainnet",
                       "never paste mainnet seed into a website",
                       "hardware/offline", "do not fund",
                       'id="mainnetWatchAddr"', "watch-only", "Balance: 0 ORAH", "mainnetImportGetLocked", "Get mainnet coins — disabled", "Send mainnet coins — disabled",
                       "/wallet/wallet.js?v=clean-wallet-1"):
            self.assertIn(needle, html)
        for needle in ("validateWalletPassword", "validateWalletPin",
                       "walletCredentialHash", "walletCredentialMatches",
                       "passkeySupported", "PublicKeyCredential", "PBKDF2-SHA256-200000",
                       "never stored in plain text"):
            self.assertIn(needle, js)
        # Mainnet selection hides testnet actions; lock gates send/get-free.
        self.assertIn('$("testnetTop").classList.toggle("hidden", mainnet)', html)
        self.assertIn('$("topSend").disabled = mainnet || !walletUnlocked', html)
        self.assertIn('$("topGetFree").disabled = mainnet || !walletUnlocked', html)
        # Secrets never in any fetch body / JSON payload.
        for line in html.splitlines():
            if "body:" in line or "JSON.stringify" in line:
                for bad in ("topseed", "lockpw", "lockpin", "unlocksecret", "phrase"):
                    self.assertNotIn(bad, line.lower())
