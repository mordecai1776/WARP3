# WARP2/warp2/work/side/progress.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/progress.py
#  Used by   : warp2/work/side/turns.py (SideTurns._record_gain, SideTurns.shares).
#  Uses      : warp2/work/side/step.py (Step.progress and Step.level, read
#              through the step).
#  Description:
#    The arithmetic of a side step's learning progress: what a turn's answer
#    says was learned, the smoothed record of it, and each learning step's
#    share of the machine worked out from that record.
#  User intention (Andrew, 2026-10-09):
#    Fix plan 6.1: "Shares worked out again every turn from measured learning
#    progress, not 'any ok = 1.0'." Smooth, weighted, measured — turns go
#    where learning is (Graves et al. 2017, learning progress as the reward;
#    Exp3's small turn for every choice).
# ============================================================================
from __future__ import annotations

# Intention: the words an answer may use for progress it measured itself, in
# the order they are trusted. "score" is not here: a score is a level, and
# progress is how much the level rose (`level_rise`).
PROGRESS_WORDS = ("progress", "gain", "net_gain", "improvement")

# Intention: how much one new turn moves the smoothed record. The two
# weights add to one, so the record stays inside what was measured; the
# old update's weights added to 1.2 and every live score climbed to its cap.
NEW_WEIGHT = 0.2


def _unit(x) -> float | None:
    """Intention: a number read as progress, kept to 0..1; None if it is not a number."""
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    x = float(x)
    if x != x:
        return None
    return max(0.0, min(1.0, x))


def said_progress(value) -> float | None:
    """Intention: the progress an answer states in one of the common words, or None."""
    if not isinstance(value, dict):
        return None
    for word in PROGRESS_WORDS:
        got = _unit(value.get(word))
        if got is not None:
            return got
    return None


def level_of(step, value) -> float | None:
    """Intention: the level an answer reports — the step's own `level` first, else its `score` — or None."""
    try:
        own = _unit(step.level(value))
    except Exception:
        # Intention: a hook that cannot read this answer gives no level; the
        # answer's own score may still.
        own = None
    if own is not None:
        return own
    return _unit(value.get("score")) if isinstance(value, dict) else None


def level_rise(level: float | None, last: float | None) -> float | None:
    """Intention: progress as how much the level rose since the last one; None with nothing to compare."""
    if level is None or last is None:
        return None
    return max(0.0, level - last)


def turn_progress(step, done: dict, last_level: float | None) -> tuple[float | None, float | None]:
    """What this turn learned (or None: nothing measured) and the level to keep.

    Intention: in order — a halt, a replay or an empty outcome says nothing
    about the step; a failure is a turn that gained nothing; the step's own
    `progress` hook; the common words; a score's rise. An "ok" with none of
    these is not progress (check E4: it counted as 1.0).
    """
    done = done or {}
    outcome = str(done.get("outcome") or "")
    if outcome in ("halted", "already_done", "refused", ""):
        return None, last_level
    if outcome != "ok":
        return 0.0, last_level
    value = done.get("value")
    level = level_of(step, value)
    kept = level if level is not None else last_level
    try:
        own = _unit(step.progress(value))
    except Exception:
        # Intention: a hook that cannot read this answer measures nothing;
        # the common words below may still.
        own = None
    if own is not None:
        return own, kept
    said = said_progress(value)
    if said is not None:
        return said, kept
    return level_rise(level, last_level), kept


def smoothed(old: float | None, new: float) -> float:
    """Intention: the record moved toward the new measure; the first measure is taken as it is."""
    if old is None:
        return float(new)
    return (1.0 - NEW_WEIGHT) * float(old) + NEW_WEIGHT * float(new)


def rate_of(score: float, seconds: float) -> float:
    """Intention: learning progress per second of the machine; with no time measured, the progress itself."""
    return float(score) / float(seconds) if seconds and seconds > 0.0 else float(score)


def share_factors(rates: dict, verbs: list) -> dict:
    """How many times the ordinary share each step gets, from its measured rate.

    Intention: a step never measured gets 1 (the ordinary share — tried
    before judged). A measured step gets its rate over the measured steps'
    mean rate, so the measured steps together keep the time they had. No step
    gets under one step's even part (1 / the number of steps), so a stalled
    step keeps a small turn and can show it recovered.
    """
    floor = 1.0 / max(len(verbs), 1)
    measured = {v: float(rates[v]) for v in verbs if rates.get(v) is not None}
    mean = sum(measured.values()) / len(measured) if measured else 0.0
    factors = {}
    for verb in verbs:
        if verb not in measured:
            factors[verb] = 1.0
        elif mean <= 0.0:
            factors[verb] = floor
        else:
            factors[verb] = max(floor, measured[verb] / mean)
    return factors
