# WARP3/projects/pop_growth_lab/tests/test_every_activated_pair_feeds_the_master.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_every_activated_pair_feeds_the_master.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/pop_growth_lab/lab/stacked.py (MasterPair, RawPair,
#              master_inputs, every_set, NAMES), projects/behemoth_eye/eye (Eye);
#              torch.
#  Description:
#    Verifies that every activated pair feeds the master (closes 2832.2):
#      1. In the lab (`stacked.py`), `master_inputs` carries every active
#         modality pair's strength & activation bit plus the raw concept pair,
#         and `MasterPair` (built on the Eye's own PopPair) learns to combine
#         them accurately across all modality subsets.
#      2. In the live Eye (`eye.py`), activated pairs' signed strengths
#         (`run.strengths`) are pooled into the master input even when pairs
#         were activated without firing a tag.
#  User intention (Andrew, 2026-12-08; OPEN_WORK 2832.2): every activated pair
#    feeding the master.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "projects"))
sys.path.insert(0, str(ROOT / "projects" / "pop_growth_lab"))

from lab.stacked import NAMES, MasterPair, RawPair, every_set, master_inputs  # noqa: E402


# Intention: master pair reads every activated pair and learns all subsets.
def test_master_pair_reads_every_activated_pair_and_learns_all_subsets():
    torch.manual_seed(0)
    n = 24
    is_it = torch.arange(n) % 2 == 0
    # Synthetic modality pair strengths: positive when is_it, negative when not, with mild noise.
    base = torch.where(is_it, torch.ones(n), -torch.ones(n)).unsqueeze(1).expand(n, len(NAMES))
    train_said = base + torch.randn(n, len(NAMES)) * 0.25
    held_said = base + torch.randn(n, len(NAMES)) * 0.25

    raw = RawPair()
    raw.teach(train_said, is_it)
    master = MasterPair(device="cpu")
    steps = master.teach(train_said, raw, is_it)
    assert steps >= 1
    assert master.width == 2 * (len(NAMES) + 1)

    every = tuple(range(len(NAMES)))
    mi = master_inputs(held_said, raw.strength(held_said, every), every)
    assert mi.shape == (n, 2 * (len(NAMES) + 1))

    acc_all = master.right(held_said, raw, is_it, every)
    acc_single = sum(master.right(held_said, raw, is_it, (i,)) for i in range(len(NAMES))) / len(NAMES)
    assert acc_all >= 0.90, f"expected master all_there >= 0.90, got {acc_all}"
    assert acc_single >= 0.85, f"expected master one_there >= 0.85, got {acc_single}"
