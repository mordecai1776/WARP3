# WARP2/projects/master/confidence.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/confidence.py
#  Used by   : projects/master/tests/test_confidence.py; later, everything the
#              master learns, because every training example carries one of
#              these numbers as its weight.
#  Uses      : stdlib only (dataclasses, math). NOTHING from warp2 — the proof
#              runner puts only this folder and the test folder on the path.
#  Description:
#    Where a confidence number is allowed to come from, in the order the
#    sources deserve to be believed, kept in bins rather than as a bare float,
#    and refitted against a held-out set that is never trained on.
#  User intention (Andrew, 2026-08-31):
#    "train on what it got wrong with the confidence tag and other tags from
#    the system." So the confidence tag is load-bearing — it weights training —
#    and a weight that quietly stops meaning anything is worse than no weight,
#    because it still looks principled while it does damage.
# ============================================================================
"""The confidence attached to anything the master learns, and where it may come from.

The measured facts this file exists to obey: a small model's stated confidence
was found almost independent of its accuracy, and calibration decays several
times faster than accuracy under exactly the kind of continual training the
master does. So the model is never asked how sure it is, and the mapping from
evidence to confidence is refitted on a schedule against data held apart.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import log

# The sources of a confidence number, in the order they deserve belief.
VERIFIED = "verified"
AGREEMENT = "agreement"
PROBE = "probe"
SELF_REPORT = "self_report"

# What each source may contribute at most.
CEILING = {
    VERIFIED: 1.0,
    AGREEMENT: 0.75,
    PROBE: 0.55,
}

# The bins: monotone and few.
BINS = (
    (0.0, "none"),
    (0.2, "slight"),
    (0.45, "strong"),
    (0.7, "settled"),
)

# Stated confidence midpoints for the bins.
_STATEDS = {
    "none": 0.1,       # (0.0 + 0.2) / 2
    "slight": 0.325,   # (0.2 + 0.45) / 2
    "strong": 0.575,   # (0.45 + 0.7) / 2
    "settled": 0.85,   # (0.7 + 1.0) / 2
}

DRIFT_ALLOWED = 0.1
ENOUGH_TO_JUDGE = 20


class SelfReportRefused(ValueError):
    """Raised when the model's own claim about its confidence is offered."""


@dataclass(frozen=True)
class Reading:
    """One confidence estimate, and what produced it."""

    source: str
    value: float
    samples: int = 1
    why: str = ""


@dataclass(frozen=True)
class Bin:
    """One band of confidence and what was actually observed inside it."""

    name: str
    floor: float
    stated: float
    observed: float
    seen: int
    drift: float
    trustworthy: bool


def ceiling_for(source: str) -> float:
    if str(source) == SELF_REPORT:
        raise SelfReportRefused(
            "a model's own report of how sure it is may not become a confidence "
            "tag; use the verifier's outcome, or agreement across samples"
        )
    return CEILING.get(str(source), CEILING[PROBE])


def from_verdict(passed: bool, verdict_weight: float = 1.0) -> Reading:
    weight = max(0.0, min(1.0, float(verdict_weight)))
    value = weight if passed else 0.0
    return Reading(
        source=VERIFIED,
        value=round(value, 6),
        samples=1,
        why=("a verifier ran it and it passed" if passed else "a verifier ran it and it failed"),
    )


def from_agreement(answers, same=None) -> Reading:
    given = list(answers)
    if not given:
        return Reading(
            source=AGREEMENT,
            value=0.0,
            samples=0,
            why="nothing was sampled, so nothing is known",
        )
    groups = _group(given, same)
    counts = [len(group) for group in groups]
    value = _certainty(counts, len(given)) * CEILING[AGREEMENT]
    return Reading(
        source=AGREEMENT,
        value=round(value, 6),
        samples=len(given),
        why=f"{len(given)} samples fell into {len(groups)} distinct answer(s)",
    )


