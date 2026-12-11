# WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_file_kept_only_small_waits_out_a_page_still_being_written.py
# Pathway: WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_file_kept_only_small_waits_out_a_page_still_being_written.py
# Used by: pytest; CHECK_FIXES.bat.
# Description: a file kept only small waits out a short read of a page still being written.
# Uses: held_small.door (PairDoor, ONLY_SMALL_LOCK_PAUSE, ONLY_SMALL_LOCK_WAIT, STAMP).
# User intention (BUILD_LOG 2871): eye.pt is kept only small. On 2026-12-11 learn_sounds (02:41Z) and
#   learn_the_dehydrated_form (02:20Z) broke "No such file eye.pt": the read of its small form met a book page another
#   process was still writing ("holds 5256 of the 595555216 bytes"), gave up at once, and the Eye then tried a file
#   that is not there. A file kept only small now waits out a short read (and memory short for the moment) the way
#   it waits out a locked book; any other failure still gives up at once.
from projects.behemoth_eye.eye.held_small import door as door_module
from projects.behemoth_eye.eye.held_small.door import PairDoor


class FailingTwice:
    """Intention: a small form whose first two reads fail with `err`, then read whole."""

    # Intention: keeps what this made-up stand-in is given, for the test to read back.
    def __init__(self, err):
        self.err = err
        self.tries = 0

    # Intention: the made-up stand-in's back, giving the code under test only what this test needs.
    def back(self, handle):
        self.tries += 1
        if self.tries <= 2:
            raise self.err
        return {"eye": "whole"}


def door_with(tmp_path, form):
    """Intention: a door whose small form for eye.pt is on disk (and no eye.pt file), reading through `form`."""
    door = PairDoor(tmp_path / "pairs")
    door.small.mkdir(parents=True)
    (door.small / "eye.tags").write_bytes(b"\0" * door_module.STAMP.size + b"rest")
    door.form = form
    return door


def test_a_page_still_being_written_is_waited_out(tmp_path, monkeypatch):
    """Intention: the short read seen on 2026-12-11 is waited out, and the Eye is read from the book."""
    monkeypatch.setattr(door_module, "ONLY_SMALL_LOCK_PAUSE", 0.01, raising=False)
    form = FailingTwice(OSError("the tensor book's page-d3.bin holds 5256 of the 595555216 bytes kept at 244796280"))
    assert door_with(tmp_path, form).read(tmp_path / "eye.pt") == {"eye": "whole"}
    assert form.tries == 3


def test_memory_short_for_the_moment_is_waited_out(tmp_path, monkeypatch):
    """Intention: a MemoryError (seen on eye.pt in web.log) is waited out too."""
    monkeypatch.setattr(door_module, "ONLY_SMALL_LOCK_PAUSE", 0.01, raising=False)
    form = FailingTwice(MemoryError())
    assert door_with(tmp_path, form).read(tmp_path / "eye.pt") == {"eye": "whole"}
    assert form.tries == 3


def test_any_other_failure_gives_up_at_once(tmp_path, monkeypatch):
    """Intention: a failure waiting cannot mend (a missing module) is not waited on."""
    monkeypatch.setattr(door_module, "ONLY_SMALL_LOCK_PAUSE", 0.01, raising=False)
    form = FailingTwice(ModuleNotFoundError("No module named 'adaptive_layers'"))
    assert door_with(tmp_path, form).read(tmp_path / "eye.pt") is None
    assert form.tries == 1


def test_a_short_read_that_never_ends_still_ends_the_wait(tmp_path, monkeypatch):
    """Intention: a page that never comes whole still ends the wait after ONLY_SMALL_LOCK_WAIT."""
    monkeypatch.setattr(door_module, "ONLY_SMALL_LOCK_PAUSE", 0.01, raising=False)
    monkeypatch.setattr(door_module, "ONLY_SMALL_LOCK_WAIT", 0.05, raising=False)
    form = FailingTwice(OSError("the tensor book's page-d3.bin holds 0 of the 32 bytes kept at 12288"))
    form.tries = -10**9
    assert door_with(tmp_path, form).read(tmp_path / "eye.pt") is None
