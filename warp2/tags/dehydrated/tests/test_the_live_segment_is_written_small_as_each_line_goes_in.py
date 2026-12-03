# WARP3/warp2/tags/dehydrated/tests/test_the_live_segment_is_written_small_as_each_line_goes_in.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/tests/test_the_live_segment_is_written_small_as_each_line_goes_in.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/tags/dehydrated/live_small.py (LiveSmall, home_of, AT, BYTES), warp2/tags/lane.py (TagLane),
#              warp2/record/journal.py (ROTATE_AFTER_BYTES), warp2/tags/dehydrated/segment_writer.py (resume).
#  Description:
#    Every line the KG's lane writes is also written small as it goes in, and the small bytes read back as the very
#    lines. What is held is on disk every so often and whenever the lane syncs, so a stop loses only the lines
#    since the last keeping; a new reader of the same folder goes on from there instead of writing the segment
#    again from its first line. When the segment closes, what was held is set aside and the next segment starts
#    from nothing. Keeping the small form never holds the lane up: a failure in it is said once, the fact is still
#    written, and the lane goes on without it.
#  User intention (Andrew, 2026-11-28 14:43): "Everything in the kg should be dehydrated nothing should be able to
#    go into it unless it is dehydrated". 21:59: "Then build it". BUILD_LOG 2399.
# ============================================================================
"""The live segment written small a line at a time: read back, carried on, set aside at close, never in the way."""
from __future__ import annotations

import json

from warp2.record import journal
from warp2.record.kept_file import read_kept
from warp2.tags.dehydrated import live_small as module
from warp2.tags.dehydrated.live_small import AT, BYTES, LiveSmall, home_of
from warp2.tags.lane import TagLane


def _fact(number: int) -> dict:
    """Intention: one fact to write, as the warp's own facts are shaped."""
    return {"fact": "assert", "row": {"subject": f"part_{number % 7}", "relation": "", "object": "",
                                      "attr": "status", "value": f"built {number % 3}", "confidence": 900,
                                      "valid_from": "2026-11-10T04:53:11.121221+00:00", "run": "web",
                                      "stamp": "6cfebf804e787d7f", "proof": 4}}


def _lane(tmp_path, every: int = 4) -> tuple:
    """Intention: a lane in its own folder, whose small form keeps what it has every `every` lines."""
    lane = TagLane(tmp_path / "state" / "store" / "tags" / "tags.jsonl")
    lane._live_small = LiveSmall(lane.path.parent, every=every)
    return lane, lane.path


def test_every_line_is_written_small_as_it_goes_in_and_reads_back(tmp_path):
    lane, path = _lane(tmp_path)
    for number in range(12):
        lane.append(_fact(number))
    small = lane.live_small()
    held = small.keep()
    assert held["lines"] == 12 and held["bytes"] > 0
    assert small.reads_back(path) == {"lines": 12, "from_line": 0, "same": True, "first_difference": None}
    assert small.covers_whole_segment()                                      # it began with the segment
    # Intention: the small form is far smaller than the lines it stands for - that is the whole point of it.
    assert held["bytes"] + held["page_bytes"] < path.stat().st_size
    assert read_kept(home_of(path.parent) / AT, dict)["lines"] == 12


def test_what_is_held_goes_down_every_so_often_and_at_the_close_of_a_segment(tmp_path):
    # Intention (BUILD_LOG 2416): every `every` lines, and at a close - NOT on every sync of the lane, which cost
    # the lane disk syncs of its own (test_kg_batch_write measured 5 where a batch is meant to cost 3).
    lane, path = _lane(tmp_path, every=4)
    for number in range(4):
        lane.append(_fact(number))
    assert read_kept(home_of(path.parent) / AT, dict)["lines"] == 4          # every four lines
    lane.append(_fact(99))
    assert read_kept(home_of(path.parent) / AT, dict)["lines"] == 4          # the fifth is not down yet
    lane._unsynced = True
    lane.sync_now()
    assert read_kept(home_of(path.parent) / AT, dict)["lines"] == 4          # a sync of the lane does not pay for it
    small = lane.live_small()
    small.closed("tags-0007.jsonl")                                          # the segment closes
    held = read_kept(home_of(path.parent) / "closed" / "tags-0007" / AT, dict)
    assert held["lines"] == 5 and held["from_line"] == 0                     # what is set aside holds every line


def test_another_reader_goes_on_from_what_is_held_instead_of_starting_again(tmp_path):
    lane, path = _lane(tmp_path)
    for number in range(8):
        lane.append(_fact(number))
    lane.live_small().keep()
    was = (home_of(path.parent) / BYTES).read_bytes()
    again = LiveSmall(path.parent, every=1)                                  # a fresh reader of the same folder
    again.add(b'{"fact": "assert", "seq": 0, "ts": "2026-11-10T04:53:11.121221+00:00"}\n')
    held = again.holds()
    assert held["lines"] == 9                                               # eight carried, one more
    assert (home_of(path.parent) / BYTES).read_bytes().startswith(was)       # the bytes already there are kept


