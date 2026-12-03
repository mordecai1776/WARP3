# WARP3/projects/behemoth_eye/pairs/tests/test_an_edit_is_judged_on_rows_it_never_learned.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_an_edit_is_judged_on_rows_it_never_learned.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pairs/task_guard.py (TaskEffectGuard._tried, _judged), pairs/pop_net.py (PopNet.held_batch,
#              held_noise), eye/eye.py (Eye.teach_rows).
#  Description:
#    An edit to a network is judged on the rows it was never taught (the held-back ones) whenever it has any, and
#    "no worse" means within the measured spread of that held loss, not 1e-6; a class pair taught rows holds some
#    back, and the two sides each carry half of the weight. Measured before this: part class pairs held nothing
#    back, so the guard judged on the rows just trained on and refused any removal that raised training loss by
#    1e-6 - a node that fitted noise never left (design/plans/POPNET_REVIEW_2026-11-07.md 2; the tested project
#    judged the validation gap with a measured tolerance, INPUT_AND_POPUP_KNOWLEDGE 3.1).
#  User intention (Andrew, 2026-11-07 07:00): the PopNet is one of the two weakest fronts and may change in how it
#    works; 04:49: the basics at their limit first.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import torch

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))


class _Model(torch.nn.Module):
    """Intention: a stand-in network whose answer an "edit" can make worse on the held rows only."""

    def __init__(self):
        super().__init__()
        self.bias = torch.nn.Parameter(torch.zeros(2))
        self.training_flag = True

    def forward(self, x):
        return x @ torch.tensor([[2.0, -2.0], [-2.0, 2.0]]) + self.bias


def _net(held: bool):
    """Intention: a PopNet-shaped stand-in: a model, held rows that point one way, probe rows that point the other."""
    from projects.behemoth_eye.pairs.pop_net import PopNet
    net = PopNet.__new__(PopNet)
    net.model = _Model()
    net.device = "cpu"
    net.classes = 2
    net.batches = 10
    from collections import deque
    net.held_x, net.held_t = deque(), deque()
    if held:
        for _ in range(6):
            net.hold(torch.tensor([[1.0, 0.0]]), torch.tensor([[1.0, 0.0]]))
    return net


def test_the_held_rows_are_the_measure_when_there_are_any():
    """Intention: held_batch gives the held rows and their loss; held_noise is their measured spread; none held gives None."""
    net = _net(held=True)
    inputs, loss_of = net.held_batch()
    assert inputs.shape == (6, 2) and float(loss_of(net.model(inputs))) < 0.1
    assert net.held_noise() >= 0.0
    assert _net(held=False).held_batch() is None


def test_an_edit_that_harms_the_held_rows_is_refused_though_training_rows_say_nothing():
    """Intention: the guard reads the held rows, not the probe; an edit that moves the bias against the held class is refused."""
    from projects.behemoth_eye.pairs.task_guard import TaskEffectGuard
    net = _net(held=True)
    net.probe = SimpleNamespace(batches=lambda: [(torch.tensor([[0.0, 1.0]]), lambda logits: torch.zeros(()))], __len__=lambda s: 4)
    guard = TaskEffectGuard.__new__(TaskEffectGuard)
    guard.refused = guard.passed = guard.untried = 0
    guard.held_back = {}
    guard.tested = SimpleNamespace(validate=lambda p, c: SimpleNamespace(accepted=True, validation_score=0.9))
    guard._net = lambda: net

    def tried(proposal):
        before = guard._measure()
        net.model.bias.data = torch.tensor([-3.0, 3.0])
        after = guard._measure()
        net.model.bias.data = torch.zeros(2)
        return before, after
    guard._tried = tried
    decision = guard._judged(SimpleNamespace(action="add_node", group_id=0, payload={}), {})
    assert decision.reason == "task_effect_guard_made_the_task_worse"


def test_a_class_pair_holds_rows_back_by_side_and_the_sides_carry_half_each():
    """Intention: ten rows, five a side: one of each side is held (never taught, the same ones every step), eight are
    taught, and the taught weights give each side half."""
    from projects.behemoth_eye.eye.eye import Eye
    got = {}

    class _Pair:
        def hold_rows(self, rows, labels):
            got["held"] = (rows.shape[0], list(labels))

        def learn(self, rows, labels, weights=None, holdable=None, rate=1.0):
            got.update(taught=rows.shape[0], labels=labels, weights=weights, holdable=holdable)
            return {}
    eye = Eye.__new__(Eye)
    eye.concepts = SimpleNamespace(pairs={"c": SimpleNamespace(pair=_Pair(), seen=lambda rows: rows)})
    eye.named = lambda name: name
    import contextlib
    import projects.behemoth_eye.eye.subnetwork_hold as hold_module
    hold_module.SubnetworkHold = lambda eye, name: contextlib.nullcontext()
    is_it = [True, False] * 5
    said = eye.teach_rows("c", torch.arange(30, dtype=torch.float32).reshape(10, 3), is_it)
    assert got["held"][0] == 2 and sorted(got["held"][1]) == ["is", "is not"]
    assert got["taught"] == 8 and got["holdable"] == [False] * 8
    w = got["weights"]
    pos = sum(float(x) for x, l in zip(w, got["labels"]) if l == "is")
    neg = sum(float(x) for x, l in zip(w, got["labels"]) if l == "is not")
    assert abs(pos - neg) < 1e-6
    assert said.get("held") == 2
