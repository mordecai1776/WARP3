# WARP3/warp2/record/tests/test_a_judged_fail_is_something_taught.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_a_judged_fail_is_something_taught.py
#  Used by   : pytest (and the plain runner — no pytest import).
#  Uses      : warp2/record/pathway.py (`_judged`).
#  Description:
#    teach_eye_what_was_made teaches its judgement parts every stage, passed
#    or failed. Measured 2026-11-22 19:28 UTC (journal seq 20074): two failed
#    stages taught to `judge: task` and `judge: wiring`, no stage passed, and
#    the receipt said worked False, "nothing taught". These tests hold the
#    judgement to what the turn did (BUILD 2181).
#  User intention (Andrew, 2026-09-25): "the fails can be just as important
#    as the pass".
# ============================================================================
from __future__ import annotations

from warp2.record.pathway import _judged


def _made(taught: dict, judged: dict) -> dict:
    """Intention: a finished teach_eye_what_was_made result, as eye_lessons.teach returns it."""
    return {"outcome": "ok", "seconds": 1.0,
            "value": {"read": 2, "taught": taught, "master": 0, "judged": judged, "judge_guesses": {}}}


def test_failed_stages_taught_as_judgements_worked():
    """Intention: seq 20074's answer — two fails judged, nothing passed — is work done, not nothing taught."""
    out = _judged(_made({}, {"task": {"failed": 1, "passed": 0}, "wiring": {"failed": 1, "passed": 0}}),
                  None, "teach_eye_what_was_made")
    assert "worked" not in out, out


def test_nothing_passed_and_nothing_judged_is_still_nothing_taught():
    """Intention: a turn with no lessons at all is still filed as nothing taught."""
    out = _judged(_made({}, {}), None, "teach_eye_what_was_made")
    assert out.get("worked") is False and out.get("worked_why") == "nothing taught", out


def test_judged_counts_of_zero_are_nothing_taught():
    """Intention: a level listed with no stage in it taught nothing."""
    out = _judged(_made({}, {"task": {"failed": 0, "passed": 0}}), None, "teach_eye_what_was_made")
    assert out.get("worked_why") == "nothing taught", out


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("PASSED", name)
