# WARP3/projects/behemoth_eye/eye/tests/test_apart_is_one_step.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_apart_is_one_step.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye/master_practice.py (apart);
#              archive/2026-10-09_phase4/master_practice_apart_loop_old.py.
#  Description:
#    How apart the master keeps things is worked out in one step, with the
#    same answer the pair-by-pair loop gave.
#  User intention (Andrew): find why the picture work crashes and stalls.
#    2026-10-09, "ok lets get it done" — fix 4.11 of
#    claude/warp2_fix_plan_2026_10_09.md (the live picture child's late
#    dumps were inside that loop).
# ============================================================================
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "projects"))

from behemoth_eye.eye.master_practice import apart  # noqa: E402


def test_the_same_as_the_loop():
    """Intention: random answers and labels, one label alone, all one label — the same numbers."""
    spec = importlib.util.spec_from_file_location("old", ROOT / "archive/2026-10-09_phase4/master_practice_apart_loop_old.py")
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    g = torch.Generator().manual_seed(0)
    for labels in (list("aabbbc"), list("abcdef"), list("aaaa"), list("ab")):
        answers = torch.randn(len(labels), 5, generator=g)
        assert abs(apart(answers, labels) - old.apart(answers, labels)) < 1e-5
