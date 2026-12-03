# WARP3/projects/behemoth_eye/eye/tests/test_a_pair_read_back_is_not_written_again.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_pair_read_back_is_not_written_again.py
#  Used by   : CHECK_FIXES.bat (BUILD_LOG 2421).
#  Uses      : eye/pair_baseline.py; eye/keeping.py and eye/eye.py (Eye) with torch, for the save itself.
#  Description:
#    A pair read back and not changed is not written again by the next save; a pair that learned after it was read
#    is. On the old keeping.py every read-back pair began with no record, so the first test fails there (the
#    unchanged pair was written again) and passes now. The fingerprint made from what was kept is the same one
#    keeping._fingerprint makes of the pair once restored.
#  User intention (Andrew, 2026-11-11 21:31: "It works in chunks of time and not in the moment ... even if we need
#    to breake things into smaller parts"; 2026-11-23 22:03: "all should be saved so none are lost").
# ============================================================================
"""A read-back pair that did not change is not written again; one that learned is."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))


def _kept(batches=3, revision=1, aside=2):
    """Intention: what a kept two-network pair looks like, as far as its fingerprint reads it."""
    return {"name": "concept:a", "classes": ["is", "is not"], "seen": 7, "set_aside": [0] * aside,
            "normal": {"batches": batches, "checkpoint_revision": revision},
            "inverse": {"batches": batches + 1, "checkpoint_revision": 0}}


def test_the_kept_fingerprint_reads_what_was_kept():
    """Intention: every part the live fingerprint reads is read from the kept pair, in the same order."""
    from behemoth_eye.eye.pair_baseline import kept_fingerprint
    assert kept_fingerprint(_kept()) == (3, 4, 7, ("is", "is not"), 2, 1, 0)
    assert kept_fingerprint({"not": "a pair"}) is None


def test_a_read_back_is_recorded_as_written():
    """Intention: the Eye's record takes the kept fingerprint; a kept thing that is not a pair leaves it alone."""
    from behemoth_eye.eye.pair_baseline import note_read_back

    class Eye:
        """Intention: only the record a save reads."""
        written = {"a": None, "b": "kept as it was"}
    eye = Eye()
    note_read_back(eye, "a", _kept())
    note_read_back(eye, "b", {"not": "a pair"})
    assert eye.written["a"] == (3, 4, 7, ("is", "is not"), 2, 1, 0)
    assert eye.written["b"] == "kept as it was"


def _saved_and_read_back():
    """Intention: an Eye whose pair "a" was made, saved, and read back from its kept form in a fresh load."""
    from behemoth_eye.eye import Eye, keeping
    home = Path(tempfile.mkdtemp()) / "eye"
    home.mkdir()
    eye = Eye(slots=4, device="cpu")
    eye.concepts.add_synthetic("a", "a test")
    eye.concepts.pairs["a"].pair
    keeping.save(eye, home / "eye.pt")
    again = keeping.load(home / "eye.pt", "cpu")
    pair = again.concepts.pairs["a"].pair
    return keeping, again, home, pair


def _pairs_written(keeping, eye, home) -> list:
    """Intention: which pairs a save of this Eye writes, counted at the one place a pair is kept."""
    written, old = [], keeping.keep_beside_only

    def counting(target, value):
        """Intention: each concept pair kept is named (the master and activation layers are not pairs), then kept
        as before."""
        if Path(target).name not in keeping.APART.values():
            written.append(Path(target).name)
        return old(target, value)
    keeping.keep_beside_only = counting
    try:
        keeping.save(eye, home / "eye.pt")
    finally:
        keeping.keep_beside_only = old
    return written


def test_a_pair_read_back_and_unchanged_is_not_written_again():
    """Intention: reading a pair is not changing it - the save leaves its kept form as it is."""
    keeping, eye, home, pair = _saved_and_read_back()
    assert eye.written["a"] == keeping._fingerprint(pair)
    assert _pairs_written(keeping, eye, home) == []


def test_a_pair_that_learned_after_it_was_read_is_written():
    """Intention: nothing learned is lost - a read-back pair that changed is written by the next save."""
    keeping, eye, home, pair = _saved_and_read_back()
    pair.normal.batches += 1
    assert _pairs_written(keeping, eye, home) == [keeping.pair_file("a")]
