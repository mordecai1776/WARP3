# WARP3/projects/single_point_of_truth/spot/analysis.py
#
# ============================================================================
#  Pathway   : WARP3/projects/single_point_of_truth/spot/analysis.py
#  Used by   : report.py (the verdict block), deep.py (end of run), tests.
#              Anything that wants to make an INFERENTIAL claim about a run.
#  Uses      : (stdlib) statistics, math; spot/report.py for row access.
#  Description:
#    THE ONLY PLACE ALLOWED TO SAY SOMETHING IS SIGNIFICANT.
#
#    WHY IT EXISTS. v9 measures 132 cells against five headline numbers, at
#    twelve depths each. That is 660 per-cell tests per rung. Under a complete
#    null, 33 of them come back under p=0.05 every single time the report is
#    drawn, and the report draws it after every cell. A person — or a model —
#    scanning that grid for the biggest number WILL find one, and it will look
#    exactly like a result.
#
#    This is not hypothetical for this project. v8's shape ruler produced 44
#    cells under p=0.05 out of 1,152. Read cell by cell that is "44 models
#    learned to grade by shape". Read correctly it is 3.8% against a null rate
#    of 5% — fewer than chance, and the honest summary of the whole grid was
#    "nothing here". The same grid ALSO contained a real effect, and it was
#    found by aggregating, not by finding the best cell.
#
#    So: aggregate first, correct for multiplicity, and never quote a cell.
#
#    THE THREE TIERS, fixed before the run in docs/ANALYSIS_PLAN.md:
#      PRIMARY      one comparison, stated in advance, alpha 0.05, no
#                   correction because there is exactly one.
#      SECONDARY    a declared family, Benjamini-Hochberg at q=0.05.
#      EXPLORATORY  everything else. Reported, never called significant.
#
#    Benjamini-Hochberg rather than Bonferroni: the secondary family's tests
#    are positively correlated (same cells, same rungs, related measures), and
#    Bonferroni on 30-odd correlated tests would be so conservative that a real
#    dimension effect could not survive it. BH controls the expected proportion
#    of false discoveries, which is the honest thing to control when the point
#    is to decide what to look at next.
#  User intention (Andrew 2026-07-30):
#    "Then resolve the two things" — the second being that 660 per-cell tests
#    invite reading the best cell as a finding.
# ============================================================================
from __future__ import annotations

import math
import statistics as st

# The pre-registered levels. Changing these after a run has started is not a
# refinement, it is a different experiment — say so in BUILD_LOG.md if it
# happens.
PRIMARY_ALPHA = 0.05
SECONDARY_FDR_Q = 0.05


def benjamini_hochberg(pvalues, q: float = SECONDARY_FDR_Q) -> dict:
    """Which of a family of p-values survive at false-discovery rate `q`.

    Returns the rejection flags in the caller's original order, the adjusted
    p-values, and the threshold that was actually applied — the threshold
    because "p < 0.05" and "survived BH at q=0.05 in a family of 30" are
    different claims and the number makes the difference visible.
    """
    items = [(i, float(p)) for i, p in enumerate(pvalues) if p is not None]
    n = len(items)
    if n == 0:
        return {"reject": [], "adjusted": [], "threshold": None, "n": 0,
                "discoveries": 0}
    items.sort(key=lambda t: t[1])
    # step-up: the largest k with p_(k) <= k/n * q
    cut = 0
    for rank, (_i, p) in enumerate(items, start=1):
        if p <= rank / n * float(q):
            cut = rank
    threshold = items[cut - 1][1] if cut else None

    # monotone adjusted p-values, so a family can be reported without the
    # reader having to re-derive the procedure
    adj = [0.0] * n
    running = 1.0
    for rank in range(n, 0, -1):
        _i, p = items[rank - 1]
        running = min(running, p * n / rank)
        adj[rank - 1] = min(1.0, running)

    reject = [False] * len(pvalues)
    adjusted = [None] * len(pvalues)
    for rank, (i, _p) in enumerate(items, start=1):
        reject[i] = rank <= cut
        adjusted[i] = round(adj[rank - 1], 6)
    return {"reject": reject, "adjusted": adjusted, "threshold": threshold,
            "n": n, "discoveries": cut}


