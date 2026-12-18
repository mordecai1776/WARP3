# WARP3/warp2/nexus/family.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/nexus/family.py
#  Used by   : warp2/nexus/{coins,here}.py, warp2/nexus/tests/.
#  Uses      : warp2/nexus/levels.py (Standing, level_named), warp2/util.py
#              (atomic_write_bytes); cryptography (Ed25519); stdlib json.
#  Description:
#    A family is everything one owner key vouches for: the person's own
#    nexus, the nexuses he layers above it, and the golems made from them.
#    The family's name is that key's public half, so a family cannot be
#    claimed — only shown, by a certificate the owner key signed:
#    {machine, its own key, family, level}. FamilyKey makes the owner key
#    once (state/share/keys/family.key, never copied, never shared) and
#    signs certificates; standing_of checks one and gives the standing, or
#    None when it is not what it says. A machine's own certificate is kept
#    in state/share/keys/certificate.json and published beside its key.
#  User intention (Andrew, 2026-11-04 00:01): "all within the same family it
#    dose not produce coins and just dose so between nexus families."
# ============================================================================
"""A family's owner key, the certificates it signs, and the standing a certificate shows."""
from __future__ import annotations

import json

from warp2.nexus.levels import Standing, level_named

# Intention: the label a certificate's signature begins with, so it is never mistaken for any other signed thing.
LABEL = b"warp-family-certificate-v1\n"


def signed_bytes(label: bytes, note: dict) -> bytes:
    """Intention: the exact bytes a signature covers — its label, then the note without its signature(s)."""
    body = {k: v for k, v in note.items() if not k.startswith("sig")}
    return label + json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")


def verified(public_hex: str, label: bytes, note: dict, field: str = "sig") -> bool:
    """Intention: whether the note's signature in this field was made by this key over these words."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(str(public_hex))).verify(
            bytes.fromhex(str(note.get(field, ""))), signed_bytes(label, note))
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


class FamilyKey:
    """The owner key a family is named by; it signs who belongs and at which level."""

    def __init__(self, state) -> None:
        """Intention: the owner key read from state/share/keys/family.key, made the first time."""
        from pathlib import Path

        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        path = Path(state) / "share" / "keys" / "family.key"
        if path.is_file():
            self.private = serialization.load_pem_private_key(path.read_bytes(), password=None)
        else:
            from warp2.util import atomic_write_bytes
            self.private = Ed25519PrivateKey.generate()
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_bytes(path, self.private.private_bytes(serialization.Encoding.PEM,
                                                                serialization.PrivateFormat.PKCS8,
                                                                serialization.NoEncryption()))
        self.family = self.private.public_key().public_bytes(serialization.Encoding.Raw,
                                                             serialization.PublicFormat.Raw).hex()

    def certify(self, machine: str, machine_key: str, level) -> dict:
        """Intention: a signed certificate that this machine, with this key, is of this family at this level."""
        note = {"machine": str(machine), "key": str(machine_key), "family": self.family,
                "level": level_named(level)}
        return dict(note, sig=self.private.sign(signed_bytes(LABEL, note)).hex())


def standing_of(certificate) -> Standing | None:
    """Intention: the standing a certificate shows, only when its family's own key signed it; None otherwise."""
    if not isinstance(certificate, dict) or not verified(certificate.get("family", ""), LABEL, certificate):
        return None
    try:
        return Standing(str(certificate["machine"]), str(certificate["key"]), str(certificate["family"]),
                        int(certificate["level"]))
    except (KeyError, TypeError, ValueError):
        return None


def keep_certificate(home, certificate: dict) -> None:
    """Intention: this machine's own certificate kept in its state and published beside its key in its feed."""
    from warp2.util import atomic_write_bytes
    data = json.dumps(certificate, sort_keys=True, indent=1).encode("utf-8")
    atomic_write_bytes(home.state / "share" / "keys" / "certificate.json", data)
    feed = home.own_feed()
    feed.mkdir(parents=True, exist_ok=True)
    atomic_write_bytes(feed / "certificate.json", data)


def certificate_of(home, machine: str = "") -> dict:
    """Intention: a machine's published certificate (this machine's own when no name is given); {} when there is none."""
    path = home.feed_of(machine) / "certificate.json" if machine else home.state / "share" / "keys" / "certificate.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
