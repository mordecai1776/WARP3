# WARP3/warp2/work/side/own_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/own_turn.py
#  Used by   : warp2/work/side/dehydrate_rest.py, needs_tags.py, pieces_book.py (each step's `turn_seconds`); tests.
#  Uses      : warp2/record/kept_file.py (read_kept - the warp's measured costs, state/deadlines.json),
#              warp2/work/cadence.py (SHARE), warp2/work/side/true_image_lessons.py (UNTRAINED_TURN_SECONDS).
#  Description:
#    A STEP'S TURN LONG ENOUGH FOR ONE UNIT OF ITS WORK. A step that is not learning and has no measure of its own
#    is given the trainers' one-turn cap times its cadence share: 30 s. A step whose smallest whole piece of work
#    takes longer than that then does nothing, turn after turn, and still says "ok" (seen 2026-11-27/28: the KG
#    lane wrote no segment for 39 hours; the dehydrate step's picture of the web, 310 s, said "not now" every
#    turn). `turn_for` gives the longest of: what the step's turn has taken on the whole (its measured mean), and
#    what its biggest single unit last took (the step says which). With neither known, the turn is what it was
#    before. Nothing here is a set number: both are measures the warp already keeps. The cadence spaces the step
#    by what its turn cost, so a longer turn comes round less often and the step's share of the machine is the same.
#  User intention (Andrew, 2026-11-28 18:58): of the 30 s turn of the dehydrate steps - "6 do it".
#    2026-09-11: "adjust what fires by how much time it takes." BUILD_LOG 2390.
# ============================================================================
"""A step's turn from what the warp has measured: long enough for one whole unit of its work."""
from __future__ import annotations

from pathlib import Path

from warp2.record.kept_file import read_kept


def usual_seconds(state, verb: str) -> float:
    """Intention: what this step's turn has taken on the whole - its measured mean; nought when never measured."""
    row = (read_kept(Path(state) / "deadlines.json", dict) or {}).get(str(verb)) or {}
    mean = row.get("mean")
    return float(mean) if isinstance(mean, (int, float)) else 0.0


def as_before() -> float:
    """Intention: the turn a step with no measure of its own had - the trainers' one-turn cap by the ordinary share."""
    from warp2.work.cadence import SHARE
    from warp2.work.side.true_image_lessons import UNTRAINED_TURN_SECONDS
    return float(UNTRAINED_TURN_SECONDS) * float(SHARE)


def turn_for(state, verb: str, unit: float = 0.0) -> float:
    """Intention: the step's turn - the longest of its usual turn and its biggest single unit (`unit`: the seconds
    that unit last took, nought when the step has none to say); what it was before when nothing is measured, and
    never shorter than that."""
    return max(usual_seconds(state, verb), float(unit or 0.0), as_before())
