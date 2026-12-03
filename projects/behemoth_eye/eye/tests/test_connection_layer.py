# WARP3/projects/behemoth_eye/eye/tests/test_connection_layer.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_connection_layer.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye (Eye, tags, node_tags); torch.
#  Description:
#    The connection layer: node tags go on the place but are read only by the
#    master (not the small pairs, not the pooled concept reading); freezing
#    holds the small networks still and comes back after a save.
#  User intention (Andrew, 2026-10-01): "keep the image pixel tagging ... a
#    node connect system"; "freezing of the smaller networks and have just the
#    master train with the action network pairs" (a backup unless proven).
# ============================================================================
from __future__ import annotations

import torch

from projects.behemoth_eye.eye.eye import Eye
from projects.behemoth_eye.eye.heads.shapes import Shape
from projects.behemoth_eye.eye.ladder.looks import Look
from projects.behemoth_eye.eye.tags import TagLayer


def _look() -> Look:
    """Intention: one place on a small picture side."""
    return Look("data", 0, (4.0, 4.0), (1.0, 1.0), 0)


def test_node_tags_are_for_the_master_only():
    """Intention: a node tag changes the node reading, but not what a small pair sees or the pooled concept reading."""
    shape = Shape(2, False)
    tags = TagLayer()
    tags.add("cat", _look(), shape, (8, 8), 1.0, "pair:cat", 0)
    seen_before, _ = tags.seen_by(_look(), shape)
    pooled_before = tags.pooled().clone()
    tags.add("cat#L0N3", _look(), shape, (8, 8), 0.7, "node:cat", 0, node=True)
    seen_after, present = tags.seen_by(_look(), shape)
    assert torch.equal(seen_before, seen_after) and "cat#L0N3" not in present
    assert torch.equal(pooled_before, tags.pooled())
    assert float(tags.node_pooled().abs().sum()) > 0.0


def test_frozen_small_pairs_do_not_learn_and_stay_frozen_after_a_save(tmp_path):
    """Intention: freeze_small holds the concept pairs still; the master still learns; a saved Eye comes back frozen."""
    eye = Eye(device="cpu")
    eye.define("dot", "a dot", "test")
    pair = eye.concepts.pairs["dot"].pair
    assert eye.freeze_small(True) > 0
    assert pair.learn(torch.randn(2, pair.normal.width), ["is", "is"]).get("frozen") is True
    assert "frozen" not in eye.master.learn(torch.randn(1, eye.master.width), torch.zeros(1, 256))
    eye.save(tmp_path / "eye.pt")
    back = Eye.load(tmp_path / "eye.pt", "cpu")
    assert back.settings["small_frozen"] == 1.0 and back.concepts.pairs["dot"].pair.frozen
