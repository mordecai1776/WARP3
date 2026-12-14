# WARP3/projects/behemoth_eye/eye/fed.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/fed.py
#  Used by   : eye/concept_cycle.py (ConceptCycle.run - which concepts' activation nodes are asked each cycle),
#              eye/tree_explore.py (Explorer - the pairs in order, for its turn through them),
#              eye/eye.py (Eye.rewired gives it the prerequisite book);
#              eye/tests/test_a_concept_is_asked_only_when_it_is_fed.py,
#              design/tests/test_andrews_words_2026_12_13_few_fire.py.
#  Uses      : eye/signal_carried.py (parents_of - a sub-concept's parents by name);
#              eye/tree_bottom.py (is_bottom - a token's own pair, never a label a lesson gave, BUILD_LOG 2938).
#  Description:
#    THE TREES DECIDE WHO MAY FIRE. A concept's activation node is asked only when the concept is fed:
#      * its own token was given with the piece (a token's pair reads the raw piece - the bottom of every tree);
#      * a numbered holder, when a token it holds was given with the piece;
#      * something that feeds it is on the piece or has fired in this cascade - what it has fired on top of
#        before (eye/dependencies.py), what it is made of by name (eye/prerequisites.py), or a sub-concept of
#        its name ("cat paw" feeds "cat").
#    So the cascade runs up the trees a layer at a time: the tokens given fire first, the concepts they feed are
#    asked next, then the concepts those feed. A concept nothing on the piece leads to is never asked, however
#    many concepts the Eye holds.
#    A concept nothing feeds yet (a person's concept or a hidden one that has not fired on top of anything, and
#    has no parts named) has no tree to wait for: it reads the raw piece like a token's pair, until its first
#    link is seen - from then on it waits for what feeds it. These are counted (`base`), so it is seen if they
#    grow.
#  User intention (Andrew, 2026-12-13 13:51): "The concepts should fire in layers and they should feed into each
#    other. That should narrow them down because they should form trees that funnel into bigger concepts."
#    (13:53): "we can use the trees I said before to limit which ones are able to fire without previous concepts."
# ============================================================================
"""Which concepts may be asked now: only those the piece, or what has fired, feeds."""
from __future__ import annotations

from .signal_carried import parents_of
from .tree_bottom import is_bottom


def given_with(tags) -> set:
    """Intention: the names given with the piece before anything looks - its own tokens and a person's tags (never
    the lines every pair leaves on every piece). A layer that does not keep them (a stand-in) gives none."""
    return set(getattr(tags, "given", ()) or ())


class Fed:
    """The concepts that may be asked, from what is on the piece and what has fired."""

    def __init__(self, concepts, dependencies, prerequisites=None) -> None:
        """Intention: the Eye's own books - its pairs, what fired on top of what, and (a callable giving) what is made
        of what. Nothing is worked out until the first cascade asks."""
        self.concepts, self.dependencies = concepts, dependencies
        self.prerequisites = prerequisites or (lambda: None)
        # Intention: the pairs as they were when last gone through (how many, and the newest name) - gone through
        # again only when a pair was made, renamed or let go, never once a cycle.
        self._seen = None
        self.base: set = set()
        # Intention (BUILD_LOG 2925): the pairs' names in the order they were made, as last gone through - what the
        # explorer takes its turn through (eye/tree_explore.py).
        self.order: list = []
        # Intention (BUILD_LOG 2929): of those, the concepts above the tokens - the only ones exploring tries where
        # nothing feeds them (a token's pair is asked by its own token and nothing else).
        self.above: list = []
        self._holder: dict = {}
        self._wholes: dict = {}
        self._links_seen = None

    def _pairs_now(self) -> dict:
        """Intention: the pairs, with the concepts nothing feeds and the numbered holders' tokens brought up to date
        when the pairs changed."""
        pairs = self.concepts.pairs
        seen = (len(pairs), next(reversed(pairs)) if pairs else None)
        if seen != self._seen:
            self.base, self._holder = set(), {}
            self.order = list(pairs)
            self.above = []
            for name, pair in pairs.items():
                if pair.kind == "synthetic":
                    for token in pair.holds:
                        self._holder[str(token)] = name
                # Intention (BUILD_LOG 2938): a label a lesson or a person gave is made the way a token's pair is, but
                # it is above the tokens - asked until its first link, then when what feeds it is on the piece.
                if not is_bottom(pair):
                    self.base.add(name)
                    self.above.append(name)
            self._seen = seen
        return pairs

    def _wholes_now(self) -> dict:
        """Intention: part -> the concepts it is a named part of, read again only when the book changed."""
        book = self.prerequisites()
        if book is None:
            return {}
        seen = (id(book.links), getattr(book, "changes", None))
        if seen != self._links_seen or getattr(book, "changes", None) is None:
            self._wholes = {}
            for whole, parts in book.links.items():
                for part in parts:
                    self._wholes.setdefault(part, []).append(whole)
            self._links_seen = seen
        return self._wholes

    def has_feeders(self, name: str) -> bool:
        """Intention: whether anything is known to feed this concept - it fired on top of something, or has named parts."""
        book = self.prerequisites()
        return self.dependencies.fed(name) or bool(book is not None and book.links.get(name))

    def askable(self, here: set, fired: set = frozenset()) -> list:
        """The concepts that may be asked now, each once, in the order they were reached.

        Intention: `here` is every name on the piece now - given with it, or fired in this cascade. From each: its
        own pair (a token's pair, or a concept free to fire again on a second pass), its holder, and every concept
        it feeds. Then the concepts nothing feeds yet. Never one that already fired in this pass.
        """
        pairs, wholes, out = self._pairs_now(), self._wholes_now(), {}
        for name in here:
            if name in pairs:
                out[name] = True
            holder = self._holder.get(name)
            if holder is not None and holder in pairs:
                out[holder] = True
            # Intention (BUILD_LOG 2929): a token's own pair is the bottom of its tree - nothing feeds it but its own
            # token. Read live 2026-12-14: 13,334 of 14,722 concepts "fed" another, nearly all of them tokens whose
            # lines had crossed where another token's pair fired - so tokens' pairs were asked with their tokens
            # nowhere on the piece. Only a concept above the tokens is asked because something feeds it.
            for above in self.dependencies.feeds(name):
                if above in pairs and not is_bottom(pairs[above]):
                    out[above] = True
            for whole in wholes.get(name, ()):
                if whole in pairs:
                    out[whole] = True
            for parent in parents_of(name, pairs):
                out[parent] = True
        for name in list(self.base):
            if name not in pairs or self.has_feeders(name):
                self.base.discard(name)
            else:
                out[name] = True
        return [name for name in out if name not in fired]