def aggregate(values) -> dict:
    """Mean, spread and a one-sample t against zero, over CELLS not rungs.

    THE UNIT OF ANALYSIS IS THE CELL. A cell contributes twelve rows, one per
    rung, and those rows are the same model measured repeatedly — they are not
    twelve independent observations. Pooling them inflates n twelve-fold and
    every t with it. Callers pass one value per cell; `deepest_per_cell` below
    is how that list is built.
    """
    vals = [float(v) for v in values if v is not None]
    n = len(vals)
    if n < 2:
        return {"mean": (vals[0] if n else None), "sd": None, "n": n,
                "t": None, "p": None}
    mean = st.fmean(vals)
    sd = st.stdev(vals)
    if sd < 1e-12:
        return {"mean": mean, "sd": 0.0, "n": n, "t": None, "p": None}
    t = mean / (sd / math.sqrt(n))
    return {"mean": round(mean, 6), "sd": round(sd, 6), "n": n,
            "t": round(t, 3), "p": round(_t_p(t, n - 1), 6)}


def _t_p(t: float, df: int) -> float:
    """Two-sided p for Student's t, from the incomplete beta. No scipy.

    The project runs on a machine with numpy and torch; adding scipy for one
    distribution function would be a dependency the rest of the code does not
    need. This is the standard continued-fraction incomplete beta.
    """
    x = float(df) / (float(df) + float(t) * float(t))
    return max(0.0, min(1.0, _betainc(0.5 * df, 0.5, x)))


