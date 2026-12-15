# WARP3/projects/behemoth_eye/eye/tests/test_the_save_line_carries_its_reads.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_save_line_carries_its_reads.py
#  Used by   : CHECK_FIXES.bat (BUILD_LOG 2422).
#  Uses      : eye/save_phases.py (ReadsSinceSave, SavePhaseLog); stdlib json.
#  Description:
#    Each save's line in save_phases.jsonl carries how many pairs the save
#    wrote and how many pairs were read back (and from the tensor book) since
#    the last save. On the old save_phases.py there is no ReadsSinceSave and
#    add() takes no "reads", so these tests fail there and pass now.
#  User intention (Andrew, 2026-11-11 21:31: "It works in chunks of time and
#    not in the moment ... even if we need to breake things into smaller
#    parts"); Muse 2706: the numbers the 2421 mark compares come from the save
#    record itself.
# ============================================================================
import json

from behemoth_eye.eye.save_phases import ReadsSinceSave, SavePhaseLog


def test_reads_are_counted_since_the_last_save():
    """Intention: the first save counts from zero; the next counts only what was read after the first."""
    reads = ReadsSinceSave()
    room = {"read_back": 40, "read_from_book": 30}
    # BUILD_LOG 2968: the line also carries the room cycle (zero here - nothing let go or read again).
    assert reads.take(room, 12) == {"pairs_written": 12, "read_back": 40, "read_from_book": 30, "read_again": 0,
                                    "distinct_read_back": 0, "resident_when_full": 0,
                                   "read_again_by_kind": {}, "distinct_by_kind": {}}
    room.update(read_back=45, read_from_book=31)
    assert reads.take(room, 2) == {"pairs_written": 2, "read_back": 5, "read_from_book": 1, "read_again": 0,
                                   "distinct_read_back": 0, "resident_when_full": 0,
                                   "read_again_by_kind": {}, "distinct_by_kind": {}}


def test_a_count_that_went_down_starts_again_from_zero():
    """Intention: a ROOM that started over (a fresh count) is never shown as a negative read."""
    reads = ReadsSinceSave()
    reads.take({"read_back": 10}, 0)
    assert reads.take({"read_back": 3}, 0)["read_back"] == 3


def test_the_line_holds_the_reads(tmp_path):
    """Intention: the reads go on the same save line as the part seconds."""
    log = SavePhaseLog(tmp_path)
    assert log.add({"eye_pt": 1.0}, reads={"pairs_written": 7, "read_back": 9, "read_from_book": 8}) == ""
    line = json.loads(log.path.read_text(encoding="utf-8").splitlines()[-1])
    assert line["reads"] == {"pairs_written": 7, "read_back": 9, "read_from_book": 8}
    assert line["total"] == 1.0
