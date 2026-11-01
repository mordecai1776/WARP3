# WARP2/projects/behemoth_eye/pairs/tests/test_the_negative_share_stays_bounded.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/pairs/tests/test_the_negative_share_stays_bounded.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/pairs/inverse_share.py (InverseShare).
#  Description:
#    The negative network's share stays below the normal network's own
#    weight however long it is pushed up, and a batch whose loss is not a
#    number changes nothing and leaves nothing behind.
#  User intention (Andrew, 2026-09-19): the negative is "weighted less".
#    2026-10-09, "ok lets get it done" — fix 4.3 of
#    claude/warp2_fix_plan_2026_10_09.md (check C2: the share reached 1e24 by
#    step 200, then NaN, then was pinned at 0.01 for good, NaN saved).
# ============================================================================
from __future__ import annotations

import math
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs.inverse_share import InverseShare  # noqa: E402


def _batch(seed):
    """Intention: a batch where more of the reversed negative is always better — the case that ran away."""
    g = torch.Generator().manual_seed(seed)
    target = torch.softmax(torch.randn(8, 4, generator=g) * 3, dim=1)
    normal = torch.zeros(8, 4)
    inverse = -torch.log(target + 1e-6)  # reversed, it points straight at the answer
    return normal, inverse, target


def test_the_share_never_reaches_the_normal_networks_weight():
    """Intention: pushed up for 400 batches it stays finite and under one."""
    share = InverseShare()
    for step in range(400):
        share.test(*_batch(step))
        assert math.isfinite(share.share) and share.share < 1.0


def test_a_batch_that_is_not_a_number_changes_nothing():
    """Intention: a NaN loss was folded into every record and pinned the share at its floor."""
    share = InverseShare()
    for step in range(5):
        share.test(*_batch(step))
    before = share.kept()
    normal, inverse, target = _batch(9)
    share.test(normal, inverse * float("nan"), target)
    assert share.kept() == before
    assert all(r is None or math.isfinite(r) for r in share.kept()["records"])


def test_a_saved_share_that_is_not_a_number_starts_again():
    """Intention: the NaN saved with a pair is not carried into the next run."""
    made = InverseShare.restore({"share": float("nan"), "records": [float("nan")] * 5, "batches": 9})
    assert math.isfinite(made.share) and all(r is None for r in made.records)
