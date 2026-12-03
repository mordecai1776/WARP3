# WARP3/warp2/ui/tests/test_snapshot_shows_blocks_small.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/ui/tests/test_snapshot_shows_blocks_small.py
#  Used by   : pytest.
#  Uses      : warp2/ui/snapshot.py (_shown).
#  Description:
#    The window is shown a training block without its concept-space map and
#    pair table; everything else in the node, and nodes without them, are
#    passed through unchanged.
#  User intention (Andrew, 2026-10-02): "Then do so" — cut what filled the
#    machine's memory (the window held 28.9 GB from a 3.46 GB snapshot).
# ============================================================================
from __future__ import annotations

from warp2.ui.snapshot import _shown


def test_a_block_is_shown_without_its_pair_map():
    node = {"id": "block:1", "kind": "training_block",
            "details": {"intent": "x", "signals": {"net_gain": 0.2, "concept_space_map": {"a": {}, "b": {}},
                                                   "concept_space_pairs": {"combo_gain": "AAAA"}}}}
    shown = _shown(node)
    assert shown["details"]["signals"] == {"net_gain": 0.2, "concept_space_items": 2}
    assert shown["details"]["intent"] == "x"
    assert "concept_space_map" in node["details"]["signals"]


def test_other_nodes_pass_unchanged():
    node = {"id": "concept:cat", "details": {"definition": "a cat"}}
    assert _shown(node) is node
    assert _shown({"id": "x"}) == {"id": "x"}
