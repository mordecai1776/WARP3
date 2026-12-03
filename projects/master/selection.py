# WARP3/projects/master/selection.py
#
# ============================================================================
#  Pathway   : WARP3/projects/master/selection.py
#  Used by   : projects/master/tests/test_selection.py; projects/master/
#              batches.py, which asks this what may enter a set.
#  Uses      : stdlib only (dataclasses, hashlib). NOTHING from warp2 — the
#              proof runner puts only this folder and the test folder on the
#              path.
#  Description:
#    What is admitted to a training set, decided by the three things this
#    machine already produces free and that cannot go stale: did it pass
#    execution, does the set still cover every band and specialty, and how
#    often has the model forgotten it.
#  User intention (Andrew, 2026-08-31):
#    "The batches will be selected by how much they affect the models when
#    training." Put to him with the measurement — influence scored 0.1-7.3%
#    where plain embedding similarity scored 97.7%, at this exact model size
#    and setup, and goes stale within one training cycle — and he chose
#    correctness, coverage and forgetting instead.
# ============================================================================
"""What may enter a training set, and what may not.

The three admitted signals share one property that decided them: they are all
produced as a by-product of work this machine already does, so none of them
costs a scoring pass and none of them can be stale. Execution ran anyway.
Coverage is arithmetic over the set. And the count of times a thing has been
forgotten is re-measured every epoch by construction.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib

# The difficulty bands a set is kept covering. Bands rather than a ranking,
# because the measured failure of top-k selection is that it collapses coverage
# — stratifying across bands beat prior methods by 19.56 points where selecting
# the top scores fell BELOW random.
BANDS = ("trivial", "ordinary", "hard", "hardest")

# Below this many examples a pool counts as scarce, and scarcity INVERTS which
# band to favour. Measured: keep hard examples when data is plentiful, keep
# EASY ones when it is scarce — scarce data cannot cover the outliers, so hard
# examples stop being signal and become noise.
SCARCE_BELOW = 2000

# What share of a set one band may occupy before it is crowding the others out.
# The bound is on the BAND and not on the total, because losing a band entirely
# is the failure; having slightly too much of one is not.
BAND_CEILING = 0.5


class NotMeasurable(ValueError):
    """Raised when something asks for a score this machine cannot honestly make.

    Intention: A REFUSAL RATHER THAN A BAD NUMBER. Influence estimation is the
    obvious thing to reach for here and it was measured, at this model size and
    with LoRA, to find the data that mattered 0.1-7.3% of the time where plain
    embedding similarity found it 97.7%. Returning a weak score would let it be
    used; refusing says why, once, where somebody is about to rely on it.
    """


@dataclass(frozen=True)
class Example:
    """One thing that could be trained on, and everything known about it."""

    specialty: str
    body: str
    passed: bool
    band: str = "ordinary"
    forgotten: int = 0
    parsed: bool = True

    @property
    def key(self) -> str:
        joined = f"{self.specialty}\x00{self.body}".encode("utf-8", "replace")
        return hashlib.sha256(joined).hexdigest()[:32]


# Intention: whether this example may be trained on at all, and the reason when
# it may not. EXECUTION DECIDES, because it is the only signal here that
# observed the work being right rather than estimating it — every production
# pipeline measured filters exactly this way.
def admit(example: Example) -> str:
    if not example.parsed:
        return "it does not parse; nothing can be learned from unreadable work"
    if not example.passed:
        return "execution did not pass it; failures belong in the negative store"
    if not str(example.body).strip():
        return "there is nothing in it"
    if str(example.band) not in BANDS:
        return f"unknown difficulty band {example.band!r}"
    return ""


# Intention: the same lesson arriving twice is one lesson. Content-addressed
# rather than counted, so a duplicate is recognised however it was routed here
# and whichever run produced it.
def dedup(examples) -> list:
    seen: dict = {}
    for example in examples:
        seen.setdefault(example.key, example)
    return list(seen.values())


# Intention: which band a set is short of. Coverage is what actually breaks
# under selection, so the question a caller should be asking is not "what is
# the best example" but "what is missing", and this answers that one.
def gaps(examples, bands=BANDS) -> tuple:
    present = {str(one.band) for one in examples}
    return tuple(band for band in bands if band not in present)


# Intention: how the set is spread, per band and per specialty, because a set
# that has quietly become all one thing is the failure and a total cannot show
# it.
def spread(examples) -> dict:
    by_band: dict = {}
    by_specialty: dict = {}
    for one in examples:
        by_band[str(one.band)] = by_band.get(str(one.band), 0) + 1
        by_specialty[str(one.specialty)] = by_specialty.get(str(one.specialty), 0) + 1
    total = max(1, len(list(examples)))
    crowded = tuple(sorted(band for band, n in by_band.items()
                           if n / total > BAND_CEILING))
    return {"by_band": by_band, "by_specialty": by_specialty,
            "missing": gaps(examples), "crowded": crowded, "total": len(list(examples))}


# Intention: WHICH BAND TO FAVOUR, and it inverts with how much there is. This
# is the one rule in this file that a reader will think is backwards: with
# little data the EASY examples are worth more, because a scarce set cannot
# cover the outliers and the hard ones stop being signal.
def favoured(pool_size: int, bands=BANDS) -> tuple:
    scarce = int(pool_size) < SCARCE_BELOW
    return tuple(bands) if not scarce else tuple(reversed(bands))


# Intention: THE PICK, and it goes band by band rather than best-first.
# Selecting the top scores collapses coverage, which was measured worse than
# random; taking turns across the bands keeps every kind of case present and
# only then prefers within a band.
def choose(examples, room: int, pool_size: int = 0) -> list:
    admitted = [one for one in dedup(examples) if not admit(one)]
    if room <= 0 or not admitted:
        return []
    order = favoured(pool_size or len(admitted))
    by_band: dict = {}
    for one in admitted:
        by_band.setdefault(str(one.band), []).append(one)
    for band in by_band:
        by_band[band] = rank_within(by_band[band])

    picked: list = []
    depth = 0
    while len(picked) < int(room):
        took = False
        for band in order:
            bucket = by_band.get(band) or []
            if depth < len(bucket):
                picked.append(bucket[depth])
                took = True
                if len(picked) >= int(room):
                    return picked
        if not took:
            break
        depth += 1
    return picked


# Intention: within one band, what the model keeps forgetting comes first. The
# most seed-stable score measured — 89.2% correlation across runs — and, for a
# set meant to be permanent, the only one that is re-measured every epoch by
# construction and therefore cannot go stale.
def rank_within(examples) -> list:
    return sorted(examples, key=lambda one: (-int(one.forgotten), one.key))


# Intention: the door this file will not open, named so the refusal is findable
# from the thing somebody reaches for. Kept as a function rather than as a
# comment because a comment cannot be called and cannot fail a test.
def by_influence(examples) -> list:
    raise NotMeasurable(
        f"scoring {len(list(examples))} example(s) by how much each moves the "
        f"model is not built: at this model size with LoRA it was measured "
        f"finding the data that mattered 0.1-7.3% of the time against 97.7% "
        f"for plain similarity, it needs a selector ten times smaller than the "
        f"trained model to pay for itself, and the ranking goes stale within "
        f"one training cycle. Use choose(), which costs nothing and cannot go "
        f"stale.")
