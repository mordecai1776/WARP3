# WARP3/projects/behemoth_eye/eye/tests/test_a_release_says_what_it_gave_back.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_release_says_what_it_gave_back.py
#  Used by   : pytest (or the plain runner).
#  Uses      : projects/behemoth_eye/eye/keeping.py (make_room, ROOM); torch.
#  Description:
#    When make_room lets a pair go, ROOM says whether that gave memory back:
#    no_drop counts releases after which what is held did not fall, freed_kb
#    adds up what the others gave back. A stand-in measure plays the machine.
#  User intention (Andrew): the Eye grows to many concepts; only what is used
#    is loaded. 2026-10-16 standing grant: get everything in working order
#    (build log 322: a picture child rose 17.5 -> 20.2 GB private while 1,136
#    pairs were let go — did letting go give anything back?).
# ============================================================================
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye import keeping  # noqa: E402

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


def _loaded(eye):
    """Intention: every pair read back into memory, oldest first."""
    for concept in eye.concepts.pairs.values():
        concept.pair
    return eye


def test_a_release_that_gives_nothing_back_is_counted():
    """Intention: a measure that never falls — the release is counted as no_drop and make_room stops."""
    eye, folder = _saved_eye()
    _loaded(eye)
    before = dict(keeping.ROOM)
    gone = keeping.make_room(eye, folder, "cpu", measure=lambda device: (10 * MB, 5 * MB))
    assert len(gone) == 1
    assert keeping.ROOM["no_drop"] == before["no_drop"] + 1
    assert keeping.ROOM["freed_kb"] == before["freed_kb"]


def test_what_a_release_gives_back_is_added_up():
    """Intention: each release lowers what is held by 3 MB until within size — freed_kb adds the drops, no_drop stays."""
    eye, folder = _saved_eye()
    _loaded(eye)
    held = [12 * MB]

    def measure(device):
        """Intention: a stand-in machine that falls 3 MB for every pair let go."""
        return held[0], 7 * MB

    def falling(device):
        """Intention: read after each release — the machine has given 3 MB back."""
        if keeping.ROOM["let_go"] > start:
            held[0] = 12 * MB - 3 * MB * (keeping.ROOM["let_go"] - start)
        return measure(device)

    before = dict(keeping.ROOM)
    start = before["let_go"]
    gone = keeping.make_room(eye, folder, "cpu", measure=falling)
    assert len(gone) == 2
    assert keeping.ROOM["freed_kb"] == before["freed_kb"] + 6 * 1024
    assert keeping.ROOM["no_drop"] == before["no_drop"]
