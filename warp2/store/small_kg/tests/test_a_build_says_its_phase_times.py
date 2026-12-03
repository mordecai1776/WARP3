# WARP3/warp2/store/small_kg/tests/test_a_build_says_its_phase_times.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/tests/test_a_build_says_its_phase_times.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/store/small_kg/{build,layout,phase_clock}.py and the
#              held-small store of test_a_new_build_keeps_only_what_is_new.
#  Description:
#    BUILD_LOG 2197 (Grok 721). A small-KG build writes, beside
#    built_in_seconds, the seconds each of its phases took, and says them in
#    its progress lines; the phases add up to (about) the whole.
#  User intention (Andrew, 2026-10-16): measure first - part times - and fix by
#    cost per return.
# ============================================================================
from __future__ import annotations

from warp2.store.small_kg.build import build
from warp2.store.small_kg.layout import read_layout
from warp2.store.small_kg.phase_clock import PhaseClock
from warp2.store.small_kg.tests.test_a_new_build_keeps_only_what_is_new import _held_small

PHASES = ("book", "name_pages", "walk", "slow", "keys", "replay", "gather", "pages")


def test_the_clock_gives_each_phase_the_time_since_the_mark_before():
    """Intention: each mark takes the time since the last; a phase marked again adds up."""
    times = iter([0.0, 2.0, 5.0, 6.5])
    clock = PhaseClock(now=lambda: next(times))
    clock.mark("a")
    clock.mark("b")
    clock.mark("a")
    assert clock.phases == {"a": 3.5, "b": 3.0}


def test_a_build_writes_and_says_its_phase_times(tmp_path, monkeypatch):
    """Intention: layout.json holds every phase's seconds beside built_in_seconds, and the build says them."""
    state = _held_small(tmp_path, monkeypatch)
    said = []
    build(state, say=said.append, workers=1)
    layout = read_layout(state / "store")
    assert tuple(layout["phases"]) == PHASES
    assert all(seconds >= 0 for seconds in layout["phases"].values())
    assert sum(layout["phases"].values()) <= layout["built_in_seconds"] + 1.0
    assert any(" phases: book " in line for line in said)
