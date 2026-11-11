# WARP2/warp2/tags/dehydrated/tests/test_the_warp_reads_the_small_lane.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tags/dehydrated/tests/test_the_warp_reads_the_small_lane.py
#  Used by   : pytest (run_tests.py), CHECK_FIXES.bat.
#  Uses      : warp2/tags/lane.py (TagLane - a real tag lane, rotated);
#              warp2/record/journal.py; warp2/tags/dehydrated/{whole_lane,
#              lane_source}.py.
#  Description:
#    A real tag lane, rotated into closed segments and written small. With
#    the original segments taken away, the lane reads the same as before:
#    every entry, the facts, the count, the tail, the last entry, the
#    entries after a place, and the check of its chain. New entries still go
#    on after it, linked to the right one.
#  User intention (Andrew, 2026-11-10 20:00): "Now we need to get everything
#    training and working on the dehydrated forms." (20:03): "It should not
#    change what it sees just make it all in dehydrated tag forms."
#    BUILD_LOG 1503.
# ============================================================================
"""The warp reads a lane whose closed segments are held small, and sees the same."""
from __future__ import annotations

import shutil

from warp2.record import journal
from warp2.tags.dehydrated.whole_lane import WholeLane
from warp2.tags.lane import TagLane


def _fact(number: int) -> dict:
    """Intention: one stated fact, the way the store hands the lane a write."""
    return {"fact": "assert", "row": {"subject": f"warp2/part_{number % 9}.py", "relation": "", "object": "",
                                      "attr": "status", "value": "built" if number % 3 else f"value {number}",
                                      "confidence": 900, "valid_from": "2026-11-10T04:53:11.121221+00:00",
                                      "run": "web", "stamp": "6cfebf804e787d7f", "proof": 4}}


def _lane(tmp_path, monkeypatch) -> TagLane:
    """Intention: a tag lane rotated into several closed segments, then written small."""
    monkeypatch.setattr(journal, "ROTATE_AFTER_BYTES", 20000)
    lane = TagLane(tmp_path / "store" / "tags" / "tags.jsonl")
    for number in range(400):
        lane.append(_fact(number))
    assert len(list(lane.archive_dir.glob("tags-*.jsonl"))) >= 3
    assert WholeLane(lane.path.parent, say=lambda text: None).run()["stopped"] == ""
    return lane


def _seen(lane) -> dict:
    """Intention: everything a reader of the lane can ask it."""
    return {"entries": list(lane.entries()), "facts": list(lane.fact_entries()), "count": lane.count(),
            "tail": lane.tail(25), "last": lane._last_entry(), "after": list(lane.entries_after(150)),
            "verify": {k: v for k, v in lane.verify().items() if k != "file"},
            "names": [path.name for path in lane.files()]}


def test_with_the_originals_gone_the_lane_reads_the_same(tmp_path, monkeypatch):
    """Intention: what the warp sees does not change - only the form it is held in."""
    lane = _lane(tmp_path, monkeypatch)
    before = _seen(lane)
    assert before["verify"]["ok"]
    aside = tmp_path / "originals"
    shutil.copytree(lane.archive_dir, aside)
    for path in lane.archive_dir.glob("tags-*.jsonl"):
        path.unlink()
    again = TagLane(lane.path)
    assert _seen(again) == before


def test_new_entries_go_on_after_a_lane_read_small(tmp_path, monkeypatch):
    """Intention: a lane whose closed segments are held small keeps its chain when it is written to again."""
    lane = _lane(tmp_path, monkeypatch)
    for path in lane.archive_dir.glob("tags-*.jsonl"):
        path.unlink()
    again = TagLane(lane.path)
    again.append(_fact(9999))
    assert again.verify()["ok"]


def test_a_lane_never_written_small_is_read_as_before(tmp_path):
    """Intention: with nothing held small, the lane reads its files and nothing else."""
    lane = TagLane(tmp_path / "store" / "tags" / "tags.jsonl")
    for number in range(20):
        lane.append(_fact(number))
    assert lane.count() == 20 and lane.verify()["ok"] and lane._small().names("tags") == []
