"""Phase 2 hardening tests: validators, gossip, store, genesis, RPC."""
import copy, json, os, tempfile, unittest
from orahchain.core import Chain, Tx, Wallet, COIN
from orahchain.genesis import (demo_addresses, extract_public_addresses,
                               genesis_document, verify_genesis_document)
from orahchain.p2p import GossipNode, make_announcement, validate_announcement
from orahchain.rpc import handle_rpc
from orahchain.store import load_into, save_chain
from orahchain.validators import quorum, validate_validator_set


def registry(n=7, stake=100):
    return {"validators": [
        {"operator": f"op-{i}", "address": Wallet.from_seed(f"v{i}").address,
         "stake_orah": stake, "commission_bps": 500,
         "endpoint": f"https://v{i}.example.invalid"} for i in range(n)]}


class TestValidators(unittest.TestCase):
    def test_ok_and_quorum(self):
        rows = validate_validator_set(registry())
        q = quorum(rows)
        self.assertEqual(q["validators"], 7)
        self.assertAlmostEqual(q["quorum_stake_orah"], 700 * 2 / 3)

    def test_too_few_duplicate_and_secret_rejected(self):
        with self.assertRaises(ValueError):
            validate_validator_set(registry(4))
        dup = registry(); dup["validators"][1]["address"] = dup["validators"][0]["address"]
        with self.assertRaises(ValueError):
            validate_validator_set(dup)
        secret = registry(); secret["validators"][0]["private_key"] = "x"
        with self.assertRaises(ValueError):
            validate_validator_set(secret)

    def test_over_third_stake_rejected(self):
        doc = registry(); doc["validators"][0]["stake_orah"] = 10000
        with self.assertRaises(ValueError):
            validate_validator_set(doc)


class TestGossip(unittest.TestCase):
    def test_signed_dedup_and_ban(self):
        alice, mallory = Wallet.from_seed("alice"), Wallet.from_seed("mallory")
        node = GossipNode(Wallet.from_seed("node").address)
        msg = make_announcement(alice, "tx", {"hash": "ab" * 32})
        self.assertEqual(validate_announcement(msg), (True, "ok"))
        self.assertEqual(node.receive(msg, alice.address), "accepted")
        self.assertEqual(node.receive(msg, alice.address), "duplicate")
        bad = copy.deepcopy(msg); bad["payload"] = {"hash": "cd" * 32}
        for _ in range(3):
            self.assertIn(node.receive(bad, mallory.address), ("rejected", "banned"))
        self.assertTrue(node.is_banned(mallory.address))

    def test_secret_payload_rejected(self):
        alice = Wallet.from_seed("alice")
        with self.assertRaises(ValueError):
            make_announcement(alice, "tx", {"seed_phrase": "never gossip this"})


def demo_chain():
    validators = [(Wallet.from_seed(f"validator-{i}"), 100) for i in range(4)]
    alice = Wallet.from_seed("alice")
    return Chain(validators, {alice.address: 1000 * COIN}), alice


class TestStoreV2(unittest.TestCase):
    def test_checksum_backup_and_tamper_fail_closed(self):
        chain, alice = demo_chain()
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "state.json")
            save_chain(chain, path)
            save_chain(chain, path)  # second save keeps .bak
            self.assertTrue(os.path.exists(path + ".bak"))
            fresh, _ = demo_chain()
            load_into(fresh, path)
            self.assertEqual(fresh.balance(alice.address), 1000 * COIN)
            doc = json.load(open(path))
            doc["balances"][alice.address] = 999999 * COIN  # tamper
            json.dump(doc, open(path, "w"))
            with self.assertRaises(ValueError):
                load_into(demo_chain()[0], path)


class TestGenesisVerify(unittest.TestCase):
    def test_checksum_and_tamper(self):
        doc = genesis_document(demo_addresses(), "testnet-demo")
        self.assertEqual(verify_genesis_document(doc), (True, "ok"))
        tampered = copy.deepcopy(doc)
        tampered["allocations"][0]["amount_base_units"] += 1
        ok, _ = verify_genesis_document(tampered)
        self.assertFalse(ok)

    def test_secret_input_rejected(self):
        with self.assertRaises(ValueError):
            extract_public_addresses({"addresses": demo_addresses(),
                                      "seed_phrase": "never"})
        self.assertEqual(len(extract_public_addresses(
            {"addresses": demo_addresses()})), 88)


class TestRpc(unittest.TestCase):
    def test_read_methods_and_errors(self):
        chain, alice = demo_chain()
        def rpc(method, params=None):
            return handle_rpc(chain, {"jsonrpc": "2.0", "id": 1,
                                      "method": method, "params": params or []})
        self.assertEqual(rpc("eth_chainId")["result"], hex(777001))
        self.assertEqual(rpc("eth_getBalance", [alice.address])["result"],
                         hex(1000 * COIN))
        self.assertEqual(rpc("eth_blockNumber")["result"], "0x0")
        block = rpc("eth_getBlockByNumber", ["latest", False])["result"]
        self.assertEqual(block["number"], "0x0")
        self.assertIn("error", rpc("eth_nope"))
        self.assertIn("error", rpc("eth_getBalance", ["not-an-address"]))

    def test_submit_signed_tx(self):
        chain, alice = demo_chain()
        bob = Wallet.from_seed("bob")
        tx = Tx(sender=alice.address, to=bob.address, amount=5 * COIN,
                nonce=0).sign_with(alice)
        from dataclasses import asdict
        resp = handle_rpc(chain, {"jsonrpc": "2.0", "id": 2,
                                  "method": "orah_submitSignedTx",
                                  "params": [asdict(tx)]},
                          submit_tx=chain.submit)
        self.assertTrue(resp["result"].startswith("0x"))
        chain.produce_block()
        self.assertEqual(chain.balance(bob.address), 5 * COIN - 0)  # amount only
        found = handle_rpc(chain, {"jsonrpc": "2.0", "id": 3,
                                   "method": "eth_getTransactionByHash",
                                   "params": [resp["result"]]})["result"]
        self.assertEqual(found["to"], bob.address)


if __name__ == "__main__":
    unittest.main()
