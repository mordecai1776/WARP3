"""THE INFERENCE RULES ARE THEMSELVES TESTED.

v9 draws 660 per-cell p-values per rung. Under a complete null ~33 of them sit
under 0.05 every time the report renders, and v8 already produced 44 out of
1,152 — which read cell-by-cell looks like 44 discoveries and read correctly is
3.8% against a 5% null rate.

spot/analysis.py is the only module allowed to say something is significant, so
its arithmetic is checked against published values rather than trusted.
"""
import random

import pytest

from spot import analysis


# --- the distribution, against known values ---------------------------------

@pytest.mark.parametrize("t, df, expected", [
    (2.000, 10, 0.07339),
    (2.228, 10, 0.05000),
    (1.000, 5, 0.36320),
    (3.169, 15, 0.00636),
    (0.000, 8, 1.00000),
])
def test_t_distribution_matches_published_values(t, df, expected):
    assert analysis._t_p(t, df) == pytest.approx(expected, abs=1e-4)


def test_t_p_is_symmetric_and_bounded():
    for t in (0.5, 2.0, 7.0):
        assert analysis._t_p(t, 12) == pytest.approx(analysis._t_p(-t, 12))
        assert 0.0 <= analysis._t_p(t, 12) <= 1.0


# --- Benjamini-Hochberg -----------------------------------------------------

def test_bh_reproduces_the_1995_worked_example():
    """Benjamini & Hochberg (1995), Table 1: four discoveries at q=0.05."""
    ps = [0.0001, 0.0004, 0.0019, 0.0095, 0.0201, 0.0278, 0.0298, 0.0344,
          0.0459, 0.3240, 0.4262, 0.5719, 0.6528, 0.7590, 1.000]
    got = analysis.benjamini_hochberg(ps, q=0.05)
    assert got["discoveries"] == 4
    assert got["threshold"] == pytest.approx(0.0095)
    assert got["reject"][:4] == [True] * 4
    assert not any(got["reject"][4:])


def test_bh_holds_the_false_discovery_rate_on_pure_null_families():
    """The property the whole procedure is for. Without it, six correlated
    secondary tests would produce a discovery in roughly a quarter of runs."""
    rng = random.Random(0)
    families = 2000
    with_a_discovery = sum(
        1 for _ in range(families)
        if analysis.benjamini_hochberg(
            [rng.random() for _ in range(6)], q=0.05)["discoveries"])
    assert with_a_discovery / families < 0.08     # bounded at q, 5.2% observed


def test_bh_is_never_more_lenient_than_the_raw_p():
    ps = [0.001, 0.02, 0.03, 0.2, 0.5]
    got = analysis.benjamini_hochberg(ps, q=0.05)
    for raw, adj in zip(ps, got["adjusted"]):
        assert adj >= raw - 1e-12


def test_bh_adjusted_values_are_monotone():
    ps = [0.001, 0.004, 0.019, 0.095, 0.201]
    adj = analysis.benjamini_hochberg(ps)["adjusted"]
    assert adj == sorted(adj)


def test_bh_handles_an_empty_or_all_missing_family():
    assert analysis.benjamini_hochberg([])["discoveries"] == 0
    assert analysis.benjamini_hochberg([None, None])["n"] == 0


# --- the unit of analysis ---------------------------------------------------

def _rows(seeds=4, rungs=(100, 1000, 10000), effect=0.02, spread=0.15):
    rng = random.Random(1)
    out = []
    for fig in ("cube", "octahedron"):
        for n in (1, 2):
            for s in range(seeds):
                base = rng.gauss(effect, spread)     # THIS CELL's value
                for step in rungs:
                    out.append({"arm": "ladder", "truth": fig, "n_nodes": n,
                                "seed_index": s, "step": step,
                                "reform_excess": base + rng.gauss(0, 0.005)})
    return out


def test_one_row_per_cell_not_one_per_rung():
    """Twelve rungs of one model are one model measured twelve times. Pooling
    them inflates n and every t with it — measured, +2.73 becomes +4.89 on data
    whose true per-cell effect is identical."""
    rows = _rows()
    per_cell = analysis.deepest_per_cell(rows, "reform_excess")
    assert len(per_cell) == 2 * 2 * 4               # figures x nodes x seeds
    pooled = analysis.aggregate([r["reform_excess"] for r in rows])
    honest = analysis.aggregate(per_cell)
    assert pooled["n"] == 3 * honest["n"]
    assert abs(pooled["t"]) > abs(honest["t"])


def test_deepest_rung_is_the_one_taken():
    rows = [{"arm": "ladder", "truth": "cube", "n_nodes": 1, "seed_index": 0,
             "step": s, "reform_excess": s / 10000.0}
            for s in (100, 1000, 10000)]
    assert analysis.deepest_per_cell(rows, "reform_excess") == [1.0]


def test_the_arm_is_not_mixed_into_the_ladder():
    rows = _rows() + [{"arm": "angle", "truth": "cross4", "n_nodes": 3,
                       "seed_index": 0, "step": 10000,
                       "reform_excess": 99.0}]
    assert 99.0 not in analysis.deepest_per_cell(rows, "reform_excess")
    assert analysis.deepest_per_cell(
        rows, "reform_excess", arm="angle") == [99.0]


def test_aggregate_refuses_to_invent_a_spread_from_one_cell():
    got = analysis.aggregate([0.5])
    assert got["n"] == 1 and got["sd"] is None and got["p"] is None


