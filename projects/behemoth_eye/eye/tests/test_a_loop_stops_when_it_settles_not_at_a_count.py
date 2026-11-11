# WARP2/projects/behemoth_eye/eye/tests/test_a_loop_stops_when_it_settles_not_at_a_count.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_a_loop_stops_when_it_settles_not_at_a_count.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/loops.py (Rerun), eye/errors/error_activation.py (ErrorActivation.cascade),
#              eye/picture_head/through.py, eye/ladder/levels_down.py, eye/overlap.py, eye/turn_clock.py.
#  Description:
#    The Eye's loops stop when the change settles (the soft cut, the fading, no level finer, no try nearer) or when
#    the turn ends - never at a count. A re-run that keeps changing keeps going; a cascade that keeps firing keeps
#    looking; the ladder goes down to single points however many levels that is; the tags-by-size path is used
#    whenever it saves tags, not under a number of groups.
#  User intention (Andrew, 2026-11-06 19:11): "There should never be a hard cap anywhere ever"; 15:34: "make sure
#    there's no more ... like that in there."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))


def test_a_rerun_that_keeps_changing_keeps_going():
    """Intention: a pass that changes the state by the same large share each time is run again each time."""
    from projects.behemoth_eye.eye.loops import Rerun
    rerun = Rerun({})
    before = np.zeros(8)
    for i in range(1, 12):
        after = before * 2.0 + 1.0  # about half the state new, every pass
        assert rerun.again(before, after) is True, f"pass {i} should run again"
        before = after
    assert rerun.passes == 12


def test_a_rerun_stops_when_the_turn_is_over():
    """Intention: with the turn's time gone, no pass is run again however much it changed."""
    import importlib, time
    from projects.behemoth_eye.eye import loops
    Rerun = loops.Rerun
    # the clock the loop itself reads (the Eye is importable under two package names; the turn must be on its one)
    turn = importlib.import_module(loops.__package__ + ".turn_clock").turn
    with turn(1e-9):
        time.sleep(0.05)  # past the clock's tick on Windows (about 16 ms)
        assert Rerun({}).again(np.zeros(4), np.ones(4)) is False


def test_a_cascade_that_keeps_firing_keeps_looking():
    """Intention: the layer activates a kind twelve rounds running; all twelve are taken, and it settles after."""
    from projects.behemoth_eye.eye.errors.error_activation import ErrorActivation
    layer = ErrorActivation()
    rounds = {"n": 0}

    def activates(picture, fired=()):
        rounds["n"] += 1
        return ["k"] if rounds["n"] <= 12 else []
    layer.activates = activates

    class Concept:
        def correct(self, now, high, wide):
            return np.clip(now + 0.05, 0.0, 1.0)
    said = layer.cascade(np.zeros((3, 8, 8)), {"k": Concept()})
    assert said["rounds"] == 12 and said["settled"] is True


def test_the_ladder_goes_down_to_single_points(monkeypatch):
    """Intention: a look whose span is 2^17 points goes down 17 levels (more than the old twelve) and stops there."""
    from types import SimpleNamespace
    from projects.behemoth_eye.eye.ladder import levels_down as module
    from projects.behemoth_eye.eye.ladder.looks import Look
    monkeypatch.setattr(module, "_level", lambda look, shape, depth, per_level: [Look("s", 0, (0.5,), (1.0,), depth)])
    first = [Look("s", 0, (0.5,), (2.0 ** 14,), 0)]
    out = module.levels_down(first, SimpleNamespace(retina=(8,)), per_level=1)
    assert [look.rung for look in out] == list(range(1, 18))


def test_the_picture_head_has_no_round_count():
    """Intention: the names of the old counts are gone."""
    from projects.behemoth_eye.eye.picture_head import through
    from projects.behemoth_eye.eye import loops
    from projects.behemoth_eye.eye.errors import error_activation
    assert not hasattr(through, "MOST_ROUNDS") and not hasattr(loops.Rerun({}), "most")
    assert not hasattr(error_activation, "MOST_LOOKS")


def test_tags_by_size_are_grouped_whenever_that_saves_tags():
    """Intention: 300 tags of 300 sizes save nothing (the full read is used); 300 tags of 299 sizes are grouped."""
    from projects.behemoth_eye.eye.overlap import SideOverlap
    centers = np.random.default_rng(0).random((300, 2))
    spans = np.stack([np.arange(300, dtype=np.float64) + 1.0] * 2, axis=1)
    assert SideOverlap(centers, spans, finite_strengths=True)._span_groups() is None
    spans[0] = spans[1]
    assert len(SideOverlap(centers, spans, finite_strengths=True)._span_groups()) == 299
