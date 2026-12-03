# WARP3/projects/behemoth_eye/eye/tests/test_a_release_runs_the_collector_before_giving_up.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_release_runs_the_collector_before_giving_up.py
#  Used by   : pytest (or the plain runner).
#  Uses      : projects/behemoth_eye/eye/keeping.py (make_room, ROOM); torch;
#              (stdlib) gc, sys, tempfile, pathlib.
#  Description:
#    When letting a pair go gives nothing back, make_room runs the garbage
#    collector once and measures again before it gives up; the run, its time
#    and what it gave back are counted in ROOM. A stand-in measure plays the
#    machine.
#  User intention (Andrew): the Eye grows to many concepts; only what is used
#    is loaded. 2026-10-16 standing grant: get everything in working order
#    (build log 325: about 7 of 10 releases gave nothing back while a
#    picture child sat at 17 GB private with 0.7 GB of commit left).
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


def test_memory_the_collector_gives_back_lets_room_making_go_on():
    """Intention: what is held falls only once the collector has run — that release is not no_drop and make_room goes on."""
    eye, folder = _loaded_eye()
    before = dict(keeping.ROOM)

    def measure(device):
        """Intention: a machine that gives 3 MB back for each collector run, from 12 MB against 7 MB."""
        runs = keeping.ROOM.get("collected", 0) - before.get("collected", 0)
        return 12 * MB - 3 * MB * runs, 7 * MB

    gone = keeping.make_room(eye, folder, "cpu", measure=measure)
    assert len(gone) == 2
    assert keeping.ROOM["no_drop"] == before["no_drop"]
    assert keeping.ROOM["collected"] == before["collected"] + 2
    assert keeping.ROOM["collected_kb"] == before["collected_kb"] + 6 * 1024


def test_a_release_that_gives_nothing_back_runs_the_collector_once_then_stops():
    """Intention: a measure that never falls — the collector runs once (really), then it is no_drop and make_room stops."""
    eye, folder = _loaded_eye()
    before = dict(keeping.ROOM)
    seen = []

    def watch(phase, info):
        """Intention: notes each full collection that starts."""
        if phase == "start" and info.get("generation") == 2:
            seen.append(1)

    gc.callbacks.append(watch)
    try:
        gone = keeping.make_room(eye, folder, "cpu", measure=lambda device: (10 * MB, 5 * MB))
    finally:
        gc.callbacks.remove(watch)
    assert len(gone) == 1
    assert keeping.ROOM["collected"] == before["collected"] + 1
    assert keeping.ROOM["no_drop"] == before["no_drop"] + 1
    assert keeping.ROOM["collect_ms"] >= before["collect_ms"]
    assert seen
