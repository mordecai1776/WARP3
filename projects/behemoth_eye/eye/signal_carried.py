# WARP2/projects/behemoth_eye/eye/signal_carried.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/signal_carried.py
#  Used by   : eye/concept_cycle.py (ConceptRun.carried, filled as pairs
#              fire), eye/eye.py (Seen.carried and the "look" record),
#              eye/warp_eye.py (run_internal_model report "carried").
#  Uses      : eye/space.py (names_vector — the tag reading a look gets);
#              torch.
#  Description:
#    A check that each sub-concept connection carries its signal. A
#    sub-concept ("cat paw" under "cat") reaches the rest of the network
#    only through the tag it puts on the place where it fired: every pair
#    that later reads that place gets it in its input. Here, each time a
#    pair fires on a look where a sub-concept's tag is present, the same
#    look is read again by that pair with only that sub-concept's tag left
#    out, as a measuring read (aside False: nothing is learned from it).
#    How much the pair's answer moved is the signal that connection carried.
#    Per sub-concept the book keeps whether it fired, how many reads by
#    other pairs it was in, and how far it moved them in all. A sub-concept
#    that fired but moved nothing anywhere is "silent": its connection does
#    not carry. Observation only: not an input, target or growth signal.
#    (muse-614, BUILD_LOG 685) A pair fires once per cascade, and a tag put
#    on in a cycle is read only from the next cycle on, so a parent that
#    fired in the same cycle as its sub-concept or earlier can never read
#    that sub-concept in the same cascade. Each sub-concept's record says
#    which of its parents fired that early ("parents_fired_first");
#    `parent_unserved` names the sub-concepts whose every parent fired that
#    early — no parent can be one of the places its signal reached.
#    (BUILD_LOG 937, 938) Each connection is read on a spread of its places —
#    Andrew's measuring share of them (`reads_for`); `places` says how many
#    it had in all; `sampled` says the verdict rests on a share (muse-837).
#  User intention (Andrew, muse-464, 2026-10-23): "We also need to make sure
#    that the subconcept network systems connects in a way that works." and
#    "If it fires once in that time, it's wired to wherever it needs to go.
#    Matter of fact, it fired means it sent somewhere. ... it only fires
#    itself once and gives that data to those 80 different places."
# ============================================================================
"""Does each sub-concept's firing reach and move the pairs that read it?"""
from __future__ import annotations

import torch

from .space import names_vector

# Intention: a move smaller than this is float noise, not a signal carried.
NOISE = 1e-6
# Intention (BUILD_LOG 924, measured live 2026-10-29): at most this many
# left-out rows are built and read at once, so one big picture cannot fill
# the machine's memory with rows waiting to be read.
CHUNK_ROWS = 4096
# Intention (BUILD_LOG 937, measured live 2026-10-29; 938): each connection
# (one reader, one sub-concept) is measured on a spread of its places, not
# every place — reading every place made 3.9 million extra reads a picture
# and doubled the picture step (about 660 s to 1,440-1,570 s). How many is
# not a number set here: it is the same share of the places as Andrew's own
# lesson measurement takes of a picture (errors/error_concept.MEASURE, his
# "about 20,000" of 2026-10-27, over the picture's places) — `reads_for`.
# How many places it could have been read on is kept too.


def reads_for(found: int, places: int) -> int:
    """Intention (BUILD_LOG 938): how many of a connection's `found` places are read when the picture has `places`
    places in all — Andrew's measuring share (MEASURE of the picture) applied to the connection, at least one."""
    from .errors.error_concept import MEASURE
    if places <= 0 or found <= 0:
        return 0
    return max(1, min(int(found), round(int(found) * float(MEASURE) / float(places))))


def is_subconcept(name: str, pairs) -> bool:
    """Intention: the sub-concept naming rule (eye/subnetwork_hold.py): "<parent> <part>" with the parent a pair too."""
    words = str(name).split()
    return any(" ".join(words[:cut]) in pairs for cut in range(1, len(words)))


def spread(found: list, most: int) -> list:
    """Intention (BUILD_LOG 937): at most `most` of `found`, evenly spaced from first to last, in order; all if fewer."""
    if len(found) <= most:
        return list(found)
    if most <= 1:
        return list(found[:max(most, 0)])
    step = (len(found) - 1) / (most - 1)
    return [found[round(k * step)] for k in range(most)]


def parents_of(name: str, pairs) -> list:
    """Intention: every shorter leading name of a sub-concept that is a pair too ("cat" for "cat paw")."""
    words = str(name).split()
    return [" ".join(words[:cut]) for cut in range(1, len(words)) if " ".join(words[:cut]) in pairs]


