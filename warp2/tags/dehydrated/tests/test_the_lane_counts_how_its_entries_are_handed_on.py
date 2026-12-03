# WARP3/warp2/tags/dehydrated/tests/test_the_lane_counts_how_its_entries_are_handed_on.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/tests/test_the_lane_counts_how_its_entries_are_handed_on.py
#  Used by   : pytest.
#  Uses      : warp2/tags/lane.py (TagLane), warp2/record/journal.py
#              (Journal.handed_on), warp2/tags/dehydrated/{lane_source,
#              whole_lane}.py.
#  Description:
#    A lane whose closed segments are held small counts, for the process
#    reading it, how its entries were handed on from the small form: rebuilt
#    as whole entries (what the store reads its facts from), written out as
#    lines of text, or in their dehydrated web-tag and tag-tree form. The
#    live file's lines are not from the small form and are not counted.
#  User intention (Andrew, 2026-11-13): "everything should run from dehydrated
#    forms" - this is the number that says how much of the lane's reading
#    still makes entries whole. BUILD_LOG 1601c.
# ============================================================================
"""Intention: the lane says how many entries it handed on whole, as lines, and in their dehydrated form."""
from warp2.record import journal
from warp2.tags.dehydrated.whole_lane import WholeLane
from warp2.tags.lane import TagLane


def test_entries_handed_on_are_counted_by_the_way(tmp_path, monkeypatch):
    """Intention: whole entries, text lines and dehydrated entries each counted as they are read from the small form."""
    monkeypatch.setattr(journal, "ROTATE_AFTER_BYTES", 20000)
    tags = tmp_path / "state" / "store" / "tags"
    lane = TagLane(tags / "tags.jsonl")
    for number in range(300):
        lane.append({"fact": "assert", "row": {"subject": f"part_{number % 7}", "relation": "", "object": "",
                                               "attr": "status", "value": "built", "confidence": 900,
                                               "valid_from": "2026-11-10T04:53:11.121221+00:00", "run": "web",
                                               "stamp": "6cfebf804e787d7f", "proof": 4}})
    done = WholeLane(tags, say=lambda text: None, form=2).run(seconds=600.0)
    assert done["done"] >= 2 and not done["stopped"]
    reader = TagLane(tags / "tags.jsonl")
    assert reader.handed_on() == {"lines": 0, "whole": 0, "dehydrated": 0}
    small = [path for path in reader.files() if reader._from_small(path)]
    held = sum(reader._small().entries(path) for path in small)
    assert len(small) == done["done"] and 0 < held < 300
    assert sum(1 for _ in reader.entries()) == 300
    assert reader.handed_on() == {"lines": 0, "whole": held, "dehydrated": 0}
    assert sum(1 for _ in reader.dehydrated_entries()) == 300
    assert reader.handed_on() == {"lines": 0, "whole": held, "dehydrated": held}
    assert sum(1 for path in small for _ in reader._lines_of(path)) == held
    assert reader.handed_on() == {"lines": held, "whole": held, "dehydrated": held}
