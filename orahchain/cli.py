"""CLI demo: python3 -m orahchain.cli demo | serve | bench"""
import sys
from .core import Tx, COIN
from .server import make_demo_chain, serve

def demo():
    chain, w = make_demo_chain()
    alice, bob = w["alice"], w["bob"]
    print(f"Alice {alice.address}  {chain.balance(alice.address)/COIN:,.0f} ORAH")
    print(f"Bob   {bob.address}  {chain.balance(bob.address)/COIN:,.0f} ORAH")
    # transfer
    tx = Tx(sender=alice.address, to=bob.address, amount=25 * COIN,
            nonce=chain.nonce(alice.address)).sign_with(alice)
    chain.submit(tx)
    # deploy token contract + mint + transfer
    deploy = Tx(sender=alice.address, to="", amount=0, nonce=1,
                data={"deploy": "token"}).sign_with(alice)
    chain.submit(deploy)
    block, receipts = chain.produce_block()
    contract = [r["result"]["contract"] for r in receipts
                if isinstance(r.get("result"), dict) and "contract" in r["result"]][0]
    print(f"Block {block.height} hash={block.hash()[:16]}… finalized={block.finalized} "
          f"reward={block.reward/COIN} ORAH votes={len(block.votes)}")
    print(f"Token contract {contract}")
    mint = Tx(sender=alice.address, to=contract, nonce=2,
              data={"method": "mint", "args": {"to": alice.address, "amount": 1000}}).sign_with(alice)
    chain.submit(mint); chain.produce_block()
    send = Tx(sender=alice.address, to=contract, nonce=3,
              data={"method": "transfer", "args": {"to": bob.address, "amount": 250}}).sign_with(alice)
    chain.submit(send); block, receipts = chain.produce_block()
    print(f"Block {block.height} token transfer receipt: {receipts}")
    print(f"Alice {chain.balance(alice.address)/COIN:,.6f} ORAH | "
          f"Bob {chain.balance(bob.address)/COIN:,.6f} ORAH")
    print(f"Height {chain.height} issued {chain.total_issued/COIN:,.2f} / 21,000,000 ORAH "
          f"valid={chain.validate_chain()}")

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "demo"
    if cmd == "demo": demo()
    elif cmd == "serve": serve(port=int(sys.argv[2]) if len(sys.argv) > 2 else 8546)
    elif cmd == "bench":
        from .bench import main; main()
    else: print(__doc__)
