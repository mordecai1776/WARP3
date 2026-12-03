# WARP3/projects/behemoth_eye/eye/errors/tests/test_faint_held_apart.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/errors/tests/test_faint_held_apart.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/errors/faint_held_apart.py.
#  Description:
#    The faint reading flags a held-apart frame as faint only when it is under
#    the step's own quarter mark, says plainly when none is, tallies how the
#    step's faint lessons fared, and says nothing is faint while too few
#    lessons are kept.
#  User intention (Andrew, 2026-10-27 23:09): "we need to leave some parts
#    unknown so we dont have it feed weird answers at times". Muse-740.
#    BUILD_LOG 848.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.errors.faint_held_apart import FaintHeldApart  # noqa: E402

STEP = {"kind": "lens bending", "strength": 0.1, "smaller_by": 1, "rung": 2}


def _rows(n=40):
    """Intention: n kept lessons of one step, off_shown 0.01..0.40; the faint (first) quarter made worse, the rest helped."""
    out = []
    for i in range(n):
        shown = round(0.01 * (i + 1), 4)
        corrected = shown + 0.001 if i < n // 4 else shown - 0.001
        out.append(dict(STEP, why="lesson", off_shown=shown, off_corrected=corrected))
    return out


def test_no_faint_held_apart_frame_is_said_plainly():
    rows = _rows()
    named = {"frame": "named", "off_shown": 0.30, "off_corrected": 0.20}
    beside = {"frames": [{"frame": "b1", "had": True, "off_shown": 0.25, "off_corrected": 0.2},
                         {"frame": "b2", "had": False}]}
    said = FaintHeldApart().reading(rows, STEP, named, beside)
    assert said["mark"] == 0.11
    assert said["held_apart_faint"] == 0 and said["held_apart_frames"] == 2
    assert "does not judge faint cases" in said["said"]
    assert said["taught_faint"] == {"of_last": 40, "faint": 10, "helped": 0, "made_worse": 10, "unchanged": 0}


def test_faint_held_apart_frame_is_flagged_and_judged():
    named = {"frame": "named", "off_shown": 0.05, "off_corrected": 0.04}
    said = FaintHeldApart().reading(_rows(), STEP, named, {"frames": []})
    assert said["frames"][0]["faint"] is True
    assert "1 of 1 held-apart frames are faint; corrected beat shown on 1" in said["said"]


def test_other_steps_and_rechecks_do_not_count():
    rows = _rows() + [dict(STEP, why="recheck", off_shown=0.001, off_corrected=0.0)] + [
        dict(STEP, why="lesson", kind="blur", off_shown=0.001, off_corrected=0.0)]
    said = FaintHeldApart().reading(rows, STEP, {"frame": "n", "off_shown": 0.3, "off_corrected": 0.2}, {})
    assert said["taught_faint"]["of_last"] == 40 and said["mark"] == 0.11


def test_too_few_lessons_says_so():
    said = FaintHeldApart().reading(_rows(10), STEP, {"frame": "n", "off_shown": 0.3, "off_corrected": 0.2}, {})
    assert said["mark"] is None and "too few" in said["said"]


def test_unchanged_faint_corrections_are_not_reported_as_made_worse():
    """Intention (Codex relay209): diagnostic counts distinguish ties from harm, without changing the streak rule."""
    rows = _rows()
    rows[0]["off_corrected"] = rows[0]["off_shown"]
    rows[1]["off_corrected"] = rows[1]["off_shown"] - 0.001
    said = FaintHeldApart().reading(rows, STEP, {"frame": "n", "off_shown": 0.3, "off_corrected": 0.2}, {})
    assert said["taught_faint"] == {"of_last": 40, "faint": 10, "helped": 1, "made_worse": 8, "unchanged": 1}
    assert "helped 1, made worse 8, unchanged 1" in said["said"]