class SubconceptSignal:
    """One sub-concept's record in one cascade."""

    def __init__(self) -> None:
        """Intention: nothing heard yet."""
        self.fired = False
        # Intention (muse-614): the cycle it fired in, and its parent pairs.
        self.cycle = -1
        self.parents: set = set()
        self.readers: set = set()
        self.reads = 0
        # Intention (BUILD_LOG 937): every place it could have been read on, measured or not.
        self.places = 0
        self.moved = 0.0

    def as_dict(self) -> dict:
        """Intention: plain numbers for the record."""
        return {"fired": self.fired, "readers": sorted(self.readers), "reads": self.reads,
                "places": self.places, "sampled": self.sampled(),
                "moved": round(self.moved, 6), "carries": self.moved > NOISE}

    def sampled(self) -> bool:
        """Intention (muse-837, claude-192): True when the verdict rests on a share of its places (reads < places),
        so no later reader takes a sampled "carries"/"silent" for a check of every place."""
        return self.reads < self.places


class SignalCarried:
    """The cascade's book of what each sub-concept connection carried."""

    def __init__(self) -> None:
        """Intention: an empty book per cascade; `when` is the cycle every pair (any kind) first fired in."""
        self.book: dict = {}
        self.when: dict = {}

    def _of(self, name: str) -> SubconceptSignal:
        """Intention: a sub-concept's record, made on first mention."""
        return self.book.setdefault(str(name), SubconceptSignal())

    def fired(self, name: str, pairs, cycle: int = 0) -> None:
        """Intention: a sub-concept that fired is marked, so a silent one can be named; every pair's cycle is kept (muse-614)."""
        self.when.setdefault(str(name), int(cycle))
        if is_subconcept(name, pairs):
            record = self._of(name)
            if not record.fired:
                record.cycle = int(cycle)
            record.fired = True
            record.parents.update(parents_of(name, pairs))

    def parents_fired_first(self, name: str) -> list:
        """Intention (muse-614): the parents that fired in the same cycle or earlier — they cannot read it this cascade."""
        record = self.book.get(str(name))
        if record is None or not record.fired:
            return []
        return sorted(p for p in record.parents if p in self.when and self.when[p] <= record.cycle)

    def heard(self, reader: str, concept, inputs: torch.Tensor, where: list, seen: list, pairs) -> None:
        """Intention: on each look the reader fired on, leave out one sub-concept's tag at a time and measure the move.

        `inputs` rows are [adapted look | tag reading]; `seen[i]` is the
        (vector, {name: amount}) the tag reading came from.
        Intention (BUILD_LOG 924, measured live 2026-10-29): the left-out
        rows are measured CHUNK_ROWS at a time, not all at once. One picture
        of 262,654 places with about fifteen sub-concept tags each made
        3,868,709 rows of 512 (7.8 GB) before a single read, then stacked
        them again; the runner grew past 28 GB. Same reads, same order, same
        sums: only how many rows are held at once changed.
        Intention (BUILD_LOG 937, 938): each connection is read on a spread
        of its places (`spread`, `reads_for`); the count of all its places is
        kept in `places`.
        """
        sub: dict = {}
        places: dict = {}
        for i in where:
            for name, amount in seen[i][1].items():
                if name == reader or abs(float(amount)) <= 0.0:
                    continue
                if name not in sub:
                    sub[name] = is_subconcept(name, pairs)
                if sub[name]:
                    places.setdefault(name, []).append(i)
        chosen = set()
        for name, found in places.items():
            self._of(name).places += len(found)
            chosen.update((name, i) for i in spread(found, reads_for(len(found), len(seen))))
        pending: list = []
        for i in where:
            present = seen[i][1]
            for name in present:
                if (name, i) not in chosen:
                    continue
                rest = {k: v for k, v in present.items() if k != name}
                tag_part = names_vector(rest).to(inputs.device, inputs.dtype)
                width = inputs.shape[1] - tag_part.shape[0]
                pending.append((name, i, torch.cat([inputs[i, :width], tag_part])))
                if len(pending) >= CHUNK_ROWS:
                    self._measure(reader, concept, inputs, pending)
                    pending = []
        if pending:
            self._measure(reader, concept, inputs, pending)

    def _measure(self, reader: str, concept, inputs: torch.Tensor, pending: list) -> None:
        """Intention: one chunk of (sub-concept, look, row without its tag): read with and without, add each move to the book."""
        with torch.no_grad():
            before = concept.strength(inputs[[i for _, i, _ in pending]], aside=False)
            after = concept.strength(torch.stack([row for _, _, row in pending]), aside=False)
        for (name, _, _), a, b in zip(pending, before.tolist(), after.tolist()):
            record = self._of(name)
            record.readers.add(str(reader))
            record.reads += 1
            record.moved += abs(float(a) - float(b))

    def summary(self) -> dict:
        """Intention: every sub-concept heard or fired this cascade, as plain numbers."""
        return {name: {**record.as_dict(), "parents_fired_first": self.parents_fired_first(name)}
                for name, record in sorted(self.book.items())}

    def parent_unserved(self) -> list:
        """Intention (muse-614): sub-concepts that fired after every parent had fired — no parent can read them this cascade."""
        return [name for name, record in sorted(self.book.items())
                if record.fired and record.parents and set(self.parents_fired_first(name)) == record.parents]

    def silent(self) -> list:
        """Intention: the sub-concepts that fired but whose signal moved no reader — connections that do not carry."""
        return [name for name, record in sorted(self.book.items()) if record.fired and record.moved <= NOISE]
