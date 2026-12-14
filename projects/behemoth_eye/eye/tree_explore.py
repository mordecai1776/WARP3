# WARP3/projects/behemoth_eye/eye/tree_explore.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tree_explore.py
#  Used by   : eye/concept_cycle.py (ConceptCycle._explore - which concepts are read quietly each cycle),
#              eye/eye.py (Eye.rewired makes it from the Eye's own books);
#              eye/tests/test_the_eye_explores_to_grow_its_trees.py.
#  Uses      : eye/tree_bottom.py (is_bottom - a label a lesson gave is tried like any concept, BUILD_LOG 2938);
#              eye/fed.py (Fed.order - the pairs, in the order they were made), eye/tree_trials.py (Trials),
#              eye/dependencies.py (Dependencies.count - how thin a concept's tree is); math.
#  Description:
#    WHO IS TRIED OUTSIDE ITS TREE. The trees decide who may fire (eye/fed.py), so a concept nothing on a piece
#    feeds would never be met there again - and no tree could grow. Each cycle a few such concepts are read
#    quietly (their pair answers; nothing is tagged, fed or said), to see whether they fire here:
#      * first, every concept with a link on trial under something on the piece (eye/tree_trials.py) - a trial
#        is proven or dropped only by being read again;
#      * then new ones, as many as were asked this cycle times what exploring pays (Trials.pay), so it costs
#        with what fires, never with how many concepts the Eye holds. Half are the concepts closest to what is
#        here - those that ran together with it before - the thinnest trees first (need: a concept with few
#        feeders has the most to gain); the rest are taken in turn through every concept above the tokens, so
#        each is tried as little as any other.
#    ONLY CONCEPTS ABOVE THE TOKENS ARE TRIED (BUILD_LOG 2929): a tree grows by a bigger concept gaining what
#    feeds it; a token's own pair is the bottom of its tree and is asked by its own token alone.
#    IN THE MEASURE OF TIME (BUILD_LOG 2929). A quiet read wakes the pair it reads, which costs far more than
#    asking a pair already awake. So over one cascade, exploring is given as many seconds as the cascade's own
#    pairs took times what exploring pays (`room`), and always one read - it can no longer make a look several
#    times longer (measured live 2026-12-14: 73 s a clip against 24 s).
#  User intention (Andrew, 2026-12-13 16:17): "does it explore the rest of the concepts to see if it can grow
#    its tree" (16:20): "lets get it done".
# ============================================================================
"""Which concepts outside their trees are read quietly this cycle."""
from __future__ import annotations

import math

from .tree_bottom import is_bottom


class Explorer:
    """Picks the concepts to try where nothing feeds them."""

    def __init__(self, fed, trials, dependencies, company=None) -> None:
        """Intention: the gate (for the pairs in order), the trials, the tree's links (for how thin a tree is), and
        a way to ask who ran together with a name before (none given: nobody)."""
        self.fed, self.trials, self.dependencies = fed, trials, dependencies
        self.company = company or (lambda name: [])
        # Intention: where the turn through every pair has reached.
        self.turn = 0

    def pick(self, around: list, asked: set, done: set, skip=frozenset(), asked_now: int = 0) -> tuple:
        """The concepts to read quietly now: (those waiting on a trial, new ones to try).

        Intention: `around` is what is on the piece, the latest fired first; `asked` what the trees already asked
        this cycle or fired; `done` what was read quietly in this cascade already; `skip` the retired;
        `asked_now` how many the trees asked this cycle - what the number of new ones follows. No concept is in
        both lists, and none that was asked, done or skipped.
        """
        pairs = self.fed.concepts.pairs
        out = set(asked) | set(done) | set(skip)
        waiting = sorted(n for n in self.trials.waiting(around)
                         if n in pairs and n not in out and not is_bottom(pairs[n]))
        out |= set(waiting)
        many = math.ceil((asked_now + 1) * self.trials.pay())  # fault: ok the one read a cycle that asked nothing still gets
        near = self._near(around, pairs, out, many - many // 2)
        out |= set(near)
        return waiting, near + self._in_turn(pairs, out, many - len(near))

    def room(self, pair_seconds: float) -> float:
        """Intention: the seconds exploring may take in a cascade whose own pairs have taken `pair_seconds` so far -
        that, times what exploring pays."""
        return max(0.0, float(pair_seconds)) * self.trials.pay()

    def keep(self, name: str, proven: list) -> list:
        """Intention: trials of `name` that ended proven ([(under, amount)]) written into the tree for good - each at
        no less than the concept's usual weight on a feeder, so the trees count it as one (Dependencies.feeds);
        the links written, as [under, name]."""
        for under, amount in proven:
            self.dependencies.saw(name, {under: max(float(amount), self.dependencies.usual(name))})
        return [[under, name] for under, _ in proven]

    def _near(self, around: list, pairs: dict, out: set, many: int) -> list:
        """Intention: up to `many` concepts that ran together with what is here, the thinnest trees first."""
        found = {}
        for name in around:
            if len(found) >= many:
                break
            for other in self.company(name):
                if other in pairs and other not in out and not is_bottom(pairs[other]):
                    found[other] = True
        return sorted(found, key=self.dependencies.count)[:many]

    def _in_turn(self, pairs: dict, out: set, many: int) -> list:
        """Intention: the next `many` concepts above the tokens in the turn through all of them, passing over those
        left out; the turn goes round at most once a call."""
        order = self.fed.above
        found = []
        for _ in range(len(order)):
            if len(found) >= many:
                break
            name = order[self.turn % len(order)]
            self.turn = (self.turn + 1) % len(order)
            if name in pairs and name not in out:
                found.append(name)
        return found
