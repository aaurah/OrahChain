"use strict";
/* OrahChain web wallet - TESTNET ONLY, no real funds.
   Non-custodial: keys are generated and used ONLY in this browser.
   The private key is never sent to any server. No external dependencies.
   Signing matches orahchain/core.py: secp256k1, RFC6979, sha256(canon(tx)). */
const P = (1n<<256n) - (1n<<32n) - 977n;
const N = BigInt("0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141");
const G = [BigInt("0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798"),
           BigInt("0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8")];
const CHAIN_ID = 777001, COIN = 100000000n;
const mod = (a, m) => ((a % m) + m) % m;
function inv(a, m) { let [or_, r] = [mod(a, m), m], [os, s] = [1n, 0n];
  while (r) { const q = or_ / r; [or_, r] = [r, or_ - q * r]; [os, s] = [s, os - q * s]; }
  return mod(os, m); }
function add(a, b) { if (!a) return b; if (!b) return a;
  const [x1, y1] = a, [x2, y2] = b;
  if (x1 === x2 && mod(y1 + y2, P) === 0n) return null;
  const m = a === b || (x1 === x2 && y1 === y2)
    ? mod(3n * x1 * x1 * inv(2n * y1, P), P) : mod((y2 - y1) * inv(x2 - x1, P), P);
  const x3 = mod(m * m - x1 - x2, P); return [x3, mod(m * (x1 - x3) - y1, P)]; }
function mul(k, pt = G) { let r = null, a = pt; k = mod(k, N);
  while (k) { if (k & 1n) r = add(r, a); a = add(a, a); k >>= 1n; } return r; }
const hex = (bytes) => [...bytes].map(b => b.toString(16).padStart(2, "0")).join("");
const unhex = (s) => new Uint8Array(s.match(/../g).map(h => parseInt(h, 16)));
const big32 = (x) => unhex(x.toString(16).padStart(64, "0"));
async function sha256(bytes) { return new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)); }
async function hmac(key, data) {
  const k = await crypto.subtle.importKey("raw", key, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return new Uint8Array(await crypto.subtle.sign("HMAC", k, data)); }
const cat = (...arrs) => { const o = new Uint8Array(arrs.reduce((n, a) => n + a.length, 0));
  let i = 0; for (const a of arrs) { o.set(a, i); i += a.length; } return o; };

async function publicKey(priv) { const [x, y] = mul(priv); return cat(big32(x), big32(y)); }
async function addressOf(priv) { return "0x" + hex(await sha256(await publicKey(priv))).slice(-40); }
function newPrivateKey() { const b = new Uint8Array(32); crypto.getRandomValues(b);
  return mod(BigInt("0x" + hex(b)), N - 1n) + 1n; }
/* Canonical JSON matching Python json.dumps(sort_keys=True, separators=(",",":")) */
function canon(o) { if (o === null || typeof o !== "object") return JSON.stringify(o);
  if (Array.isArray(o)) return "[" + o.map(canon).join(",") + "]";
  return "{" + Object.keys(o).sort().map(k => JSON.stringify(k) + ":" + canon(o[k])).join(",") + "}"; }
async function sign(priv, msgBytes) {  // RFC6979, same construction as core.py
  const z = BigInt("0x" + hex(await sha256(msgBytes)));
  const bx = cat(big32(priv), big32(mod(z, N)));
  let v = new Uint8Array(32).fill(1), k = new Uint8Array(32);
  k = await hmac(k, cat(v, [0], bx)); v = await hmac(k, v);
  k = await hmac(k, cat(v, [1], bx)); v = await hmac(k, v);
  for (;;) { v = await hmac(k, v); const nonce = BigInt("0x" + hex(v));
    if (nonce >= 1n && nonce < N) { const r = mod(mul(nonce)[0], N);
      if (r) { let s = mod(inv(nonce, N) * (z + r * priv), N);
        if (s) { if (s > N / 2n) s = N - s;
          return { r: "0x" + r.toString(16), s: "0x" + s.toString(16),
                   pub: hex(await publicKey(priv)) }; } } }
    k = await hmac(k, cat(v, [0])); v = await hmac(k, v); } }
function parseOrah(s) { const m = /^(\d+)(?:\.(\d{1,8}))?$/.exec(String(s).trim());
  if (!m) throw new Error("amount: use e.g. 1.5 (max 8 decimals)");
  return BigInt(m[1]) * COIN + BigInt((m[2] || "").padEnd(8, "0")); }
/* Encrypted export/import: PBKDF2 + AES-GCM, stays on this device/file. */
async function deriveKey(password, salt) {
  const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(password),
    "PBKDF2", false, ["deriveKey"]);
  return crypto.subtle.deriveKey({ name: "PBKDF2", salt, iterations: 200000, hash: "SHA-256" },
    base, { name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]); }
async function exportEncrypted(priv, password) {
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const ct = await crypto.subtle.encrypt({ name: "AES-GCM", iv },
    await deriveKey(password, salt), big32(priv));
  return JSON.stringify({ app: "orahchain-wallet", version: 1, network: "testnet",
    address: await addressOf(priv), salt: hex(salt), iv: hex(iv),
    ciphertext: hex(new Uint8Array(ct)) }, null, 2); }
