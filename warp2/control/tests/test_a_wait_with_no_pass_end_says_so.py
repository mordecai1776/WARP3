# WARP3/warp2/control/tests/test_a_wait_with_no_pass_end_says_so.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_a_wait_with_no_pass_end_says_so.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/control/reload_wait_count.py (ReloadWaitCount, face).
#  Description:
#    A reload wait that has seen no pass end says "no pass end yet" on the face, with the usual pass and the count
#    it was measured over (or "not measured"), the step in flight, and louder words only past twice the usual pass.
#    Never "stuck" or "hung". Fails on the old code (face took no pass, said nothing of it). BUILD_LOG 3082, Muse 4022.
#  User intention (Andrew, 2026-10-16): the warp reloads itself when its source changes.
# ============================================================================
from __future__ import annotations

import time

from warp2.control.reload_wait_count import ReloadWaitCount, face


def _waiting(state, hours: float, pass_end: bool) -> float:
    """Intention: one waiting line, first seen `hours` ago."""
    first = time.time() - hours * 3600
    ReloadWaitCount(state).seen(first, (("a.py", 1, 1),), (("a.py", 2, 1),), pass_end=pass_end)
    return first


def test_no_pass_end_is_said_with_its_measure_and_step(tmp_path):
    """Intention: the fact, the usual pass with its count, the step and its time; no alarm words."""
    state = tmp_path / "state"
    _waiting(state, 3.0, pass_end=False)
    said = face(state, pass_now={"usual_seconds": 7200.0, "passes": 20, "running_seconds": 3600.0},
                step_now={"verb": "learn_volumes", "since": 0.0})
    words = said["no_pass_end"]
    assert words.startswith("no pass end yet")
    assert "usual pass 2.0 h over 20 passes" in words
    assert "more than twice" not in words
    assert "in learn_volumes since 00:00Z" in words
    assert "stuck" not in words and "hung" not in words


def test_louder_past_twice_and_not_measured_without_passes(tmp_path):
    """Intention: past twice the usual pass the words say so; with no measured pass it says "not measured"."""
    state = tmp_path / "state"
    _waiting(state, 5.0, pass_end=False)
    assert "more than twice the usual pass" in face(state, pass_now={"usual_seconds": 7200.0, "passes": 3})["no_pass_end"]
    assert "usual pass not measured" in face(state)["no_pass_end"]


def test_a_wait_that_passed_a_pass_end_does_not_say_it(tmp_path):
    """Intention: "no pass end yet" and "pass end passed, not taken" stay apart: once one passed, it is not said."""
    state = tmp_path / "state"
    _waiting(state, 1.0, pass_end=True)
    assert "no_pass_end" not in face(state, pass_now={"usual_seconds": 7200.0, "passes": 3})
