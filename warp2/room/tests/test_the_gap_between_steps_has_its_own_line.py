# WARP3/warp2/room/tests/test_the_gap_between_steps_has_its_own_line.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_the_gap_between_steps_has_its_own_line.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/room/inline.py (InlineGrowth).
#  Description:
#    BUILD_LOG 2896 (Muse 3607). The runner grew 7.9 -> 21.3 GB between two steps that each said grew 0. Now an
#    inline step's line says the gap since the last inline step ended (verb, both sizes, signed difference),
#    separate from its own grew_mb. The first step in a process has no gap (None, not nought).
#  User intention (Andrew, 2026-11-09 18:37): "it needs to do checks, and if it doesn't have enough, it needs
#    to adjust. If it has more, it needs to adjust to that."
# ============================================================================
from __future__ import annotations

import types

from warp2.room import inline

GB = 1 << 30


def _step(verb: str, sizes: list) -> dict:
    """Intention: one inline step measured with the runner's sizes read in turn, room always enough."""
    readings = iter(sizes)
    peaks = types.SimpleNamespace(record=lambda verb, grew: None)
    budget = types.SimpleNamespace(reading=lambda held=False: {"new": 64 * GB})
    return inline.InlineGrowth(peaks, verb, budget=budget, give_back=lambda: None,
                               own=lambda: next(readings)).ended()


def test_growth_between_two_steps_is_its_own_number_not_either_steps(monkeypatch):
    """Intention: step A ends at 8 GB, step B starts at 21 GB and grows nothing - B's line says a 13 GB gap after A."""
    monkeypatch.setattr(inline, "_LAST_END", None)
    first = _step("take_what_was_asked_for", [8 * GB, 8 * GB])
    second = _step("say_how_reliable_research_is", [21 * GB, 21 * GB])
    assert first["gap_before"] is None
    assert second["grew_mb"] == 0
    gap = second["gap_before"]
    assert (gap["after"], gap["prev_end_mb"], gap["start_mb"], gap["mb"]) == ("take_what_was_asked_for", 8192, 21504, 13312)
    assert "unknown" in gap["owner"]


def test_a_shrink_between_steps_is_said_with_its_sign(monkeypatch):
    """Intention: a shrink between steps is the same line with a negative number, not silence."""
    monkeypatch.setattr(inline, "_LAST_END", None)
    _step("a", [10 * GB, 10 * GB])
    assert _step("b", [6 * GB, 6 * GB])["gap_before"]["mb"] == -4096
