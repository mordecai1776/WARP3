# WARP3/projects/behemoth_eye/eye/tests/test_the_master_orders_the_action_side.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_master_orders_the_action_side.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/master_order.py (NextPlace, Nearness, Gaps, MasterOrder),
#              eye/eye.py (Eye), eye/space.py (identity), eye/activation.py (REST).
#  Description:
#    BUILD_LOG 2279. The master builds the order of the action side. Checks: a taught place is given back exactly;
#    a taught order is given back member by member and ends in rest; far is measured, and a far place that comes
#    back is a gap; in an Eye the concepts have no activation node on the action side and a concept taught into the
#    order is placed there by the master; hidden and synthetic action-side networks have their own node and no
#    effect; all of it comes back from a save.
#  User intention (Andrew, 2026-11-26 15:05-15:09): "the eye should have the master network build out the order of
#    the action side with the concept models in there and the concept modes on that side should have no activation
#    node in them and on the other side they should"; "the action side should also have hidden and synthetic
#    networks like this"; "those should also have their own activation node as well".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye, Metadata  # noqa: E402
from behemoth_eye.eye.activation import REST  # noqa: E402
from behemoth_eye.eye.master_order import Gaps, MasterOrder, Nearness, NextPlace  # noqa: E402
from behemoth_eye.eye.space import SPACE_WIDTH, identity  # noqa: E402


def _vector(seed: int, width: int = SPACE_WIDTH) -> torch.Tensor:
    """Intention: a fixed made-up vector."""
    return torch.randn(width, generator=torch.Generator().manual_seed(seed))


def test_a_taught_place_is_given_back_exactly():
    head = NextPlace(32, 8)
    x, place = _vector(1, 32), _vector(2, 8)
    assert float(head.read(x).norm()) == 0.0
    head.teach(x, place)
    assert torch.allclose(head.read(x), place, atol=1e-5)


def test_a_taught_order_is_given_back_and_ends_in_rest():
    order, master = MasterOrder(), _vector(3)
    assert not order.taught and order.place(master, []) is None
    assert order.teach(master, ["a", "b"], identity) == 3
    names = ["a", "b", "c", REST]
    places = torch.stack([identity(n) for n in names])
    went, done = [], []
    for _ in range(3):
        best, _near = order.nearest(order.place(master, done), names, places)
        went.append(best)
        done.append(best)
    assert went == ["a", "b", REST]


def test_far_is_measured_and_a_far_place_that_comes_back_is_a_gap():
    near = Nearness()
    assert not near.far(0.0)                 # nothing seen: nothing is far
    for v in (0.9, 0.8, 0.9, 0.8):
        near.saw(v)
    assert near.far(0.1) and not near.far(0.85)
    gaps, place = Gaps(), _vector(4)
    assert gaps.landed(place, 0.1) is None   # the first time it is only kept
    back = gaps.landed(place + 0.01 * _vector(5), 0.1)
    assert back is not None and abs(float(back.norm()) - 1.0) < 1e-5 and gaps.places == []
    assert Gaps().landed(place, 0.1) is None


def _picture(eye, level: int):
    data = np.clip(np.random.default_rng(level).normal(level, 30, (3, 12, 12)), 0, 255).astype(np.uint8)
    return eye.heads.take("picture", data, Metadata("picture"))


def test_concepts_have_no_node_on_the_action_side_and_the_master_places_them():
    eye = Eye(slots=4, device="cpu")
    eye.define("bright", "a lot of light", "Andrew")
    eye.need_action("say", ["it", "not it"])
    assert "bright" in eye.concept_activation.among()            # its node, before the master
    assert eye.action_activation.among() == ["say"]              # no concept node after it
    taken = _picture(eye, 200)
    before = eye.see(taken, quiet=True)
    assert before.action_order == [] or "bright" not in before.action_order   # the order knows nothing yet
    assert eye.teach_order(before.master, ["bright", "say"]) == 3
    after = eye.see(taken, quiet=True)
    assert after.action_order[:1] == ["bright"], "the master's order places the concept first on the action side"
    assert after.action_order.count("bright") == 1


def test_hidden_and_synthetic_action_networks_have_their_own_node_and_no_effect():
    eye = Eye(slots=4, device="cpu")
    step = eye.synthetic_action("check it", "Andrew")
    assert step.kind == "synthetic" and step.effect is None
    assert "check it" in eye.action_activation.own and "check it" in eye.activation_nodes.at
    width = eye.activation_nodes.width
    eye._action_gap(_vector(6), torch.zeros(2 * SPACE_WIDTH), torch.zeros(width))
    hidden = [a for a in eye.actions.pairs.values() if a.kind == "hidden"]
    assert len(hidden) == 1 and hidden[0].effect is None and hidden[0].place is not None
    assert hidden[0].name in eye.action_activation.own and hidden[0].name in eye.activation_nodes.at
    named = eye.name_hidden_action(hidden[0].name, "look twice", "Andrew")
    assert named.name == "look twice" and "look twice" in eye.activation_nodes.at
    assert torch.equal(named.where(), hidden[0].place)           # it keeps its place under the new name
    made = eye.need_action("check it", ["yes", "no"])
    assert made is step and made.kind == "action" and "yes" in made.choices


def test_the_order_and_the_networks_come_back_from_a_save(tmp_path):
    eye = Eye(slots=4, device="cpu")
    eye.define("bright", "a lot of light", "Andrew")
    eye.need_action("say", ["it", "not it"])
    eye.synthetic_action("check it", "Andrew")
    eye._action_gap(_vector(7), torch.zeros(2 * SPACE_WIDTH), torch.zeros(eye.activation_nodes.width))
    seen = eye.see(_picture(eye, 200), quiet=True)
    eye.teach_order(seen.master, ["bright", "check it", "say"])
    eye.save(tmp_path / "eye.pt")
    back = Eye.load(tmp_path / "eye.pt", device="cpu")
    assert {n: a.kind for n, a in back.actions.pairs.items()} == {n: a.kind for n, a in eye.actions.pairs.items()}
    assert back.master_order.taught and back.action_cycle.master_order is back.master_order
    assert torch.allclose(back.master_order.place(seen.master, []), eye.master_order.place(seen.master, []))
    assert sorted(back.action_activation.own) == sorted(eye.action_activation.own)
    assert "bright" not in back.action_activation.among()
    hidden = [a for a in back.actions.pairs.values() if a.kind == "hidden"]
    assert len(hidden) == 1 and hidden[0].place is not None and back.actions.hidden_made == 1
