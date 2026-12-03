# WARP3/projects/behemoth_eye/eye/tests/test_room_making_rests_after_a_pass_gave_nothing.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_room_making_rests_after_a_pass_gave_nothing.py
#  Used by   : pytest (or the plain runner); CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/keeping.py (make_room, ROOM, own_held); torch;
#              (stdlib) gc, sys, tempfile, pathlib.
#  Description:
#    After a make_room pass that gave nothing back, the next pass lets no pair
#    go and runs no collector until this process's own holding has grown by
#    the size of the pair that pass let go; then it tries again.
#  User intention (Andrew): the Eye grows to many concepts; only what is used
#    is loaded. 2026-10-16 standing grant: get everything in working order
#    (2026-11-09: py-spy caught 7 of 10 samples of the live runner in the
#    collector under make_room, one full collection per pair read).
# ============================================================================
from __future__ import annotations

import gc
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye import keeping  # noqa: E402

MB = 1024 * 1024


def _loaded_eye(names="abcd"):
    """Intention: an Eye saved, read back on the processor, and every pair read into memory."""
    home = Path(tempfile.mkdtemp()) / "eye"
    home.mkdir()
    eye = Eye(slots=4, device="cpu")
    for n in names:
        eye.concepts.add_synthetic(n, "a test")
    keeping.save(eye, home / "eye.pt")
    eye = keeping.load(home / "eye.pt", "cpu")
    for concept in eye.concepts.pairs.values():
        concept.pair
    return eye, home / keeping.PAIRS


def _full_collections():
    """Intention: a list that gains one entry for each full collection started while it is watched, and its watcher."""
    seen = []

    def watch(phase, info):
        """Intention: notes each full collection that starts."""
        if phase == "start" and info.get("generation") == 2:
            seen.append(1)
    return seen, watch


def test_a_pass_after_one_that_gave_nothing_lets_nothing_go_and_runs_no_collector():
    """Intention: the machine never falls and this process does not grow - the second pass is spared entirely."""
    eye, folder = _loaded_eye()
    mine = [100 * MB]
    over = lambda device: (10 * MB, 5 * MB)
    first = keeping.make_room(eye, folder, "cpu", measure=over, own=lambda: mine[0])
    assert len(first) == 1
    before = dict(keeping.ROOM)
    seen, watch = _full_collections()
    gc.callbacks.append(watch)
    try:
        second = keeping.make_room(eye, folder, "cpu", measure=over, own=lambda: mine[0])
    finally:
        gc.callbacks.remove(watch)
    assert second == []
    assert not seen
    assert keeping.ROOM["collected"] == before["collected"]
    assert keeping.ROOM["let_go"] == before["let_go"]
    assert keeping.ROOM["skipped_after_nothing"] == before["skipped_after_nothing"] + 1


def test_room_making_is_tried_again_once_this_process_grew_by_a_pair():
    """Intention: once this process holds a pair's size more than when nothing came back, a pair may go again."""
    eye, folder = _loaded_eye()
    mine = [100 * MB]
    over = lambda device: (10 * MB, 5 * MB)
    first = keeping.make_room(eye, folder, "cpu", measure=over, own=lambda: mine[0])
    pair = eye.room_gave_nothing["pair"]   # 2026-11-22: the pair's own tensors, measured before it went
    assert pair > 0
    mine[0] += pair - 1
    assert keeping.make_room(eye, folder, "cpu", measure=over, own=lambda: mine[0]) == []
    mine[0] += 1
    again = keeping.make_room(eye, folder, "cpu", measure=over, own=lambda: mine[0])
    assert len(again) == 1 and again != first


def test_a_pass_that_gave_back_leaves_no_rest():
    """Intention: when releases lower what is held, nothing is remembered and the next pass goes on as before."""
    eye, folder = _loaded_eye()
    held = [12 * MB]
    start = keeping.ROOM["let_go"]

    def falling(device):
        """Intention: a stand-in machine that falls 3 MB for every pair let go, from 12 MB against 7 MB."""
        return 12 * MB - 3 * MB * (keeping.ROOM["let_go"] - start), 7 * MB

    gone = keeping.make_room(eye, folder, "cpu", measure=falling, own=lambda: 100 * MB)
    assert len(gone) == 2
    assert not getattr(eye, "room_gave_nothing", None)


def test_own_held_reads_this_process_off_the_card():
    """Intention: off a card, this process's own holding is a positive number of bytes (or None where it cannot say)."""
    got = keeping.own_held("cpu")
    assert got is None or got > 0
