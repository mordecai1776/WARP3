# WARP3/warp2/work/side/tests/test_one_verdict_concepts_are_reported_apart.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_one_verdict_concepts_are_reported_apart.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/eye.py (EyeStep._held_out, _one_verdict),
#              projects/behemoth_eye/eye/warp_eye.py (held_verdicts).
#  Description:
#    A concept whose held-back pieces all have one verdict (every make stage
#    "failed") stays in the held-out score and is said apart beside it, with
#    how many watched rows rest on it.
#  Beside the headline: the share right without them (muse-2188).
#  User intention (muse-2185, 2026-11-22, under Andrew's keep-everything
#    rule): "Keep them in and report them apart. Do not leave them out."
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

from warp2.work.side.eye import EyeStep


def _step(tmp_path):
    step = object.__new__(EyeStep)
    step.shared = SimpleNamespace(state=tmp_path)
    return step


def _row(part, cls, after, watched, verdicts=None):
    row = {"part": part, "class": cls, "watched": watched, "right_before": 0.0, "right_after": 0.0,
           "watched_right_before": after, "watched_right_after": after}
    if verdicts is not None:
        row["watched_verdicts"] = verdicts
    return row


def test_a_one_verdict_concept_stays_in_the_score_and_is_said_apart(tmp_path):
    """Intention: 24 of 42 watched rows on all-'failed' judge pieces: headline unchanged, both said apart."""
    rows = [_row("judge: wiring", "failed", 1.0, 12, {"is": 4, "is_not": 0}),
            _row("judge: proposal", "failed", 1.0, 12, {"is": 0, "is_not": 6}),
            _row("blocks: video", "right", 0.5, 18, {"is": 3, "is_not": 3})]
    held = _step(tmp_path)._held_out(rows)
    assert held["concepts"] == 3 and held["watched"] == 42
    assert abs(held["right"] - (12 + 12 + 9) / 42) < 1e-6  # kept in, not left out
    assert held["one_verdict_watched"] == 24
    said = {a["concept"]: a for a in held["one_verdict"]}
    assert said["judge: wiring: failed"]["verdict"] == "all are it" and said["judge: wiring: failed"]["pieces"] == 4
    assert said["judge: proposal: failed"]["verdict"] == "none are it"
    assert "blocks: video: right" not in said


def test_unread_verdicts_are_not_called_one_verdict(tmp_path):
    """Intention: an older row with no verdict count is never guessed to be one-verdict."""
    held = _step(tmp_path)._held_out([_row("math", "right", 0.75, 8)])
    assert held["one_verdict"] == [] and held["one_verdict_watched"] == 0
    assert EyeStep._one_verdict({"is": 0, "is_not": 0}) is None
    assert EyeStep._one_verdict({"is": True, "is_not": 0}) is None


def test_the_eye_counts_held_back_verdicts():
    """Intention: the row's count comes from the Eye's held-back (piece, is_it) pairs."""
    from projects.behemoth_eye.eye.warp_eye import held_verdicts
    assert held_verdicts([("a", True), ("b", True), ("c", False)]) == {"is": 2, "is_not": 1}
    assert held_verdicts(()) == {"is": 0, "is_not": 0}


def test_an_eye_with_nothing_held_gives_no_count_and_never_fails():
    """Intention: a stand-in Eye with no held-back pieces is no count (None), not a stopped turn."""
    from types import SimpleNamespace as NS
    from projects.behemoth_eye.eye.warp_eye import WarpEye
    warp = object.__new__(WarpEye)
    warp.eye = NS()
    assert warp._held_verdicts("math: right") is None
    warp.eye = NS(held={"math: right": [("a", False)]}, named=lambda n: n)
    assert warp._held_verdicts("math: right") == {"is": 0, "is_not": 1}


def test_the_held_out_share_without_one_verdict_concepts_sits_beside_the_headline(tmp_path):
    """Intention (muse-2188): a second number - right over the two-verdict concepts only - beside the headline."""
    rows = [_row("judge: wiring", "failed", 1.0, 12, {"is": 4, "is_not": 0}),
            _row("judge: proposal", "failed", 1.0, 12, {"is": 0, "is_not": 6}),
            _row("blocks: video", "right", 0.5, 18, {"is": 3, "is_not": 3})]
    held = _step(tmp_path)._held_out(rows)
    assert abs(held["right"] - 33 / 42) < 1e-6
    assert held["right_without_one_verdict"] == 0.5


def test_with_only_one_verdict_concepts_the_second_number_is_none(tmp_path):
    """Intention (muse-2188): nothing left to weigh is said as None, never 0 or 1."""
    held = _step(tmp_path)._held_out([_row("judge: wiring", "failed", 1.0, 12, {"is": 4, "is_not": 0})])
    assert held["right_without_one_verdict"] is None
    assert _step(tmp_path)._held_out([_row("math", "right", 0.75, 8)])["right_without_one_verdict"] == 0.75
