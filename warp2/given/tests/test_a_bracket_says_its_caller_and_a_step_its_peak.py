# WARP3/warp2/given/tests/test_a_bracket_says_its_caller_and_a_step_its_peak.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/given/tests/test_a_bracket_says_its_caller_and_a_step_its_peak.py
#  Used by   : CHECK_FIXES.bat, run_tests.py.
#  Uses      : warp2/given/settle_bracket.py, warp2/record/intent_now.py,
#              warp2/room/inline.py; stdlib json, threading, types.
#  Description:
#    (1) A Giver bracket line with no step intent says who called it and why
#    no intent was there (a thread, or outside any step), so the first
#    inferred line can be traced; a line with an intent stays as it was.
#    (2) An inline step says the highest commit it reached: the exact new
#    high when the step set one, "not set here" when it did not, and unknown
#    (None) when the system cannot say.
#  User intention (Andrew, 2026-10-16 standing grant; defect rule 7: no
#    silent degradation). Asked on the relay by Codex 871 (via Muse 3564) and
#    Muse 3561, 2026-12-11. BUILD_LOG 2879.
# ============================================================================
"""An inferred bracket line names its caller and why; an inline step says its peak commit."""
from __future__ import annotations

import json
import threading
import types

from warp2.given.settle_bracket import Bracket
from warp2.record.intent_now import within
from warp2.room import inline

MB = 2**20


def _lines(tmp_path) -> list:
    """Intention: the bracket lines written under this test's state."""
    return [json.loads(x) for x in (tmp_path / "diagnostics" / "giver_brackets.jsonl").read_text().splitlines()]


def _settle_here(tmp_path) -> None:
    """Intention: one settlement bracketed from a named function, so the caller can be checked by name."""
    with Bracket(tmp_path, "settle", {"id": "t1"}) as bracket:
        bracket.done = "settled"


def test_an_inferred_line_names_its_caller_and_why(tmp_path):
    """Intention: with no step around it, the line says inferred, the calling function, and that it is outside any step."""
    _settle_here(tmp_path)
    row = _lines(tmp_path)[0]
    assert row["join"] == "inferred_pid_time"
    assert any("_settle_here" in frame for frame in row["caller"])
    assert not any("settle_bracket.py" in frame for frame in row["caller"])
    assert "outside any Resume.step" in row["why_no_intent"]


def test_a_line_from_a_new_thread_says_the_thread_lost_the_intent(tmp_path):
    """Intention: a settlement run in a new thread inside a step has no intent there, and the line says it was the thread."""
    with within("k1", "do_work"):
        worker = threading.Thread(target=_settle_here, args=(tmp_path,), name="giver-side")
        worker.start()
        worker.join()
    row = _lines(tmp_path)[0]
    assert row["join"] == "inferred_pid_time"
    assert "giver-side" in row["why_no_intent"]


def test_an_exact_line_carries_no_caller(tmp_path):
    """Intention: a line joined by its intent stays as before - no caller or reason fields."""
    with within("k2", "do_work"):
        _settle_here(tmp_path)
    row = _lines(tmp_path)[0]
    assert row["join"] == "exact_by_intent" and row["intent"] == "k2"
    assert "caller" not in row and "why_no_intent" not in row


def _growth(peaks_seen: list):
    """Intention: an inline growth whose size stays put and whose highest commit is read from the given list in turn."""
    readings = iter(peaks_seen)
    store = types.SimpleNamespace(record=lambda verb, grew: None)
    return inline.InlineGrowth(store, "do_work", own=lambda: 100 * MB, peak=lambda: next(readings))


def test_a_step_that_set_a_new_high_says_that_high():
    """Intention: a spike inside the step (size back down by the end) is still seen as the step's exact peak."""
    said = _growth([500 * MB, 2300 * MB]).ended()
    assert said["peak_mb"] == 2300 and said["peak_set_here"] is True and said["grew_mb"] == 0


def test_a_step_under_the_old_high_says_it_did_not_set_it():
    """Intention: when the highest commit did not rise, the step's peak is not claimed as that high."""
    said = _growth([2300 * MB, 2300 * MB]).ended()
    assert said["peak_set_here"] is False


def test_an_unread_peak_stays_unknown():
    """Intention: where the system cannot say a peak, it is None - never a made-up 0."""
    said = _growth([None, None]).ended()
    assert said["peak_mb"] is None and said["peak_set_here"] is None
