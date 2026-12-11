# WARP3/warp2/tags/dehydrated/tests/test_a_live_form_follows_pages_put_down_beside_it.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/tests/test_a_live_form_follows_pages_put_down_beside_it.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/tags/dehydrated/live_small.py (LiveSmall, home_of, AT), warp2/tags/lane.py (TagLane),
#              warp2/tags/dehydrated/whole_lane.py (WholeLane - the upkeep that puts closed pages down),
#              warp2/record/journal.py (ROTATE_AFTER_BYTES).
#  Description:
#    Seen on the live warp 2026-12-08 (BUILD_LOG 2814): the runner's live form was begun while a closed segment
#    still waited for its page, so it marked the book too early; when the page was put down - and later when a
#    child closed the segment - the runner went on writing a page that no longer followed, and every reader that
#    opened the form set it aside (17 times that day). A form must notice the closed pages moving under it, write
#    nothing stale, and start again on the book as it stands.
#  User intention (Andrew, 2026-11-28 14:43): "Everything in the kg should be dehydrated nothing should be able to
#    go into it unless it is dehydrated". BUILD_LOG 2399, 2814.
# ============================================================================
"""A live form follows the closed pages put down beside it, and waits while one is still to come."""
from __future__ import annotations

from warp2.record import journal
from warp2.tags.dehydrated.live_small import LiveSmall, home_of
from warp2.tags.dehydrated.whole_lane import WholeLane
from warp2.tags.lane import TagLane


def _fact(number: int) -> dict:
    """Intention: one fact to write, as the warp's own facts are shaped."""
    return {"fact": "assert", "row": {"subject": f"part_{number % 7}", "relation": "", "object": "",
                                      "attr": "status", "value": f"built {number % 3}", "confidence": 900,
                                      "valid_from": "2026-11-10T04:53:11.121221+00:00", "run": "web",
                                      "stamp": "6cfebf804e787d7f", "proof": 4}}


def _lane(path, every: int = 1) -> TagLane:
    """Intention: a lane on the shared file, with its own small form - as one process of the warp holds."""
    lane = TagLane(path)
    lane._live_small, lane._live_small_off = LiveSmall(lane.path.parent, every=every), False
    return lane


def _first_close(tmp_path, monkeypatch) -> tuple:
    """Intention: one segment closed and its page put down by the upkeep, so the book has a page to follow."""
    monkeypatch.setattr(journal, "ROTATE_AFTER_BYTES", 2400)
    path = tmp_path / "state" / "store" / "tags" / "tags.jsonl"
    lane, number = _lane(path), 0
    while not list((path.parent / "archive").glob("tags-*.jsonl")) and number < 400:
        lane.append(_fact(number))
        number += 1
    WholeLane(path.parent, say=lambda text: None, form=2).run()
    return path, number


def _not_followed(path) -> list:
    """Intention: every form a reader had to set aside because its page did not follow."""
    return list((home_of(path.parent) / "not_followed").glob("*"))


# Intention: a form begun while a page is waiting writes nothing until the page is down.
def test_a_form_begun_while_a_page_is_waiting_writes_nothing_until_the_page_is_down(tmp_path, monkeypatch):
    path, number = _first_close(tmp_path, monkeypatch)
    other = _lane(path)                                                       # another process closes the next one
    while len(list((path.parent / "archive").glob("tags-*.jsonl"))) < 2 and number < 800:
        other.append(_fact(number))
        number += 1
    monkeypatch.setattr(journal, "ROTATE_AFTER_BYTES", 10 ** 9)                # no more closes from here on
    runner = _lane(path)                                                      # opened while page two still waits
    for step in range(3):
        runner.append(_fact(number + step))
    assert runner.live_small().writer is None                                 # it waits, writing nothing
    WholeLane(path.parent, say=lambda text: None, form=2).run()               # the upkeep puts page two down
    for step in range(3, 8):
        runner.append(_fact(number + step))
    small = runner.live_small()
    assert small.writer is not None and small.pages == 2                      # caught up, without reading again
    small.keep()
    fresh = LiveSmall(path.parent, every=1)                                   # a reader in another process
    fresh.add(b'{"fact": "assert", "seq": 0, "ts": "2026-11-10T04:53:11.121221+00:00"}\n')
    assert not _not_followed(path)                                            # the page follows: nothing set aside


# Intention: a form whose pages move under it starts again and reads back.
def test_a_form_whose_pages_move_under_it_starts_again_and_reads_back(tmp_path, monkeypatch):
    path, number = _first_close(tmp_path, monkeypatch)
    runner = _lane(path)
    for step in range(3):
        runner.append(_fact(number + step))                                   # the runner's form, on one page
    number += 3
    other = _lane(path)                                                       # a child closes the segment
    while len(list((path.parent / "archive").glob("tags-*.jsonl"))) < 2 and number < 800:
        other.append(_fact(number))
        number += 1
    monkeypatch.setattr(journal, "ROTATE_AFTER_BYTES", 10 ** 9)                # no more closes from here on
    WholeLane(path.parent, say=lambda text: None, form=2).run()               # and the upkeep pages it
    for step in range(6):
        runner.append(_fact(number + step))
    small = runner.live_small()
    assert small.pages == 2 and small.writer is not None
    held = small.keep()
    assert held["from_line"] + held["lines"] == sum(1 for _line in path.open("rb"))
    assert small.reads_back(path)["same"]                                     # its lines are the file's own
    fresh = LiveSmall(path.parent, every=1)
    fresh.add(b'{"fact": "assert", "seq": 0, "ts": "2026-11-10T04:53:11.121221+00:00"}\n')
    assert not _not_followed(path)


def test_a_segment_this_process_closes_is_carried_and_the_next_form_covers_its_whole_segment(tmp_path, monkeypatch):
    """Intention: the form's whole point (BUILD_LOG 2402) - the upkeep takes the closed segment from the form
    written while it was open, and the next segment's form, begun on top of it, still follows once it is paged."""
    path, number = _first_close(tmp_path, monkeypatch)
    lane = _lane(path)
    while len(list((path.parent / "archive").glob("tags-*.jsonl"))) < 2 and number < 800:
        lane.append(_fact(number))                                            # this process closes segment two
        number += 1
    monkeypatch.setattr(journal, "ROTATE_AFTER_BYTES", 10 ** 9)
    small = lane.live_small()
    assert small.writer is not None and small.from_line == 0 and small.carried  # carried, next form begun
    WholeLane(path.parent, say=lambda text: None, form=2).run()
    record = WholeLane(path.parent, say=lambda text: None, form=2).record()
    for step in range(4):
        lane.append(_fact(number + step))
    assert not small.carried and small.from_line == 0                         # its page was the carried one
    held = small.keep()
    assert held["lines"] == sum(1 for _line in path.open("rb"))
    assert small.covers_whole_segment() and small.reads_back(path)["same"]
    fresh = LiveSmall(path.parent, every=1)
    fresh.add(b'{"fact": "assert", "seq": 0, "ts": "2026-11-10T04:53:11.121221+00:00"}\n')
    assert not _not_followed(path)
    assert any(entry.get("from_live") for entry in record.values())            # taken from the live form
