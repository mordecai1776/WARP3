# WARP3/projects/behemoth_eye/pairs/tests/test_networks_are_tiny_and_grow_by_their_own_growth.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_networks_are_tiny_and_grow_by_their_own_growth.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pairs/pop_net.py, pairs/fronts.py, eye/tensegrity/trainable.py; torch.
#  Description:
#    A vector network has no fixed front (its nodes read the input). It is
#    born with one node and grows by the PopUp network's own growth — there
#    is no second growth system beside it. It comes back from a save
#    exactly; a network saved with the old fixed front comes back tiny; its
#    edit guard always checks for the network it sits on.
#  User intention (Andrew, Intent 10; 2026-10-25: "All the concept networks
#    should be tiny"; "it should not have any of those set blocks"; "The pop
#    up network already has a groth system don't make some weird other
#    thing"). BUILD_LOG 654.
# ============================================================================
from __future__ import annotations

import copy
import gc
import importlib.util
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs.fronts import VECTOR, ThroughFront  # noqa: E402
from behemoth_eye.pairs.pop_net import PopNet  # noqa: E402

PAIRS = Path(__file__).resolve().parents[1]


def _weights(net):
    return sum(p.numel() for p in net.model.parameters())


def _task(width, rule, seed=7):
    g = torch.Generator().manual_seed(seed)
    x = torch.randn(512, width, generator=g)
    y = rule(x)
    return x, y, torch.nn.functional.one_hot(y, 2).float()


def test_a_network_is_born_with_one_node_and_no_fixed_front():
    """Intention: nodes read the input directly; a one-node network is a few hundred weights, not 260,000."""
    net = PopNet("tiny_born", 2, VECTOR, "cpu")
    assert isinstance(net.model.features, ThroughFront)
    assert not any(p.numel() for p in net.model.features.parameters())
    assert net.nodes() == 1
    assert _weights(net) < 4 * (net.width + 8)


def test_there_is_no_second_growth_system():
    """Intention (Andrew: "The pop up network already has a groth system"): nothing beside it decides growth."""
    assert importlib.util.find_spec("behemoth_eye.pairs.tiny_growth") is None
    source = (PAIRS / "pop_net.py").read_text(encoding="utf-8")
    for name in ("tiny_growth", "OneNodeGrowth", "SlowingGrowth", "ExactBank"):
        assert name not in source


def test_it_grows_by_the_pop_up_growth_on_a_task_that_needs_more_nodes():
    """Intention: XOR needs more than one node; the PopUp network's own growth gives them."""
    net = PopNet("tiny_xor", 2, VECTOR, "cpu")
    x, y, t = _task(net.width, lambda x: ((x[:, 0] > 0) ^ (x[:, 1] > 0)).long())
    for _ in range(3000):
        net.learn(x, t)
    assert net.nodes() >= 2
    assert float((net.read(x).argmax(1) == y).float().mean()) > 0.95


def test_it_comes_back_from_a_save_exactly():
    """Intention: nodes, bank and readings survive kept()/restore()."""
    net = PopNet("tiny_saved", 2, VECTOR, "cpu")
    x, _, t = _task(net.width, lambda x: (x[:, 0] > 0).long())
    for _ in range(50):
        net.learn(x, t)
    back = PopNet.restore(net.kept(), "cpu")
    assert back.nodes() == net.nodes() and back.config.graph.node_bank_size == net.config.graph.node_bank_size
    assert float((back.read(x) - net.read(x)).abs().max()) < 1e-6


def test_a_network_saved_with_the_old_fixed_front_comes_back_tiny():
    """Intention: an old save (VectorFront weights inside) is rebuilt as a fresh tiny network, and says so."""
    net = PopNet("tiny_old", 2, VECTOR, "cpu")
    kept = net.kept()
    kept["growth"]["state_dict"]["features.body.0.weight"] = torch.zeros(224, net.width)
    back = PopNet.restore(kept, "cpu")
    assert isinstance(back.model.features, ThroughFront)
    assert back.events and back.events[-1]["type"] == "rebuilt_tiny_from_fixed_front"


def test_a_quick_put_back_after_a_whole_put_back_keeps_the_guard_on_its_network():
    """Intention: the edit guard always checks for the network it sits on, even after the network it was copied from is let go.

    The speaking start-up test failed with "'NoneType' object has no
    attribute 'probe'" — the quick copy's guard pointed at a let-go network
    once a whole put-back had swapped the network.
    """
    from behemoth_eye.eye.tensegrity.trainable import _back, _quick
    first = PopNet("tiny_guard", 2, VECTOR, "cpu")
    quick = _quick(first)
    second = copy.deepcopy(first)
    quick["model"], quick["optimizer"] = second.model, second.optimizer
    del first
    gc.collect()
    _back(second, quick)
    assert second.controller.bundle.validation.net is second


def test_one_grow_one_promote_and_one_merge_each_step():
    """Intention (Andrew, 2026-10-25: "It should be able to promote a node merge nodes and grow one node each step"): one of each kind may happen in a step, a second of the same kind is refused, and over a run the node count never rises by more than two in a step (one grown, one promoted)."""
    from adaptive_layers.automation import ControllerContext
    from adaptive_layers.group_graph import EditProposal
    net = PopNet("tiny_one_each", 2, VECTOR, "cpu")
    one = net.controller.bundle.validation.one
    change = lambda action: EditProposal(action=action, group_id="g", level=0, score=1.0, reason="test", payload={})
    step = net.batches
    for action in ("add_node", "push_node", "merge_groups"):
        assert not one.refuses(change(action), step)
        one.took(change(action), step)
        assert one.refuses(change(action), step)
        assert not one.refuses(change(action), step + 1)
    context = ControllerContext(epoch=1, train_loss=1.0, val_loss=1.0, train_accuracy=0.5, val_accuracy=0.5)
    assert net.controller.bundle.validation.validate(change("add_node"), context).reason == "one_node_at_a_time"
    x, _, t = _task(net.width, lambda x: ((x[:, 0] > 0) ^ (x[:, 1] > 0)).long())
    before = net.nodes()
    for _ in range(3000):
        net.learn(x, t)
        now = net.nodes()
        assert now - before <= 2, f"{now - before} nodes added in one step"
        before = now
