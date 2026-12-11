# WARP3/projects/behemoth_eye/eye/tests/test_a_combination_reads_only_its_own_columns.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_combination_reads_only_its_own_columns.py
#  Used by   : CHECK_FIXES.bat; run_tests.py.
#  Uses      : eye/relations/mixes.py (combined_corr); torch.
#  Description:
#    BUILD_LOG 2808. A combination's correlation with every name is read from
#    the combination's own columns of the covariance, not from a whole-table
#    multiply. The save's mixes spent most of their time in two whole-table
#    multiplies per ask (7824 names: 385 s of a 925 s save). The numbers are
#    the same; only what is read changes.
#  User intention: BUILD_LOG 2808 (the save must not spend most of its time in whole-table multiplies).
# ============================================================================
"""Intention: a combination's correlations come from its own columns and give the same numbers as before."""

import torch

from eye.relations.mixes import combined_corr


class _Gram:
    """Intention: the smallest stand-in for a gram: its names and where each one is."""

    def __init__(self, n: int) -> None:
        """Intention: n names, each at its own place."""
        self.names = [f"n{i}" for i in range(n)]
        self.index = {name: i for i, name in enumerate(self.names)}


def _cov(n: int, seed: int = 3) -> torch.Tensor:
    """Intention: a real (symmetric, non-negative) covariance of n names."""
    g = torch.Generator().manual_seed(seed)
    a = torch.randn(n, 40, generator=g, dtype=torch.float64)
    return a @ a.T / 40


def test_the_numbers_are_the_whole_table_numbers():
    """Intention: the same correlations the whole-table multiply gave, for one name and for a weighted mix."""
    n, cov, gram = 60, _cov(60), _Gram(60)
    for target in ("n7", {"n3": 1.0, "n10": 0.5, "n44": -0.25}, {"n3": 1.0, "missing": 2.0}):
        combo = target if isinstance(target, dict) else {target: 1.0}
        w = torch.zeros(n, dtype=torch.float64)
        for name, weight in combo.items():
            if name in gram.index:
                w[gram.index[name]] = weight
        var = float(w @ cov @ w)
        d = cov.diagonal().clamp(min=0.0).sqrt()
        want = ((cov @ w) / (var ** 0.5 * d.clamp(min=1e-12))).clamp(-1.0, 1.0)
        got = combined_corr(gram, target, cov=cov)
        assert torch.allclose(got, want, atol=1e-12), target


def test_cells_outside_the_combination_are_never_read():
    """Intention: a covariance cell between two names outside the combination plays no part - the old whole-table
    multiply read every cell (and a NaN there spoiled every answer); now only the combination's columns are read."""
    n, gram = 50, _Gram(50)
    clean = _cov(n)
    spoiled = clean.clone()
    inside = [4, 9]
    for i in range(n):
        for j in range(n):
            if i != j and i not in inside and j not in inside:
                spoiled[i, j] = float("nan")
    target = {"n4": 1.0, "n9": -0.5}
    got = combined_corr(gram, target, cov=spoiled)
    assert torch.isfinite(got).all()
    assert torch.allclose(got, combined_corr(gram, target, cov=clean), atol=1e-12)


def test_a_combination_the_gram_never_saw_is_zeros():
    """Intention: no name of the combination in the gram - every correlation is zero, as before."""
    got = combined_corr(_Gram(5), {"absent": 1.0}, cov=_cov(5))
    assert torch.equal(got, torch.zeros(5, dtype=torch.float64))
