# WARP3/warp2/share/trust.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/share/trust.py
#  Used by   : warp2/share/feed.py (FeedWriter signs, FeedReader checks),
#              warp2/work/side/share.py (tells who is waiting), warp2/share/tests/.
#  Uses      : warp2/share/home.py (ShareHome), warp2/util.py (atomic_write_bytes);
#              the store's view (has_key - a key asked by index, BUILD_LOG 1655c);
#              cryptography (Ed25519); stdlib hashlib, json, sqlite3.
#  Description:
#    Zero trust for the share (BUILD_LOG 1156). Nothing is trusted for being
#    on the home network or in the share folder; every chunk proves who wrote
#    it and that it is whole before one line of it is taken in.
#    MachineKey: this machine's own signing key (Ed25519), made once, kept in
#    its own state and never copied — not into the share folder, not into the
#    seed. Its public half goes in its feed (key.pub) so others can check it.
#    Peers: the machines this one trusts, each pinned to the key Andrew
#    approved by its fingerprint. A new feed waits until he does; a key that
#    changes, a chain that forks, or a revoke stops a feed.
#    Manifest: one small signed note per chunk — whose, which number, the
#    chunk before's hash, this chunk's hash, how many lines — so a chunk that
#    is swapped, cut short, re-ordered or rolled back is caught.
#    Origins: which machine and chunk every fact taken in came from, so all
#    of one machine's facts after a chunk can be ended in one go.
#    BUILD_LOG 2243: Peers.until - a pin may say the chunk it is read up to
#    (a warp started from a seed takes the seed's public KG, no tie back).
#  User intention (Andrew, 2026-11-03 23:33): "We also need to have it work in a
#    zero trust way." And 23:23: "get the most safe and efficient sharing we can have."
# ============================================================================
"""Who wrote a chunk, whether it is whole, and which machines this one trusts."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from warp2.share.home import ShareHome

# Intention: the label every signed note begins with, so a signature made for a chunk can never be passed off as
# anything else.
LABEL = b"warp-chunk-v1\n"
# Intention: the states a peer can be in. Only a trusted peer's chunks are read.
WAITING, TRUSTED, STOPPED = "waiting", "trusted", "stopped"


def digest(data: bytes) -> str:
    """Intention: the hash a chunk or a key is known by."""
    return hashlib.sha256(data).hexdigest()


def fingerprint(public_hex: str) -> str:
    """Intention: a key short enough to read aloud and compare by eye, in groups of four."""
    short = digest(bytes.fromhex(public_hex))[:20]
    return "-".join(short[i:i + 4] for i in range(0, len(short), 4))


def _signed_bytes(note: dict) -> bytes:
    """Intention: the exact bytes a note's signature covers — the label, then the note without its signature."""
    body = {k: v for k, v in note.items() if k != "sig"}
    return LABEL + json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")


class MachineKey:
    """This machine's own signing key; the private half never leaves its state folder."""

    def __init__(self, home: ShareHome) -> None:
        """Intention: the key read from state/share/keys/, made the first time."""
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        self.home = home
        path = home.state / "share" / "keys" / "machine.key"
        if path.is_file():
            self.private = serialization.load_pem_private_key(path.read_bytes(), password=None)
        else:
            from warp2.util import atomic_write_bytes
            self.private = Ed25519PrivateKey.generate()
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_bytes(path, self.private.private_bytes(serialization.Encoding.PEM,
                                                                serialization.PrivateFormat.PKCS8,
                                                                serialization.NoEncryption()))
        self.public_hex = self.private.public_key().public_bytes(serialization.Encoding.Raw,
                                                                 serialization.PublicFormat.Raw).hex()

    def publish(self) -> Path:
        """Intention: the public half in this machine's feed, where other machines look for it."""
        feed = self.home.own_feed()
        feed.mkdir(parents=True, exist_ok=True)
        path = feed / "key.pub"
        if not path.is_file() or path.read_text(encoding="utf-8").strip() != self.public_hex:
            (feed / "key.pub.tmp").write_text(self.public_hex, encoding="utf-8")
            (feed / "key.pub.tmp").replace(path)
        return path

    def sign(self, note: dict) -> dict:
        """Intention: the note with this machine's signature on it."""
        return dict(note, sig=self.private.sign(_signed_bytes(note)).hex())


