# WARP3/projects/master/batches.py
#
# ============================================================================
#  Pathway   : WARP3/projects/master/batches.py
#  Used by   : projects/master/tests/test_batches.py; later, the trainer, which
#              reads a batch and feeds it through stream.py one example at a
#              time.
#  Uses      : projects/master/selection.py (what may enter). Stdlib otherwise.
#  Description:
#    The named permanent training sets — one master and one per specialty —
#    that accumulate and are never replaced, with the master built by taking
#    turns across the specialty sets under stated quotas.
#  User intention (Andrew, 2026-08-31):
#    "we need the master batch and a batch for each specialty. These batches
#    will have all the training that the model will ever do in one big run."
# ============================================================================
"""The batches: what is trained on, kept forever, one per specialty and one over all.

A BATCH HERE IS NOT A MINI-BATCH. It is the curated set — what is trained on.
How it is fed is `stream.py`'s business, one example at a time with the decay
derived from the rate, and the two never touch. The word collides only in
English; this file says `batch` for the set and leaves `cadence` to the stream.

Accumulating rather than replacing is the whole structural claim, and it is the
one part of this design with a theorem behind it: when a system trains on data
that REPLACES what came before, error grows without bound; when the data
ACCUMULATES, error is bounded by a constant independent of how many rounds are
run.
"""
from __future__ import annotations

from dataclasses import dataclass, field

if __package__:
    from . import selection
else:
    import selection

# The name of the set built over all the others. Not a specialty itself — it is
# a view assembled from them, which is why it cannot be written to directly.
MASTER = "master"

# What share of the master set each specialty is entitled to when no quota is
# stated. Equal shares by default, because an unstated quota should not quietly
# encode somebody's guess about which specialty matters.
def even_quota(specialties) -> dict:
    names = sorted({str(name) for name in specialties})
    if not names:
        return {}
    share = 1.0 / len(names)
    return {name: share for name in names}


class Sealed(ValueError):
    """Raised when something tries to remove from a batch, or write the master.

    Intention: TWO RULES IN ONE REFUSAL, because both are structural. A batch
    accumulates and is never replaced — removing from it is the exact operation
    the bounded-error result does not cover. And the master is assembled from
    the specialty batches rather than filled directly, because building it by
    taking turns across them was measured about three points better than
    pooling, and a master somebody can write to is one that will drift away
    from the sets it is supposed to be a view of.
    """


@dataclass
class Batch:
    """One named, permanent, accumulating set."""

    name: str
    examples: dict = field(default_factory=dict)
    refused: list = field(default_factory=list)

    # Intention: add, and only ever add. The return says what happened rather
    # than being silent, because "it was already there" and "it was refused"
    # and "it went in" are three different facts a caller may need.
    def add(self, example) -> str:
        why = selection.admit(example)
        if why:
            self.refused.append((example.key, why))
            return why
        if example.key in self.examples:
            return "already here"
        self.examples[example.key] = example
        return ""

    def __len__(self) -> int:
        return len(self.examples)

    def all(self) -> list:
        return list(self.examples.values())

    def spread(self) -> dict:
        return selection.spread(self.all())


@dataclass
class Batches:
    """Every set this machine keeps, and the master view over them."""

    sets: dict = field(default_factory=dict)

    # Intention: a specialty's set, made on first use. Named by the specialty
    # the example already carries — the label is known, and a label already
    # held beats any similarity score at no cost.
    def of(self, specialty: str) -> Batch:
        name = str(specialty)
        if name == MASTER:
            raise Sealed(
                "the master batch is assembled from the specialty batches; "
                "write to a specialty and read master() instead")
        return self.sets.setdefault(name, Batch(name=name))

    def add(self, example) -> str:
        return self.of(example.specialty).add(example)

    # Intention: THE MASTER, ASSEMBLED BY TAKING TURNS. Round-robin across the
    # specialty sets under quotas, which was measured about three points better
    # than pooling every example and scoring them together — and it is also the
    # cheaper thing to build, because the specialty sets already exist.
    def master(self, room: int = 0, quota=None) -> list:
        names = sorted(self.sets)
        if not names:
            return []
        shares = dict(quota) if quota else even_quota(names)
        wanted = int(room) if room > 0 else sum(len(self.sets[n]) for n in names)

        ranked = {}
        for name in names:
            pool = self.sets[name].all()
            allowance = max(1, int(round(shares.get(name, 0.0) * wanted)))
            ranked[name] = selection.choose(pool, allowance, pool_size=len(pool))

        taken: list = []
        depth = 0
        while len(taken) < wanted:
            moved = False
            for name in names:
                bucket = ranked.get(name) or []
                if depth < len(bucket):
                    taken.append(bucket[depth])
                    moved = True
                    if len(taken) >= wanted:
                        return taken
            if not moved:
                break
            depth += 1
        return taken

    # Intention: what nothing may do. Kept as a method so the refusal is
    # reachable from the object somebody is holding when they think of it.
    def drop(self, specialty: str, key: str) -> None:
        raise Sealed(
            f"nothing is removed from a batch — {specialty}/{key} stays. A set "
            f"that accumulates has an error bounded by a constant however many "
            f"rounds are run; one that is replaced does not.")

    # Intention: the reading a person gets, per set and over all, with the
    # things that go wrong named rather than left to be inferred from counts:
    # a band missing entirely, and a band crowding the others out.
    def standing(self) -> dict:
        rows = {}
        for name in sorted(self.sets):
            rows[name] = self.sets[name].spread()
        every = [one for name in self.sets for one in self.sets[name].all()]
        return {
            "specialties": len(self.sets),
            "examples": len(every),
            "per_specialty": rows,
            "over_all": selection.spread(every),
            "why": (f"{len(every)} example(s) across {len(self.sets)} specialty "
                    f"set(s); master is assembled from them, never written to"),
        }
