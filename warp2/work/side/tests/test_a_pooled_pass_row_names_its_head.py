# WARP3/warp2/work/side/tests/test_a_pooled_pass_row_names_its_head.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_pooled_pass_row_names_its_head.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (NotRealPassed).
#  Description:
#    A pooled pass is earned on the not-real head. Each pass row says so on
#    the row itself ("head": "not real"), a new row and a row filed before
#    this alike, so the not-real head's passes and the real head's ladder
#    are read apart. Filing a pooled pass never moves the real head's rung
#    or streak (each head earns its own climb).
#  User intention: Andrew, 2026-10-28: "shovel it to an alternate version of
#    the head that can handle that with its own concepts, its own errors,
#    and its own functions". Muse-1060 (its view): "each head must earn its
#    own climb ... File the pooled pass beside the real-head ladder, with
#    its head named". BUILD_LOG 1082.
# ============================================================================
from __future__ import annotations

import copy

from warp2.work.side.true_image_lessons import NotRealPassed


def _rows(kind: str, beats: int, **extra) -> list:
    """Intention: `beats` kept not-real lesson rows of one kind that beat what was shown."""
    beat = {"kind": kind, "head": "not real", "off_shown": 0.05, "off_corrected": 0.04, **extra}
    return [dict(beat) for _ in range(beats)]


def test_a_new_pooled_pass_row_names_the_not_real_head():
    """Intention: a kind that passes on the not-real head is filed with "head": "not real" on its own row."""
    progress = {"results": _rows("flare", 10, size="1/8", rung=0)}
    NotRealPassed().kinds(progress)
    assert progress["not_real_passed"][0]["head"] == "not real"


def test_a_row_filed_before_names_its_head_too():
    """Intention: a pass row filed before this rule (no "head") gains "head": "not real"; nothing else is lost."""
    progress = {"results": _rows("vignetting", 8, size="1/8", rung=0),
                "not_real_passed": [{"kind": "vignetting", "pass": "pooled", "beats": 8, "lessons": 8}]}
    NotRealPassed().kinds(progress)
    row = progress["not_real_passed"][0]
    assert row["head"] == "not real" and row["pass"] == "pooled" and row["beats"] == 8


def test_a_pooled_pass_never_moves_the_real_heads_rung():
    """Intention: filing a pooled pass leaves the real head's ladder (rung, streak, each kind's place) as it was."""
    progress = {"results": _rows("flare", 10, size="1/8", rung=0), "rung": 0, "streak": 1,
                "places": {"flare": {"rung": 0, "streak": 1}}}
    before = {k: copy.deepcopy(progress[k]) for k in ("rung", "streak", "places")}
    NotRealPassed().kinds(progress)
    assert {k: progress[k] for k in ("rung", "streak", "places")} == before
