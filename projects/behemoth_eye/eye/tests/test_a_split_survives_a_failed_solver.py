# WARP3/projects/behemoth_eye/eye/tests/test_a_split_survives_a_failed_solver.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_split_survives_a_failed_solver.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/hierarchy/split.py; torch.
#  Description:
#    On 2026-11-18 16:22 UTC train_chat ended in error because
#    torch.linalg.eigh "failed to converge" inside one hierarchy split. A
#    split must give the same cut when torch's solver fails (numpy's is asked), and must not
#    cut (nor end the step) when the relations hold NaN.
#  User intention (Andrew, 2026-10-16): get everything in working order.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.hierarchy import split  # noqa: E402
split_module = sys.modules["behemoth_eye.eye.hierarchy.split"]  # the module, not the function the package exports


def _two_kinds() -> torch.Tensor:
    """Intention: names 0,1 go together, names 2,3 go together, the two kinds apart."""
    w = torch.tensor([[0.0, 1.0, -1.0, -1.0],
                      [1.0, 0.0, -1.0, -1.0],
                      [-1.0, -1.0, 0.0, 1.0],
                      [-1.0, -1.0, 1.0, 0.0]], dtype=torch.float64)
    return w


def test_the_same_cut_when_the_full_solver_fails(monkeypatch):
    side_ok, gain_ok = split(_two_kinds())

    def broken(_):
        raise getattr(torch.linalg, "LinAlgError", RuntimeError)("linalg.eigh: The algorithm failed to converge")

    monkeypatch.setattr(split_module.torch.linalg, "eigh", broken)
    side, gain = split(_two_kinds())
    assert gain > 0.0 and abs(gain - gain_ok) < 1e-9
    assert bool((side * side_ok > 0).all()) or bool((side * side_ok < 0).all())
    assert side[0] == side[1] and side[2] == side[3] and side[0] != side[2]
    print(f"\n  [OK] solver failed, same cut found, gain {gain:.3f}")


def test_relations_holding_nan_are_not_cut_and_do_not_end_the_step():
    w = _two_kinds()
    w[0, 1] = float("nan")
    side, gain = split(w)
    assert gain == 0.0 and bool((side > 0).all())
    print("\n  [OK] NaN relations: no cut, no crash")
