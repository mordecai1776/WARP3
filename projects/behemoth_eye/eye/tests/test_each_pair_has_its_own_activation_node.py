# WARP3/projects/behemoth_eye/eye/tests/test_each_pair_has_its_own_activation_node.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_each_pair_has_its_own_activation_node.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/activation.py (NodeStore, ActivationNodes, REST),
#              eye/eye.py (Eye), eye/heads (Metadata).
#  Description:
#    BUILD_LOG 2253. Activation is no longer one layer over all pairs: each pair has its own detached node, held in
#    one store that both sides of the master read. Checks: teaching one node moves only that node, and moves it
#    exactly across its undecided point; a new pair takes nothing from the others; a new Eye gives every pair a node
#    and the action side may wake every concept; the store comes back as it was kept; the old layer teaches a node
#    until the node agrees more than it disagrees, then the node decides.
#  User intention (Andrew, 2026-11-25 18:27): "change the activation from a layer to single detached activation
#    node for all concept network pair and have all networks be able to be used on both sides of the master network".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.activation import ActivationNodes, NodeStore  # noqa: E402


def _state(seed: int, width: int = 16) -> torch.Tensor:
    """Intention: a fixed made-up state to read."""
    return torch.randn(width, generator=torch.Generator().manual_seed(seed))


def test_teaching_one_node_moves_it_across_and_no_other():
    store = NodeStore(16)
    for name in ("a", "b", "c"):
        store.add(name)
    x = _state(1)
    before = store.answers(x, ["a", "b", "c"])
    assert all(abs(p - 0.5) < 1e-6 for p in before.values())   # untaught: at the undecided middle
    w_b, w_c = store.w[store.at["b"]].clone(), store.w[store.at["c"]].clone()
    assert store.teach(x, ["a"], False) == 1
    after = store.answers(x, ["a", "b", "c"])
    assert abs(after["a"] - 0.25) < 1e-4            # exactly halfway between nothing and the middle
    assert torch.equal(store.w[store.at["b"]], w_b) and torch.equal(store.w[store.at["c"]], w_c)
    assert store.teach(x, ["a"], False) == 0         # already on the right side: not moved
    assert store.teach(x, ["a"], True) == 1
    assert abs(store.answers(x, ["a"])["a"] - 0.75) < 1e-4   # halfway between the middle and sure


def test_a_new_pair_takes_nothing_from_the_others():
    side = ActivationNodes("concepts", 16)
    side.join("a")
    x = _state(2)
    side.store.teach(x, ["a"], False)
    was = side.shares(x)["a"]
    side.join("b")
    now = side.shares(x)
    assert abs(now["a"] - was) < 1e-6 and not side.fires(now, "a") and side.fires(now, "b")


def test_each_side_reads_only_its_own_pairs_nodes():
    """Intention (BUILD_LOG 2279): one store holds both sides' nodes; a side reads only its own - a concept has no
    node on the action side (the master's order places it there)."""
    store = NodeStore(16)
    concepts = ActivationNodes("concepts", 16, store=store)
    actions = ActivationNodes("actions", 16, store=store)
    concepts.join("bright")
    actions.join("say")
    assert concepts.among() == ["bright"] and actions.among() == ["say"]
    assert "bright" not in actions.shares(_state(3))


def test_the_store_comes_back_as_it_was_kept():
    store = NodeStore(16)
    for name in ("a", "b"):
        store.add(name)
    x = _state(4)
    store.teach(x, ["b"], True)
    back = NodeStore.restore(store.kept())
    assert back.names == store.names and back.answers(x, ["a", "b"]) == store.answers(x, ["a", "b"])
    assert bool(back.taken[back.at["b"]]) and not bool(back.taken[back.at["a"]])


class _OldLayer:
    """Intention: the old layer as a teacher - it gives `a` the share it is set to."""

    seen = 1
    classes = ["a", "rest"]
    share = 0.0

    def read(self, x):
        return [{"a": self.share, "rest": 1.0 - self.share}]


def test_a_node_takes_over_only_after_agreeing_on_a_yes_and_on_a_no():
    side = ActivationNodes("concepts", 16)
    side.join("a")
    side.pair = _OldLayer()
    x, at = _state(5), side.store.at["a"]
    for _ in range(5):                                   # however often it agrees on "no" alone, it waits
        assert not side.fires(side.shares(x), "a")
    assert not bool(side.store.taken[at])
    side.pair.share = 1.0
    assert side.fires(side.shares(x), "a")               # the teacher's yes is used while the node waits
    side.shares(x)                                       # now it has agreed on a yes too: it takes over
    assert bool(side.store.taken[at])
    side.pair = None
    assert side.fires(side.shares(x), "a")               # the node alone says what the teacher last taught


def test_nodes_kept_before_the_rule_and_never_taught_wait_on_the_teacher_again():
    store = NodeStore(16)
    store.add("a")
    store.taken[0], store.agree[0], store.b[0] = True, 1, -3.0
    kept = store.kept()
    del kept["said_yes"], kept["said_no"]
    back = NodeStore.restore(kept)
    assert not bool(back.taken[0]) and float(back.b[0]) == 0.0


def test_a_new_eye_gives_every_pair_its_own_node():
    from behemoth_eye.eye import Eye, Metadata
    eye = Eye(slots=4, device="cpu")
    eye.define("bright", "a lot of light", "Andrew")
    assert "bright" in eye.concept_activation.own and "bright" in eye.activation_nodes.at
    assert eye.action_activation.store is eye.activation_nodes
    assert "bright" not in eye.action_activation.among()     # BUILD_LOG 2279: no concept node on the action side
    rng = np.random.default_rng(0)
    data = np.clip(rng.normal(200, 30, (3, 24, 24)), 0, 255).astype(np.uint8)
    seen = eye.see(eye.heads.take("picture", data, Metadata("picture")))
    assert seen is not None
