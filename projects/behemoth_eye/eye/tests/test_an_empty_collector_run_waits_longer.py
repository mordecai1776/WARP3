# WARP3/projects/behemoth_eye/eye/tests/test_an_empty_collector_run_waits_longer.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_an_empty_collector_run_waits_longer.py
#  Used by   : pytest (or the plain runner).
#  Uses      : projects/behemoth_eye/eye/keeping.py (make_room, ROOM); warp2/work/side/pairs_child.py (eye_room);
#              torch; (stdlib) gc, sys, tempfile, pathlib.
#  Description:
#    A full collection that gave nothing back is followed by skipped chances that double with each empty run in a
#    row (1, 3, 7 ...); a run that gives back brings it back to every time. The pair is still let go each time.
#    The train_pairs child hands the Eye's room counts back on the step's record.
#  User intention (Andrew, 2026-11-08 15:39): "We can't have the program taking up the entire RAM of the device."
#    2026-10-16 standing grant: get everything in working order (BUILD_LOG 2860: 35 of 50 dumps of a 6,000 s
#    train_pairs child sat in the collector).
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


def _loaded_eye(names="abcdefghijklmnop"):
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


def _full_collections(run):
    """Intention: how many full collections start while run() runs."""
    seen = []

    def watch(phase, info):
        """Intention: notes each full collection that starts."""
        if phase == "start" and info.get("generation") == 2:
            seen.append(1)

    gc.callbacks.append(watch)
    try:
        run()
    finally:
        gc.callbacks.remove(watch)
    return len(seen)


def test_empty_collector_runs_wait_one_then_three_chances():
    """Intention: a machine that never falls - runs at chances 1, 3 and 7 of 7; every chance still lets a pair go."""
    eye, folder = _loaded_eye()
    before = dict(keeping.ROOM)
    full = lambda device: (10 * MB, 5 * MB)
    gone = []
    runs = _full_collections(lambda: [gone.extend(keeping.make_room(eye, folder, "cpu", measure=full))
                                      for _ in range(7)])
    assert len(gone) == 7
    assert runs == 3
    assert keeping.ROOM["collected"] == before["collected"] + 3
    assert keeping.ROOM.get("collect_skipped", 0) == before.get("collect_skipped", 0) + 4
    assert keeping.ROOM["no_drop"] == before["no_drop"] + 7


def test_a_run_that_gives_back_brings_the_collector_back_every_time():
    """Intention: after an empty run the next chance is skipped; a run that gives back ends the waiting."""
    eye, folder = _loaded_eye()
    keeping.make_room(eye, folder, "cpu", measure=lambda device: (10 * MB, 5 * MB))
    assert eye.collector_wait == 1
    keeping._note_collector(eye, True)
    assert eye.collector_wait == 0 and eye.collector_empty == 0
    assert keeping._collector_due(eye)


def test_the_wait_never_passes_its_most():
    """Intention: many empty runs in a row wait at most COLLECTOR_SKIP_MOST chances."""
    eye, _ = _loaded_eye("ab")
    for _ in range(20):
        keeping._note_collector(eye, False)
    assert eye.collector_wait == keeping.COLLECTOR_SKIP_MOST


def test_the_pairs_child_hands_back_the_eye_room_counts():
    """Intention: eye_room reads the loaded keeping module's ROOM, so the step's record carries collected and skips."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
    from warp2.work.side.pairs_child import eye_room
    said = eye_room()
    assert "collected" in said and "let_go" in said
