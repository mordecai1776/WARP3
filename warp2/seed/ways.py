# WARP2/warp2/seed/ways.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/seed/ways.py
#  Used by   : warp2/seed/start.py (the way a person chose),
#              warp2/seed/tests/test_three_ways_to_start_from_a_seed.py.
#  Uses      : warp2/seed/parts.py (Parts), warp2/share/home.py (ShareHome,
#              ShareWhere), warp2/share/trust.py (MachineKey, Peers, TRUSTED,
#              fingerprint).
#  Description:
#    THREE WAYS TO START FROM ONE SEED. Each way says which parts it takes
#    and what it ties, and nothing else:
#      own        - "start your own": every part; a new warp with its own key
#                   and no tie to the maker. Where it came from is kept as
#                   history only.
#      build_on   - "build off of something else": every part; the maker is
#                   trusted from the first run, pinned to the key on the
#                   seed's card - but only when the person typed the maker's
#                   fingerprint and it matched; the share folder is the
#                   maker's, so the maker's public side comes in; this warp's
#                   own key is put in the share folder, where it waits for
#                   the maker to approve it back. One tie, both ends agreed.
#      different  - "build something different": the core, the parts chosen,
#                   and whatever they need; its own key, no live tie; the
#                   family line is kept, so where it branched from is known.
#  User intention (Andrew, 2026-11-09 01:40): "an adaptive system that can
#    accommodate a person just wanting to start their own, a person wanting to
#    build off of something else, or a person wanting to build something
#    different ... Clean, adaptive, smooth, modular." (BUILD_LOG 1467.)
# ============================================================================
"""The three ways to start from a seed: your own, building on it, or something different."""
from __future__ import annotations

from warp2.seed.parts import Parts


class Way:
    """One way to start: which parts it takes, and what it ties once the warp is in place."""

    name = ""
    said = ""

    def parts(self, parts: Parts, chosen) -> list:
        """Intention: every part, unless the way says otherwise."""
        return parts.names()

    def tie(self, root, state, card: dict, fingerprint_said: str) -> dict:
        """Intention: nothing tied, unless the way says otherwise."""
        return {"tied": False}


class OwnWay(Way):
    """A new warp of your own."""

    name = "own"
    said = "Start your own: a new warp, its own key, no tie to where it came from."


class BuildOnWay(Way):
    """A warp tied to its maker by one agreed link."""

    name = "build_on"
    said = "Build on it: trust the maker and take in its public side; the maker approves you back."

    def tie(self, root, state, card: dict, fingerprint_said: str) -> dict:
        """Intention: the maker pinned and trusted only on a matching fingerprint; the share folder kept; this warp's key offered."""
        from warp2.share.home import ShareHome, ShareWhere
        from warp2.share.trust import TRUSTED, MachineKey, Peers
        maker = card.get("maker") or {}
        if not maker.get("key"):
            raise ValueError("this seed has no maker on its card, so there is nothing to build on")
        if str(fingerprint_said).strip().lower() != str(maker.get("fingerprint", "")).lower():
            raise ValueError("the fingerprint typed is not the maker's - read it off the maker's machine "
                             "(state\\seed\\last.json, \"maker_fingerprint\") and try again")
        folder = str((card.get("share") or {}).get("folder", ""))
        ShareWhere(state).keep(folder)
        home = ShareHome(root, state)
        peers = Peers(home)
        peers.known[maker["machine"]] = {"state": TRUSTED, "key": maker["key"], "fingerprint": maker["fingerprint"],
                                         "stopped": "", "why": "the maker of the seed this warp started from"}
        peers.keep()
        offered = None
        if folder:
            key = MachineKey(home)
            try:
                offered = str(key.publish())
            except OSError as exc:
                offered = f"not yet: the share folder could not be written ({type(exc).__name__}); it is offered on the first share turn"
        return {"tied": True, "maker": maker["machine"], "share": folder, "offered": offered}


class DifferentWay(Way):
    """A branch: the parts chosen and what they need, its own key, its family line kept."""

    name = "different"
    said = "Build something different: pick the parts; its own key; where it branched from is kept."

    def parts(self, parts: Parts, chosen) -> list:
        """Intention: the core, the chosen parts, and whatever any of them needs."""
        return parts.closed(chosen)


WAYS = {way.name: way for way in (OwnWay(), BuildOnWay(), DifferentWay())}
