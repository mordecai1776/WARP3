# WARP3/projects/behemoth_eye/pairs/tests/test_a_one_node_network_restores_under_a_low_ceiling.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_a_one_node_network_restores_under_a_low_ceiling.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/pairs/pop_net.py (PopNet.restore).
#  Description:
#    A network born at one node has a bank of 2. When its learned
#    grow_threshold falls below 1/2 (it fell to 0.451 live), even that one
#    node is over the birth check's ceiling. Restore must still bring it back,
#    with the learned ceiling unchanged. On the old code restore raised
#    ValueError and train_pairs died (2026-11-22 06:05 UTC). BUILD_LOG 2165.
#  User intention (Andrew): concept pairs are SAVED AND RETRAINED, not thrown
#    away (2026-10-25); "It should never start off with more than a single
#    node" (muse-540).
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

EYE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(EYE.parent))
sys.path.insert(0, str(EYE.parents[1]))

from behemoth_eye.pairs.pop_net import PopNet  # noqa: E402


def test_a_one_node_network_with_a_ceiling_below_half_comes_back() -> None:
    """Intention: the live case - bank 2, one node, grow_threshold 0.451 - restores and keeps 0.451."""
    net = PopNet("one_node_low_ceiling", classes=2, device="cpu")
    assert net.config.graph.node_bank_size == 2 and net.nodes() == 1
    net.config.adaptive.grow_threshold = 0.451
    restored = PopNet.restore(net.kept(), device="cpu")
    assert abs(restored.config.adaptive.grow_threshold - 0.451) < 1e-9
    assert restored.controller.config is restored.config
    assert restored.nodes() == 1
