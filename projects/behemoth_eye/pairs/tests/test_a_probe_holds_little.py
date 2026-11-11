# WARP2/projects/behemoth_eye/pairs/tests/test_a_probe_holds_little.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/pairs/tests/test_a_probe_holds_little.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pairs/pop_net.py (learn, PROBE_ROWS, probe),
#              pairs/ability_probe.py (EACH).
#  Description:
#    One pop network's ability probe holds at most 32 MB of 512-wide rows, and
#    a class-taught batch of 1,500 rows is kept as a sample of PROBE_ROWS rows.
#    (BUILD_LOG: on 2026-11-01 the concept pairs' probes held 7.9 GB on the
#    graphics card at 4096 rows; runner 1836 went from 3.1 GB to 16.4 GB.)
#  User intention (Andrew, 2026-10-02): "then lets fix it" — the memory.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs import pop_net  # noqa: E402
from behemoth_eye.pairs.ability_probe import EACH  # noqa: E402
from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.pop_net import PopNet  # noqa: E402
from behemoth_eye.pairs.targets import normal  # noqa: E402

# Intention: the most one network's probe may hold of the Eye's 512-wide rows.
MOST_BYTES = 32 * 1024 * 1024


def test_one_probe_holds_at_most_32_mb_of_wide_rows():
    """Intention: both halves of the probe full of capped 512-wide float rows stay within 32 MB."""
    assert pop_net.PROBE_ROWS * 512 * 4 * 2 * EACH <= MOST_BYTES


def test_a_1500_row_class_batch_is_kept_as_a_sample():
    """Intention: a batch bigger than the cap but smaller than the old 4096 is sampled, not kept whole."""
    torch.manual_seed(2)
    x = torch.randn(1500, 8)
    net = PopNet("test:probe holds little", 2, VECTOR, "cpu", width=8)
    net.learn(x, normal((x[:, 0] > 0).long(), 2))
    kept = net.probe.batches()[-1][0]
    assert kept.shape == (pop_net.PROBE_ROWS, 8)
    assert kept.shape[0] < 1500
