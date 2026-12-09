# WARP3/warp2/tags/dehydrated/tests/test_a_process_holds_the_lanes_book_once.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/tests/test_a_process_holds_the_lanes_book_once.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/tags/lane.py (TagLane), warp2/tags/dehydrated/whole_lane.py (WholeLane),
#              warp2/tags/dehydrated/live_small.py (lends), warp2/tags/dehydrated/lane_source.py (borrow_from),
#              warp2/record/journal.py (ROTATE_AFTER_BYTES).
#  Description:
#    A process that writes the KG's lane holds the lane's whole book once. The reader of the closed segments
#    borrows the writer's book when that book was read from the same pages, and keeps none of its own; what it
#    reads is the same either way. When the writer's book does not cover the pages, the reader reads its own.
#  User intention (Andrew, 2026-11-09 17:45): "get the ram use down to reasonable levels and get it to be adaptive
#    to what it has access to." Measured 2026-12-04: the runner and the web side each held the book twice.
#    BUILD_LOG 2651.
# ============================================================================
"""The lane's reader borrows the writer's book: one book in a process, the same lines read."""
from __future__ import annotations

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
    """Intention: a lane with closed segments held small against web tags, as the live lane's are."""
    monkeypatch.setattr(journal, "ROTATE_AFTER_BYTES", 20000)
    lane = TagLane(tmp_path / "store" / "tags" / "tags.jsonl")
    lane._live_small_off = True                      # written plain first; the small form is made below
    for number in range(400):  # fault: ok enough facts to close several segments
        lane.append(_fact(number))
    assert WholeLane(lane.path.parent, say=lambda text: None, form=2).run()["stopped"] == ""
    return TagLane(lane.path)


def test_the_reader_borrows_the_writers_book_and_reads_the_same(tmp_path, monkeypatch):
    lane = _lane(tmp_path, monkeypatch)
    alone = list(lane.entries())                     # read before any write: the reader's own book
    tagged = lane._small()._tagged
    assert tagged._book is not None
    lane.append(_fact(9001))                         # the writer opens its book
    assert tagged._book is None                      # BUILD_LOG 2654: let go at once, with no further read
    writer = lane.live_small()
    assert writer.book is not None and writer.pages == len(tagged.record())
    assert tagged._whole_book() is writer.book       # lent
    assert tagged._book is None                      # and the reader's own copy is let go
    assert list(lane.entries())[:len(alone)] == alone
    assert lane.verify()["ok"]


def test_a_book_that_does_not_cover_the_pages_is_not_lent(tmp_path, monkeypatch):
    lane = _lane(tmp_path, monkeypatch)
    lane.append(_fact(9001))
    writer, tagged = lane.live_small(), lane._small()._tagged
    assert writer.lends(tagged.home, writer.pages) is writer.book
    assert writer.lends(tagged.home, writer.pages + 1) is None        # another page was written since it opened
    assert writer.lends(tagged.home.parent, writer.pages) is None     # another folder's pages
    writer.pages += 1                                                 # as if the reader's record were a page ahead
    own = tagged._whole_book()
    assert own is not writer.book and tagged._book is own


def test_after_the_segment_closes_the_writer_goes_on_with_its_book_and_lends_it_while_it_covers_the_pages(
        tmp_path, monkeypatch):
    # Intention (BUILD_LOG 2814, was "nothing is lent until the writer opens again"): at a close the writer now
    # keeps its book (a form that covered its segment is carried in it; one that began mid-segment is dropped
    # from it), so the book still holds the reader's pages and is still lent; once another page is written it is not.
    lane = _lane(tmp_path, monkeypatch)
    alone = list(lane.entries())
    lane.append(_fact(9001))
    writer, tagged = lane.live_small(), lane._small()._tagged
    writer.closed("tags-9999.jsonl")
    # Intention: this form began mid-segment, so it is not carried - it is dropped from the book, which stays,
    # and the writer waits for that segment's page.
    assert writer.book is not None and writer.writer is None and not writer.carried
    assert writer.lends(tagged.home, len(tagged.record())) is writer.book
    assert writer.lends(tagged.home, len(tagged.record()) + 1) is None
    assert list(lane.entries())[:len(alone)] == alone
