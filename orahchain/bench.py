"""Local benchmark. Measures THIS prototype on THIS machine only.
No 'fastest in the world' claim: real chains run distributed consensus,
networking and audited clients; this is a single-process Python prototype."""
import time
from .core import Chain, Tx, Wallet, COIN

def main(n_wallets=100, tx_per_wallet=5):
    validators = [(Wallet.from_seed(f"validator-{i}"), 100) for i in range(4)]
    wallets = [Wallet.from_seed(f"bench-{i}") for i in range(n_wallets)]
    sinks = [Wallet.from_seed(f"sink-{i}") for i in range(n_wallets)]
    alloc = {w.address: 10_000 * COIN for w in wallets}
    chain = Chain(validators, alloc)
    txs = []
    t0 = time.perf_counter()
    for i, w in enumerate(wallets):
        for nonce in range(tx_per_wallet):
            txs.append(Tx(sender=w.address, to=sinks[i].address, amount=COIN,
                          nonce=nonce).sign_with(w))
    sign_s = time.perf_counter() - t0
    for tx in txs: chain.mempool.append(tx)  # bypass per-tx mempool nonce scan
    t0 = time.perf_counter()
    block, receipts = chain.produce_block(workers=8)
    exec_s = time.perf_counter() - t0
    ok = sum(1 for r in receipts if r["status"] == "ok")
    print(f"txs={len(txs)} ok={ok} block={block.height} finalized={block.finalized}")
    print(f"signing: {len(txs)/sign_s:,.0f} tx/s ({sign_s:.2f}s, pure-Python ECDSA)")
    print(f"parallel execution+finality: {len(txs)/exec_s:,.0f} TPS ({exec_s:.3f}s) "
          f"on this machine, disjoint accounts")
    print(f"valid={chain.validate_chain()}")
    return len(txs) / exec_s

if __name__ == "__main__":
    main()
