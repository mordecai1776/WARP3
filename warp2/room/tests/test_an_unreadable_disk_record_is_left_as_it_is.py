# WARP3/warp2/room/tests/test_an_unreadable_disk_record_is_left_as_it_is.py
# Pathway: WARP3/warp2/room/tests/test_an_unreadable_disk_record_is_left_as_it_is.py
# Used by: pytest; CHECK_FIXES.bat.
# Description: an unreadable disk_taken.json is left as it is and said, never read as empty and written over.
# Uses: warp2/room/disk.py (DiskTaken, DiskWatch), warp2/record/kept_file.py (UnreadableKept).
# User intention (BUILD_LOG 2871): disk_taken.json (BUILD_LOG 2868) is read and written through warp2/record/kept_file.py,
#   as design/tests/test_no_new_faults.py asks of every kept JSON file. The old code read an unreadable record as
#   empty and then wrote over it, losing every step's measure; now it is left exactly as it is, said, and the run
#   being watched still ends as it would have.
import pytest

from warp2.record.kept_file import UnreadableKept
from warp2.room.disk import DiskTaken, DiskWatch


def test_an_unreadable_record_is_said_not_read_as_empty(tmp_path):
    """Intention: a torn record raises UnreadableKept instead of passing for 'nothing measured'."""
    record = tmp_path / "room" / "disk_taken.json"
    record.parent.mkdir(parents=True)
    record.write_text("{torn", encoding="utf-8")
    with pytest.raises(UnreadableKept):
        DiskTaken(tmp_path).read()


def test_a_watched_run_leaves_an_unreadable_record_as_it_is(tmp_path):
    """Intention: the watch ends quietly and the torn record is not written over."""
    record = tmp_path / "room" / "disk_taken.json"
    record.parent.mkdir(parents=True)
    record.write_text("{torn", encoding="utf-8")
    looks = iter([100, 90, 80, 80, 80, 80])
    with DiskWatch(tmp_path, "some_step", look=lambda: next(looks, 80), every=0.01):
        pass
    assert record.read_text(encoding="utf-8") == "{torn"


def test_a_measure_is_kept_whole_and_read_back(tmp_path):
    """Intention: with no record yet, a watched run's take is kept and read back."""
    looks = iter([100, 60])
    with DiskWatch(tmp_path, "some_step", look=lambda: next(looks, 60), every=0.01):
        pass
    assert DiskTaken(tmp_path).took("some_step") == 40