def test_a_segment_that_closes_is_set_aside_and_the_next_starts_from_nothing(tmp_path, monkeypatch):
    """Intention: the lane rotates BEFORE it writes the line that crossed the size, so the line that follows a
    close is the first line of the next segment - and what is held is of that segment alone."""
    monkeypatch.setattr(journal, "ROTATE_AFTER_BYTES", 900)
    lane, path = _lane(tmp_path, every=1)
    number, before_close = 0, 0
    while not list((path.parent / "archive").glob("tags-*.jsonl")) and number < 200:
        before_close = read_kept(home_of(path.parent) / AT, dict).get("lines", 0)
        lane.append(_fact(number))
        number += 1
    assert list((path.parent / "archive").glob("tags-*.jsonl")) and before_close >= 1   # it closed with lines held
    lane.append(_fact(number))
    held = read_kept(home_of(path.parent) / AT, dict)
    live_lines = sum(1 for _line in path.open("rb"))
    assert "closed" not in held and held["lines"] == live_lines < before_close + live_lines
    assert lane.live_small().reads_back(path) == {"lines": live_lines, "from_line": 0, "same": True,
                                                 "first_difference": None}


def test_keeping_the_small_form_never_holds_the_lane_up(tmp_path, monkeypatch):
    lane, path = _lane(tmp_path)

    def broken(self, line, sync=False):
        raise OSError("the small form cannot be written")
    monkeypatch.setattr(module.LiveSmall, "add", broken)
    stored = lane.append(_fact(1))                                           # the fact is still written
    assert stored and path.stat().st_size > 0
    assert lane._live_small_off and lane.live_small() is None                 # and it is left off from then on
    monkeypatch.undo()
    assert lane.append(_fact(2))                                             # the lane goes on either way


def test_a_form_that_began_while_a_segment_was_open_covers_it_from_there_and_proves_itself_from_there(tmp_path):
    """BUILD_LOG 2401: seen on the live lane at 23:04 - the form held 21 lines of a segment of about 66,000, and
    its own proof compared its first line against the FILE's first line and said they differ."""
    import shutil

    lane, path = _lane(tmp_path, every=1)
    for number in range(6):
        lane.append(_fact(number))                                           # written before any small form
    shutil.rmtree(home_of(path.parent))                                       # as a lane that was open before it
    lane._live_small, lane._live_small_off = LiveSmall(path.parent, every=1), False
    for number in range(6, 10):
        lane.append(_fact(number))
    small = lane.live_small()
    held = small.holds()
    assert held["from_line"] == 6 and held["lines"] == 4                      # six were already there
    assert not small.covers_whole_segment()                                   # so it is not the segment's own form
    assert small.reads_back(path) == {"lines": 4, "from_line": 6, "same": True, "first_difference": None}


def test_a_record_that_cannot_say_where_it_begins_starts_again_from_here(tmp_path):
    """BUILD_LOG 2401: the record on the live warp was written before `from_line` was kept; a form that read it
    would have called itself the whole segment's own and been proved against the wrong lines."""
    from warp2.record.kept_file import write_kept
    lane, path = _lane(tmp_path, every=1)
    for number in range(5):
        lane.append(_fact(number))
    held = lane.live_small().holds()
    write_kept(home_of(path.parent) / AT, {key: value for key, value in held.items() if key != "from_line"})
    lane._live_small, lane._live_small_off = LiveSmall(path.parent, every=1), False
    lane.append(_fact(99))
    now = lane.live_small().holds()
    assert now["lines"] == 1 and now["from_line"] == 5                        # started again, and says where
    assert lane.live_small().reads_back(path)["same"] and not lane.live_small().covers_whole_segment()


def test_a_form_whose_segment_has_closed_says_nothing_and_proves_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "ROTATE_AFTER_BYTES", 900)
    lane, path = _lane(tmp_path, every=1)
    number = 0
    while not list((path.parent / "archive").glob("tags-*.jsonl")) and number < 200:
        lane.append(_fact(number))
        number += 1
    lane.live_small().closed()
    assert not lane.live_small().covers_whole_segment()
    assert lane.live_small().reads_back(path) == {"lines": 0, "from_line": 0, "same": True, "first_difference": None}


def _closed_one(tmp_path, monkeypatch) -> tuple:
    """Intention: a lane driven until one segment closes, with the open segment written small all the way - and
    the closed segment's own form set aside under the name it closed as."""
    monkeypatch.setattr(journal, "ROTATE_AFTER_BYTES", 2400)
    lane, path = _lane(tmp_path, every=1)
    number = 0
    while not list((path.parent / "archive").glob("tags-*.jsonl")) and number < 400:
        lane.append(_fact(number))
        number += 1
    closed = sorted((path.parent / "archive").glob("tags-*.jsonl"))[0]
    return lane, path, closed


