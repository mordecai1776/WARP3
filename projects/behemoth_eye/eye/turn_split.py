# WARP3/projects/behemoth_eye/eye/turn_split.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/turn_split.py
#  Used by   : projects/behemoth_eye/eye/warp_eye.py (WarpEye.claims,
#              train_pending), warp2/work/side/eye.py (the raw concept's part
#              of the turn), eye/tests/test_the_turn_is_split_by_pace.py.
#  Uses      : (none).
#  Description:
#    A training turn's seconds split among what wants them — the raw concept,
#    each part due, the master — in proportion to what each one's due work
#    costs by its own measured pace (seconds an example times the examples
#    waiting). Nothing is a set number: a claimant not yet measured claims
#    what the measured ones claim on average; with none measured, all claim
#    alike.
#  User intention (Andrew, 2026-11-01): "If there is no improvement from
#    training there is a problem. It means we need better training." Measured
#    10-29..11-01: the raw concept took what was left of each turn first, the
#    parts then ran out of time on 2-4 examples ("a weighted block (out of
#    time)") and the master was taught 1 piece a turn while its backlog grew
#    28 -> 349. Andrew (2026-09-24): "if a limit really has to exist, make it
#    adaptive".
# ============================================================================
"""A turn's seconds split by measured pace."""
from __future__ import annotations

import math


def split(seconds: float, claims: dict) -> dict:
    """Each claimant's seconds of `seconds`, in proportion to its claim (seconds its due work costs, or None).

    Intention: an unmeasured claim (None, not a number, or not above nought) is the mean of the measured ones, so
    nothing unseen is starved or handed the whole turn; with no claim measured, every claimant gets an even part.
    The parts always add up to `seconds`.
    """
    seconds = max(0.0, float(seconds or 0.0))
    if not claims:
        return {}
    measured = {k: float(v) for k, v in claims.items()
                if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v)) and float(v) > 0.0}
    if not measured:
        even = seconds / len(claims)
        return {k: even for k in claims}
    mean = sum(measured.values()) / len(measured)
    wanted = {k: measured.get(k, mean) for k in claims}
    total = sum(wanted.values())
    return {k: seconds * w / total for k, w in wanted.items()}
