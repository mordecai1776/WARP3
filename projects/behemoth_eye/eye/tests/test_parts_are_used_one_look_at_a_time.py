# WARP3/projects/behemoth_eye/eye/tests/test_parts_are_used_one_look_at_a_time.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_parts_are_used_one_look_at_a_time.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : projects/behemoth_eye/eye/keeping.py (put_away_unused, in_use,
#              the deferred load), projects/behemoth_eye/eye/eye.py (Eye.see
#              marks look_began), projects/behemoth_eye/eye/concepts.py (_USE).
#  Description:
#    The Eye uses its parts one look at a time (BUILD_LOG 1154): when a part
#    is read, the parts used before the current look began, that nothing
#    holds, are put away; a part running code still holds stays; the parts
#    of the look going on stay; what a put-away part learned is on its file
#    and comes back with it; before any look nothing is put away this way;
#    and a look marks when it began.
#  User intention (Andrew, 2026-11-03 22:17): "Also the eye should be using all
#    of its parts one at a time to keep down on memory."
# ============================================================================
"""Tests that the Eye keeps only the parts of the look going on, and nothing a running lesson holds is lost."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye import keeping  # noqa: E402
from behemoth_eye.eye.concepts import _USE  # noqa: E402


def _saved_eye(names="abcd"):
    """Intention: an Eye saved and read back on the processor, so every pair waits on disk."""
    home = Path(tempfile.mkdtemp()) / "eye"
    home.mkdir()
    eye = Eye(slots=4, device="cpu")
    for n in names:
        eye.concepts.add_synthetic(n, "a test")
    keeping.save(eye, home / "eye.pt")
    return keeping.load(home / "eye.pt", "cpu"), home / keeping.PAIRS


def _resident(eye) -> set:
    """Intention: the names of the parts in memory now."""
    return {n for n, c in eye.concepts.pairs.items() if c.peek_pair() is not None}


def test_before_any_look_nothing_is_put_away_this_way():
    """Intention: with no look begun, reading parts keeps them (the old rule, make_room, still guards the machine)."""
    eye, _ = _saved_eye()
    pairs = eye.concepts.pairs
    pairs["a"].pair, pairs["b"].pair
    assert _resident(eye) == {"a", "b"}


def test_a_new_look_puts_away_the_last_looks_parts_when_it_reads_its_own():
    """Intention: parts of the last look go when this look reads a part; this look's parts stay together."""
    eye, _ = _saved_eye()
    pairs = eye.concepts.pairs
    pairs["a"].pair, pairs["b"].pair
    eye.look_began = next(_USE)
    pairs["c"].pair
    assert _resident(eye) == {"c"}
    pairs["d"].pair
    pairs["c"].pair
    assert _resident(eye) == {"c", "d"}, "a look going over its own parts again reads none from the disk"


def test_a_part_running_code_holds_stays():
    """Intention: a lesson holding a part (a set taught together) keeps it, however old its use."""
    eye, _ = _saved_eye()
    pairs = eye.concepts.pairs
    held = pairs["a"].pair
    pairs["b"].pair
    eye.look_began = next(_USE)
    pairs["c"].pair
    assert _resident(eye) == {"a", "c"}
    del held
    pairs["d"].pair
    assert "a" not in _resident(eye)


def test_what_a_put_away_part_learned_comes_back_with_it():
    """Intention: a part that learned is written as it leaves and read back the same."""
    eye, _ = _saved_eye()
    pairs = eye.concepts.pairs
    pair = pairs["a"].pair
    pair.normal.batches += 7
    before = keeping._fingerprint(pair)
    del pair
    eye.look_began = next(_USE)
    pairs["b"].pair
    assert pairs["a"].peek_pair() is None
    assert keeping._fingerprint(pairs["a"].pair) == before


def test_a_look_marks_when_it_began():
    """Intention: Eye.see sets look_began from the same clock the parts' uses are marked on."""
    text = (Path(__file__).resolve().parents[1] / "eye.py").read_text(encoding="utf-8")
    assert "self.look_began = next(_USE)" in text
    keep = (Path(__file__).resolve().parents[1] / "keeping.py").read_text(encoding="utf-8")
    assert "put_away_unused(eye, folder, device)" in keep