# --- the plan is what the code does -----------------------------------------

def _swept_rows(curve, n_cells=24, step=None, jitter=0.03, seed=2):
    """Cells whose swept grade curve follows `curve`, plus noise."""
    from spot import patterns, deep
    if step is None:
        step = deep.COMMON_DEPTH_TARGET
    rng = random.Random(seed)
    rows = []
    for i in range(n_cells):
        r = {"arm": "ladder", "truth": f"f{i % 6}", "n_nodes": 1 + i % 4,
             "seed_index": i // 6, "step": step}
        for p, g in zip(patterns.SURFACE_PERIODS_PX, curve):
            r[f"grade_p{str(p).replace('.', '_')}"] = (
                None if g is None else g + rng.gauss(0, jitter))
        rows.append(r)
    return rows


def test_the_primary_is_a_trend_over_the_whole_swept_curve():
    """Ordered dependence on surface period, not two endpoints."""
    got = analysis.primary(_swept_rows([-0.10, -0.05, 0.0, 0.07, 0.11]))
    assert got["alpha"] == analysis.PRIMARY_ALPHA
    assert got["mean"] > 0.5 and got["significant"]
    assert "rank correlation" in got["statement"]


def test_the_primary_is_not_fooled_by_one_noisy_end():
    """THE FAILURE THE ENDPOINT VERSION HAD.

    Grade at the coarsest period minus grade at the finest passes whenever the
    coarse end is positive and the fine end is anything smaller — INCLUDING
    pure noise. Simulated with a real ruler coarse and nothing at all fine, it
    returned t = +10.2 and read SUPPORTED. But "the figure is unreadable at
    6 px" and "the ruler inverts at 6 px" are different claims and only the
    second is the hypothesis. Noise carries no ORDERING, so a rank correlation
    over five rungs cannot be built out of it — the trend must be carried by
    the middle rungs too.
    """
    ordered = analysis.primary(_swept_rows([-0.10, -0.05, 0.0, 0.07, 0.11]))
    noisy_end = analysis.primary(
        _swept_rows([0.0, 0.0, 0.0, 0.0, 0.11], jitter=0.05))
    assert ordered["mean"] > noisy_end["mean"] + 0.3, (
        "a single elevated endpoint is scoring like a real trend")


def test_the_primary_rejects_a_flat_curve():
    got = analysis.primary(_swept_rows([0.0] * 5, jitter=0.05))
    assert not got["significant"]


def test_the_primary_rejects_a_backwards_trend():
    """Direction is predicted. Ordered the other way is not support."""
    got = analysis.primary(_swept_rows([0.11, 0.07, 0.0, -0.05, -0.10]))
    assert got["mean"] < 0 and not got["significant"]


def test_the_primary_is_evaluated_at_one_stated_depth():
    """'Deepest rung' would mix 10,000-example cells with 100,000-example ones
    once the deep stage starts, and v8 showed this effect GROWS with depth —
    so that would average two different quantities and report one."""
    from spot import deep
    shallow = _swept_rows([-0.10, -0.05, 0.0, 0.07, 0.11], n_cells=24)
    deeper = [dict(r, step=deep.TARGET_STEPS) for r in shallow[:8]]
    got = analysis.primary(shallow + deeper)
    assert got["step"] == deep.COMMON_DEPTH_TARGET
    assert got["n"] == 24, "cells from another depth leaked into the primary"


def test_cells_at_takes_one_row_per_cell_at_exactly_that_step():
    rows = [{"arm": "ladder", "truth": "cube", "n_nodes": 1, "seed_index": 0,
             "step": s} for s in (1000, 10000, 100000)]
    assert len(analysis.cells_at(rows, 10000)) == 1
    assert analysis.cells_at(rows, 10000)[0]["step"] == 10000
    assert analysis.cells_at(rows, 12345) == []


def test_spearman_handles_ties_and_constants():
    """A constant input must not correlate perfectly with anything — the same
    defect grade.py and zones.py were both fixed for."""
    assert analysis._rho([1, 2, 3, 4], [7, 7, 7, 7]) == 0.0
    assert analysis._rho([1, 2, 3, 4], [1, 2, 3, 4]) == pytest.approx(1.0)
    assert analysis._rho([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    assert analysis._rho([1, 2], [1, 2]) is None       # too few points


def test_the_secondary_family_is_fixed_and_corrected_together():
    """Declared in code so it cannot be widened after seeing the data."""
    assert len(analysis.SECONDARY_FAMILY) >= 4
    got = analysis.secondary(_rows())
    assert got["q"] == analysis.SECONDARY_FDR_Q
    # the declared family plus the depth-trend test appended by secondary()
    assert len(got["family"]) == len(analysis.SECONDARY_FAMILY) + 1
    for entry in got["family"]:
        assert "survives_fdr" in entry and "p_adjusted" in entry


def test_inversion_is_a_separate_claim_from_dependence():
    """The primary tests whether the ruler DEPENDS on surface period. Whether
    it actually runs BACKWARDS at the fine end is a stronger, separate claim,
    and it is in the secondary family under its own name."""
    labels = [lab for lab, _f, _a in analysis.SECONDARY_FAMILY]
    assert any("inverts" in lab for lab in labels)


def test_render_says_what_is_exploratory():
    text = analysis.render(_rows())
    assert "PRIMARY" in text and "SECONDARY" in text
    assert "EXPLORATORY" in text
    assert "660" in text          # the multiplicity is stated, not implied
