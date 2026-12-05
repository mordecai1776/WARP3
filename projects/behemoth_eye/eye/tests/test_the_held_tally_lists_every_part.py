# WARP3/projects/behemoth_eye/eye/tests/test_the_held_tally_lists_every_part.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_held_tally_lists_every_part.py
#  Used by   : run_tests.py, CHECK_FIXES.bat.
#  Uses      : eye/held_tally.py, eye/kg_hold.py; numpy.
#  Description:
#    The held tally lists every part of the Eye, a part that counts no KG example with zeros (Claude 909, Muse 3145),
#    and at the held cap of 32 still judges check 2b from what survived of the list before (the cap-32 question).
#    The old code left non-KG parts out and wrote "full, not judged" for every full concept.
#  User intention (Andrew, 2026-11-01): held-back pieces judge training; nothing is thrown away.
# ============================================================================
"""The held tally lists every part and judges a full concept."""
from __future__ import annotations

from collections import deque
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from projects.behemoth_eye.eye.held_tally import HeldTally, Survived
from projects.behemoth_eye.eye.kg_hold import KgHold


def _piece(v: float):
    """Intention: a small stand-in held piece."""
    return SimpleNamespace(modality="web", data=np.full(4, v, dtype=np.float32))


class _Eye:
    """Intention: just the held set (capped at 32, oldest out first) and the name lookup the tally reads."""

    def __init__(self) -> None:
        """Intention: no held pieces yet."""
        self.held = {}

    def named(self, name):
        """Intention: names stand as they are."""
        return name

    def hold(self, name, taken, is_it):
        """Intention: as eye.py's hold - into a deque of 32, the oldest out first."""
        self.held.setdefault(name, deque(maxlen=32)).append((taken, bool(is_it)))


def _part(eye, parts, name="blocks: text"):
    """Intention: a part as KgHold sees it."""
    parts.setdefault(name, {"classes": ["right"]})
    warp = SimpleNamespace(parts=parts, piece=lambda tags, modality: _piece(float(len(tags))))
    return SimpleNamespace(name=name, warp=warp, eye=eye, seen=0, classes=["right"],
                           concept=lambda c: f"{name}: {c}")


def test_a_part_that_counts_no_kg_example_is_listed_with_zeros(tmp_path: Path):
    """Intention: a missing line never reads as 'not checked' - every part is listed."""
    eye = _Eye()
    parts = {"pictures: curated as web tags": {"classes": ["cat", "dog"]},
             "blocks: math": {"classes": ["right"], "kg_counted": 5, "kg_held": 1, "kg_kept_keys": list("abcd")}}
    tally = HeldTally(tmp_path).write(eye, parts)["parts"]
    assert set(tally) == {"pictures: curated as web tags", "blocks: math"}
    zero = tally["pictures: curated as web tags"]
    assert zero["counts_kg"] is False and zero["kg_counted"] == 0 and zero["kg_held"] == 0 and zero["concepts"] == {}
    assert tally["blocks: math"]["counts_kg"] is True


def test_a_full_concept_is_judged_from_what_survived(tmp_path: Path):
    """Intention: at the cap, three pieces held since are seen and 2b passes."""
    eye, parts = _Eye(), {}
    part = _part(eye, parts)
    hold = KgHold(1, "web", 32)
    tally = HeldTally(tmp_path)
    for i in range(32):
        hold.held_back(part, "x" * (i + 1), "right", f"k{i}")
    tally.write(eye, parts)
    for i in range(32, 35):
        hold.held_back(part, "x" * (i + 1), "right", f"k{i}")
    row = tally.write(eye, parts)["parts"]["blocks: text"]["concepts"]["blocks: text: right"]
    assert row["pieces"] == 32 and row["held_since"] == 3 and row["check_2b"] is True


def test_a_full_concept_with_keys_but_no_new_piece_fails_2b(tmp_path: Path):
    """Intention: at the cap, a rise in kg_held with no new piece is caught."""
    eye, parts = _Eye(), {}
    part = _part(eye, parts)
    hold = KgHold(1, "web", 32)
    tally = HeldTally(tmp_path)
    for i in range(32):
        hold.held_back(part, "x" * (i + 1), "right", f"k{i}")
    tally.write(eye, parts)
    parts["blocks: text"]["kg_held"] += 2
    row = tally.write(eye, parts)["parts"]["blocks: text"]["concepts"]["blocks: text: right"]
    assert row["held_since"] == 0 and row["check_2b"] is False


def test_nothing_surviving_is_not_judged(tmp_path: Path):
    """Intention: what survived is the end of the list before at the start of the list now."""
    assert Survived.count(["a", "b"], ["c", "d"]) == 0
    assert Survived.count(["a", "b", "c"], ["b", "c", "d"]) == 2