def signed_by(note: dict, public_hex: str) -> bool:
    """Intention: whether the note was signed by this key and not changed since."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_hex)).verify(bytes.fromhex(str(note.get("sig", ""))),
                                                                            _signed_bytes(note))
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


class Peers:
    """The machines this one trusts, each pinned to one key; kept in state/share/peers.json."""

    def __init__(self, home: ShareHome) -> None:
        """Intention: the pinned peers, {} at first."""
        self.home = home
        self.path = home.state / "share" / "peers.json"
        try:
            self.known = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.known = {}

    def keep(self) -> None:
        """Intention: the peers written whole."""
        from warp2.util import atomic_write_bytes
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(self.path, json.dumps(self.known, sort_keys=True, indent=1).encode("utf-8"))

    def offered_key(self, machine: str) -> str:
        """Intention: the public key a feed says it has — a claim, until it is pinned."""
        try:
            return (self.home.feed_of(machine) / "key.pub").read_text(encoding="utf-8").strip()
        except OSError:
            return ""

    def look(self) -> list:
        """Every feed in the share folder checked against what is pinned; what is new or wrong, said once.

        Intention: a feed never seen is put down as waiting with its key's
        fingerprint, for Andrew to approve; a trusted feed whose key is not the
        pinned one is stopped. Returns what changed, to be told.
        """
        news = []
        for machine in self.home.peers():
            offered = self.offered_key(machine)
            had = self.known.get(machine)
            if had is None:
                if offered:
                    self.known[machine] = {"state": WAITING, "key": offered, "fingerprint": fingerprint(offered)}
                    news.append(f"machine {machine} is waiting to be trusted, key {fingerprint(offered)}")
            elif had["state"] != STOPPED and offered and offered != had["key"]:
                if had["state"] == TRUSTED:
                    self.stop(machine, f"its key changed to {fingerprint(offered)}")
                    news.append(f"machine {machine} stopped: its key changed")
                else:
                    had.update(key=offered, fingerprint=fingerprint(offered))
        if news:
            self.keep()
        return news

    def trust(self, machine: str, fingerprint_said: str) -> bool:
        """Intention: a waiting machine trusted, only when the fingerprint Andrew read off it is its key's."""
        had = self.known.get(machine) or {}
        said = str(fingerprint_said).strip().lower()
        if not had.get("key") or fingerprint(had["key"]) != said:
            return False
        had.update(state=TRUSTED, fingerprint=said, stopped="")
        self.known[machine] = had
        self.keep()
        return True

    def stop(self, machine: str, why: str) -> None:
        """Intention: a machine's feed no longer read, and why."""
        had = self.known.setdefault(machine, {"key": "", "fingerprint": ""})
        had.update(state=STOPPED, stopped=str(why))
        self.keep()

    def trusted_key(self, machine: str) -> str:
        """Intention: the pinned key of a trusted machine; '' for any other."""
        had = self.known.get(machine) or {}
        return had.get("key", "") if had.get("state") == TRUSTED else ""

    def until(self, machine: str):
        """Intention (BUILD_LOG 2243): the chunk a trusted machine is read up to (not including), when it was pinned
        only for the public KG a seed carried; None when it is read on."""
        said = (self.known.get(machine) or {}).get("until_chunk")
        return int(said) if isinstance(said, int) and not isinstance(said, bool) else None   # fault: ok None means read on - no limit was pinned

    def waiting(self) -> list:
        """Intention: the machines waiting for Andrew, with their fingerprints."""
        return [(m, p.get("fingerprint", "")) for m, p in sorted(self.known.items()) if p.get("state") == WAITING]


class Origins:
    """Which machine and chunk each fact taken in came from (state/share/came_in.sqlite3)."""

    def __init__(self, home: ShareHome, db=None) -> None:
        """Intention: the table beside the came-in keys, made when first needed; on the came-in table's own
        connection when one is open, so the two never lock each other."""
        import sqlite3
        self.owned = db is None
        if db is None:
            path = home.state / "share" / "came_in.sqlite3"
            path.parent.mkdir(parents=True, exist_ok=True)
            db = sqlite3.connect(str(path))
        self.db = db
        self.db.execute("CREATE TABLE IF NOT EXISTS origin (key TEXT, machine TEXT, chunk INTEGER, "
                        "PRIMARY KEY (key, machine))")

    def add(self, key: str, machine: str, chunk: int) -> None:
        """Intention: one fact's origin, the first chunk it came in."""
        self.db.execute("INSERT OR IGNORE INTO origin (key, machine, chunk) VALUES (?, ?, ?)",
                        (str(key), str(machine), int(chunk)))

    def only_from(self, machine: str, after_chunk: int) -> list:
        """Intention: the facts that came in only from this machine, in a chunk after the one named."""
        return [row[0] for row in self.db.execute(
            "SELECT key FROM origin o WHERE machine = ? AND chunk > ? AND NOT EXISTS "
            "(SELECT 1 FROM origin p WHERE p.key = o.key AND p.machine != o.machine)",
            (str(machine), int(after_chunk)))]

    def close(self) -> None:
        """Intention: what was added kept, and the table let go when this opened it."""
        self.db.commit()
        if self.owned:
            self.db.close()


def undo_from(store, home: ShareHome, machine: str, after_chunk: int, why: str) -> int:
    """Every fact that came only from one machine after a chunk, ended, and the machine stopped; how many.

    Intention: a bad machine is undone in one go and nothing is deleted —
    the endings are facts like any other, and they travel.
    """
    Peers(home).stop(machine, why)
    origins = Origins(home)
    try:
        keys = origins.only_from(machine, after_chunk)
    finally:
        origins.close()
    ended = 0
    for key in keys:
        if store.has_key(key, live=True):   # Intention (BUILD_LOG 1656c): asked of the KG held small, by the key
            store.invalidate(key, reason=f"undone: machine {machine} after chunk {after_chunk}: {why}")
            ended += 1
    return ended
