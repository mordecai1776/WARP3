# WARP3/projects/behemoth_eye/pairs/tests/test_rest.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_rest.py
#  Used by   : pytest.
#  Uses      : pairs/pop_net.py, pairs/rest.py; torch.
#  Description:
#    A network keeps its optimizer state while it learns and lets it go after
#    a whole turn without learning; its weights are untouched, and it learns
#    again from a fresh optimizer. The rest is written into what is kept.
#  User intention (Andrew, 2026-10-02): "then lets fix it" — the memory.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.pop_net import PopNet  # noqa: E402
from behemoth_eye.pairs.rest import rest, rest_idle, state_bytes  # noqa: E402


def _taught(name: str) -> PopNet:
    net = PopNet(name, 4, VECTOR, "cpu", width=8)
    torch.manual_seed(0)
    x = torch.randn(16, 8)
    net.learn_values(x, torch.tanh(x[:, :4]))
    return net


def test_an_idle_network_rests_after_a_whole_turn_and_keeps_its_weights():
    net = _taught("test:rest")
    assert state_bytes(net.optimizer) > 0
    assert rest(net) == 0, "it learned this turn, so it keeps its state"
    weights = [p.detach().clone() for p in net.model.parameters()]
    before = state_bytes(net.optimizer)
    freed = rest(net)
    # Intention (Andrew, 2026-11-19: "all stored parts remain remembered"; BUILD_LOG 2167): its history
    # is kept whole, and resting never makes what it holds grow.
    assert freed >= 0 and net.optimizer.state_dict()["state"]
    memory = net.optimizer._remembered_optimizer
    assert state_bytes(net.optimizer) + len(memory.packed or b"") <= before
    assert all(torch.equal(a, b) for a, b in zip(weights, net.model.parameters()))


def test_a_rested_network_learns_again_and_is_kept_small():
    net = _taught("test:rest2")
    rest(net)
    rest(net)
    x = torch.randn(16, 8)
    said = net.learn_values(x, torch.tanh(x[:, :4]))
    assert "loss" in said and state_bytes(net.optimizer) > 0
    rest(net)
    rest(net)
    back = PopNet.restore(net.kept(), "cpu")
    # Intention (Andrew, 2026-11-19: "all stored parts remain remembered"; BUILD_LOG 2167): what was kept
    # carries the optimizer's history back.
    assert back.optimizer.state_dict()["state"]


def test_rest_idle_counts_what_it_freed():
    a, b = _taught("test:rest3"), _taught("test:rest4")
    rest_idle()
    x = torch.randn(16, 8)
    a.learn_values(x, torch.tanh(x[:, :4]))
    said = rest_idle()
    assert said["rested"] >= 1 and said["freed_mb"] >= 0.0
    # Intention (Andrew, 2026-11-19: "all stored parts remain remembered"; BUILD_LOG 2167): the one that
    # learned keeps its working state; the idle one keeps its whole history, never more than it held.
    assert state_bytes(a.optimizer) > 0 and b.optimizer.state_dict()["state"]


def test_a_loaded_eye_holds_no_optimizer_state(tmp_path):
    """Intention: right after the Eye is loaded, no network holds optimizer state; one that learns takes it again."""
    from behemoth_eye.eye.warp_eye import WarpEye
    warp = WarpEye(tmp_path)
    painter = warp.painter.pair.normal
    import numpy as np
    picture = np.zeros((3, 8, 8))
    warp.painter.learn("red", picture, passes=1)
    assert state_bytes(painter.optimizer) > 0
    warp.save()
    assert state_bytes(painter.optimizer) > 0, "it learned this turn, so its state was saved with it"
    back = WarpEye(tmp_path)
    assert state_bytes(back.painter.pair.normal.optimizer) == 0


def test_one_list_under_both_names():
    """Intention: imported as two modules, rest still sees one list of networks."""
    import importlib.util
    import behemoth_eye.pairs.rest as first
    spec = importlib.util.spec_from_file_location("second_name_rest", first.__file__)
    second = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(second)
    assert second._NETS is first._NETS


def test_a_resting_networks_statistics_are_packed_and_come_back_exactly():
    """Intention (2026-10-03): packed while resting, opened before learning — two copies, one rested, learn on identically."""
    import copy
    from behemoth_eye.pairs.fronts import VECTOR
    from behemoth_eye.pairs.pop_net import PopNet
    from behemoth_eye.pairs.rest import pack, rest, wake
    torch.manual_seed(0)
    net = PopNet("test:packed", 3, VECTOR, "cpu", width=6)
    x = torch.randn(8, 6)
    targets = torch.softmax(torch.randn(8, 3), dim=1)
    for _ in range(3):
        net.learn(x, targets)
    twin = copy.deepcopy(net)
    before = [t.clone() for t in net.model._epoch_metrics.cofire_sums]
    net._learned_since_rest = False
    freed = rest(net)
    assert freed > 0 and net.model._metrics_packed
    assert all(t.layout == torch.sparse_coo for t in net.model._epoch_metrics.cofire_sums)
    assert pack(net.model) == 0
    wake(net.model)
    assert all(torch.equal(a, b) for a, b in zip(before, net.model._epoch_metrics.cofire_sums))
    # Intention (Andrew, 2026-11-19: "all stored parts remain remembered"; BUILD_LOG 2167): the rested one
    # keeps its optimizer history, so it learns on exactly as its twin that never rested.
    for _ in range(3):
        net.learn(x, targets)
        twin.learn(x, targets)
    for a, b in zip(net.model.parameters(), twin.model.parameters()):
        assert torch.equal(a, b)


def test_a_rested_network_learns_without_being_woken_by_hand():
    """Intention: learning wakes it — nothing else has to remember to."""
    from behemoth_eye.pairs.fronts import VECTOR
    from behemoth_eye.pairs.pop_net import PopNet
    from behemoth_eye.pairs.rest import rest
    net = PopNet("test:wakes", 3, VECTOR, "cpu", width=6)
    x, targets = torch.randn(8, 6), torch.softmax(torch.randn(8, 3), dim=1)
    net.learn(x, targets)
    net._learned_since_rest = False
    rest(net)
    net.learn(x, targets)
    assert not net.model._metrics_packed
