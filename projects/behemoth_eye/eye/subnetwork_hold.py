# WARP3/projects/behemoth_eye/eye/subnetwork_hold.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/subnetwork_hold.py
#  Used by   : eye/eye.py (Eye.teach, teach_rows, teach_looks),
#              eye/concept_blocks.py (fitted_block).
#  Uses      : eye/dependencies.py (what a pair fired on top of — read from
#              the Eye's concept_dependencies); (stdlib) nothing else.
#  Description:
#    While a labeled concept pair trains, the subnetwork it is built from is
#    held still, so the parts it stands on do not move under it while it
#    learns. Its subnetwork is (1) its sub-concepts by name — every concept
#    named "<it> ..." (cat -> cat paw, cat paw pads; the sub-concept guesses
#    are named that way, warp2/ask/subconcept_tries.py) — and (2) every pair
#    it has fired on top of in the cascades (eye/dependencies.py). Only pairs
#    already awake are held: holding a sleeping one would wake it, and a
#    sleeping one cannot be trained in this step anyway. Whatever was frozen
#    before stays frozen after; only what this hold froze is let go.
#  User intention (Andrew, muse-463, 2026-10-23 ~22:28 CDT): "the subnetwork of
#    any labeled concept pair should freeze when training and part of a
#    subnetwork concept hierarchy to prevent internal drift." BUILD_LOG 589.
# ============================================================================
"""Holding a labeled pair's subnetwork still while that pair trains."""
from __future__ import annotations


class Subnetwork:
    """The names a labeled pair is built from."""

    @staticmethod
    def of(eye, name: str) -> list:
        """Intention: its sub-concepts by name, then what it fired on top of; never itself."""
        own = " ".join(str(name).lower().split())
        pairs = getattr(getattr(eye, "concepts", None), "pairs", {}) or {}
        found = [other for other in pairs if other != name and str(other).lower().startswith(own + " ")]
        weights = getattr(getattr(eye, "concept_dependencies", None), "weights", {}) or {}
        for (under, fired), amount in weights.items():
            if fired == name and under != name and under in pairs and amount > 0.0 and under not in found:
                found.append(under)
        return found


class SubnetworkHold:
    """`with SubnetworkHold(eye, name):` — the pair's subnetwork frozen for the lesson, then let go."""

    def __init__(self, eye, name: str) -> None:
        """Intention: nothing is frozen until the lesson starts."""
        self.eye, self.name = eye, name
        self.held: list = []

    def __enter__(self) -> "SubnetworkHold":
        """Intention: every awake pair of the subnetwork that was free is frozen, and remembered."""
        pairs = self.eye.concepts.pairs
        for other in Subnetwork.of(self.eye, self.name):
            concept = pairs.get(other)
            peek = getattr(concept, "peek_pair", None)
            pair = peek() if callable(peek) else getattr(concept, "pair", None)
            if pair is not None and not getattr(pair, "frozen", False):
                pair.frozen = True
                self.held.append(pair)
        return self

    def __exit__(self, *exc) -> bool:
        """Intention: only what this hold froze is let go; an error in the lesson still lets go."""
        for pair in self.held:
            pair.frozen = False
        self.held = []
        return False

    def holds_any(self) -> bool:
        """Intention: whether this pair has a subnetwork to hold at all (the shared scale is held too then)."""
        return bool(Subnetwork.of(self.eye, self.name))
