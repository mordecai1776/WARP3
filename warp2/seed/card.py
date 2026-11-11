# WARP2/warp2/seed/card.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/seed/card.py
#  Used by   : warp2/seed/grow.py (every seed grown gets its card),
#              warp2/seed/start.py (a start reads and checks the card),
#              warp2/seed/tests/test_three_ways_to_start_from_a_seed.py.
#  Uses      : warp2/seed/parts.py (Parts), warp2/share/home.py (ShareHome),
#              warp2/share/trust.py (MachineKey, fingerprint); cryptography
#              (Ed25519); stdlib json, zipfile.
#  Description:
#    THE SEED'S CARD (seed_card.json, beside seed_manifest.json in the zip):
#      maker   - the machine that grew it: its name, its public key and the
#                key's fingerprint (never the private half, which stays in
#                the maker's state);
#      share   - the share folder the maker writes its public side to, so a
#                warp that builds on it knows where to look;
#      line    - the family line: every warp this one came from, oldest
#                first (read from the maker's own start record);
#      parts   - the core and every part, with what each needs;
#      manifest_sha256 - the hash of the file list, so the card covers every
#                file in the seed;
#      sig     - the maker's signature over all of the above.
#    A card checks out only when its signature is the maker key's over the
#    card as it is, and its manifest hash is the seed's. A seed with no card
#    (one grown before this) still starts, as a seed from no one.
#  User intention (Andrew, 2026-11-09 01:37): "And does it have a single
#    connection to where it came from?"; 01:40: "an adaptive system that can
#    accommodate a person just wanting to start their own, a person wanting to
#    build off of something else, or a person wanting to build something
#    different ... Clean, adaptive, smooth, modular." (BUILD_LOG 1467.)
# ============================================================================
"""The seed's card: who made it, where they share, the family line, the parts - signed by the maker."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

from warp2.record.kept_file import read_kept
from warp2.seed.parts import Parts

# Intention: the card's name in the zip, and the label its signature begins with, so the signature can never be
# passed off as a signature on anything else (a share chunk has its own label).
CARD_NAME = "seed_card.json"
LABEL = b"warp-seed-card-v1\n"


def _signed_bytes(card: dict) -> bytes:
    """Intention: the exact bytes the signature covers - the label, then the card without its signature."""
    body = {k: v for k, v in card.items() if k != "sig"}
    return LABEL + json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")


def line_of(state) -> list:
    """Intention: the family line this warp carries - the line it started with and the seed it started from."""
    start = read_kept(Path(state) / "seed" / "start.json", {})
    line = list(start.get("line") or [])
    came = start.get("from") or {}
    if came.get("fingerprint"):
        line.append({k: came.get(k, "") for k in ("machine", "fingerprint", "manifest_sha256", "grown_at")}
                    | {"way": start.get("way", "")})
    return line


class SeedCard:
    """A card made by this machine for a seed it grew, signed with this machine's key."""

    def __init__(self, root, state) -> None:
        """Intention: the tree, and the state the machine's key and start record are in."""
        from warp2.share.home import ShareHome
        self.root, self.state = Path(root), Path(state)
        self.home = ShareHome(self.root, self.state)

    def make(self, files: dict, manifest_sha256: str, grown_at: str) -> dict:
        """Intention: the card for these files, signed."""
        from warp2.share.trust import MachineKey, fingerprint
        key = MachineKey(self.home)
        parts = Parts(files)
        card = {"kind": "warp_seed_card", "manifest_sha256": str(manifest_sha256), "grown_at": str(grown_at),
                "maker": {"machine": self.home.machine, "key": key.public_hex,
                          "fingerprint": fingerprint(key.public_hex)},
                "share": {"folder": str(self.home.dir)}, "line": line_of(self.state),
                "parts": {name: sorted(needs) for name, needs in parts.needs().items()}}
        return dict(card, sig=key.private.sign(_signed_bytes(card)).hex())

    def put_in(self, seed_zip, card: dict) -> None:
        """Intention: the card added to the seed, beside its manifest."""
        with zipfile.ZipFile(seed_zip, "a", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(CARD_NAME, json.dumps(card, indent=1, sort_keys=True))


def read_card(zf: zipfile.ZipFile) -> dict:
    """Intention: the card in an open seed; {} for a seed grown before cards."""
    if CARD_NAME not in zf.namelist():
        return {}
    return json.loads(zf.read(CARD_NAME).decode("utf-8"))


def card_checks(card: dict, manifest_sha256: str) -> str:
    """Intention: "" when the card is signed by its maker's key and covers this seed; otherwise why not."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from warp2.share.trust import fingerprint
    maker = card.get("maker") or {}
    if card.get("manifest_sha256") != manifest_sha256:
        return "the card is for another seed"
    try:
        if fingerprint(maker.get("key", "")) != maker.get("fingerprint"):
            return "the card's fingerprint is not its key's"
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(maker["key"])).verify(
            bytes.fromhex(str(card.get("sig", ""))), _signed_bytes(card))
    except (InvalidSignature, ValueError, TypeError, KeyError):
        return "the card's signature does not check out"
    return ""