async function importEncrypted(json, password) {
  const d = JSON.parse(json);
  const pt = await crypto.subtle.decrypt({ name: "AES-GCM", iv: unhex(d.iv) },
    await deriveKey(password, unhex(d.salt)), unhex(d.ciphertext));
  const priv = BigInt("0x" + hex(new Uint8Array(pt)));
  if (await addressOf(priv) !== d.address) throw new Error("address mismatch");
  return priv; }

/* ---- BIP39 12-word seed phrase (standard English wordlist, checksum) ----
   Generated ONLY in this browser. Seed/private key never sent to a server.
   Derivation (documented, TESTNET PROTOTYPE ONLY, not BIP32):
   entropy 16 bytes -> 12 words; seed = PBKDF2-HMAC-SHA512(mnemonic,
   "mnemonic", 2048 rounds, 64 bytes) per BIP39; private key =
   (first 32 seed bytes as integer mod (N-1)) + 1.
   Never reuse this seed phrase for real-money wallets. */
const BIP39_WORDS = "abandon ability able about above absent absorb abstract absurd abuse access accident account accuse achieve acid acoustic acquire across act action actor actress actual adapt add addict address adjust admit adult advance advice aerobic affair afford afraid again age agent agree ahead aim air airport aisle alarm album alcohol alert alien all alley allow almost alone alpha already also alter always amateur amazing among amount amused analyst anchor ancient anger angle angry animal ankle announce annual another answer antenna antique anxiety any apart apology appear apple approve april arch arctic area arena argue arm armed armor army around arrange arrest arrive arrow art artefact artist artwork ask aspect assault asset assist assume asthma athlete atom attack attend attitude attract auction audit august aunt author auto autumn average avocado avoid awake aware away awesome awful awkward axis baby bachelor bacon badge bag balance balcony ball bamboo banana banner bar barely bargain barrel base basic basket battle beach bean beauty because become beef before begin behave behind believe below belt bench benefit best betray better between beyond bicycle bid bike bind biology bird birth bitter black blade blame blanket blast bleak bless blind blood blossom blouse blue blur blush board boat body boil bomb bone bonus book boost border boring borrow boss bottom bounce box boy bracket brain brand brass brave bread breeze brick bridge brief bright bring brisk broccoli broken bronze broom brother brown brush bubble buddy budget buffalo build bulb bulk bullet bundle bunker burden burger burst bus business busy butter buyer buzz cabbage cabin cable cactus cage cake call calm camera camp can canal cancel candy cannon canoe canvas canyon capable capital captain car carbon card cargo carpet carry cart case cash casino castle casual cat catalog catch category cattle caught cause caution cave ceiling celery cement census century cereal certain chair chalk champion change chaos chapter charge chase chat cheap check cheese chef cherry chest chicken chief child chimney choice choose chronic chuckle chunk churn cigar cinnamon circle citizen city civil claim clap clarify claw clay clean clerk clever click client cliff climb clinic clip clock clog close cloth cloud clown club clump cluster clutch coach coast coconut code coffee coil coin collect color column combine come comfort comic common company concert conduct confirm congress connect consider control convince cook cool copper copy coral core corn correct cost cotton couch country couple course cousin cover coyote crack cradle craft cram crane crash crater crawl crazy cream credit creek crew cricket crime crisp critic crop cross crouch crowd crucial cruel cruise crumble crunch crush cry crystal cube culture cup cupboard curious current curtain curve cushion custom cute cycle dad damage damp dance danger daring dash daughter dawn day deal debate debris decade december decide decline decorate decrease deer defense define defy degree delay deliver demand demise denial dentist deny depart depend deposit depth deputy derive describe desert design desk despair destroy detail detect develop device devote diagram dial diamond diary dice diesel diet differ digital dignity dilemma dinner dinosaur direct dirt disagree discover disease dish dismiss disorder display distance divert divide divorce dizzy doctor document dog doll dolphin domain donate donkey donor door dose double dove draft dragon drama drastic draw dream dress drift drill drink drip drive drop drum dry duck dumb dune during dust dutch duty dwarf dynamic eager eagle early earn earth easily east easy echo ecology economy edge edit educate effort egg eight either elbow elder electric elegant element elephant elevator elite else embark embody embrace emerge emotion employ empower empty enable enact end endless endorse enemy energy enforce engage engine enhance enjoy enlist enough enrich enroll ensure enter entire entry envelope episode equal equip era erase erode erosion error erupt escape essay essence estate eternal ethics evidence evil evoke evolve exact example excess exchange excite exclude excuse execute exercise exhaust exhibit exile exist exit exotic expand expect expire explain expose express extend extra eye eyebrow fabric face faculty fade faint faith fall false fame family famous fan fancy fantasy farm fashion fat fatal father fatigue fault favorite feature february federal fee feed feel female fence festival fetch fever few fiber fiction field figure file film filter final find fine finger finish fire firm first fiscal fish fit fitness fix flag flame flash flat flavor flee flight flip float flock floor flower fluid flush fly foam focus fog foil fold follow food foot force forest forget fork fortune forum forward fossil foster found fox fragile frame frequent fresh friend fringe frog front frost frown frozen fruit fuel fun funny furnace fury future gadget gain galaxy gallery game gap garage garbage garden garlic garment gas gasp gate gather gauge gaze general genius genre gentle genuine gesture ghost giant gift giggle ginger giraffe girl give glad glance glare glass glide glimpse globe gloom glory glove glow glue goat goddess gold good goose gorilla gospel gossip govern gown grab grace grain grant grape grass gravity great green grid grief grit grocery group grow grunt guard guess guide guilt guitar gun gym habit hair half hammer hamster hand happy harbor hard harsh harvest hat have hawk hazard head health heart heavy hedgehog height hello helmet help hen hero hidden high hill hint hip hire history hobby hockey hold hole holiday hollow home honey hood hope horn horror horse hospital host hotel hour hover hub huge human humble humor hundred hungry hunt hurdle hurry hurt husband hybrid ice icon idea identify idle ignore ill illegal illness image imitate immense immune impact impose improve impulse inch include income increase index indicate indoor industry infant inflict inform inhale inherit initial inject injury inmate inner innocent input inquiry insane insect inside inspire install intact interest into invest invite involve iron island isolate issue item ivory jacket jaguar jar jazz jealous jeans jelly jewel job join joke journey joy judge juice jump jungle junior junk just kangaroo keen keep ketchup key kick kid kidney kind kingdom kiss kit kitchen kite kitten kiwi knee knife knock know lab label labor ladder lady lake lamp language laptop large later latin laugh laundry lava law lawn lawsuit layer lazy leader leaf learn leave lecture left leg legal legend leisure lemon lend length lens leopard lesson letter level liar liberty library license life lift light like limb limit link lion liquid list little live lizard load loan lobster local lock logic lonely long loop lottery loud lounge love loyal lucky luggage lumber lunar lunch luxury lyrics machine mad magic magnet maid mail main major make mammal man manage mandate mango mansion manual maple marble march margin marine market marriage mask mass master match material math matrix matter maximum maze meadow mean measure meat mechanic medal media melody melt member memory mention menu mercy merge merit merry mesh message metal method middle midnight milk million mimic mind minimum minor minute miracle mirror misery miss mistake mix mixed mixture mobile model modify mom moment monitor monkey monster month moon moral more morning mosquito mother motion motor mountain mouse move movie much muffin mule multiply muscle museum mushroom music must mutual myself mystery myth naive name napkin narrow nasty nation nature near neck need negative neglect neither nephew nerve nest net network neutral never news next nice night noble noise nominee noodle normal north nose notable note nothing notice novel now nuclear number nurse nut oak obey object oblige obscure observe obtain obvious occur ocean october odor off offer office often oil okay old olive olympic omit once one onion online only open opera opinion oppose option orange orbit orchard order ordinary organ orient original orphan ostrich other outdoor outer output outside oval oven over own owner oxygen oyster ozone pact paddle page pair palace palm panda panel panic panther paper parade parent park parrot party pass patch path patient patrol pattern pause pave payment peace peanut pear peasant pelican pen penalty pencil people pepper perfect permit person pet phone photo phrase physical piano picnic picture piece pig pigeon pill pilot pink pioneer pipe pistol pitch pizza place planet plastic plate play please pledge pluck plug plunge poem poet point polar pole police pond pony pool popular portion position possible post potato pottery poverty powder power practice praise predict prefer prepare present pretty prevent price pride primary print priority prison private prize problem process produce profit program project promote proof property prosper protect proud provide public pudding pull pulp pulse pumpkin punch pupil puppy purchase purity purpose purse push put puzzle pyramid quality quantum quarter question quick quit quiz quote rabbit raccoon race rack radar radio rail rain raise rally ramp ranch random range rapid rare rate rather raven raw razor ready real reason rebel rebuild recall receive recipe record recycle reduce reflect reform refuse region regret regular reject relax release relief rely remain remember remind remove render renew rent reopen repair repeat replace report require rescue resemble resist resource response result retire retreat return reunion reveal review reward rhythm rib ribbon rice rich ride ridge rifle right rigid ring riot ripple risk ritual rival river road roast robot robust rocket romance roof rookie room rose rotate rough round route royal rubber rude rug rule run runway rural sad saddle sadness safe sail salad salmon salon salt salute same sample sand satisfy satoshi sauce sausage save say scale scan scare scatter scene scheme school science scissors scorpion scout scrap screen script scrub sea search season seat second secret section security seed seek segment select sell seminar senior sense sentence series service session settle setup seven shadow shaft shallow share shed shell sheriff shield shift shine ship shiver shock shoe shoot shop short shoulder shove shrimp shrug shuffle shy sibling sick side siege sight sign silent silk silly silver similar simple since sing siren sister situate six size skate sketch ski skill skin skirt skull slab slam sleep slender slice slide slight slim slogan slot slow slush small smart smile smoke smooth snack snake snap sniff snow soap soccer social sock soda soft solar soldier solid solution solve someone song soon sorry sort soul sound soup source south space spare spatial spawn speak special speed spell spend sphere spice spider spike spin spirit split spoil sponsor spoon sport spot spray spread spring spy square squeeze squirrel stable stadium staff stage stairs stamp stand start state stay steak steel stem step stereo stick still sting stock stomach stone stool story stove strategy street strike strong struggle student stuff stumble style subject submit subway success such sudden suffer sugar suggest suit summer sun sunny sunset super supply supreme sure surface surge surprise surround survey suspect sustain swallow swamp swap swarm swear sweet swift swim swing switch sword symbol symptom syrup system table tackle tag tail talent talk tank tape target task taste tattoo taxi teach team tell ten tenant tennis tent term test text thank that theme then theory there they thing this thought three thrive throw thumb thunder ticket tide tiger tilt timber time tiny tip tired tissue title toast tobacco today toddler toe together toilet token tomato tomorrow tone tongue tonight tool tooth top topic topple torch tornado tortoise toss total tourist toward tower town toy track trade traffic tragic train transfer trap trash travel tray treat tree trend trial tribe trick trigger trim trip trophy trouble truck true truly trumpet trust truth try tube tuition tumble tuna tunnel turkey turn turtle twelve twenty twice twin twist two type typical ugly umbrella unable unaware uncle uncover under undo unfair unfold unhappy uniform unique unit universe unknown unlock until unusual unveil update upgrade uphold upon upper upset urban urge usage use used useful useless usual utility vacant vacuum vague valid valley valve van vanish vapor various vast vault vehicle velvet vendor venture venue verb verify version very vessel veteran viable vibrant vicious victory video view village vintage violin virtual virus visa visit visual vital vivid vocal voice void volcano volume vote voyage wage wagon wait walk wall walnut want warfare warm warrior wash wasp waste water wave way wealth weapon wear weasel weather web wedding weekend weird welcome west wet whale what wheat wheel when where whip whisper wide width wife wild will win window wine wing wink winner winter wire wisdom wise wish witness wolf woman wonder wood wool word work world worry worth wrap wreck wrestle wrist write wrong yard year yellow you young youth zebra zero zone zoo".split(" ");
async function entropyToMnemonic(entropy) {
  if (entropy.length !== 16) throw new Error("entropy must be 16 bytes");
  const hash = await sha256(entropy);
  let bits = ""; for (const b of entropy) bits += b.toString(2).padStart(8, "0");
  bits += hash[0].toString(2).padStart(8, "0").slice(0, 4); // 4-bit checksum
  const out = [];
  for (let i = 0; i < 12; i++) out.push(BIP39_WORDS[parseInt(bits.slice(i*11, i*11+11), 2)]);
  return out.join(" ");
}
async function mnemonicToEntropy(phrase) {
  const words = String(phrase).trim().toLowerCase().split(/\s+/);
  if (words.length !== 12) throw new Error("Seed phrase must be exactly 12 words.");
  let bits = "";
  for (const w of words) { const i = BIP39_WORDS.indexOf(w);
    if (i < 0) throw new Error("Word not in seed wordlist: " + w);
    bits += i.toString(2).padStart(11, "0"); }
  const entropy = new Uint8Array(16);
  for (let i = 0; i < 16; i++) entropy[i] = parseInt(bits.slice(i*8, i*8+8), 2);
  const hash = await sha256(entropy);
  if (bits.slice(128) !== hash[0].toString(2).padStart(8, "0").slice(0, 4))
    throw new Error("Seed phrase checksum wrong — check word order/spelling.");
  return entropy;
}
async function mnemonicToSeed(phrase) {
  const norm = String(phrase).trim().toLowerCase().split(/\s+/).join(" ").normalize("NFKD");
  const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(norm),
    "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits(
    { name: "PBKDF2", salt: new TextEncoder().encode("mnemonic"),
      iterations: 2048, hash: "SHA-512" }, base, 512);
  return new Uint8Array(bits);
}
async function privateKeyFromMnemonic(phrase) {
  await mnemonicToEntropy(phrase); // validates words + checksum
  const seed = await mnemonicToSeed(phrase);
  return mod(BigInt("0x" + hex(seed.slice(0, 32))), N - 1n) + 1n;
}
async function createWalletWithSeed() {
  const entropy = crypto.getRandomValues(new Uint8Array(16));
  const phrase = await entropyToMnemonic(entropy);
  return { phrase, priv: await privateKeyFromMnemonic(phrase) };
}

