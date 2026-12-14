# WARP3/projects/behemoth_eye/eye/subnetwork_hold.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/subnetwork_hold.py
#  Used by   : eye/eye.py (Eye.teach, teach_rows, teach_looks),
#              eye/concept_blocks.py (fitted_block).
#  Uses      : eye/tree_bottom.py (is_bottom - who has no chain to hold or free, BUILD_LOG 2938);
#              eye/dependencies.py (what a pair fired on top of — read from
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
#    HELD AND FREE IN THE SAME MEASURE (BUILD_LOG 2927). A pair that has a
#    subnetwork is taught with it held and with it free, lesson about
#    (eye/chain_turns.py): on a free lesson nothing is frozen (`free` says
#    so), and where the lesson knows the piece (Eye.teach_looks) the chain
#    is taught first, lowest layer first.
#    A token's own pair is the bottom of its tree and takes no turn.
#  User intention (Andrew, muse-463, 2026-10-23 ~22:28 CDT): "the subnetwork of
#    any labeled concept pair should freeze when training and part of a
#    subnetwork concept hierarchy to prevent internal drift." BUILD_LOG 589.
#    (2026-12-13 18:36): "when they are frozen is improtant and it should
#    train with and without in the same measure."
# ============================================================================
"""Holding a labeled pair's subnetwork still while that pair trains."""
from __future__ import annotations

from .tree_bottom import is_bottom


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

    def __init__(self, eye, name: str, count: bool = True) -> None:
        """Intention: nothing is frozen until the lesson starts. `count` False is a lesson inside another pair's free
        lesson (a chain member being taught): it is always held, and not counted as a turn of its own."""
        self.eye, self.name, self.count = eye, name, bool(count)
        self.held: list = []
        # Intention (BUILD_LOG 2927): whether this lesson leaves the subnetwork free to learn; decided once, when
        # first asked (`_turn`).
        self.free = False
        # Intention: whether this lesson was counted as one of the pair's turns (it has a chain to hold or free).
        self.counted = False
        self._decided = False

    def _turn(self) -> bool:
        """Intention: this lesson's turn, decided and counted once - free only for a pair that has a subnetwork, on
        an Eye that keeps the turns, when its free lessons are behind its held ones. Whether it is free."""
        if not self._decided:
            self._decided = True
            turns = getattr(self.eye, "chain_turns", None)
            # Intention: a token's own pair is the bottom of its tree - it has no chain to hold or free, so it
            # takes no turn (its lessons are as they always were).
            mine = (getattr(getattr(self.eye, "concepts", None), "pairs", {}) or {}).get(self.name)
            # (BUILD_LOG 2938: a label a lesson gave is above the tokens and has a chain; eye/tree_bottom.py.)
            above_tokens = not is_bottom(mine)
            if self.count and above_tokens and turns is not None and Subnetwork.of(self.eye, self.name):
                self.free = turns.free_next(self.name)
                turns.took(self.name, self.free)
                self.counted = True
        return self.free

    def __enter__(self) -> "SubnetworkHold":
        """Intention: every awake pair of the subnetwork that was free is frozen, and remembered."""
        if self._turn():
            return self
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
        """Intention: whether this pair has a subnetwork that this lesson holds (the shared scale is held too then);
        on a free lesson nothing is held."""
        return not self._turn() and bool(Subnetwork.of(self.eye, self.name))
