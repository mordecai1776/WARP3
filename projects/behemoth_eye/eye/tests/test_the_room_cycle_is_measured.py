# WARP3/projects/behemoth_eye/eye/tests/test_the_room_cycle_is_measured.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_room_cycle_is_measured.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : behemoth_eye.eye (Eye, keeping, save_phases).
#  User intention: measure and store only; never supply training input or direction.
#  Description:
#    BUILD_LOG 2968 (Muse 3803): the pairs' coming and going is measured -
#    a pair let go and read back counts as a read again, distinct pairs read
#    back are counted, the pairs in memory when room was made are kept, and
#    all three ride the save line. Fails on the old code (no room_cycle, no
#    such counts); passes now.
# ============================================================================
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye import keeping  # noqa: E402
from behemoth_eye.eye.save_phases import ReadsSinceSave  # noqa: E402

MB = 1024 * 1024


def _saved_eye(names="abcd"):
    """Intention: an Eye saved and read back on the processor, so every pair waits on disk."""
    home = Path(tempfile.mkdtemp()) / "eye"
    home.mkdir()
    eye = Eye(slots=4, device="cpu")
    for n in names:
        eye.concepts.add_synthetic(n, "a test")
    keeping.save(eye, home / "eye.pt")
    return keeping.load(home / "eye.pt", "cpu"), home / keeping.PAIRS


def test_a_pair_let_go_and_read_back_counts_as_read_again():
    """Intention: reading the same pair back after it was let go is counted apart from a first read."""
    eye, folder = _saved_eye()
    for name in "ab":
        eye.concepts.pairs[name].pair
        keeping.release(eye, folder, name, "cpu")  # Intention: each now kept in its small form, waiting to be read.
    before = dict(keeping.ROOM)
    eye.concepts.pairs["a"].pair
    eye.concepts.pairs["b"].pair
    keeping.release(eye, folder, "a", "cpu")
    eye.concepts.pairs["a"].pair
    assert keeping.ROOM["read_back"] == before["read_back"] + 3
    assert keeping.ROOM["read_again"] == before.get("read_again", 0) + 3
    assert {"a", "b"} <= keeping.CYCLE.read
    assert keeping.ROOM["distinct_read_back"] == len(keeping.CYCLE.read)


def test_pairs_in_memory_when_room_was_made_are_kept():
    """Intention: make_room notes how many pairs were in memory when it had to let one go."""
    eye, folder = _saved_eye()
    for concept in eye.concepts.pairs.values():
        concept.pair
    resident = sum(1 for c in eye.concepts.pairs.values() if c.peek_pair() is not None)
    keeping.make_room(eye, folder, "cpu", measure=lambda device: (10 * MB, 5 * MB))
    assert keeping.ROOM["resident_when_full"] == resident


def test_the_save_line_carries_the_cycle():
    """Intention: reads again count since the last save; distinct pairs and pairs in memory are carried as they stand."""
    reads = ReadsSinceSave()
    room = {"read_back": 10, "read_from_book": 10, "read_again": 4, "distinct_read_back": 6, "resident_when_full": 3}
    line = reads.take(room, 0)
    assert line["read_again"] == 4 and line["distinct_read_back"] == 6 and line["resident_when_full"] == 3
    room.update(read_again=9, distinct_read_back=7)
    line = reads.take(room, 0)
    assert line["read_again"] == 5 and line["distinct_read_back"] == 7
