# WARP3/warp2/control/tests/test_the_card_names_who_holds_the_biggest_sets.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_the_card_names_who_holds_the_biggest_sets.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/control/inside.py (report, _biggest_sets).
#  Description:
#    The memory card names the biggest sets and frozensets: the frame (function
#    and line) whose local holds each, that local's name as the target, and —
#    on a later census — proof that it is the very same object, kept by a weak
#    reference, with the time it was first seen. The old card named lists,
#    dicts and deques only, though 4.1 GB of the runner was sets (BUILD_LOG 2897).
#  User intention (Andrew, 2026-10-02): "Then do so" — find what fills the
#    runner's memory, then cut it.
# ============================================================================
from __future__ import annotations

from warp2.control.inside import _biggest_sets, report


def test_a_big_set_is_named_by_its_frame_and_local():
    """Intention: the fix — the old card had no biggest_sets at all."""
    held_words = frozenset(f"w{i}" for i in range(300_000))
    said = report()
    assert "biggest_sets" in said, sorted(said)
    mine = [s for s in said["biggest_sets"] if s["length"] == 300_000]
    assert mine, said["biggest_sets"][:2]
    assert mine[0]["target"] == "held_words"
    assert "test_a_big_set_is_named_by_its_frame_and_local" in mine[0]["frames"][0]["frame"]
    del held_words


def test_the_same_set_seen_twice_is_proven_the_same_object():
    """Intention: two censuses that see the very same set say since when; a new set in the same place does not."""
    # Intention: held in a list, so no frame's locals snapshot keeps the old set alive.
    box = [set(range(250_000))]
    first = [s for s in _biggest_sets() if s["length"] == 250_000][0]
    assert first["same_object_since"] is None
    second = [s for s in _biggest_sets() if s["length"] == 250_000][0]
    assert second["same_object_since"] == first["first_seen"]
    box[0] = set(range(250_000))  # a new object, same size, same place
    third = [s for s in _biggest_sets() if s["length"] == 250_000][0]
    assert third["same_object_since"] is None
    del box


def test_a_set_no_frame_names_has_an_unknown_target():
    """Intention: no guessed target — 'unknown' when no frame's local names it."""
    box = {"inner": set(range(260_000))}
    found = [s for s in _biggest_sets() if s["length"] == 260_000][0]
    assert found["target"] == "unknown"
    assert found["frames"] == []
    del box