def _betainc(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbeta = (math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
             + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return math.exp(lbeta) * _betacf(a, b, x) / a
    return 1.0 - math.exp(lbeta) * _betacf(b, a, 1.0 - x) / b


def _betacf(a: float, b: float, x: float, iters: int = 200) -> float:
    tiny = 1e-30
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    h = d
    for m in range(1, iters + 1):
        m2 = 2 * m
        num = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + num * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + num / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        h *= d * c
        num = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + num * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + num / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 3e-12:
            break
    return h


def deepest_per_cell(rows: list, field: str, arm: str = "ladder",
                     truth: str | None = None, n_nodes: int | None = None):
    """One value per cell — the deepest rung each cell reached.

    A cell is (arm, figure, node width, seed). This is the list `aggregate`
    expects, and building it this way is what stops twelve rungs of one model
    being counted as twelve models.
    """
    best: dict = {}
    for r in rows:
        if str(r.get("arm") or "ladder") != arm:
            continue
        if truth is not None and r.get("truth") != truth:
            continue
        if n_nodes is not None and r.get("n_nodes") != n_nodes:
            continue
        key = (r.get("truth"), r.get("n_nodes"),
               r.get("seed_index", r.get("batch_size")))
        prev = best.get(key)
        if prev is None or (r.get("step") or 0) >= (prev.get("step") or 0):
            best[key] = r
    return [r.get(field) for r in best.values()]


def _rho(xs, ys) -> float | None:
    """Spearman rank correlation, ties averaged.

    Ranks and not raw values, because the swept curve's units are a grade on
    one axis and pixels on the other and no linear form is claimed for either.
    Ties averaged for the reason grade.py and zones.py both carry: without it a
    constant input is handed an arbitrary strict order and correlates
    perfectly with anything.
    """
    pairs = [(float(a), float(b)) for a, b in zip(xs, ys)
             if a is not None and b is not None]
    if len(pairs) < 3:
        return None

    def ranked(vals):
        order = sorted(range(len(vals)), key=lambda i: vals[i])
        out = [0.0] * len(vals)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
                j += 1
            share = (i + j) / 2.0 + 1.0
            for k in range(i, j + 1):
                out[order[k]] = share
            i = j + 1
        return out

    ra = ranked([a for a, _b in pairs])
    rb = ranked([b for _a, b in pairs])
    n = len(pairs)
    ma, mb = sum(ra) / n, sum(rb) / n
    num = sum((a - ma) * (b - mb) for a, b in zip(ra, rb))
    da = math.sqrt(sum((a - ma) ** 2 for a in ra))
    db = math.sqrt(sum((b - mb) ** 2 for b in rb))
    if da < 1e-12 or db < 1e-12:
        return 0.0
    return num / (da * db)


def swept_curve(row: dict, periods) -> list:
    """The grade at each swept surface period, for one row."""
    return [row.get(f"grade_p{str(p).replace('.', '_')}") for p in periods]


def cells_at(rows: list, step: int, arm: str = "ladder") -> list:
    """Rows at EXACTLY one depth, one per cell.

    AT A STATED DEPTH, not "the deepest each cell reached". Once the deep stage
    starts, 24 ladder cells sit at 100,000 while 72 stay at 10,000, and v8
    showed this effect GROWS with depth — so "deepest" would average two
    different quantities and report the result as one.
    """
    out: dict = {}
    for r in rows:
        if str(r.get("arm") or "ladder") != arm:
            continue
        if int(r.get("step") or -1) != int(step):
            continue
        key = (r.get("truth"), r.get("n_nodes"),
               r.get("seed_index", r.get("batch_size")))
        out[key] = r
    return list(out.values())


def primary(rows: list, step: int | None = None) -> dict:
    """THE ONE PRE-REGISTERED RESULT — see docs/ANALYSIS_PLAN.md.

    Does the shape ruler's ordering depend on the surface period? Per cell,
    the rank correlation between rendered surface period and grade across the
    WHOLE swept curve. Tested one-sample against zero over cells, at one
    stated depth.

    A TREND, NOT THE TWO ENDPOINTS, and the difference is not cosmetic. The
    endpoint version — grade at 48 px minus grade at 6 px — passes whenever
    the coarse end is positive and the fine end is anything smaller, INCLUDING
    pure noise. Simulated with a real ruler at the coarse end and nothing at
    all at the fine end, it returned t = +10.2 and read as SUPPORTED. But "the
    figure is unreadable at 6 px" and "the ruler inverts at 6 px" are different
    claims, and only the second is the hypothesis. A rank correlation over five
    rungs cannot be manufactured by one noisy end: noise contributes no
    ordering, it does not contribute a difference.

    One test, one alpha, no correction — there is exactly one primary and it
    was named before the run.
    """
    from spot import patterns
    periods = list(patterns.SURFACE_PERIODS_PX)
    if len(periods) < 3:
        return {"name": "surface-period dependence of the shape ruler",
                "error": "the swept axis is too short for a trend"}
    if step is None:
        from spot.deep import COMMON_DEPTH_TARGET
        step = COMMON_DEPTH_TARGET
    rhos = []
    for r in cells_at(rows, step):
        rho = _rho(periods, swept_curve(r, periods))
        if rho is not None:
            rhos.append(rho)
    out = aggregate(rhos)
    return {
        "name": "surface-period dependence of the shape ruler",
        "statement": (f"per cell, rank correlation of grade with rendered "
                      f"surface period over {len(periods)} rungs "
                      f"({periods[0]}-{periods[-1]} px), one-sample against "
                      f"zero over ladder cells at exactly {step:,} examples"),
        "alpha": PRIMARY_ALPHA,
        "step": int(step),
        "prediction": "positive — the ruler works coarse and inverts fine",
        **out,
        "significant": (out["p"] is not None and out["p"] < PRIMARY_ALPHA
                        and (out["mean"] or 0) > 0),
    }


# The SECONDARY family, declared here so it cannot be widened after the fact.
# Each entry is (label, field, arm). Every one is aggregated over cells, and
# the whole family goes through Benjamini-Hochberg together.
SECONDARY_FAMILY = (
    # THE INVERSION CLAIM, which the primary does NOT make. The primary tests
    # ordered DEPENDENCE on surface period; a curve that is positive at the
    # coarse end and merely NOISE at the fine end has that dependence without
    # inverting anything. "The ruler runs backwards on a fine surface" is the
    # separate, stronger claim, and it is this test: is the grade at the finest
    # swept period below zero in its own right? Read beside
    # `grade_p<finest>_contrast` — a grade at zero because the figure was
    # invisible is not a grade of zero.
    ("ruler inverts at the finest surface", "_finest_grade", "ladder"),
    ("reform above untrained", "reform_excess", "ladder"),
    ("reform registered above untrained", "reform_registered_excess",
     "ladder"),
    ("angle ruler above untrained", "angle_grade_excess", "ladder"),
    ("specificity above untrained", "test_false_alarm_ratio_excess",
     "ladder"),
    ("angle ruler, arm", "angle_grade_excess", "angle"),
    ("reform, arm", "reform_excess", "angle"),
)


def depth_trend(rows: list) -> dict:
    """Does the surface-period trend STRENGTHEN with depth?

    The deep stage's own question, declared as a secondary rather than folded
    into the primary. v8 saw both halves of the split grow monotonically
    (medium +0.029 to +0.113, fine -0.036 to -0.103 from rung 147 to 10,000),
    so the natural temptation is to read the deep cells as "more of the same
    result". They are a different measurement at a different depth and they get
    their own test.

    Paired within cell: the same cell's trend at the deep target minus its
    trend at the common depth. Only cells that reached both contribute.
    """
    from spot import patterns
    from spot.deep import COMMON_DEPTH_TARGET, TARGET_STEPS
    periods = list(patterns.SURFACE_PERIODS_PX)

    def by_cell(step):
        out = {}
        for r in cells_at(rows, step):
            rho = _rho(periods, swept_curve(r, periods))
            if rho is not None:
                out[(r.get("truth"), r.get("n_nodes"),
                     r.get("seed_index", r.get("batch_size")))] = rho
        return out

    shallow, deep = by_cell(COMMON_DEPTH_TARGET), by_cell(TARGET_STEPS)
    paired = [deep[k] - shallow[k] for k in deep if k in shallow]
    return {"label": f"trend strengthens from {COMMON_DEPTH_TARGET:,} to "
                     f"{TARGET_STEPS:,}",
            "field": "grade trend", "arm": "ladder", **aggregate(paired)}


def secondary(rows: list) -> dict:
    """The declared secondary family, corrected together at q=0.05."""
    from spot import patterns
    finest = f"grade_p{str(patterns.SURFACE_PERIODS_PX[0]).replace('.', '_')}"
    results = []
    for label, field, arm in SECONDARY_FAMILY:
        if field == "_finest_grade":
            # tested for being BELOW zero, so the sign is flipped to keep the
            # whole family one-directional and readable
            vals = [(-v if v is not None else None)
                    for v in deepest_per_cell(rows, finest, arm=arm)]
            got = aggregate(vals)
        else:
            got = aggregate(deepest_per_cell(rows, field, arm=arm))
        results.append({"label": label, "field": field, "arm": arm, **got})
    results.append(depth_trend(rows))
    bh = benjamini_hochberg([r["p"] for r in results])
    for r, rej, adj in zip(results, bh["reject"], bh["adjusted"]):
        r["survives_fdr"] = bool(rej)
        r["p_adjusted"] = adj
    return {"family": results, "q": SECONDARY_FDR_Q,
            "discoveries": bh["discoveries"], "threshold": bh["threshold"],
            "family_size": bh["n"]}


def render(rows: list) -> str:
    """The inferential block. Everything above it in the report is descriptive.

    Deliberately short and deliberately last. The grids show where things are;
    this says what may be claimed, and nothing else in the report is allowed to
    make a claim.
    """
    if not rows:
        return "  (no rows yet)"
    out = ["  WHAT MAY BE CLAIMED  (docs/ANALYSIS_PLAN.md, fixed before the "
           "run)", ""]
    p = primary(rows)
    out.append(f"  PRIMARY — {p['name']}")
    out.append(f"    rank correlation with surface period, at exactly "
               f"{p.get('step', 0):,} examples")
    if p.get("n", 0) < 2:
        out.append("    not enough cells at that depth yet")
    else:
        out.append(f"    rho {p['mean']:+.4f} +- {p['sd']:.4f} over {p['n']} "
                   f"cells   t {p['t']:+.2f}   p {p['p']:.4f}")
        out.append("    " + ("SUPPORTED at alpha 0.05"
                             if p["significant"] else
                             "NOT supported at alpha 0.05"))
    out.append("")
    s = secondary(rows)
    out.append(f"  SECONDARY — {s['family_size']} tests, "
               f"Benjamini-Hochberg q={s['q']}, "
               f"{s['discoveries']} discoveries")
    for r in s["family"]:
        if r["n"] < 2:
            out.append(f"    {r['label']:<38s} not enough cells")
            continue
        mark = "*" if r["survives_fdr"] else " "
        out.append(f"  {mark} {r['label']:<38s} {r['mean']:+.4f} "
                   f"(n {r['n']:>3d}, p {r['p']:.4f}, "
                   f"adj {r['p_adjusted']:.4f})")
    out.append("")
    out.append("  Everything else in this report is EXPLORATORY. Per-cell "
               "p-values are not tests:")
    out.append("    132 cells x 5 measures = 660 of them, so ~33 fall under "
               "0.05 under a complete null.")
    return "\n".join(out)
