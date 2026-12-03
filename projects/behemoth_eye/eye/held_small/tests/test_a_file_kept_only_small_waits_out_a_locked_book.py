# WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_file_kept_only_small_waits_out_a_locked_book.py
# Used by: pytest; CHECK_FIXES.bat.
# Uses: held_small.door (PairDoor, ONLY_SMALL_LOCK_PAUSE); sqlite3, pathlib.
# Intention (BUILD_LOG 2396): eye.pt is kept only small. On 2026-11-29 00:56Z learn_true_image held the book's lock
#   263 s, past its 60 s wait; the read of eye.pt gave up ("database is locked"), the Eye then tried the file, which
#   is not there, and feed_concept_datasets broke "No such file". A file kept only small waits the lock out; a file
#   still on disk is read from the file at once, as before.
import sqlite3

from projects.behemoth_eye.eye.held_small import door as door_module
from projects.behemoth_eye.eye.held_small.door import PairDoor


class LockedTwice:
    """Intention: a small form whose book is locked by another process for the first two reads."""

    def __init__(self):
        self.tries = 0

    def back(self, handle):
        self.tries += 1
        if self.tries <= 2:
            raise sqlite3.OperationalError("database is locked")
        return {"eye": "whole"}


def door_with(tmp_path, form):
    """Intention: a door whose small form for eye.pt is on disk, reading through `form`."""
    door = PairDoor(tmp_path / "pairs")
    door.small.mkdir(parents=True)
    (door.small / "eye.tags").write_bytes(b"\0" * door_module.STAMP.size + b"rest")
    door.form = form
    return door


def test_a_file_kept_only_small_is_read_once_the_lock_is_let_go(tmp_path, monkeypatch):
    """Intention: no eye.pt on disk; the book is locked twice, then free - the read waits and returns the Eye."""
    monkeypatch.setattr(door_module, "ONLY_SMALL_LOCK_PAUSE", 0.01, raising=False)
    form = LockedTwice()
    door = door_with(tmp_path, form)
    assert door.read(tmp_path / "eye.pt") == {"eye": "whole"}
    assert form.tries == 3


def test_a_file_still_on_disk_is_read_from_the_file_at_once(tmp_path, monkeypatch):
    """Intention: when the file is on disk the locked small form is not waited for - the file is the fallback."""
    monkeypatch.setattr(door_module, "ONLY_SMALL_LOCK_PAUSE", 0.01, raising=False)
    target = tmp_path / "eye.pt"
    target.write_bytes(b"file")
    form = LockedTwice()
    door = door_with(tmp_path, form)
    (door.small / "eye.tags").write_bytes(door_module.stamp_of(target) + b"rest")
    assert door.read(target) is None
    assert form.tries == 1


def test_the_wait_ends(tmp_path, monkeypatch):
    """Intention: a lock never let go still ends the wait - the read gives up after ONLY_SMALL_LOCK_WAIT."""
    monkeypatch.setattr(door_module, "ONLY_SMALL_LOCK_PAUSE", 0.01, raising=False)
    monkeypatch.setattr(door_module, "ONLY_SMALL_LOCK_WAIT", 0.05, raising=False)

    class AlwaysLocked:
        def back(self, handle):
            raise sqlite3.OperationalError("database is locked")

    door = door_with(tmp_path, AlwaysLocked())
    assert door.read(tmp_path / "eye.pt") is None
