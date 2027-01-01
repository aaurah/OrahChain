import sys, unittest
sys.path.insert(0, __file__.rsplit("/tests/", 1)[0])
from orahchain.core import (Chain, Tx, Wallet, COIN, MAX_SUPPLY, block_reward,
                            verify_sig, canon)

def make(halving=210_000):
    vals = [(Wallet.from_seed(f"v{i}"), 100) for i in range(4)]
    alice, bob = Wallet.from_seed("alice"), Wallet.from_seed("bob")
    chain = Chain(vals, {alice.address: 1_000_000 * COIN}, halving_interval=halving)
    return chain, alice, bob

class TestOrahChain(unittest.TestCase):
    def test_wallet_sign_verify(self):
        w = Wallet.new(); sig = w.sign(b"hello")
        self.assertTrue(verify_sig(b"hello", sig, w.address))
        self.assertFalse(verify_sig(b"tampered", sig, w.address))

    def test_transfer_and_finality(self):
        chain, alice, bob = make()
        tx = Tx(sender=alice.address, to=bob.address, amount=10 * COIN, nonce=0).sign_with(alice)
        chain.submit(tx); block, receipts = chain.produce_block()
        self.assertEqual(receipts[0]["status"], "ok")
        self.assertTrue(block.finalized)
        self.assertEqual(chain.balance(bob.address), 10 * COIN)
        self.assertEqual(chain.validate_chain(), (True, "ok"))

    def test_bad_signature_and_nonce_rejected(self):
        chain, alice, bob = make()
        tx = Tx(sender=alice.address, to=bob.address, amount=COIN, nonce=5).sign_with(alice)
        with self.assertRaises(ValueError): chain.submit(tx)
        tx2 = Tx(sender=alice.address, to=bob.address, amount=COIN, nonce=0).sign_with(alice)
        tx2.amount = 999 * COIN
        with self.assertRaises(ValueError): chain.submit(tx2)

    def test_fixed_supply_and_halving(self):
        self.assertEqual(block_reward(0), 50 * COIN)
        self.assertEqual(block_reward(210_000), 25 * COIN)
        self.assertEqual(block_reward(420_000), 12 * COIN + COIN // 2)
        chain, alice, bob = make(halving=2)
        for i in range(6):
            tx = Tx(sender=alice.address, to=bob.address, amount=COIN,
                    nonce=chain.nonce(alice.address)).sign_with(alice)
            chain.submit(tx); chain.produce_block()
        self.assertLessEqual(chain.total_issued, MAX_SUPPLY)
        rewards = [b.reward for b in chain.blocks[1:]]
        # heights 1..: reward halves every 2 blocks in this test chain
        self.assertEqual(rewards[:3], [50 * COIN, 25 * COIN, 25 * COIN])

    def test_genesis_over_cap_rejected(self):
        vals = [(Wallet.from_seed("v0"), 1)]
        with self.assertRaises(AssertionError):
            Chain(vals, {Wallet.from_seed("x").address: MAX_SUPPLY + 1})

    def test_token_contract(self):
        chain, alice, bob = make()
        chain.submit(Tx(sender=alice.address, to="", nonce=0,
                        data={"deploy": "token"}).sign_with(alice))
        _, receipts = chain.produce_block()
        contract = receipts[0]["result"]["contract"]
        chain.submit(Tx(sender=alice.address, to=contract, nonce=1,
                        data={"method": "mint", "args": {"to": alice.address, "amount": 500}}).sign_with(alice))
        chain.produce_block()
        chain.submit(Tx(sender=alice.address, to=contract, nonce=2,
                        data={"method": "transfer", "args": {"to": bob.address, "amount": 200}}).sign_with(alice))
        _, receipts = chain.produce_block()
        self.assertEqual(receipts[0]["status"], "ok")
        bal = chain.contracts[contract]["storage"]["balances"]
        self.assertEqual((bal[alice.address], bal[bob.address]), (300, 200))

    def test_contract_revert_keeps_fee(self):
        chain, alice, bob = make()
        chain.submit(Tx(sender=alice.address, to="", nonce=0,
                        data={"deploy": "counter"}).sign_with(alice))
        _, r = chain.produce_block(); contract = r[0]["result"]["contract"]
        before = chain.balance(alice.address)
        chain.submit(Tx(sender=alice.address, to=contract, amount=5 * COIN, nonce=1,
                        data={"method": "nope", "args": {}}).sign_with(alice))
        _, receipts = chain.produce_block()
        self.assertEqual(receipts[0]["status"], "reverted")
        self.assertEqual(chain.balance(alice.address), before - 1000)  # fee only

    def test_parallel_conflict_components(self):
        a, b, c, d = [Wallet.from_seed(x) for x in "abcd"]
        txs = [Tx(sender=a.address, to=b.address), Tx(sender=c.address, to=d.address),
               Tx(sender=b.address, to=c.address)]
        comps = Chain.conflict_components(txs)
        self.assertEqual(len(comps), 1)  # b and c link all three
        txs2 = txs[:2]
        self.assertEqual(len(Chain.conflict_components(txs2)), 2)

    def test_parallel_execution_many_wallets(self):
        vals = [(Wallet.from_seed(f"v{i}"), 100) for i in range(4)]
        wallets = [Wallet.from_seed(f"w{i}") for i in range(20)]
        sinks = [Wallet.from_seed(f"s{i}") for i in range(20)]
        chain = Chain(vals, {w.address: 1000 * COIN for w in wallets})
        for i, w in enumerate(wallets):
            for nonce in range(5):
                chain.mempool.append(Tx(sender=w.address, to=sinks[i].address,
                                        amount=COIN, nonce=nonce).sign_with(w))
        block, receipts = chain.produce_block(workers=8)
        self.assertEqual(sum(1 for r in receipts if r["status"] == "ok"), 100)
        self.assertTrue(all(chain.balance(s.address) == 5 * COIN for s in sinks))

    def test_vault(self):
        chain, alice, bob = make()
        chain.submit(Tx(sender=alice.address, to="", nonce=0,
                        data={"deploy": "vault"}).sign_with(alice))
        _, r = chain.produce_block(); vault = r[0]["result"]["contract"]
        chain.submit(Tx(sender=alice.address, to=vault, amount=7 * COIN, nonce=1,
                        data={"method": "deposit", "args": {}}).sign_with(alice))
        chain.produce_block()
        self.assertEqual(chain.balance(vault), 7 * COIN)

if __name__ == "__main__":
    unittest.main()
