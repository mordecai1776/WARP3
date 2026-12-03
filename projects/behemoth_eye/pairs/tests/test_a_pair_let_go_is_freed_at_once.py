# WARP3/projects/behemoth_eye/pairs/tests/test_a_pair_let_go_is_freed_at_once.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_a_pair_let_go_is_freed_at_once.py
#  Used by   : pytest (and a plain runner on the VM); CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/pairs (PopNet, PopPair, task_guard,
#              compensate); torch; (stdlib) copy, gc, weakref.
#  Description:
#    A pop network (and so a concept pair) is freed the moment the last hold
#    on it goes, with the garbage collector off — no reference cycle through
#    its guard or its compensated apply_edit. A copied network checks and
#    edits its own copy, not the original.
#  User intention (Andrew, 2026-10-16): "get everything in working order"
#    (build log 326: picture children spent 317 s of 31 min in the collector
#    and still sat at the machine's size).
# ============================================================================
from __future__ import annotations

import copy
import gc
import sys
import weakref
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.pop_net import PopNet  # noqa: E402
from behemoth_eye.pairs.pop_pair import PopPair  # noqa: E402


# Intention: the first optimizer a process builds imports torch._dynamo, and
# that import keeps the frames it ran under (the first network's __init__
# among them) — once per process, not per network. One network is built
# before anything is measured, so what is measured is a network's own holds.
PopNet("free:warm", 2, VECTOR, "cpu", width=8)


def _freed_without_collector(make, part=lambda made: made) -> bool:
    """Intention: build one, drop the only hold with the collector off, and say whether it (or `part` of it) is gone."""
    was = gc.isenabled()
    gc.disable()
    try:
        made = make()
        held = weakref.ref(part(made))
        del made
        return held() is None
    finally:
        if was:
            gc.enable()


def test_a_network_is_freed_without_the_collector():
    """Intention: fails on the old code — the guard and apply_edit held the network strongly."""
    assert _freed_without_collector(lambda: PopNet("free:normal", 2, VECTOR, "cpu", width=8))


def test_a_pair_is_freed_without_the_collector():
    """Intention: what keeping.make_room lets go is a pair, so the pair must go too."""
    for side in ("normal", "inverse"):
        assert _freed_without_collector(
            lambda: PopPair("free:pair", ["is", "is_not"], VECTOR, "cpu", width=8),
            lambda pair, side=side: getattr(pair, side))


def test_a_copied_network_checks_and_edits_its_own_copy():
    """Intention: fails on the old code — a copied model's apply_edit edited the original model."""
    net = PopNet("copy:normal", 2, VECTOR, "cpu", width=8)
    twin = copy.deepcopy(net)
    assert twin.controller.bundle.validation.net is twin
    assert twin.model.apply_edit._model() is twin.model
    assert twin.model.apply_edit._edit().__self__ is twin.model
    assert twin.model.apply_edit._inputs().__self__ is twin
    assert net.controller.bundle.validation.net is net
    assert net.model.apply_edit._model() is net.model


def test_a_copy_of_only_the_controller_still_checks_the_one_network():
    """Intention: eye/tensegrity/trainable.py copies a network's parts without the network; the guard must keep reading that network, not a stale second one."""
    net = PopNet("part:normal", 2, VECTOR, "cpu", width=8)
    memo = {id(net.model): net.model, id(net.optimizer): net.optimizer}
    controller = copy.deepcopy(net.controller, memo)
    assert controller.bundle.validation.net is net
