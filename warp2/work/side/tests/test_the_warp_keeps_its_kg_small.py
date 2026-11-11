# WARP2/warp2/work/side/tests/test_the_warp_keeps_its_kg_small.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_the_warp_keeps_its_kg_small.py
#  Used by   : pytest (run_tests.py), CHECK_FIXES.bat.
#  Uses      : warp2/work/side/keep_kg_small.py (KeepKgSmallStep);
#              warp2/work/side/turns.py (ORDER); warp2/tags/lane.py (TagLane);
#              projects/behemoth_eye/eye/turn_clock.py (turn).
#  Description:
#    The warp's own step keeps its knowledge graph dehydrated: it is in the
#    round, it writes every closed segment small against web tags inside its
#    turn, what it wrote reads back the same, and a turn with no room keeps
#    what it did and leaves the rest for the next.
#  User intention (Andrew, 2026-11-10 21:17): "Build it all in and have it
#    active as needed in it building itself". BUILD_LOG 1504.
# ============================================================================
"""The warp keeps its own knowledge graph dehydrated, turn by turn."""
from __future__ import annotations

from types import SimpleNamespace

from projects.behemoth_eye.eye.turn_clock import turn
from warp2.record import journal
from warp2.tags.dehydrated.whole_lane import WholeLane
from warp2.tags.lane import TagLane
from warp2.work.side.keep_kg_small import KeepKgSmallStep
from warp2.work.side.turns import ORDER


def _shared(tmp_path, monkeypatch) -> SimpleNamespace:
    """Intention: a state folder whose tag lane has rotated into closed segments, and what the step reads of `shared`."""
    monkeypatch.setattr(journal, "ROTATE_AFTER_BYTES", 20000)
    lane = TagLane(tmp_path / "state" / "store" / "tags" / "tags.jsonl")
    for number in range(300):
        lane.append({"fact": "assert", "row": {"subject": f"part_{number % 7}", "relation": "", "object": "",
                                               "attr": "status", "value": "built", "confidence": 900,
                                               "valid_from": "2026-11-10T04:53:11.121221+00:00", "run": "web",
                                               "stamp": "6cfebf804e787d7f", "proof": 4}})
    said = []
    return SimpleNamespace(state=tmp_path / "state", root=tmp_path, tell=lambda text, **_: said.append(text), said=said)


def test_the_step_is_in_the_round():
    """Intention: it runs as part of the warp, not by hand."""
    assert KeepKgSmallStep in ORDER


def test_a_turn_writes_the_closed_segments_small_and_they_read_back(tmp_path, monkeypatch):
    """Intention: every closed segment written small against web tags, each the same when read back."""
    shared = _shared(tmp_path, monkeypatch)
    with turn(600.0):
        done = KeepKgSmallStep(shared).body()
    archive = shared.state / "store" / "tags" / "archive"
    names = sorted(path.name for path in archive.glob("tags-*.jsonl"))
    assert done["done"] == len(names) >= 2 and done["left"] == 0 and not done["stopped"]
    lane = WholeLane(shared.state / "store" / "tags", say=lambda text: None, form=2)
    for name in names:
        assert b"".join(lane.read(name)) == (archive / name).read_bytes()
    assert shared.said and "held small with web tags" in shared.said[-1]


def test_a_turn_with_no_room_leaves_the_rest_for_the_next(tmp_path, monkeypatch):
    """Intention: kept as it goes - what a turn did not reach is done by the next turn."""
    from warp2.tags.dehydrated import whole_lane
    shared = _shared(tmp_path, monkeypatch)
    ticks = iter(range(0, 10**6, 10))
    monkeypatch.setattr(whole_lane.time, "monotonic", lambda: float(next(ticks)))
    with turn(15.0):
        first = KeepKgSmallStep(shared).body()
    monkeypatch.undo()
    assert first["left"] >= 1
    with turn(600.0):
        second = KeepKgSmallStep(shared).body()
    assert second["left"] == 0
