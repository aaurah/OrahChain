"""P2P gossip prototype: message validation, dedup, peer scoring.

Phase 2 design step, NOT production networking. Production client
(go-ethereum fork recommended, see PHASE2.md) provides devp2p/libp2p,
peer discovery, encrypted transport and sync. This module pins the
application-level rules any transport must enforce, and is unit-tested
in-memory: signed announcements only, replay/dedup by hash, size caps,
peer score + ban on invalid messages, no secret fields ever gossiped.
"""
import re, time
from .core import canon, sha256, verify_sig

MAX_MESSAGE_BYTES = 256 * 1024
MESSAGE_KINDS = ("tx", "block", "vote", "peer")
SECRET_FIELD_RE = re.compile(
    r"(private|seed|mnemonic|password|secret|keystore)", re.I)
ADDR_RE = re.compile(r"^0x[0-9a-f]{40}$")


def _has_secret_field(obj):
    if isinstance(obj, dict):
        return any(SECRET_FIELD_RE.search(str(k)) or _has_secret_field(v)
                   for k, v in obj.items())
    if isinstance(obj, list):
        return any(_has_secret_field(v) for v in obj)
    return False


def make_announcement(wallet, kind, payload):
    """Sign an announcement with the sender's (testnet) wallet."""
    if kind not in MESSAGE_KINDS:
        raise ValueError(f"unknown message kind {kind!r}")
    body = {"kind": kind, "from": wallet.address, "payload": payload,
            "ts": int(time.time())}
    if _has_secret_field(body):
        raise ValueError("secret-like field forbidden in gossip")
    body["sig"] = wallet.sign(canon(body))
    body["id"] = sha256(canon(body)).hex()
    return body


def validate_announcement(msg):
    """Return (ok, reason). Checks shape, size, signature, no secrets."""
    try:
        if not isinstance(msg, dict):
            return False, "not an object"
        if len(canon(msg)) > MAX_MESSAGE_BYTES:
            return False, "message too large"
        if msg.get("kind") not in MESSAGE_KINDS:
            return False, "unknown kind"
        sender = str(msg.get("from", "")).lower()
        if not ADDR_RE.match(sender):
            return False, "bad sender address"
        if _has_secret_field(msg.get("payload")):
            return False, "secret-like field in payload"
        body = {k: msg[k] for k in ("kind", "from", "payload", "ts")}
        if sha256(canon({**body, "sig": msg.get("sig")})).hex() != msg.get("id"):
            return False, "id mismatch"
        if not verify_sig(canon(body), msg.get("sig") or {}, sender):
            return False, "bad signature"
        return True, "ok"
    except Exception as e:  # malformed input must never crash a node
        return False, f"malformed: {e}"


class GossipNode:
    """In-memory gossip relay rules: dedup, forward-once, peer scoring."""

    def __init__(self, address, ban_threshold=-10):
        self.address = address
        self.seen = set()
        self.peers = {}            # address -> score
        self.ban_threshold = ban_threshold
        self.accepted = []

    def add_peer(self, address):
        self.peers.setdefault(address.lower(), 0)

    def is_banned(self, address):
        return self.peers.get(address.lower(), 0) <= self.ban_threshold

    def receive(self, msg, from_peer):
        """Returns 'accepted' | 'duplicate' | 'rejected' | 'banned'."""
        peer = str(from_peer).lower()
        self.add_peer(peer)
        if self.is_banned(peer):
            return "banned"
        ok, _reason = validate_announcement(msg)
        if not ok:
            self.peers[peer] -= 5
            return "rejected"
        if msg["id"] in self.seen:
            return "duplicate"
        self.seen.add(msg["id"])
        self.accepted.append(msg)
        self.peers[peer] += 1
        return "accepted"

    def status(self):
        return {"address": self.address, "seen": len(self.seen),
                "accepted": len(self.accepted),
                "peers": dict(self.peers),
                "banned": [p for p in self.peers if self.is_banned(p)]}
