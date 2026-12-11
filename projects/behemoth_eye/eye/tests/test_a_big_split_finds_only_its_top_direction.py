# WARP3/projects/behemoth_eye/eye/tests/test_a_big_split_finds_only_its_top_direction.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_big_split_finds_only_its_top_direction.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/hierarchy/split.py; torch.
#  Description:
#    Measured 2026-12-10: one learn_sounds turn spent 50 of 71 minutes rebuilding the concept hierarchy, most of it
#    in torch.linalg.eigh working out every direction of a 3,925-name matrix when a split reads only the strongest.
#    A big group must find its top direction without the full solver, and give the same cut and gain as it did;
#    when the top-only answer fails, the group is solved whole (and its fallbacks) as before.
#  User intention (Andrew, 2026-10-16): get everything in working order.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.hierarchy import split  # noqa: E402
split_module = sys.modules["behemoth_eye.eye.hierarchy.split"]  # the module, not the function the package exports


def _kinds(n: int, seed: int = 3) -> torch.Tensor:
    """Intention: n names in three kinds - together inside a kind, apart across kinds - with some noise."""
    g = torch.Generator().manual_seed(seed)
    kind = torch.arange(n) % 3
    w = torch.where(kind.unsqueeze(0) == kind.unsqueeze(1), 1.0, -0.5).double()
    w = w + 0.2 * torch.randn(n, n, generator=g, dtype=torch.float64)
    w = (w + w.T) / 2.0
    w.fill_diagonal_(0.0)
    return w


# Intention: a big group does not ask for every direction.
def test_a_big_group_does_not_ask_for_every_direction(monkeypatch):
    w = _kinds(300)
    side_full, gain_full = split(w)
    calls = []
    real = torch.linalg.eigh

    # Intention: the made-up stand-in's counted, giving the code under test only what this test needs.
    def counted(m, *args, **kwargs):
        calls.append(m.shape[0])
        return real(m, *args, **kwargs)

    monkeypatch.setattr(split_module.torch.linalg, "eigh", counted)
    side, gain = split(w)
    # Intention: the top-only solver solves tiny inner problems of its own; the whole 300-name matrix is never solved.
    assert 300 not in calls, "the full solver was asked for every direction of the whole group"
    assert abs(gain - gain_full) < 1e-9
    assert bool((side * side_full > 0).all()) or bool((side * side_full < 0).all())
    print(f"\n  [OK] 300 names cut without eigh, same gain {gain:.4f}")


# Intention: the top direction is the full solvers top.
def test_the_top_direction_is_the_full_solvers_top():
    w = _kinds(200, seed=7)
    b, _ = split_module.modularity(w)
    b = (b + b.T) / 2.0
    value, vector = split_module.top_direction(b)
    values, vectors = torch.linalg.eigh(b)
    assert abs(value - float(values[-1])) < 1e-6 * float(b.norm())
    assert abs(float(vector @ vectors[:, -1])) > 1.0 - 1e-6
    print(f"\n  [OK] top value {value:.4f} matches eigh {float(values[-1]):.4f}")


# Intention: when the top only answer fails the group is solved whole.
def test_when_the_top_only_answer_fails_the_group_is_solved_whole(monkeypatch):
    w = _kinds(120, seed=5)
    side_ok, gain_ok = split(w)
    calls = []
    real = torch.linalg.eigh

    # Intention: the made-up stand-in's counted, giving the code under test only what this test needs.
    def counted(m, *args, **kwargs):
        calls.append(m.shape[0])
        return real(m, *args, **kwargs)

    # Intention: the made-up stand-in's broken, giving the code under test only what this test needs.
    def broken(*args, **kwargs):
        raise RuntimeError("lobpcg did not converge")

    monkeypatch.setattr(split_module.torch, "lobpcg", broken)
    monkeypatch.setattr(split_module.torch.linalg, "eigh", counted)
    side, gain = split(w)
    assert 120 in calls, "with no top-only answer the whole group should be solved by the full solver"
    assert abs(gain - gain_ok) < 1e-9
    print("\n  [OK] top-only solver failed: solved whole, same gain")
