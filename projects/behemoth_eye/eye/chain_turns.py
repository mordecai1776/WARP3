# WARP3/projects/behemoth_eye/eye/chain_turns.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/chain_turns.py
#  Used by   : eye/subnetwork_hold.py (SubnetworkHold - whether this lesson holds the chain still or lets it
#              learn), eye/eye.py (Eye.chain_turns; Eye._teach_chain - the chain in order), eye/keeping.py
#              (kept with the Eye); eye/tests/test_a_concept_learns_with_its_chain_held_and_free_in_equal_measure.py.
#  Uses      : nothing but builtins.
#  Description:
#    HELD AND FREE, IN THE SAME MEASURE. A concept that stands on other concepts (its chain) is taught two ways:
#    with the chain HELD still, so it learns on parts that do not move under it, and with the chain FREE, so the
#    chain learns the same lesson with it, the lowest layer first. For each concept the two are counted, and the
#    next lesson is whichever has had fewer - held first when they are even, so a concept always learns on a
#    still chain before the chain moves with it. Neither ever gets more than one lesson ahead of the other.
#    THE SAME MEASURE IN TIME TOO. The seconds a concept's held lessons took, and the seconds its chain has been
#    taught, are kept. A free lesson teaches the chain until the chain's seconds have caught up with the held
#    lessons' (always at least one member), then stops; the next free lesson carries on from the member it
#    reached. So a concept that stands on many others (every token of a piece, before anything has grown
#    between) costs no more than twice its own lessons, and only a few of its chain are taught at a time.
#    `chain_below` gives a concept's chain in the order it is taught: everything under it, lowest layer first,
#    each once.
#  User intention (Andrew, 2026-12-13 11:21): "when it learns something it should learn that concept and its
#    chain and run it a layer at a time." (18:36, asked whether the chain learns or stays frozen as his rule of
#    2026-10-23 holds it): "when they are frozen is improtant and it should train with and without in the same
#    measure."
# ============================================================================
"""Whose turn it is - the chain held still, or learning too - and the chain in the order it is taught."""
from __future__ import annotations


class ChainTurns:
    """For each concept, how many lessons it has had with its chain held and with it free."""

    def __init__(self) -> None:
        """Intention: no concept has had either yet."""
        self.turns: dict = {}
        # Intention: for each concept, the seconds its held lessons took, the seconds its chain was taught, and
        # how far through its chain the last free lesson reached.
        self.spent: dict = {}

    def free_next(self, name: str) -> bool:
        """Intention: whether this concept's next lesson lets its chain learn - only when the free lessons are behind
        the held ones; even, the chain is held."""
        held, free = self.turns.get(str(name), (0, 0))
        return free < held

    def took(self, name: str, free: bool) -> None:
        """Intention: one lesson counted, on the side it was."""
        held, was_free = self.turns.get(str(name), (0, 0))
        self.turns[str(name)] = [held + (0 if free else 1), was_free + (1 if free else 0)]

    def held_took(self, name: str, seconds: float) -> None:
        """Intention: the seconds one held lesson of this concept took."""
        self.spent.setdefault(str(name), [0.0, 0.0, 0])[0] += max(0.0, float(seconds))

    def chain_took(self, name: str, seconds: float, reached: int) -> None:
        """Intention: the seconds its chain was just taught, and the member the next free lesson starts from."""
        mine = self.spent.setdefault(str(name), [0.0, 0.0, 0])
        mine[1] += max(0.0, float(seconds))
        mine[2] = int(reached)

    def chain_room(self, name: str) -> float:
        """Intention: the seconds the chain may still be taught before it has had as much as the held lessons."""
        held, chain, _ = self.spent.get(str(name), (0.0, 0.0, 0))
        return max(0.0, held - chain)

    def reached(self, name: str) -> int:
        """Intention: how far through its chain the last free lesson got."""
        return int(self.spent.get(str(name), (0.0, 0.0, 0))[2])

    def kept(self) -> dict:
        """Intention: the counts and seconds as plain data, to keep with the Eye."""
        return {name: list(counts) + list(self.spent.get(name, [0.0, 0.0, 0])) for name, counts in self.turns.items()}

    @classmethod
    def restore(cls, kept: dict | None) -> "ChainTurns":
        """Intention: the counts and seconds back as kept; an Eye kept before this starts from none."""
        turns = cls()
        for name, row in dict(kept or {}).items():
            held, free, held_s, chain_s, at = (list(row) + [0.0, 0.0, 0])[:5]
            turns.turns[str(name)] = [int(held), int(free)]
            if held_s or chain_s or at:
                turns.spent[str(name)] = [float(held_s), float(chain_s), int(at)]
        return turns


def chain_below(name: str, under_of) -> list:
    """Intention: everything under a concept - what feeds it, what feeds those, and so on - lowest layer first, each
    once, never the concept itself, a loop never followed twice. `under_of(name)` gives what feeds one concept."""
    out, seen = [], {str(name)}
    # Intention (BUILD_LOG 2961): THE WALK KEEPS ITS OWN PLACE, HOWEVER DEEP THE CHAIN. It called itself once a layer,
    # and a chain of web tags (each made of two parts, one of them the web tag before) is as deep as the run is
    # long - read 2026-12-15: a lesson on a sound's web tags ended in "maximum recursion depth exceeded" at 1,000
    # layers. The same order as before: what is under a concept first, each once.
    waiting = [(str(name), iter(under_of(str(name))))]
    while waiting:
        one, below = waiting[-1]
        for under in below:
            under = str(under)
            if under not in seen:
                seen.add(under)
                waiting.append((under, iter(under_of(under))))
                break
        else:
            waiting.pop()
            if waiting:
                out.append(one)
    return out