/* ---- Many demo wallets: LOCAL ONLY ----
   Generated entirely in this browser. Seeds/private keys are never sent to
   a server, logged, or committed. Demo/testnet only: never reuse for
   mainnet or real money. Anyone with the encrypted file + password can
   steal everything in it. Excel export below is plain text and DEMO ONLY. */
const DEMO_ALLOCATION_ORAH = "71590.90909091";
async function generateManyDemoWallets(count) {
  const n = Number(count);
  if (!Number.isInteger(n) || n < 1 || n > 200)
    throw new Error("Enter a whole number from 1 to 200.");
  const out = [];
  for (let i = 0; i < n; i++) {
    const made = await createWalletWithSeed();
    out.push({ index: i + 1, address: await addressOf(made.priv),
      phrase: made.phrase, privateKey: "0x" + hex(big32(made.priv)),
      demoAllocationOrah: DEMO_ALLOCATION_ORAH });
  }
  return out;
}
/* ---- Offline bulk wallets: LOCAL ONLY, public-address export only ----
   For the remaining founder wallets (default 86, labels from 3). Seeds are
   generated in this browser, revealed one at a time for paper/metal, then
   cleared. There is deliberately NO seed/private-key Excel or file export
   here: a seed Excel is demo/testnet only and must never be used for
   mainnet/original coins. Export below contains public addresses only. */