def test_a_closed_segment_is_set_aside_under_the_name_it_closed_as(tmp_path, monkeypatch):
    """BUILD_LOG 2402."""
    lane, path, closed = _closed_one(tmp_path, monkeypatch)
    held = lane.live_small().for_segment(closed.name)
    assert held and held["from_line"] == 0 and held["lines"] == sum(1 for _line in closed.open("rb"))
    assert held["bytes_path"].is_file() and held["page_path"].is_file()
    assert not lane.live_small().for_segment("tags-9999.jsonl")               # none for a segment with no form


def test_the_upkeep_takes_the_form_written_while_the_segment_was_open(tmp_path, monkeypatch):
    """BUILD_LOG 2402: the step wrote nothing small for 39 hours because reading its book took longer than its
    turn; a segment already written small while it was open costs the reading alone."""
    from warp2.tags.dehydrated.whole_lane import WholeLane
    lane, path, closed = _closed_one(tmp_path, monkeypatch)
    said = []
    whole = WholeLane(path.parent, say=said.append, form=2)
    done = whole.run()
    assert done["done"] == 1 and done["left"] == 0 and not done["stopped"]
    kept = whole.record()[closed.name]
    assert kept["from_live"] is True and kept["entries"] == sum(1 for _line in closed.open("rb"))
    assert any("written while it was open" in line for line in said)
    assert b"".join(whole.read(closed.name)) == closed.read_bytes()            # and it reads back as the segment


def test_a_form_that_does_not_hold_is_passed_over_and_the_segment_is_written_the_ordinary_way(tmp_path, monkeypatch):
    from warp2.tags.dehydrated import live_small as module
    from warp2.tags.dehydrated.whole_lane import WholeLane
    lane, path, closed = _closed_one(tmp_path, monkeypatch)
    held = lane.live_small().for_segment(closed.name)
    bytes_path = held["bytes_path"]
    bytes_path.write_bytes(bytes_path.read_bytes()[:-1] + b"\x7f")            # its bytes no longer hold the lines
    whole = WholeLane(path.parent, say=lambda line: None, form=2)
    done = whole.run()
    assert done["done"] == 1 and not done["stopped"]                           # written the ordinary way
    assert not whole.record()[closed.name].get("from_live")
    assert b"".join(whole.read(closed.name)) == closed.read_bytes()

def test_a_form_carried_on_by_another_reader_still_writes_a_page_that_follows_the_closed_pages(tmp_path):
    # Intention (BUILD_LOG 2406): the page is ONE FILE written again and again, so every page it writes must carry
    # everything added since the CLOSED segments' pages. A reader that carried the form on used to take its mark
    # after reading the page it was about to write over, so what that page held fell out of every page: the next
    # page no longer followed, and the form could not be read back. Measured on the live lane 2026-11-29.
    lane, path = _lane(tmp_path, every=1)
    for number in range(6):
        lane.append(_fact(number))
    for round_ in range(3):                                                  # carried on three times over
        line = b'{"fact": "assert", "seq": %d, "ts": "2026-11-10T04:53:11.1212%02d+00:00"}\n' % (round_, round_)
        with path.open("ab") as handle:                                      # the lane writes the line, then this
            handle.write(line)
        LiveSmall(path.parent, every=1).add(line)
    fresh = LiveSmall(path.parent, every=1)                                  # a reader that knows nothing yet
    held = fresh.holds()
    assert held["lines"] == 9
    assert fresh.reads_back(path) == {"lines": 9, "from_line": 0, "same": True, "first_difference": None}


def test_a_page_that_does_not_follow_is_set_aside_and_the_form_starts_again(tmp_path):
    # Intention (BUILD_LOG 2406): a form that cannot be read is never left to fail for ever, and never thrown away
    # either - it is moved into live/not_followed/<stamp>/ and the form starts from the line coming in now. The
    # segment's own plain lines are untouched, so nothing of the record goes with it.
    lane, path = _lane(tmp_path, every=1)
    for number in range(6):
        lane.append(_fact(number))
    page = home_of(path.parent) / "book.json"
    broken = json.loads(page.read_bytes().decode("utf-8"))
    broken["signatures_from"] = int(broken["signatures_from"]) + 11          # a page that follows nothing
    page.write_bytes(json.dumps(broken, separators=(",", ":")).encode("utf-8"))
    line = b'{"fact": "assert", "seq": 7, "ts": "2026-11-10T04:53:11.121299+00:00"}\n'
    with path.open("ab") as handle:                                          # the lane writes the line, then this
        handle.write(line)
    again = LiveSmall(path.parent, every=1)
    again.add(line)
    held = again.holds()
    aside = sorted((home_of(path.parent) / "not_followed").glob("*/book.json"))
    assert len(aside) == 1 and held["lines"] == 1                            # set aside, and started again here
    assert held["from_line"] == 6                                            # it covers the segment from here on
    assert again.reads_back(path)["same"] is True
