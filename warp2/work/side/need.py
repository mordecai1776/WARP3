# WARP3/warp2/work/side/need.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/need.py
#  Used by   : warp2/work/side/turns.py (SideTurns.shares - each learning step's share by its need;
#              SideTurns.take_round - the round's training steps in order of need),
#              warp2/work/side/media_lessons.py and eye_from_models.py, mine_lessons.py, dehydrated_lessons.py (their
#              `level` - measured_share), warp2/work/side/tests/test_the_worst_is_trained_the_most.py.
#  Uses      : warp2/train/worst_first.py (Candidate, WorstFirst - error times front plus how long it waited);
#              warp2/make/training_needs.py (STEPS_FOR - which steps answer which kind of need).
#  Description:
#    WHAT IS TRAINED IS WHAT HAS THE MOST NEED. A learning step's need is how far it is from done: one less how good
#    its own measure says it is (its `level` - a held-back score, the share it gets right), and as much need as
#    there can be while it has never shown a measure. Its share of the machine is its need over the mean need of the
#    learning steps, never under one step's even part, so the worst is trained the most, what is mostly trained has
#    less, and nothing is left with nothing (it can show it fell back). The round's training steps go in order of
#    need too - need times the front, with how long each has waited (warp/train/worst_first.py, the rule Andrew
#    set 2026-10-29) - instead of a fixed list, so any learning step can come first when it is the worst; it is
#    an open list, not a closed one.
#    BUILD_LOG 2720: THE OLDER NEEDS ARE COUNTED IN, not set aside. warp2/make/training_needs.py (Andrew 2026-09-24)
#    already ranked what needs training most - each maker's scored answers, the agents' trust, the gate's refusals,
#    the tasks the Eye cannot do, every skill - and named the steps that answer each kind. A step's need is now the
#    larger of its own measure and the biggest of those needs it answers (`answered_needs`, `joined_errors`).
#  User intention (Andrew, 2026-12-05 22:57): "What is trained on should be a open system that dose what has the
#    most need and that includes how things are doing to where things that are mostly trained have less need. To
#    where the worst is done the most." (2026-10-29): "constantly trying to train the thing that was worst".
#    BUILD_LOG 2719.
# ============================================================================
"""Training by need: the worst is trained the most."""
from __future__ import annotations


def need_of(error) -> float:
    """Intention: a step's need from its error (one less its level) - as much as there can be when not measured."""
    if error is None:
        return 1.0
    try:
        value = float(error)
    except (TypeError, ValueError):  # fault: ok a level that is not a number is no measure - all the need there is
        return 1.0
    if value != value:
        return 1.0
    return max(0.0, min(1.0, value))


def need_factors(errors: dict) -> dict:
    """Intention: each step's share factor - its need over the mean need, never under one step's even part."""
    if not errors:
        return {}
    needs = {name: need_of(error) for name, error in errors.items()}
    floor = 1.0 / len(needs)
    mean = sum(needs.values()) / len(needs)
    if mean <= 0.0:
        return {name: floor for name in needs}
    return {name: max(floor, need / mean) for name, need in needs.items()}


def answered_needs(rows) -> dict:
    """Intention: for each step, the biggest need it answers in the ranked needs (training_needs.needs rows), by the
    steps that file says answer each kind of need (STEPS_FOR)."""
    from warp2.make.training_needs import STEPS_FOR
    out = {}
    for row in rows or ():
        if not isinstance(row, dict):
            continue  # fault: ok a row that is not a need row names no need
        need = need_of(row.get("need"))
        for verb in STEPS_FOR.get(str(row.get("kind")), ()):
            out[verb] = max(out.get(verb, 0.0), need)
    return out


def joined_errors(own: dict, answered: dict) -> dict:
    """Intention: each step's error as need weighs it - the larger of its own measure and the biggest older need it
    answers; a step with neither keeps None (never measured, all the need there is)."""
    out = {}
    for name, error in own.items():
        if name in answered:
            out[name] = max(need_of(error), answered[name])
        else:
            out[name] = error
    return out


def by_need(names, errors: dict, waited: dict, front) -> list:
    """Intention: the names, most need first - error times the front plus how long each has waited, as the worst-
    first pick weighs them (warp2/train/worst_first.py); names it cannot weigh keep their order after the rest."""
    from warp2.train.worst_first import Candidate, WorstFirst
    names = list(dict.fromkeys(names))
    weights = WorstFirst(front).weights([Candidate(n, errors.get(n), waited.get(n, float("inf"))) for n in names])
    weighed = [n for n in names if n in weights]
    weighed.sort(key=lambda n: -float(weights[n]))
    return weighed + [n for n in names if n not in weights]


def measured_share(value, key: str):
    """Intention: a step's level as its answer says it - the share under `key` (0..1) - or None when the answer
    holds no such measure (then the step has all the need there is, `need_of`)."""
    got = value.get(key) if isinstance(value, dict) else None  # fault: ok no answer, no measure
    if isinstance(got, bool) or not isinstance(got, (int, float)):
        return None  # fault: ok not a number is no measure
    return float(got)
