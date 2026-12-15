# WARP3/projects/behemoth_eye/eye/tree_wake.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tree_wake.py
#  Used by   : eye/concept_cycle.py (ConceptCycle.run - which of the concepts the trees ask are run each cycle;
#              comes_raw - where a pass is measured from, BUILD_LOG 2956),
#              eye/keeping.py (kept with the Eye and put back);
#              eye/tests/test_a_concept_wakes_by_its_own_tree.py.
#  Uses      : eye/dependencies.py (Dependencies.share - how much of what feeds a concept is on the piece),
#              eye/signal_carried.py (parents_of), eye/tree_bottom.py (is_bottom).
#  Description:
#    THE TREE IS THE ACTIVATION (BUILD_LOG 2950). Which concepts are run in a cycle was decided by an activation
#    node for each concept - one small learner that read the whole state of the look, with learning of its own
#    beside the pair's. Here there is no learner: a concept wakes by how much of its OWN TREE is on the piece,
#    measured against its own usual, and the pair then says is or is not.
#      * A token's own pair (and a holder of tokens) wakes when its token is given with the piece - as before.
#      * A concept whose own name is given with the piece (a lesson's label) wakes: the lesson says it is here.
#      * A concept with a named part, or a sub-concept of its name, on the piece wakes - as the trees ask it.
#      * Any other concept above the tokens wakes when the share of what feeds it that is on the piece - by the
#        weights the Eye's own book of what fired on top of what keeps - is at least the least share it has ever
#        fired with. One that has not fired with a tree yet wakes when ALL of what it usually rests on is here -
#        the whole of its tree, as it was made - so a new concept costs nothing where only a part of its tree is.
#      * A concept nothing feeds, on a piece that comes with tokens: it does not wake unless its own name is
#        given - the tokens are the first layer there, and it cannot fire without previous concepts. The look a
#        lesson makes with its label on the piece writes its tree; exploring (eye/tree_explore.py) still reads a
#        few such concepts quietly each cycle, so a tree can start.
#      * A concept nothing feeds, on a RAW piece - one that comes with no tokens at all, so there is nothing for
#        any tree to rest on: the trees cannot say, and it is left to its activation node, as before (`bare`).
#        NOT DECIDED BY ANDREW: his words were for the trees; a raw piece has none. (Corrected 2026-12-14,
#        BUILD_LOG 2954: pieces with no tokens ARE given to the live Eye - the depth, true-image and media
#        lessons take raw pictures, picture changes, sound and video. Measured there: no tree is written, the
#        node decides, 129 of 168 fresh raw pictures right. What was tried in its place is in 2954 and 2955.)
#    What each concept has fired with is kept with the Eye (its least share). No number is set here.
#  User intention (Andrew, 2026-12-14 17:49): "We should also sit there and figure out a better system than the
#    node activation system for actually activating the concept pairs, since we're doing it in trees." (17:59, to
#    "The tree is the activation. A concept wakes by how much of its own tree has fired, measured against its own
#    usual. The pair then says is or is not. No learned node."): "lets go with one". 2026-12-13 13:53: "we can use
#    the trees I said before to limit which ones are able to fire without previous concepts".
# ============================================================================
"""Which asked concepts are run: each by how much of its own tree is on the piece."""
from __future__ import annotations

from .signal_carried import parents_of
from .tree_bottom import is_bottom


def comes_raw(pairs: dict, given) -> bool:
    """Intention: whether a piece comes RAW - with no tokens at all. Everything given with it, if anything, is a
    label (a pair above the tokens); a token (or a name with no pair yet) given with it makes it a piece with
    tokens. One rule for whoever asks (TreeWake.asked; the cascade's passes, BUILD_LOG 2956)."""
    return all(other in pairs and not is_bottom(pairs[other]) for other in given)


class TreeWake:
    """The concepts that wake in a cycle, and what each has fired with."""

    def __init__(self, concepts, dependencies, prerequisites=None) -> None:
        """Intention: the Eye's own books - its pairs, what fired on top of what, and (a callable giving) what is
        made of what. Nothing has fired with a tree yet."""
        self.concepts, self.dependencies = concepts, dependencies
        self.prerequisites = prerequisites or (lambda: None)
        # Intention: for each concept, the least share of its tree it has ever fired with - its own usual's floor.
        self.least: dict = {}
        # Intention: the share each asked concept had the last time it was asked - what a firing is written at.
        self.last: dict = {}
        # Intention: the concepts of the last asking that nothing feeds, on a raw piece - the trees cannot say.
        self.bare: list = []

    def _led(self, here: set) -> set:
        """Intention: the concepts a name on the piece leads to by name or by the book of parts - the parents of a
        sub-concept that is here, and the wholes of a named part that is here."""
        pairs, out = self.concepts.pairs, set()
        for name in here:
            out.update(parents_of(name, pairs))
        book = self.prerequisites()
        for whole, parts in (book.links.items() if book is not None else ()):
            if whole in pairs and any(part in here for part in parts):
                out.add(whole)
        return out

    def asked(self, names, here: set, given: set) -> dict:
        """{name: -1..1} for the concepts the trees ask this cycle; nought and above wakes. The concepts nothing
        feeds, when the piece is raw, are not in it - they are listed in `bare` for whoever can say.

        Intention: `here` is every name on the piece now - given with it or fired in this look; `given` the names
        given with the piece before anything looked (its tokens and a person's tags). How far above or below its
        own floor a concept's share stands is what the number says, so what woke most surely sorts first and what
        is most surely not here is known.
        """
        pairs, led, out = self.concepts.pairs, self._led(here), {}
        raw = comes_raw(pairs, given)
        self.bare = []
        for name in names:
            pair = pairs.get(name)
            if pair is None:
                continue
            share = None if is_bottom(pair) else self.dependencies.share(name, here)
            self.last[name] = share
            if is_bottom(pair) or name in given or name in led:
                out[name] = 1.0
                continue
            if share is None:
                if raw:
                    self.bare.append(name)
                else:
                    out[name] = -1.0
                continue
            floor = self.least.get(name, 1.0)
            if share >= floor:
                out[name] = (share - floor) / (1.0 - floor) if floor < 1.0 else 1.0
            else:
                out[name] = (share - floor) / floor
        return out

    @staticmethod
    def pick(said: dict, fired: set) -> list:
        """Intention: the concepts that woke and have not fired in this pass."""
        return [name for name, value in said.items() if value >= 0.0 and name not in fired]

    def fired(self, name: str) -> None:
        """Intention: a concept fired - the share of its tree it was asked with is kept if it is the least it has
        fired with. One asked with no tree (a label's first lesson) leaves no mark."""
        share = self.last.get(name)
        if share is None:
            return
        floor = self.least.get(name)
        if floor is None or share < floor:
            self.least[name] = float(share)

    def renamed(self, old: str, new: str) -> None:
        """Intention: a concept's record follows its name."""
        if old in self.least:
            self.least[str(new)] = self.least.pop(old)

    def kept(self) -> dict:
        """Intention: plain data to keep with the Eye."""
        return {"least": dict(self.least)}

    def restore(self, kept) -> None:
        """Intention: back as kept; an Eye kept before this starts with no record (each concept wakes with any of
        its tree until it has fired)."""
        self.least = {str(k): float(v) for k, v in dict((kept or {}).get("least", {})).items()}
