# WARP2/projects/behemoth_eye/eye/tests/test_loops.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_loops.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : eye/loops.py, eye/action_cycle.py, eye/errors/
#              error_activation.py, eye/picture_head/ (PictureHead); torch,
#              numpy.
#  Description:
#    Re-runs and order (BUILD_LOG 891): a settled cascade is looked at again
#    while a pass changed enough — a change under the soft cut hardly
#    counts, the cut cools, a fading re-run is the last, and there are at
#    most so many passes; the order learned puts first what settled soonest;
#    the action cycle and the error cascade re-run (each pair still once per
#    pass); the orders are kept.
#  User intention (Andrew, 2026-10-28): "rerunning if needed ... initial
#    check, then run a different one, then run it again ... build that in to
#    the concept network itself and the action pairs ... guard this by the
#    temperature mechanism"; "just get it all in there". These fail on the
#    old code (no loops.py; each pair ran once per cascade).
# ============================================================================
"""Tests for re-runs guarded by temperature and the learned order."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.action_cycle import ActionCycle  # noqa: E402
from behemoth_eye.eye.activation import REST  # noqa: E402
from behemoth_eye.eye.errors.error_activation import ErrorActivation  # noqa: E402
from behemoth_eye.eye.loops import CUT, OrderBook, Rerun, soft  # noqa: E402
from behemoth_eye.eye.picture_head import PictureHead  # noqa: E402


def test_a_change_under_the_soft_cut_hardly_counts():
    """Intention: half at the cut, little below it, nearly all well above."""
    assert abs(soft(CUT, CUT) - 0.5) < 1e-9 and soft(CUT / 4, CUT) < 0.1 and soft(CUT * 4, CUT) > 0.9


def test_a_rerun_needs_a_big_enough_change_cools_fades_and_ends():
    """Intention: no re-run for a small change; a big one re-runs; one that faded to under half is the last; never more
    than the most passes."""
    one = torch.ones(10)
    assert Rerun().again(one, one * (1 + CUT / 4)) is False
    loop = Rerun()
    assert loop.again(one, one * 1.2) is True
    assert loop.again(one, one * 1.05) is False      # faded under half of the pass before
    loop = Rerun({"rerun_most": 2})
    assert loop.again(torch.zeros(4), torch.ones(4)) is True and loop.again(torch.zeros(4), torch.ones(4)) is False
    assert loop.said()["passes"] == 2


def test_the_order_puts_first_what_settled_soonest_and_is_kept():
    """Intention: among names given together, the one whose cascades settled in fewest cycles goes first."""
    book = OrderBook()
    for _ in range(3):
        book.record("slow", 6)
        book.record("quick", 2)
    assert book.sort(["slow", "quick", "new"]) == ["quick", "new", "slow"]
    assert OrderBook(book.kept()).sort(["slow", "quick"]) == ["quick", "slow"]


class _Layer:
    """Intention: an activation layer that gives "a" whenever it is free to act."""

    retired: set = set()

    def shares(self, state):
        return {REST: 0.5, "a": 0.5}

    def pick(self, given, fired, point=1.0):
        return [] if "a" in fired else ["a"]

    def signed(self, given, point=1.0):
        return {"a": 0.0}


class _Prime:
    """Intention: a prime space whose view is what was put in."""

    def view(self, contributions):
        out = torch.zeros(4)
        for _, vector, _ in contributions:
            out += vector.reshape(-1)[:4]
        return out

    def settle(self, contributions):
        return 0.0


def test_the_action_cycle_looks_again_and_acts_again_while_it_changed():
    """Intention: an action that acted (changing the action side) acts again in the next pass — once per pass — and
    stops when the second pass changed under half what the first did; before, it acted once."""
    action = type("A", (), {"choose": lambda self, x: ("go", 1.0), "effect": None})()
    actions = type("Actions", (), {"pairs": {"a": action}})()
    deps = type("D", (), {"saw": lambda self, name, on_top: None})()
    cycle = ActionCycle(actions, _Layer(), _Prime(), deps, {"rerun_most": 3})
    run = cycle.run(torch.zeros(4))
    # Intention: the second pass is a cascade of its own — the action acts once in each, kept apart.
    assert [s["action"] for s in run["steps"]] == ["a"] and [s["action"] for s in run["rerun_steps"]] == ["a"]
    assert run["passes"]["passes"] == 2
    assert cycle.order.mean("a") is not None


def test_the_error_cascade_runs_a_pair_again_when_the_picture_changed():
    """Intention: a pair that changed the picture runs again in the next pass (each pass once); it stops when it no
    longer changes it."""
    layer = ErrorActivation()
    layer.activates = lambda picture, fired=(): [] if "k" in fired else ["k"]
    class _K:
        def __init__(self):
            self.n = 0
        def correct(self, picture, high, wide):
            self.n += 1
            return np.clip(picture + (0.1 if self.n < 3 else 0.0), 0, 1)
    got = layer.cascade(np.zeros((3, 8, 8)), {"k": _K()})
    assert got["fired"] == ["k", "k", "k"] and got["passes"]["passes"] == 3


def test_the_heads_order_is_kept_with_it():
    """Intention: the picture head's learned order comes back with it."""
    head = PictureHead()
    head.order.record("lens bending", 2)
    assert PictureHead.restore(head.kept()).order.mean("lens bending") == 2.0


def test_what_the_eye_saw_says_each_sides_passes():
    """Intention: a look says how many passes each side's cascade took and what its re-runs did."""
    from behemoth_eye.eye import Eye, Metadata
    eye = Eye(slots=8, device="cpu")
    eye.define("bright", "a lot of light", "Andrew")
    rng = np.random.default_rng(0)
    take = lambda level: eye.heads.take("picture", np.clip(rng.normal(level, 30, (3, 24, 24)), 0, 255).astype(np.uint8),  # noqa: E731
                                        Metadata("picture"))
    for _ in range(20):
        eye.teach("bright", take(200), True)
        eye.teach("bright", take(50), False)
    seen = eye.see(take(210))
    assert seen.passes["concepts"].get("passes", 1) >= 1 and "action rerun steps" in seen.passes
