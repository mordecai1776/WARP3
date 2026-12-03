# WARP3/projects/behemoth_eye/eye/tests/test_room_making_is_counted.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_room_making_is_counted.py
#  Used by   : pytest (or the plain runner).
#  Uses      : projects/behemoth_eye/eye/keeping.py (ROOM, make_room, the
#              deferred load); torch.
#  Description:
#    Every pair the room-making lets go, every pair written on the way out
#    because it learned, and every pair read back from its file is counted in
#    keeping.ROOM, so a picture child's size line can carry the counts. A
#    stand-in machine counts pairs in place of bytes.
#  User intention (Andrew, 2026-10-16 standing grant: get everything in
#    working order). Muse, muse-31: "worth logging evictions per hour next to
#    crash times, so the pattern is already in the record when the next crash
#    lands" (build log 321).
# ============================================================================
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye import keeping  # noqa: E402


def _saved_eye(names="abcd"):
    """Intention: an Eye saved and read back on the processor, so every pair waits on disk."""
    home = Path(tempfile.mkdtemp()) / "eye"
    home.mkdir()
    eye = Eye(slots=4, device="cpu")
    for n in names:
        eye.concepts.add_synthetic(n, "a test")
    keeping.save(eye, home / "eye.pt")
    return keeping.load(home / "eye.pt", "cpu"), home / keeping.PAIRS


def _machine_of(eye, size):
    """Intention: a stand-in machine — what the process holds is how many pairs are in memory; its size is `size`."""
    return lambda device: (sum(c.peek_pair() is not None for c in eye.concepts.pairs.values()), size)


def test_letting_go_writing_and_reading_back_are_counted():
    """Intention: a pair let go is counted once, written once (it had no file yet), and read back once when next used."""
    eye, folder = _saved_eye()
    pairs = eye.concepts.pairs
    before = dict(keeping.ROOM)
    old = keeping.machine
    keeping.machine = _machine_of(eye, 2)
    try:
        pairs["a"].pair, pairs["b"].pair, pairs["c"].pair
        gone = keeping.make_room(eye, folder, "cpu")
    finally:
        keeping.machine = old
    assert gone == ["a"]
    assert keeping.ROOM["let_go"] - before["let_go"] == 1
    assert keeping.ROOM["written_on_leaving"] - before["written_on_leaving"] == 1
    pairs["a"].pair
    assert keeping.ROOM["read_back"] - before["read_back"] == 1


def test_a_pair_that_did_not_learn_is_not_counted_as_written():
    """Intention: a pair read back and let go again without learning is not written again, so the written count does not move."""
    eye, folder = _saved_eye("ab")
    eye.concepts.pairs["a"].pair
    keeping.release(eye, folder, "a", "cpu")
    eye.concepts.pairs["a"].pair
    before = dict(keeping.ROOM)
    keeping.release(eye, folder, "a", "cpu")
    assert keeping.ROOM["written_on_leaving"] == before["written_on_leaving"]
    assert keeping.ROOM["read_back"] >= 1
