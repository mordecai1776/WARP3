# WARP2/projects/behemoth_eye/pairs/tests/test_compensation_reads_a_level_at_once.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/pairs/tests/test_compensation_reads_a_level_at_once.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/pairs/compensate.py (stand_in);
#              archive/2026-10-09_phase4/compensate_per_node_old.py (the old
#              node-at-a-time version, as the reference).
#  Description:
#    The stand-in for a removed node is found for the whole level at once and
#    gives the same answer as asking node by node did.
#  User intention (Andrew): growth must not stall the card. 2026-10-09, "ok
#    lets get it done" — fix 4.9 of claude/warp2_fix_plan_2026_10_09.md
#    (check C10: a round trip to the card per node on every growth edit).
# ============================================================================
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "projects"))

from behemoth_eye.pairs.compensate import stand_in  # noqa: E402


def _old():
    """Intention: the archived node-at-a-time stand_in."""
    spec = importlib.util.spec_from_file_location("old", ROOT / "archive/2026-10-09_phase4/compensate_per_node_old.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.stand_in


def test_the_same_stand_in_as_node_by_node():
    """Intention: on random outputs, a flat node among them, the same node, scale and constant."""
    old = _old()
    for seed in range(20):
        g = torch.Generator().manual_seed(seed)
        outputs = torch.randn(64, 9, generator=g)
        outputs[:, 3] = 0.5  # a node that does not vary
        outputs[:, 0] = 2.0 * outputs[:, 5] + 0.1 * torch.randn(64, generator=g)
        new, was = stand_in(outputs, 0, [1, 2, 3, 4, 5, 6]), old(outputs, 0, [1, 2, 3, 4, 5, 6])
        assert new[0] == was[0]
        assert all(abs(a - b) < 1e-5 for a, b in zip(new[1:], was[1:]))


def test_a_flat_removed_node_is_kept_as_a_constant():
    """Intention: nothing to explain — no stand-in, its mean kept."""
    outputs = torch.zeros(8, 3)
    outputs[:, 0] = 0.25
    assert stand_in(outputs, 0, [1, 2])[0] is None