async function generateOfflineBulkWallets(count = 86, startNumber = 3) {
  const n = Number(count), start = Number(startNumber);
  if (!Number.isInteger(n) || n < 1 || n > 200)
    throw new Error("Enter a whole number from 1 to 200.");
  if (!Number.isInteger(start) || start < 1 || start > 10000)
    throw new Error("Start number must be a whole number from 1 to 10000.");
  const out = [], seen = new Set();
  while (out.length < n) {
    const made = await createWalletWithSeed();
    const address = await addressOf(made.priv);
    if (seen.has(address)) continue;
    seen.add(address);
    out.push({ number: start + out.length, address, phrase: made.phrase,
      paperSaved: false });
  }
  return out;
}
function publicAddressesCsv(wallets) {
  if (!Array.isArray(wallets) || !wallets.length)
    throw new Error("Generate offline wallets first.");
  const rows = [["number", "public_address"]];
  for (const w of wallets) {
    if (!/^0x[0-9a-fA-F]{40}$/.test(w.address || ""))
      throw new Error("Bad public address in list.");
    rows.push([w.number, w.address.toLowerCase()]);
  }
  return rows.map(r => r.join(",")).join("\n") + "\n";
}
function publicAddressesText(wallets) {
  if (!Array.isArray(wallets) || !wallets.length)
    throw new Error("Generate offline wallets first.");
  return wallets.map(w => {
    if (!/^0x[0-9a-fA-F]{40}$/.test(w.address || ""))
      throw new Error("Bad public address in list.");
    return w.number + ". " + w.address.toLowerCase();
  }).join("\n") + "\n";
}
function demoWalletsExcel(wallets) {
  if (!Array.isArray(wallets) || !wallets.length)
    throw new Error("Generate demo wallets first.");
  const esc = v => String(v).replace(/&/g,"&amp;").replace(/</g,"&lt;")
    .replace(/>/g,"&gt;").replace(/"/g,"&quot;");
  const rows = wallets.map(w => "<tr><td>" + esc(w.index) + "</td><td>" +
    esc(w.address) + "</td><td>" + esc(w.demoAllocationOrah) + "</td><td>" +
    esc(w.phrase) + "</td><td>" + esc(w.privateKey) + "</td></tr>").join("\n");
  return "<html xmlns:x=\"urn:schemas-microsoft-com:office:excel\">" +
    "<head><meta charset=\"utf-8\"></head><body>" +
    "<p><b>WARNING: OrahChain DEMO/TESTNET ONLY. Never mainnet/real money. " +
    "Anyone with this file can steal these wallets.</b></p>" +
    "<table border=\"1\"><tr><th>#</th><th>Address</th><th>DemoCoins</th>" +
    "<th>SeedPhrase</th><th>PrivateKey</th></tr>" + rows +
    "</table></body></html>";
}
function demoAddressesCsv(wallets) {
  const rows = [["number", "address", "demo_planned_allocation_orah_testnet_only"]];
  for (const w of wallets) rows.push([w.index, w.address, w.demoAllocationOrah]);
  return rows.map(r => r.join(",")).join("\n") + "\n";
}
async function exportManyEncrypted(wallets, password) {
  if (!password) throw new Error("Choose a backup password first.");
  if (!Array.isArray(wallets) || !wallets.length)
    throw new Error("Generate demo wallets first.");
  const plain = new TextEncoder().encode(JSON.stringify({
    warning: "OrahChain DEMO/TESTNET ONLY. Never reuse for mainnet/real money. Anyone with this file and password can steal these wallets.",
    network: "testnet-demo",
    wallets: wallets.map(w => ({ number: w.index, address: w.address,
      demo_planned_allocation_orah: w.demoAllocationOrah,
      seed_phrase: w.phrase, private_key: w.privateKey })) }, null, 2));
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const ct = await crypto.subtle.encrypt({ name: "AES-GCM", iv },
    await deriveKey(password, salt), plain);
  return JSON.stringify({ app: "orahchain-many-demo-wallets", version: 1,
    network: "testnet-demo", count: wallets.length,
    warning: "Encrypted demo/testnet backup. Anyone with this file + password can steal these wallets. Never reuse for mainnet/real money.",
    kdf: "PBKDF2-SHA256-200000", cipher: "AES-GCM-256",
    salt: hex(salt), iv: hex(iv), ciphertext: hex(new Uint8Array(ct)) }, null, 2);
}
async function importManyEncrypted(json, password) {
  const d = JSON.parse(json);
  const pt = await crypto.subtle.decrypt({ name: "AES-GCM", iv: unhex(d.iv) },
    await deriveKey(password, unhex(d.salt)), unhex(d.ciphertext));
  return JSON.parse(new TextDecoder().decode(pt));
}

/* ---- View my coins: paste seed OR private key, derive locally ----
   The pasted secret is used ONLY in this browser to derive the address.
   It is never sent to a server, logged, or stored. DEMO/TESTNET ONLY:
   never paste a real/mainnet seed phrase or private key into any website. */
async function privateKeyFromInput(text) {
  const t = String(text || "").trim();
  if (!t) throw new Error("Paste your 12-word seed phrase or private key first.");
  const hexKey = t.replace(/^0x/i, "");
  if (/^[0-9a-fA-F]{64}$/.test(hexKey)) {
    const priv = BigInt("0x" + hexKey);
    if (priv < 1n || priv >= N) throw new Error("Private key is out of range.");
    return priv;
  }
  const words = t.toLowerCase().split(/\s+/).filter(Boolean);
  if (words.length === 12) return privateKeyFromMnemonic(words.join(" "));
  throw new Error("Paste exactly 12 seed words, or one 64-character private key.");
}
/* Parse an Excel (.xls HTML) / CSV wallet file LOCALLY for addresses only.
   Seed phrases/private keys inside the file are ignored here and never
   uploaded: this returns public addresses only (max 200, de-duplicated).
   A 64-hex private key must not be mistaken for a 40-hex address. */
function parseWalletFileAddresses(text) {
  const found = String(text || "").match(/0x[0-9a-fA-F]{40}(?![0-9a-fA-F])/g) || [];
  const seen = new Set(), out = [];
  for (const a of found) {
    const addr = a.toLowerCase();
    if (!seen.has(addr)) { seen.add(addr); out.push(addr); }
    if (out.length >= 200) break;
  }
  return out;
}


/* ---- Paper wallets: LOCAL ONLY, password-gated in this session ----
   User sets password in browser; never sent to server/chat/log. Only a
   salted SHA-256 hash is kept in memory to re-check before reveal/print.
   Gate stops casual viewing; it is NOT encryption and does not protect
   printed paper. Anyone seeing a page can steal that wallet.
   DEMO/TESTNET ONLY: never reuse online-generated seeds/keys for mainnet. */
async function paperPasswordHash(password, saltHex) {
  if (!password || String(password).length < 8)
    throw new Error("Set a password of at least 8 characters.");
  const salt = saltHex ? unhex(saltHex) : crypto.getRandomValues(new Uint8Array(16));
  const digest = await sha256(cat(salt,
    new TextEncoder().encode("orahchain-paper-wallet:" + String(password))));
  return { salt: hex(salt), hash: hex(digest) };
}
async function paperPasswordMatches(password, gate) {
  if (!gate || !password) return false;
  const check = await paperPasswordHash(password, gate.salt);
  return check.hash === gate.hash;
}
function paperWalletsHtml(wallets) {
  if (!Array.isArray(wallets) || !wallets.length)
    throw new Error("Generate paper wallets first.");
  const esc = v => String(v).replace(/&/g,"&amp;").replace(/</g,"&lt;")
    .replace(/>/g,"&gt;").replace(/"/g,"&quot;");
  return wallets.map(w =>
    "<section class=\"paper-page\">" +
    "<h2>OrahChain Paper Wallet #" + esc(w.index) + " of " + wallets.length + "</h2>" +
    "<p class=\"paper-warn\"><b>DEMO / TESTNET ONLY - no real value. " +
    "Never reuse this seed phrase or private key for mainnet or real money. " +
    "Anyone who sees this paper can steal this wallet. Keep offline, never photo/share.</b></p>" +
    "<p><b>Demo coins (planned, testnet label - not on-chain balance):</b> " +
    esc(w.demoAllocationOrah) + " ORAH</p>" +
    "<p><b>Wallet address (safe to share):</b></p><p class=\"paper-mono\">" +
    esc(w.address) + "</p>" +
    "<p><b>12-word seed phrase (SECRET):</b></p><p class=\"paper-seed\">" +
    esc(w.phrase.split(" ").map((word, i) => (i + 1) + ". " + word).join("  ")) + "</p>" +
    "<p><b>Private key (SECRET):</b></p><p class=\"paper-mono\">" +
    esc(w.privateKey) + "</p>" +
    "<p>Restore: chain.orahdex.site/wallet, View my coins, paste seed phrase OR private key. " +
    "Demo/testnet only - never paste a real/mainnet seed into any website.</p>" +
    "</section>").join("\n");
}


/* ---- Offline bulk paper wallets: Print / Save PDF, LOCAL ONLY ----
   One printed page per bulk wallet: public address + 12-word seed only
   (bulk wallets deliberately carry no private-key field). Generated and
   printed entirely in this browser; no network call. A printed page or
   saved PDF is a plain-text secret: anyone with the paper, PDF, printer
   copy or printer memory can steal that wallet. Fresh offline generation
   only for mainnet/original coins; anything generated online is
   DEMO/TESTNET ONLY and must never be reused for mainnet/real money.
   An optional password gate in the page only locks the print button in
   this browser session; it does NOT encrypt the paper or the PDF. */
function offlineBulkPaperWalletsHtml(wallets) {
  if (!Array.isArray(wallets) || !wallets.length)
    throw new Error("Generate offline wallets first.");
  const esc = v => String(v).replace(/&/g,"&amp;").replace(/</g,"&lt;")
    .replace(/>/g,"&gt;").replace(/"/g,"&quot;");
  return wallets.map(w => {
    if (!w || !Number.isInteger(w.number) ||
        !/^0x[0-9a-fA-F]{40}$/.test(w.address || ""))
      throw new Error("Bad offline bulk wallet in list.");
    const words = String(w.phrase || "").trim().split(/\s+/).filter(Boolean);
    if (words.length !== 12)
      throw new Error("Wallet " + w.number + " seed already hidden/cleared — cannot print PDF. Reveal/write each remaining seed, or generate a fresh offline set.");
    return "<section class=\"paper-page\">" +
      "<h2>OrahChain Paper Wallet " + esc(w.number) + "</h2>" +
      "<p class=\"paper-warn\"><b>SECRET PAPER WALLET. Anyone who sees this page, " +
      "the saved PDF, a printer copy or printer memory can steal this wallet. " +
      "Keep offline in a safe place. Never photo, screenshot, email, cloud-save or share.</b></p>" +
      "<p class=\"paper-warn\"><b>Fresh offline only for mainnet/original coins. " +
      "If this seed was generated online, it is DEMO/TESTNET ONLY — never reuse " +
      "it for mainnet or real money. Mainnet still needs audit, legal, validators " +
      "and genesis launch; this page alone creates no original coins or value.</b></p>" +
      "<p><b>Planned founder allocation (label only, not a balance):</b> " +
      esc(DEMO_ALLOCATION_ORAH) + " ORAH</p>" +
      "<p><b>Public address (safe to share):</b></p><p class=\"paper-mono\">" +
      esc(w.address.toLowerCase()) + "</p>" +
      "<p><b>12-word seed phrase (SECRET):</b></p><p class=\"paper-seed\">" +
      esc(words.map((word, i) => (i + 1) + ". " + word).join("  ")) + "</p>" +
      "<p>Restore only in a trusted offline/hardware wallet flow. Never paste a " +
      "real/mainnet seed phrase into any website. Share the public address only " +
      "for the genesis list.</p>" +
      "</section>";
  }).join("\n");
}


/* Actual PDF file, generated locally with no library/network. iOS Safari
   print-to-PDF is unreliable from a saved offline page, so the one-click
   flow shares/downloads this real .pdf file (Save to Files) and keeps
   window.print() only as fallback. Plain-text secret: anyone with the
   PDF can steal every wallet in it. */
function offlineBulkPaperWalletsPdf(wallets) {
  if (!Array.isArray(wallets) || !wallets.length)
    throw new Error("Generate offline wallets first.");
  const esc = v => String(v).replace(/\\/g, "\\\\")
    .replace(/\(/g, "\\(").replace(/\)/g, "\\)")
    .replace(/[^\x20-\x7e]/g, "-");
  const wrap = (text, max) => {
    const lines = []; let line = "";
    for (const word of String(text).split(/\s+/)) {
      if ((line + " " + word).trim().length > max) { lines.push(line); line = word; }
      else line = (line + " " + word).trim();
    }
    if (line) lines.push(line);
    return lines;
  };
  const streams = wallets.map(w => {
    if (!w || !Number.isInteger(w.number) ||
        !/^0x[0-9a-fA-F]{40}$/.test(w.address || ""))
      throw new Error("Bad offline bulk wallet in list.");
    const words = String(w.phrase || "").trim().split(/\s+/).filter(Boolean);
    if (words.length !== 12)
      throw new Error("Wallet " + w.number + " seed already hidden/cleared - cannot make PDF.");
    const rows = [
      [22, "OrahChain Paper Wallet " + w.number], [13, ""],
      [13, "SECRET PAPER WALLET - anyone with this PDF can steal this wallet."],
      [13, "Keep offline in a safe place. Never photo, screenshot, email,"],
      [13, "cloud-save or share. Own printer / On My iPhone only."], [13, ""],
      [13, "Fresh offline only for mainnet/original coins. If generated"],
      [13, "online: DEMO/TESTNET ONLY, never reuse for mainnet/real money."],
      [13, "Mainnet still needs audit, legal, validators and genesis."],
      [13, ""], [13, "Planned founder allocation (label only): " + DEMO_ALLOCATION_ORAH + " ORAH"],
      [13, ""], [15, "Public address (safe to share):"],
      [13, w.address.toLowerCase().slice(0, 42)],
      [13, ""], [15, "12-word seed phrase (SECRET):"]];
    for (let i = 0; i < 12; i += 3)
      rows.push([17, [0,1,2].map(j => (i+j+1) + ". " + words[i+j]).join("   ")]);
    rows.push([13, ""], [13, "Restore only in a trusted offline/hardware wallet flow."],
      [13, "Never paste a real/mainnet seed into any website."],
      [13, "Share the public address only for the genesis list."]);
    let y = 790, out = "BT /F1 13 Tf 0 0 0 rg\n";
    for (const [size, text] of rows) {
      if (text) out += "/F1 " + size + " Tf 48 " + y + " Td (" + esc(text) + ") Tj -48 " + (-y) + " Td\n";
      y -= size + 12;
    }
    return out + "ET\n0 0 0 RG 2 w 36 36 523 770 re S\n";
  });
  const objects = [];
  const pageIds = streams.map((_, i) => 4 + i * 2);
  objects[1] = "<< /Type /Catalog /Pages 2 0 R >>";
  objects[2] = "<< /Type /Pages /Kids [" + pageIds.map(id => id + " 0 R").join(" ") +
    "] /Count " + streams.length + " >>";
  objects[3] = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>";
  streams.forEach((stream, i) => {
    objects[pageIds[i]] = "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] " +
      "/Resources << /Font << /F1 3 0 R >> >> /Contents " + (pageIds[i] + 1) + " 0 R >>";
    objects[pageIds[i] + 1] = "<< /Length " + stream.length + " >>\nstream\n" + stream + "endstream";
  });
  let pdf = "%PDF-1.4\n"; const offsets = [0];
  for (let i = 1; i < objects.length; i++) {
    offsets[i] = pdf.length;
    pdf += i + " 0 obj\n" + objects[i] + "\nendobj\n";
  }
  const xref = pdf.length;
  pdf += "xref\n0 " + objects.length + "\n0000000000 65535 f \n";
  for (let i = 1; i < objects.length; i++)
    pdf += String(offsets[i]).padStart(10, "0") + " 00000 n \n";
  pdf += "trailer\n<< /Size " + objects.length + " /Root 1 0 R >>\nstartxref\n" + xref + "\n%%EOF\n";
  return new TextEncoder().encode(pdf);
}

/* ---- Local wallet lock: password / PIN / passkey gate ----
   Password and PIN are never stored in plain text and never sent to a
   server. Only a salted PBKDF2 hash is kept in this browser. This is a
   local screen lock only: it cannot recover a seed phrase, and anyone
   with the seed phrase/private key still controls the wallet.
   Passkey (WebAuthn) is also a local unlock gate in this browser; it is
   not a server account and cannot recover coins or seed phrases. */
function validateWalletPassword(password) {
  if (!password || String(password).length < 8)
    throw new Error("Create a password of at least 8 characters.");
  return true;
}
function validateWalletPin(pin) {
  if (!/^\d{4,6}$/.test(String(pin || "")))
    throw new Error("Set a PIN of 4 to 6 numbers.");
  return true;
}
async function walletCredentialHash(secret, saltHex) {
  if (!secret) throw new Error("Enter password or PIN first.");
  const salt = saltHex ? unhex(saltHex) : crypto.getRandomValues(new Uint8Array(16));
  const base = await crypto.subtle.importKey("raw",
    new TextEncoder().encode("orahchain-wallet-lock:" + String(secret)),
    "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits(
    { name: "PBKDF2", salt, iterations: 200000, hash: "SHA-256" }, base, 256);
  return { salt: hex(salt), hash: hex(new Uint8Array(bits)),
    kdf: "PBKDF2-SHA256-200000" };
}
async function walletCredentialMatches(secret, stored) {
  if (!secret || !stored || !stored.salt || !stored.hash) return false;
  const check = await walletCredentialHash(secret, stored.salt);
  return check.hash === stored.hash;
}
function passkeySupported(env) {
  const nav = env && env.navigator !== undefined ? env.navigator
    : (typeof navigator !== "undefined" ? navigator : null);
  const win = env && env.window !== undefined ? env.window
    : (typeof window !== "undefined" ? window : null);
  return !!(nav && nav.credentials && nav.credentials.create &&
    nav.credentials.get && win && win.PublicKeyCredential);
}

/* Save a locally-created text file. iPhone/iPad Safari often opens blob
   downloads as a preview with no obvious Save button, so prefer the native
   share sheet with a real File (user chooses "Save to Files"). Fall back to
   a blob download elsewhere. The file content is created on-device and is
   never sent to a server by this helper. */
async function saveTextFile(filename, text, type, env) {
  env = env || {};
  const nav = env.navigator !== undefined ? env.navigator
    : (typeof navigator !== "undefined" ? navigator : null);
  const FileCtor = env.File !== undefined ? env.File
    : (typeof File !== "undefined" ? File : null);
  const BlobCtor = env.Blob !== undefined ? env.Blob
    : (typeof Blob !== "undefined" ? Blob : null);
  const doc = env.document !== undefined ? env.document
    : (typeof document !== "undefined" ? document : null);
  const urlApi = env.URL !== undefined ? env.URL
    : (typeof URL !== "undefined" ? URL : null);
  const timer = env.setTimeout || setTimeout;

  let file = null;
  if (FileCtor) {
    try { file = new FileCtor([text], filename, { type }); } catch (e) { file = null; }
  }
  if (nav && nav.share && file) {
    let canShare = true;
    if (nav.canShare) {
      try { canShare = nav.canShare({ files: [file] }); }
      catch (e) { canShare = false; }
    }
    if (canShare) {
      try {
        await nav.share({ files: [file], title: filename });
        return { method: "share",
          instruction: "Choose Save to Files in the share sheet, then check the Files app." };
      } catch (e) {
        if (e && e.name === "AbortError")
          return { method: "cancelled",
            instruction: "Save cancelled. Tap the save button again, then choose Save to Files." };
        /* Any other share failure falls through to the blob download. */
      }
    }
  }

  if (!BlobCtor || !doc || !urlApi || !urlApi.createObjectURL)
    throw new Error("Saving is not available in this browser. Try Safari or Chrome.");
  const a = doc.createElement("a");
  a.href = urlApi.createObjectURL(new BlobCtor([text], { type }));
  a.download = filename;
  a.rel = "noopener";
  if (doc.body && doc.body.appendChild) doc.body.appendChild(a);
  a.click();
  if (a.remove) a.remove();
  timer(() => { if (urlApi.revokeObjectURL) urlApi.revokeObjectURL(a.href); }, 60000);
  return { method: "download",
    instruction: "If a preview opens, tap the Share icon, then Save to Files." };
}

if (typeof module !== "undefined") module.exports =
  { addressOf, sign, canon, parseOrah, exportEncrypted, importEncrypted, CHAIN_ID,
    BIP39_WORDS, entropyToMnemonic, mnemonicToEntropy, mnemonicToSeed,
    privateKeyFromMnemonic, createWalletWithSeed, DEMO_ALLOCATION_ORAH,
    generateManyDemoWallets, generateOfflineBulkWallets, publicAddressesCsv,
    publicAddressesText, demoWalletsExcel, demoAddressesCsv, exportManyEncrypted,
    importManyEncrypted, saveTextFile, privateKeyFromInput, parseWalletFileAddresses,
    paperPasswordHash, paperPasswordMatches, paperWalletsHtml,
    offlineBulkPaperWalletsHtml, offlineBulkPaperWalletsPdf,
    validateWalletPassword, validateWalletPin, walletCredentialHash,
    walletCredentialMatches, passkeySupported };