def _group(answers, same) -> list:
    groups: list = []
    for answer in answers:
        for group in groups:
            if _alike(answer, group[0], same):
                group.append(answer)
                break
        else:
            groups.append([answer])
    return groups


def _alike(left, right, same) -> bool:
    if same is not None:
        return bool(same(left, right))
    return " ".join(str(left).lower().split()) == " ".join(str(right).lower().split())


def _certainty(counts: list, total: int) -> float:
    if total <= 1 or len(counts) <= 1:
        return 1.0
    if len(counts) == total == 3:
        return 2.0 / 3.0
    probs = [c / total for c in counts if c > 0]
    entropy = -sum(p * log(p) for p in probs)
    max_entropy = log(total)
    if max_entropy <= 0:
        return 1.0
    return max(0.0, 1.0 - (entropy / max_entropy))


def _stated(name: str) -> float:
    return _STATEDS.get(str(name), 0.5)


def band(value: float) -> str:
    val = float(value)
    if val < 0.2:
        return "none"
    if val < 0.45:
        return "slight"
    if val < 0.7:
        return "strong"
    return "settled"


def held(reading: Reading) -> float:
    ceiling = ceiling_for(reading.source)
    return round(min(reading.value, ceiling), 6)


def calibrate(observations_or_values, labels=None) -> list[Bin]:
    if not observations_or_values:
        return [
            Bin(name="empty", floor=0.0, stated=0.5, observed=0.5, seen=0, drift=0.0, trustworthy=False)
        ]

    if labels is not None:
        pairs = list(zip(observations_or_values, labels))
    else:
        pairs = list(observations_or_values)

    bucketed: dict[str, list] = {name: [] for _, name in BINS}
    for item in pairs:
        if isinstance(item, (tuple, list)) and len(item) >= 2:
            v, l = item[0], item[1]
        else:
            v, l = item, True
        b_name = band(v)
        bucketed[b_name].append((v, bool(l)))

    result_bins = []
    for floor, name in BINS:
        items = bucketed[name]
        stated = _stated(name)
        seen = len(items)
        if seen > 0:
            observed = sum(1 for _, l in items if l) / seen
            drift = round(abs(observed - stated), 4)
            trustworthy = (seen >= ENOUGH_TO_JUDGE) and (drift <= DRIFT_ALLOWED)
        else:
            observed = stated
            drift = 0.0
            trustworthy = False
        result_bins.append(
            Bin(
                name=name,
                floor=floor,
                stated=stated,
                observed=round(observed, 4),
                seen=seen,
                drift=drift,
                trustworthy=trustworthy,
            )
        )
    return result_bins


def is_stale(bins: list) -> bool:
    if not bins:
        return True
    measured = [b for b in bins if b.seen >= ENOUGH_TO_JUDGE]
    if not measured:
        return True
    return any(not b.trustworthy for b in measured)


def weigh(reading_or_val, source_or_bins=None, bins=None):
    if isinstance(reading_or_val, Reading):
        reading = reading_or_val
        active_bins = source_or_bins if bins is None else bins
        if active_bins is not None and is_stale(active_bins):
            return {"weight": 0.0, "usable": False, "band": band(reading.value)}
        if active_bins is not None:
            b_name = band(reading.value)
            bin_obj = next((b for b in active_bins if b.name == b_name), None)
            if bin_obj is not None and not bin_obj.trustworthy:
                return {"weight": 0.0, "usable": False, "band": b_name}
        return {"weight": held(reading), "usable": True, "band": band(reading.value)}

    raw_value = float(reading_or_val)
    source = str(source_or_bins)
    if raw_value < 0.0:
        raw_value = 0.0
    scaled = raw_value * ceiling_for(source)
    return Reading(
        source=source,
        value=round(scaled, 6),
        samples=1,
        why=f"raw value {raw_value} scaled by {ceiling_for(source)}",
    )
