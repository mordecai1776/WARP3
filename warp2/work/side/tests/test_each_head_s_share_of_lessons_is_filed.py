# WARP3/warp2/work/side/tests/test_each_head_s_share_of_lessons_is_filed.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_each_head_s_share_of_lessons_is_filed.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (HeadShare, the turn).
#  Description:
#    Each turn files, per kind, how many of the kept lessons each head was
#    given (and counted), the real head's share, and the kind's real-head
#    rung beside it, so a low rung reads as slow or starved. A reading only:
#    nothing else in progress changes.
#  User intention: Andrew: a self-test is a measure and a store, never a
#    direction. Muse-1061 (its view): "File the share of lessons each head
#    gets over the next stretch, beside the rungs, so we can see starved
#    versus slow." BUILD_LOG 1084.
# ============================================================================
from __future__ import annotations

import copy
import inspect

from warp2.work.side import true_image_lessons
from warp2.work.side.true_image_lessons import HeadShare


def _progress() -> dict:
    """Intention: 3 real and 1 not-real flare rows (one real row nothing-to-see), and the flare place at rung 2."""
    rows = [{"kind": "flare", "head": "real"} for _ in range(2)]
    rows += [{"kind": "flare", "head": "real", "nothing_to_see": True}, {"kind": "flare", "head": "not real"}]
    return {"results": rows, "places": {"flare": {"rung": 2, "streak": 1}}, "rung": 2, "streak": 1}


def test_each_heads_share_is_filed_beside_the_rung():
    """Intention: given and counted rows per head, the real share and the real rung are filed per kind."""
    progress = _progress()
    flare = HeadShare().file(progress)["kinds"]["flare"]
    assert flare["given"] == {"real": 3, "not real": 1}
    assert flare["counted"] == {"real": 2, "not real": 1}
    assert flare["real_share"] == 0.75 and flare["real_rung"] == 2
    assert progress["head_share"]["over_rows"] == 4


def test_the_share_is_a_reading_only():
    """Intention: filing the share changes nothing but progress["head_share"] - no rung, streak, place or row."""
    progress = _progress()
    before = copy.deepcopy(progress)
    HeadShare().file(progress)
    progress.pop("head_share")
    assert progress == before


def test_the_turn_files_the_share():
    """Intention: the picture turn files the share each time, after the passes are marked."""
    source = inspect.getsource(true_image_lessons)
    assert "HeadShare().file(progress)" in source.split("class HeadShare")[1]
