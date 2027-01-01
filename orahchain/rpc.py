"""JSON-RPC 2.0 compatibility layer (read methods + raw signed tx submit).

Explorer/wallet compatibility step toward Ethereum tooling. Honest limits:
OrahChain prototype addresses are sha256(pubkey) truncated, NOT Ethereum
keccak addresses, and tx signing is prototype RFC6979 over canonical JSON,
NOT EIP-155 RLP. So MetaMask/Rabby cannot sign for this prototype yet;
that arrives with the go-ethereum fork (PHASE2.md). Read methods here use
Ethereum hex-quantity conventions so explorers/indexers can integrate now.
"""
import re
from .core import Tx, CHAIN_ID, COIN

ADDR_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")


def _hex(n):
    return hex(int(n))


def _block_tag(chain, tag):
    if tag in (None, "latest", "finalized", "safe"):
        return chain.blocks[-1]
    if tag == "earliest":
        return chain.blocks[0]
    if isinstance(tag, int):
        height = tag
    elif isinstance(tag, str) and tag.startswith("0x"):
        height = int(tag, 16)
    else:
        raise ValueError(f"bad block tag {tag!r}")
    if not (0 <= height < len(chain.blocks)):
        return None
    return chain.blocks[height]


def _block_json(chain, b, full_txs=False):
    if b is None:
        return None
    txs = []
    for t in b.txs:
        h = "0x" + Tx(**t).hash()
        if full_txs:
            txs.append({"hash": h, "from": t["sender"], "to": t["to"] or None,
                        "value": _hex(t["amount"]), "nonce": _hex(t["nonce"]),
                        "blockNumber": _hex(b.height)})
        else:
            txs.append(h)
    return {"number": _hex(b.height), "hash": "0x" + b.hash(),
            "parentHash": "0x" + b.prev_hash,
            "timestamp": _hex(int(b.timestamp)),
            "miner": b.proposer, "transactions": txs,
            "finalized": b.finalized, "txRoot": "0x" + b.tx_root}


def handle_rpc(chain, req, submit_tx=None):
    """req: parsed JSON-RPC request dict (single, not batch).
    submit_tx: callable(Tx)->hash for orah_submitSignedTx."""
    if not isinstance(req, dict) or req.get("jsonrpc") != "2.0":
        return _err(req, -32600, "invalid request: want JSON-RPC 2.0")
    method, params = req.get("method", ""), req.get("params") or []
    try:
        if method == "eth_chainId":
            result = _hex(CHAIN_ID)
        elif method == "net_version":
            result = str(CHAIN_ID)
        elif method == "web3_clientVersion":
            result = "OrahChain/testnet-prototype-phase2"
        elif method == "eth_blockNumber":
            result = _hex(chain.height)
        elif method == "eth_getBalance":
            addr = _addr(params)
            result = _hex(chain.balance(addr))
        elif method == "eth_getTransactionCount":
            result = _hex(chain.nonce(_addr(params)))
        elif method == "eth_getBlockByNumber":
            result = _block_json(chain, _block_tag(chain, params[0] if params else "latest"),
                                 bool(params[1]) if len(params) > 1 else False)
        elif method == "eth_getTransactionByHash":
            result = _tx_by_hash(chain, str(params[0]).lower().removeprefix("0x"))
        elif method == "orah_health":
            result = {"network": "testnet-demo", "height": chain.height,
                      "finalized": chain.blocks[-1].finalized,
                      "issued_orah": chain.total_issued / COIN,
                      "warning": "TESTNET DEMO ONLY - no real value, not mainnet"}
        elif method == "orah_submitSignedTx":
            if submit_tx is None:
                return _err(req, -32601, "tx submission not enabled here")
            if not params or not isinstance(params[0], dict):
                return _err(req, -32602, "want signed tx object (prototype format)")
            result = "0x" + submit_tx(Tx(**params[0]))
        else:
            return _err(req, -32601, f"method not found: {method}")
    except Exception as e:
        return _err(req, -32602, str(e))
    return {"jsonrpc": "2.0", "id": req.get("id"), "result": result}


def _addr(params):
    if not params or not ADDR_RE.match(str(params[0])):
        raise ValueError("want 0x + 40 hex address")
    return str(params[0]).lower()


def _tx_by_hash(chain, h):
    for b in chain.blocks:
        for t in b.txs:
            if Tx(**t).hash() == h:
                return {"hash": "0x" + h, "from": t["sender"],
                        "to": t["to"] or None, "value": _hex(t["amount"]),
                        "nonce": _hex(t["nonce"]),
                        "blockNumber": _hex(b.height),
                        "blockHash": "0x" + b.hash()}
    return None


def _err(req, code, message):
    return {"jsonrpc": "2.0", "id": req.get("id") if isinstance(req, dict) else None,
            "error": {"code": code, "message": message}}
