# WARP3/warp2/nexus/here.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/nexus/here.py
#  Used by   : warp2/work/side/share.py (ShareStep, every share turn).
#  Uses      : warp2/nexus/family.py (FamilyKey, standing_of, keep_certificate,
#              certificate_of), warp2/nexus/levels.py (PERSONAL, EXTENSION,
#              GOLEM, name_of), warp2/share/trust.py (MachineKey, Peers);
#              stdlib json.
#  Description:
#    This machine's own standing, kept every share turn (BUILD_LOG 1159).
#    - It has a certificate of its own key: that is its standing.
#    - It holds its family's owner key: it is the family's personal nexus
#      and certifies itself so.
#    - No machine in the share folder has a certificate yet: it is the first,
#      so it starts the family and is its personal nexus (Andrew's PC, the
#      memory, is the first).
#    - Otherwise it waits to be taken into the family: it publishes what it
#      bloomed as (asks.json) and looks for its certificate in the feeds of
#      machines it trusts.
#    The family's personal nexus takes in every machine Andrew trusted by its
#    key's fingerprint: a machine that bloomed as a nexus as an extension
#    nexus (Layer 1), anything lighter as a golem. Its certificate is put in
#    the personal nexus's own feed, certificates/<machine>.json.
#  User intention (Andrew, 2026-11-04 00:01): "the system recognizes levels of
#    control. The nexuses should be able to layer in levels."
# ============================================================================
"""This machine's standing in its family, kept each turn; trusted machines taken into the family."""
from __future__ import annotations

import json

from warp2.nexus.family import FamilyKey, certificate_of, keep_certificate, standing_of
from warp2.nexus.levels import EXTENSION, GOLEM, PERSONAL, name_of


class FamilyHere:
    """This machine's place in its family, and the machines it takes in when it is the personal nexus."""

    def __init__(self, home) -> None:
        """Intention: the share home, this machine's own key, and the news to tell."""
        from warp2.share.trust import MachineKey
        self.home, self.key = home, MachineKey(home)
        self.news: list = []

    def _bloomed_as(self) -> str:
        """Intention: what the bloom fitted this machine as ("nexus", "light", ...), "nexus" when unsaid."""
        try:
            said = json.loads((self.home.state / "seed" / "bloom.json").read_text(encoding="utf-8"))
            return str((said.get("plan") or {}).get("tier") or "nexus")
        except (OSError, ValueError, AttributeError):
            return "nexus"

    def _mine(self, certificate):
        """Intention: the standing a certificate gives, only when it is for this machine's own key."""
        standing = standing_of(certificate)
        return standing if standing is not None and standing.key == self.key.public_hex else None

    def _first_here(self) -> bool:
        """Intention: whether no other machine in the share folder has a certificate yet."""
        return not any(certificate_of(self.home, peer) for peer in self.home.peers())

    def standing(self):
        """This machine's standing, made or found; None while it waits to be taken in.

        Intention: a family is started only once, by the first machine; every
        later one is taken in by it, so Andrew's machines are one family and
        never pay each other external coins.
        """
        standing = self._mine(certificate_of(self.home))
        if standing is not None:
            return standing
        owner = self.home.state / "share" / "keys" / "family.key"
        if owner.is_file() or self._first_here():
            certificate = FamilyKey(self.home.state).certify(self.home.machine, self.key.public_hex, PERSONAL)
            keep_certificate(self.home, certificate)
            self.news.append(f"this machine is the personal nexus of family {certificate['family'][:16]}")
            return standing_of(certificate)
        return self._taken_in()

    def _taken_in(self):
        """Intention: a waiting machine says what it bloomed as, and keeps its certificate once a trusted machine gives it."""
        from warp2.share.trust import Peers
        feed = self.home.own_feed()
        feed.mkdir(parents=True, exist_ok=True)
        (feed / "asks.json").write_text(json.dumps({"bloomed_as": self._bloomed_as()}), encoding="utf-8")
        peers = Peers(self.home)
        for peer in self.home.peers():
            if not peers.trusted_key(peer):
                continue
            path = self.home.feed_of(peer) / "certificates" / f"{self.home.machine}.json"
            try:
                certificate = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            standing = self._mine(certificate)
            if standing is not None:
                keep_certificate(self.home, certificate)
                self.news.append(f"taken into family {standing.family[:16]} as {name_of(standing.level)}")
                return standing
        return None

    def take_in(self) -> list:
        """Every machine Andrew trusted and this family has not certified, certified at its level; the names.

        Intention: only the holder of the family's owner key does this, and
        only for machines trusted by their key's fingerprint — zero trust: the
        key it certifies is the one Andrew approved, never the one a feed says.
        """
        from warp2.share.trust import Peers
        if not (self.home.state / "share" / "keys" / "family.key").is_file():
            return []
        family, peers, given = FamilyKey(self.home.state), Peers(self.home), []
        place = self.home.own_feed() / "certificates"
        for peer in self.home.peers():
            key = peers.trusted_key(peer)
            if not key or (place / f"{peer}.json").is_file():
                continue
            try:
                asks = json.loads((self.home.feed_of(peer) / "asks.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                asks = {}
            level = EXTENSION if asks.get("bloomed_as", "nexus") == "nexus" else GOLEM
            place.mkdir(parents=True, exist_ok=True)
            (place / f"{peer}.json").write_text(json.dumps(family.certify(peer, key, level), sort_keys=True),
                                               encoding="utf-8")
            given.append(peer)
            self.news.append(f"took machine {peer} into the family as {name_of(level)}")
        return given
