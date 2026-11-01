# WARP2/projects/master/veracity.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/veracity.py
#  Used by   : projects/master/tests/test_veracity.py; later, the research path
#              of the master, which scores anything learned from the open web
#              before it is allowed to weight training.
#  Uses      : stdlib only (dataclasses, math, re). NOTHING from warp2 — the
#              proof runner puts only this folder and the test folder on the
#              path, so an artifact that imports the tree cannot be verified.
#  Description:
#    The truth tag: given the evidence gathered for one claim, a signed score
#    from -1 to +1 saying which way the evidence points and how much of it
#    there is, with certainty made unreachable from the open web by design.
#  User intention (Andrew, 2026-08-31):
#    "we need to add in a true tag for online research that goes from -1 to 1."
#    Read against the standing law that outside evidence informs and never
#    proves: this file is that law written as arithmetic rather than as a
#    sentence somebody has to remember.
# ============================================================================
"""The signed truth tag for anything learned from outside this machine.

Two numbers are kept and one is derived, because "nothing is known about this"
and "the evidence is balanced both ways" are different states of the world and
a single scalar cannot tell them apart. Direction says which way the evidence
points; mass says how much of it there is; the tag is what the two together
earn, clamped.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import exp, tanh
import re

# How much evidence it takes for the mass to be most of the way to 1. Mass
# saturates rather than accumulating, so the third independent corroboration is
# worth much more than the tenth, and no amount of piling on reaches certainty.
MASS_SCALE = 1.5

# How much signed evidence it takes for the direction to be most of the way to
# 1. Tuned so that two clean, independent, well-regarded corroborations land
# near 0.6 rather than near the cap — the cap is for things this file cannot
# see, not for things it can.
DIRECTION_SCALE = 1.0

# The share of the evidence that has to point the other way before a claim is
# called contested. Below this it is a minority report; at or above it, the
# claim is UNRESOLVED, which is not the same as weakly true.
CONTESTED_SHARE = 0.30

# What a contested claim's direction is clamped to. Not zero: the disagreement
# is real information and the lean is worth keeping. Not more: a claim the
# sources fight over has not earned a position.
CONTESTED_CEILING = 0.20

# The caps, and they are DELIBERATELY NOT SYMMETRIC. Refutation is measurably
# the easier task — clearly-false claims are detected far more reliably than
# half-true ones — so a refutation earns more magnitude than a confirmation
# that looks equally clean. Certainty is unreachable from the open web BY
# CONSTRUCTION: nothing here can produce |tag| >= 0.9, and that band is
# reserved for executable tests, proofs, and what Andrew states himself.
POSITIVE_CAP = 0.70
NEGATIVE_CAP = -0.85

# The floor under a source nobody has rated. An unrated source is not a bad
# source — trust and link-popularity were measured to be almost orthogonal, and
# accurate tail sources are common — so an unknown source starts in the middle
# rather than being punished for being unknown.
UNRATED_PRIOR = 0.5

# The narrowest and widest a source's standing may be. A reputation may shade
# the evidence; it may never be the evidence.
MIN_PRIOR = 0.3
MAX_PRIOR = 1.0

# Words that carry no identity, dropped before two texts are compared for
# near-duplication. Short on purpose: this is a shingle comparison, not a
# language model.
_SKIP = frozenset({"the", "a", "an", "and", "or", "of", "to", "in", "is", "it",
                   "that", "this", "for", "on", "as", "at", "by", "with"})

_WORD = re.compile(r"[A-Za-z0-9]+")

# How much of two sources' wording has to coincide before they are treated as
# one voice rather than two. Two accounts of the same fact share the fact; they
# do not usually share the sentences.
DUPLICATE_SHARE = 0.6


@dataclass(frozen=True)
class Evidence:
    """One piece of evidence for or against a claim, as it was found.

    Intention: everything that goes into the tag is kept, because every part of
    it changes on a different schedule — a source's standing, the verifier that
    read it, the clustering rule — and a tag that cannot be recomputed from its
    inputs is a tag that cannot be corrected when one of them turns out wrong.
    """

    source: str
    stance: int
    strength: float = 1.0
    prior: float = UNRATED_PRIOR
    text: str = ""
    upstream: str = ""
    found_at: str = ""


@dataclass(frozen=True)
class Veracity:
    """What the evidence earned, and enough of the working to check it.

    Intention: the tag travels with the two numbers it came from and the count
    of independent voices behind it, so a reader can see whether a 0.0 means
    "nobody knows" or "they are evenly split" without going back to the source.
    """

    tag: float
    direction: float
    mass: float
    contested: bool
    clusters: int
    for_weight: float
    against_weight: float
    why: str = ""


# Intention: the words of a text, lowercased, with the connective tissue
# dropped. Used only to ask whether two sources are saying the same thing in
# the same words, which is the cheapest signal that one copied the other.
def shingles(text: str) -> frozenset:
    words = [word.lower() for word in _WORD.findall(str(text))]
    return frozenset(word for word in words if word not in _SKIP and len(word) > 2)


# Intention: how much two sources' wording coincides, as a share of the smaller
# one. Asked of the SMALLER so that a long article quoting a short wire report
# is still recognised as carrying that report rather than as being independent
# of it.
def overlap(left: str, right: str) -> float:
    first, second = shingles(left), shingles(right)
    if not first or not second:
        return 0.0
    smaller = min(len(first), len(second))
    return len(first & second) / float(smaller)


# Intention: the registrable part of a source, so that two pages of one
# publication are one voice. Deliberately crude — the last two labels — because
# the alternative is a public-suffix list this file will not carry, and being
# slightly too eager to merge sources is the safe direction to be wrong in.
def publisher(source: str) -> str:
    host = str(source).split("//")[-1].split("/")[0].split("@")[-1].lower()
    labels = [label for label in host.split(".") if label]
    if len(labels) < 2:
        return host
    return ".".join(labels[-2:])


# Intention: THE HEART OF THE HONESTY. Ten sources that copied one wire report
# are one piece of evidence, not ten, and counting them as ten is how a rumour
# becomes a fact. Sources are grouped when they share a publisher, share an
# upstream citation, or share their actual wording; each group then speaks with
# ONE voice, the strongest in it.
def cluster(evidence) -> list:
    groups: list = []
    for item in evidence:
        for group in groups:
            if _same_voice(item, group):
                group.append(item)
                break
        else:
            groups.append([item])
    return groups


# Intention: whether this piece of evidence is already represented by a group.
# Any one of the three signals is enough — independence has to be earned on all
# of them, because a source that agrees by copying tells us nothing new however
# different its address looks.
def _same_voice(item: Evidence, group: list) -> bool:
    for other in group:
        if item.upstream and item.upstream == other.upstream:
            return True
        if publisher(item.source) == publisher(other.source):
            return True
        if item.text and other.text and overlap(item.text, other.text) >= DUPLICATE_SHARE:
            return True
    return False


# Intention: one group speaks once, at the strength of its best-supported
# member. The MAXIMUM and never the sum — summing within a group is exactly the
# arithmetic that turns one story told ten times into ten times the evidence.
def voice(group: list) -> tuple:
    best = max(group, key=lambda item: float(item.strength) * _prior(item))
    weight = float(best.strength) * _prior(best)
    return (1 if int(best.stance) >= 0 else -1, max(0.0, weight))


# Intention: a source's standing, held inside its bounds. A reputation may
# shade the evidence and may never be the evidence, so the range never reaches
# zero (nothing is silenced) and an unrated source sits in the middle.
def _prior(item: Evidence) -> float:
    return min(MAX_PRIOR, max(MIN_PRIOR, float(item.prior)))


# Intention: how much evidence there is, saturating. The tenth independent
# voice adds almost nothing, which is the shape corroboration actually has —
# and it means no quantity of agreement can substitute for a real check.
def mass_of(supporting: float, opposing: float) -> float:
    return 1.0 - exp(-(supporting + opposing) / MASS_SCALE)


# Intention: which way the evidence points, saturating in both directions, so
# that the difference between two voices and three matters and the difference
# between twenty and thirty does not.
def direction_of(supporting: float, opposing: float) -> float:
    return tanh((supporting - opposing) / DIRECTION_SCALE)


# Intention: a claim the sources fight over is UNRESOLVED, and unresolved is
# not the same as weakly true. Judged on the share of evidence pointing the
# minority way, so that one dissenting voice among many is a minority report
# while a real split is named as one.
def is_contested(supporting: float, opposing: float) -> bool:
    total = supporting + opposing
    if total <= 0.0:
        return False
    return min(supporting, opposing) / total >= CONTESTED_SHARE


# Intention: a fact that was true and has been superseded is OUT OF SCOPE, not
# refuted, so age pulls the direction toward zero and never toward -1. The
# half-life belongs to the kind of claim: an API signature ages in months, a
# version number in weeks, a mathematical identity never.
def weathered(direction: float, age: float, half_life: float) -> float:
    if half_life <= 0.0 or age <= 0.0:
        return direction
    return direction * exp(-float(age) / float(half_life))


# Intention: the whole procedure, in the order the reasons apply — group the
# voices, weigh them, see whether they are split, let age tell, and only then
# clamp. The caps are last because they are a statement about what this file
# can know, not an adjustment to what the evidence said.
def veracity(evidence, age: float = 0.0, half_life: float = 0.0) -> Veracity:
    groups = cluster(evidence)
    supporting = 0.0
    opposing = 0.0
    for group in groups:
        stance, weight = voice(group)
        if stance >= 0:
            supporting += weight
        else:
            opposing += weight

    mass = mass_of(supporting, opposing)
    direction = direction_of(supporting, opposing)
    split = is_contested(supporting, opposing)
    if split:
        direction = max(-CONTESTED_CEILING, min(CONTESTED_CEILING, direction))
    direction = weathered(direction, age, half_life)

    tag = max(NEGATIVE_CAP, min(POSITIVE_CAP, direction * mass))
    return Veracity(
        tag=round(tag, 6),
        direction=round(direction, 6),
        mass=round(mass, 6),
        contested=split,
        clusters=len(groups),
        for_weight=round(supporting, 6),
        against_weight=round(opposing, 6),
        why=_why(groups, split, mass),
    )


# Intention: the tag says a number; this says the sentence behind it, so that a
# reader is never handed a bare score. Written for a person, because the person
# is who has to decide whether the score deserves to be believed.
def _why(groups: list, split: bool, mass: float) -> str:
    voices = len(groups)
    if not voices:
        return "nothing was found either way"
    if split:
        return f"{voices} independent voices and they disagree; unresolved"
    if mass < 0.4:
        return f"only {voices} independent voice(s); too little to lean on"
    return f"{voices} independent voice(s) agreeing"


# Intention: THE LINE NOTHING FROM OUTSIDE MAY CROSS. A negative tag is not a
# negative gradient: the commonest confusion in every measured verification
# pipeline is between "refuted" and "not enough evidence", and a scalar puts
# those next to each other. Anything leaning refuted, or contested at all, goes
# to a person instead of into the optimizer.
def may_train_on(result: Veracity) -> bool:
    if result.contested:
        return False
    return result.tag > -0.3
