# WARP3/warp2/work/side/tests/test_the_warp_keeps_its_kg_small.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_warp_keeps_its_kg_small.py
#  Used by   : pytest (run_tests.py), CHECK_FIXES.bat.
#  Uses      : warp2/work/side/keep_kg_small.py (KeepKgSmallStep);
#              warp2/work/side/turns.py (ORDER); warp2/tags/lane.py (TagLane);
#              projects/behemoth_eye/eye/turn_clock.py (turn).
#  Description:
#    The warp's own step keeps its knowledge graph dehydrated: it is in the
#    round, it writes every closed segment small against web tags inside its
#    turn, what it wrote reads back the same, and a turn with no room keeps
#    what it did and leaves the rest for the next. Every tensor book is
#    kept small by one shared rule: a book is given epochs while each gains
#    as fast as the turn's epochs so far (BUILD_LOG 1618c).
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
    # BUILD_LOG 1602c: the step hands the media turn its loop's store (since 2026-11-13 07:05); this stand-in has a
    # loop with no store, as a warp that keeps no facts of its pictures.
    return SimpleNamespace(state=tmp_path / "state", root=tmp_path, tell=lambda text, **_: said.append(text), said=said,
                           loop=SimpleNamespace(store=None))


class _Book:
    """Intention: a stand-in book - each epoch gains what it is given, in one second."""

    def __init__(self, gains) -> None:
        self.gains, self.budgets = list(gains), []

    def epoch(self, max_tensors: int, time_budget_s: float) -> dict:
        """Intention: one epoch - the next gain, and the time it was given noted."""
        self.budgets.append(time_budget_s)
        gain = self.gains.pop(0) if self.gains else 0
        return {"upgraded": 1 if gain else 0, "gain_bytes": gain, "left_to_try": len(self.gains), "seconds": 1.0,
                "gain_per_second": float(gain)}


def test_every_book_is_given_epochs_by_one_rule_while_it_gains_as_fast_as_the_turn_so_far():
    """Intention (BUILD_LOG 1618c): the books take turns; each epoch as long as all before it; a book that gains
    nothing or more slowly than the turn so far is asked no more; with no turn clock, one epoch of each."""
    from projects.behemoth_eye.eye.turn_clock import current
    house, eye = _Book([100, 100, 120, 40, 100]), _Book([100, 0, 500])
    with turn(600.0):
        done = KeepKgSmallStep._epochs([("house", house.epoch), ("eye", eye.epoch)], current())
    assert done["house"]["gain_bytes"] == 360 and done["house"]["epochs"] == 4
    assert done["eye"]["gain_bytes"] == 100 and done["eye"]["epochs"] == 2
    assert house.budgets[0] == 1.0 and house.budgets[1:] == sorted(house.budgets[1:]) and house.budgets[-1] > 1.0
    once = KeepKgSmallStep._epochs([("house", _Book([100, 100]).epoch), ("eye", _Book([7]).epoch)], None)
    assert once["house"]["epochs"] == 1 and once["eye"]["epochs"] == 1
    assert KeepKgSmallStep._epochs([("none", lambda **_: None)], None)["none"]["epochs"] == 0


def test_the_step_is_in_the_round():
    """Intention: it runs as part of the warp, not by hand."""
    assert KeepKgSmallStep in ORDER


def test_a_turn_writes_the_closed_segments_small_and_they_read_back(tmp_path, monkeypatch):
    """Intention: every closed segment written small against web tags, each the same when read back."""
    shared = _shared(tmp_path, monkeypatch)
    from warp2.tags.dehydrated.deep_storage import DeepStorage
    # BUILD_LOG 2529: distinguish the deep result from the later page-file result without freeing live files.
    monkeypatch.setattr(DeepStorage, "free", lambda self, seconds=None: {"removed": 7, "bytes": 12345})
    archive = shared.state / "store" / "tags" / "archive"
    originals = {path.name: path.read_bytes() for path in archive.glob("tags-*.jsonl")}
    with turn(600.0):
        done = KeepKgSmallStep(shared).body()
    assert done["done"] == len(originals) >= 2 and done["left"] == 0 and not done["stopped"]
    assert done["deep_freed"] == 7 and done["deep_freed_bytes"] == 12345
    # Intention (BUILD_LOG 1653c): each original whose small form gives back its very bytes is then taken out.
    assert done["originals_removed"] == len(originals) and not list(archive.glob("tags-*.jsonl"))
    lane = WholeLane(shared.state / "store" / "tags", say=lambda text: None, form=2)
    for name, raw in originals.items():
        assert b"".join(lane.read(name)) == raw
    assert any("held small with web tags" in line for line in shared.said)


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
