# WARP3/projects/behemoth_eye/pairs/tests/test_the_growth_controller_is_saved.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_the_growth_controller_is_saved.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/pairs/pop_net.py (PopNet.kept, restore).
#  Description:
#    A network brought back from its save has its growth controller's memory
#    too — the averaged pressures it decides growth and pruning by, and when
#    it last edited — so a restart does not edit on one batch's raw pressure.
#  User intention (Andrew): nothing learned is lost on a restart. 2026-10-09,
#    "ok lets get it done" — fix 4.9 of claude/warp2_fix_plan_2026_10_09.md
#    (check C5: the case that once pruned 77 nodes to 9).
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.pop_net import BATCHES_PER_EPOCH, PopNet  # noqa: E402


def test_the_controllers_averages_come_back():
    """Intention: trained past an epoch turn, saved, restored — the same averaged pressures."""
    torch.manual_seed(0)
    net = PopNet("test:controller", 4, VECTOR, "cpu", width=8)
    x = torch.randn(32, 8)
    for _ in range(2 * BATCHES_PER_EPOCH + 1):
        net.learn_values(x, torch.tanh(x[:, :4]))
    before = dict(net.controller._pressure_ema)
    assert before
    again = PopNet.restore(net.kept(), "cpu")
    assert again.controller._pressure_ema == before
    assert again.controller._current_epoch == net.controller._current_epoch
