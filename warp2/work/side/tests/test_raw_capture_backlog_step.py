# WARP3/warp2/work/side/tests/test_raw_capture_backlog_step.py
# Pathway   : side step / the raw capture backlog, settled by the Warp itself.
# Used by   : pytest (targeted; small fixtures only).
# Uses      : warp2/work/side/raw_capture_backlog.py, warp2/store/raw_captures.py, warp2/work/side/turns.py (ORDER),
#             projects/behemoth_eye/eye/in_flight_capture.py (writes generations as they were before).
# Description: one bounded batch a turn, in a body that crosses into a child; what is settled is never listed again;
#              what the live capture just wrote and what would take the machine under its memory floor wait; with
#              nothing left a turn does nothing.
# User intention (Andrew, 2026-11-01): "Wait have the warp itself do it."
from __future__ import annotations

import pickle
from types import SimpleNamespace

from projects.behemoth_eye.eye.in_flight_capture import InFlightCapture
from warp2.store import raw_captures
from warp2.work.side.raw_capture_backlog import RawCaptureBacklogStep


def _write(state, count):
    capture = InFlightCapture(archive_dir=state / "archive" / "raw_capture", child_mark="t", pace_seconds=0.0)
    for n in range(count):
        capture.maybe_capture_paced(f"c{n % 2}", "p", "b", n, compact_records={"n": n, "rows": list(range(50))},
                                    tag_summary={}, force=True)


def _step(state):
    return RawCaptureBacklogStep(SimpleNamespace(state=state, root=state.parent, loop=None))


def test_each_turn_is_one_bounded_batch_in_a_child_body_and_settled_work_is_not_taken_again(tmp_path, monkeypatch):
    state = tmp_path / "state"
    _write(state, 3)
    monkeypatch.setattr(raw_captures, "LIVE_SECONDS", 0.0)
    step = _step(state)
    body = step.child()
    assert isinstance(body, raw_captures.Turn)
    pickle.dumps(body)  # crosses a spawn on Windows
    body.limit = 2
    first = body()
    assert first["did"] == "dehydrated" and first["settled"] == 2 and first["failed"] == 0 and first["left"] == 1
    second = step.child()()
    assert second["settled"] == 1 and second["left"] == 0
    assert step.child() is None
    assert step()["did"] == "nothing"
    log = (state / "archive" / raw_captures.LOG_NAME).read_text().splitlines()
    assert len(log) == 3


def test_what_the_live_capture_just_wrote_and_what_memory_cannot_hold_both_wait(tmp_path, monkeypatch):
    state = tmp_path / "state"
    _write(state, 2)
    live = raw_captures.batch(state, seconds=30)
    assert live["settled"] == 0 and live["live"] == 2 and live["did"] == "nothing"
    assert "live capture" in live["why"]
    monkeypatch.setattr(raw_captures, "LIVE_SECONDS", 0.0)
    monkeypatch.setattr(raw_captures, "_room_for", lambda size, per_byte: False)
    held = raw_captures.batch(state, seconds=30)
    assert held["settled"] == 0 and held["waited"] == 2 and held["left"] == 2
    assert "memory floor" in held["why"]
    assert len(raw_captures.backlog_order(state / "archive" / "raw_capture")) == 2


def test_the_step_is_one_of_the_warps_own_turns_and_the_concept_pairs_stay_last_of_the_web():
    """Intention: what actually matters is that the concept pairs come after every OTHER WEB STEP, which is where
    Andrew's design test reads them (BUILD_LOG 895). This used to assert they were the last thing in ORDER
    altogether, which stopped being true the moment a side step was added after them - SentenceRolesStep (2482)
    and then DehydratedLessonsStep (2483), neither of them a web step. Pinning the literal end of ORDER made
    adding any side step at all break a test about the web lane, which is not what it was for."""
    from warp2.work.lanes import WEB_STEPS
    from warp2.work.side.concept_datasets_step import ConceptDatasetsStep
    from warp2.work.side.turns import ORDER
    assert RawCaptureBacklogStep in ORDER
    web = [step for step in ORDER if step.verb in WEB_STEPS]
    assert web and web[-1] is ConceptDatasetsStep
    assert RawCaptureBacklogStep.learning is False  # the cadence's ordinary share, not training's
