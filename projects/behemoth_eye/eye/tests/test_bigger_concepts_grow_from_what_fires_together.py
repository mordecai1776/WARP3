# WARP3/projects/behemoth_eye/eye/tests/test_bigger_concepts_grow_from_what_fires_together.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_bigger_concepts_grow_from_what_fires_together.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/fired_together.py (together, stood_for, state_after); the Eye (Eye._joined_from, its hidden
#              finder, dependencies and the gate); eye/space.py (SPACE_WIDTH); torch.
#  Description:
#    Bigger concepts grow from concepts that fired together (BUILD_LOG 2926). Checked: a look two or more fired
#    on is given with who fired; a look one of them already stands for (fed by all the rest), a look one concept
#    fired on, and a look whose row was not kept are left out; the state a new concept is taught is the cycle
#    after its members fired; and in the Eye, two groups that come back in a second piece each become a hidden
#    concept above their members - fed by them, asked by the trees when a member is on the piece - and coming
#    back a third time makes nothing more.
#  User intention (Andrew, 2026-12-13 13:51): "they should form trees that funnel into bigger concepts".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.fired_together import state_after, stood_for, together  # noqa: E402
from behemoth_eye.eye.space import SPACE_WIDTH  # noqa: E402


def test_a_look_two_fired_on_is_given_and_one_already_stood_for_is_not():
    """Intention: (0,0) has a and b - given. (1,0) has a, c and h, and h is fed by a and c - left out. (2,0) has
    only a; (3,0) has a and b but its row was not kept - both left out."""
    rows = {(0, 0): torch.zeros(4), (1, 0): torch.ones(4), (2, 0): torch.ones(4)}
    run = SimpleNamespace(rows=rows, fired_on={"a": {(0, 0), (1, 0), (2, 0), (3, 0)}, "b": {(0, 0), (3, 0)},
                                               "c": {(1, 0)}, "h": {(1, 0)}})
    weights = {("a", "h"): 1.0, ("c", "h"): 0.5}
    found = together(run, weights)
    assert len(found) == 1 and found[0][1] == {"a": 1.0, "b": 1.0} and found[0][0] is rows[(0, 0)]
    assert stood_for(["a", "c", "h"], weights) and not stood_for(["a", "b", "h"], weights)


def test_a_new_concept_is_taught_the_state_after_its_members_fired():
    """Intention: a fired in cycle 0 and b in cycle 1 - the state of cycle 2; with no later cycle, that of cycle 1;
    none of them fired, or no states kept - nothing."""
    states = {0: "s0", 1: "s1", 2: "s2"}
    run = SimpleNamespace(states=states, first_fired={"a": 0, "b": 1})
    assert state_after(run, ["a", "b", "never"]) == "s2"
    assert state_after(SimpleNamespace(states={0: "s0", 1: "s1"}, first_fired={"a": 0, "b": 1}), ["a", "b"]) == "s1"
    assert state_after(run, ["never"]) is None and state_after(SimpleNamespace(), ["a"]) is None


def _run(bear: torch.Tensor, sky: torch.Tensor) -> SimpleNamespace:
    """Intention: one cascade where cat and dog fired on one look, and sun and sea on another."""
    return SimpleNamespace(first_state=None, states={}, first_fired={}, rows={(0, 0): bear, (0, 1): sky},
                           fired_on={"cat": {(0, 0)}, "dog": {(0, 0)}, "sun": {(0, 1)}, "sea": {(0, 1)}})


def test_groups_that_come_back_become_concepts_above_their_members():
    """Intention: cat+dog and sun+sea fire together in two pieces running - each becomes a hidden concept fed by
    its two members, which the trees then ask when a member is on a piece; the third time nothing more is made."""
    torch.manual_seed(0)
    eye = Eye(slots=2, device="cpu")
    for name in ("cat", "dog", "sun", "sea"):
        eye.define(name, name, "test")
    width = SPACE_WIDTH * 2
    bear, sky = torch.randn(width), torch.randn(width)
    assert eye._joined_from("piece 0", _run(bear, sky)) == []
    made = eye._joined_from("piece 1", _run(bear + 0.001, sky))
    assert len(made) == 2
    by_members = {frozenset(eye.concepts.pairs[name].signature): name for name in made}
    assert set(by_members) == {frozenset({"cat", "dog"}), frozenset({"sun", "sea"})}
    above = by_members[frozenset({"cat", "dog"})]
    assert eye.concepts.pairs[above].kind == "hidden"
    assert eye.concept_dependencies.weights[("cat", above)] > 0.0 and eye.concept_dependencies.weights[("dog", above)] > 0.0
    assert above in eye.concept_cycle.fed.askable({"cat"}) and above not in eye.concept_cycle.fed.askable({"sun"})
    assert "fired together" in eye.growth.receipts[-1]["why"]
    assert eye._joined_from("piece 2", _run(bear + 0.002, sky)) == []
    assert eye._joined_from("piece 3", _run(bear + 0.003, sky)) == []
