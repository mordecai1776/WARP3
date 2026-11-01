# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_expressible.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_expressible.py
#  Used by   : pytest.
#  Uses      : spot/{expressible,motion,scene,config,solids}.py.
#  Description:
#    THE DUAL SCALE CURVE, AND THE FOUR DEFECTS IT ALREADY HAD.
#
#    Every test in the second half of this file is a defect that was live and
#    was caught by building the curve rather than by reasoning about it. They
#    are written as tests so they cannot come back:
#
#      the weight field charged a rival pixel that MISSED the figure 45x what
#      one of the figure's own pixels was worth, turning a plain overlap of
#      0.079 into 0.004;
#
#      `max(best or 1.0, 1e-6)` read a true zero as falsy and reported the
#      sphere as having no fine structure at all;
#
#      orientations were redrawn at every rung, so `contain` ROSE with size —
#      geometrically impossible, and it means the curve was a fresh sample at
#      each rung rather than a function of size;
#
#      and the two arms used different window placements, which manufactured a
#      false violation on all four test figures at once.
#
#    THE ROSTER HERE IS SMALL ON PURPOSE. The statistic is O(figures^2) and the
#    full 23-figure table takes about half a minute; these run on four figures
#    spanning 1D to 5D, which is enough to exercise every path. The full table
#    is built by the run's own preflight (spot/run_all.scale_preflight) where
#    its cost belongs.
#  User intention (Andrew 2026-08-02): "lets do a dual from a top down and
#    expected bottom up of capability to express in the pixel field", and
#    "it has to be weighted to the small devations of its smallest parts."
# ============================================================================
from __future__ import annotations

import numpy as np
import pytest

from spot import expressible as ex
from spot import motion, solids
from spot.config import SpotConfig

# 1D through 5D, sparse through dense, and one edge-count twin pair.
ROSTER = ("segment", "triangle", "cube", "octahedron", "hypercube5")
FRAME = 384


@pytest.fixture(scope="module")
def curve():
    return ex.curve(FRAME, roster=ROSTER)


# --------------------------------------------------------------------------
#  THE TWO ARMS DO WHAT THEY ARE NAMED
# --------------------------------------------------------------------------

def test_the_bottom_up_arm_rises_from_nothing_to_nearly_everything(curve):
    """At 2 px every figure is the same handful of pixels; by the frame each is
    itself. If this is flat, the curve is measuring nothing."""
    for f in ROSTER:
        vals = [p["express"] for p in curve[f] if p["express"] is not None]
        # THE CLAIM IS THE RISE, NOT AN ABSOLUTE STARTING VALUE. It used to
        # assert the first rung read below 0.55; with an anti-aliased stroke
        # even a 2 px figure carries some sub-pixel structure and a triangle
        # starts at 0.635, so a fixed start would fail for a reason that is not
        # about the curve being flat. What must hold is that the arm CLIMBS —
        # if it does not, the measurement is not measuring size.
        assert max(vals) > 0.75, (f, max(vals))
        assert max(vals) - vals[0] > 0.25, (f, vals[0], max(vals))


def test_the_top_down_arm_is_one_inside_the_frame_and_falls_outside(curve):
    for f in ROSTER:
        inside = [p["contain"] for p in curve[f] if p["px"] <= FRAME]
        assert all(v == 1.0 for v in inside), f
        far = [p["contain"] for p in curve[f] if p["px"] > FRAME * 8]
        assert far and max(far) < 0.2, (f, max(far) if far else None)


def test_contain_never_rises_with_size(curve):
    """GEOMETRY, NOT A HOPE: a larger figure cannot put more of itself inside a
    fixed window. This is the check that replaced a false `express <= contain`
    bound, and it is the one that caught per-rung orientation redraw."""
    for f in ROSTER:
        v = [p["contain"] for p in curve[f]]
        for a, b in zip(v, v[1:]):
            assert b <= a + 1e-9, (f, a, b)


def test_capability_is_whichever_arm_binds(curve):
    for f in ROSTER:
        for p in curve[f]:
            if p["express"] is not None:
                assert p["capable"] == pytest.approx(
                    min(p["express"], p["contain"]), abs=1e-6)


# --------------------------------------------------------------------------
#  EVERY FIGURE GETS A FLOOR, AND THE FLOORS ORDER BY COMPLEXITY
# --------------------------------------------------------------------------

def test_every_figure_has_a_readable_band(curve):
    for f in ROSTER:
        c = ex.crossing(curve[f])
        assert c["floor_px"] is not None, f
        assert c["ceiling_px"] is not None, f
        assert c["floor_px"] < c["ceiling_px"], (f, c)


def test_a_denser_figure_needs_more_pixels_to_be_itself(curve):
    """THE WHOLE REASON THE FLOOR IS PER FIGURE. A segment is unmistakably
    itself at a few pixels; a 5D hypercube is not. One global 16 px floor
    trained one of those well inside its readable range and the other well
    below it, and a ladder read across those cells was comparing rungs that did
    not mean the same thing."""
    fl = {f: ex.crossing(curve[f])["floor_px"] for f in ROSTER}
    assert fl["segment"] < fl["triangle"] < fl["hypercube5"], fl
    assert fl["hypercube5"] > 3 * fl["segment"], fl


def test_the_floor_is_where_capability_actually_crosses(curve):
    for f in ROSTER:
        c = ex.crossing(curve[f])
        below = ex.read_at(curve[f], c["floor_px"] * 0.6)
        at = ex.read_at(curve[f], c["floor_px"])
        assert at == pytest.approx(ex.DISTINCT_FLOOR, abs=0.02), (f, at)
        assert below < ex.DISTINCT_FLOOR, (f, below)


# --------------------------------------------------------------------------
#  THE FADED SEARCH
# --------------------------------------------------------------------------

def test_the_search_reaches_far_past_the_frame_and_stops_itself(curve):
    px = [p["px"] for p in curve["cube"]]
    assert px[-1] > FRAME * 100, px[-1]
    assert px[-1] < ex.HORIZON_PX, "the settle condition never fired"


def test_the_fill_fades(curve):
    """Resolution follows where the answer is still changing. If the far
    decades carry as many points as the near ones, it is not a faded search,
    it is an expensive uniform one."""
    px = [p["px"] for p in curve["cube"] if p["rung"] == "fill"]
    edge = FRAME * ex.NEAR_TOP_FRAMES
    per_decade = []
    while edge < max(px):
        per_decade.append(len([x for x in px if edge <= x < edge * 10]))
        edge *= 10
    assert len(per_decade) >= 3, per_decade
    for a, b in zip(per_decade, per_decade[1:]):
        assert b <= a, per_decade
    assert per_decade[0] > per_decade[-1], per_decade


def test_the_ladder_carries_the_decade_anchors_and_the_critical_sizes(curve):
    kinds = {p["rung"] for p in curve["cube"]}
    assert {"near", "anchor", "fill"} <= kinds, kinds


def test_the_horizon_is_the_observable_universe_in_planck_lengths():
    """"to a reasonibal limit in known space from reaserch" — a raster cannot
    be wider than the universe nor finer than the Planck length, so the search
    stops there rather than at a round number somebody liked."""
    assert ex.HORIZON_PX == pytest.approx(5.4e61, rel=0.05)


# --------------------------------------------------------------------------
#  THE WEIGHTING — "the small deviations of its smallest parts"
# --------------------------------------------------------------------------

def test_fine_structure_outweighs_bulk():
    """An isolated stroke must be worth more per pixel than one buried in a
    tangle, or the weighting is not doing the thing it is named for."""
    m = np.zeros((64, 64), dtype=bool)
    m[10, 5:60] = True                      # a lone line: fine
    m[40:56, 20:36] = True                  # a solid block: bulk
    w = ex.fine_weights(m, 3.0)
    assert w[10, 30] > 4 * w[48, 28], (w[10, 30], w[48, 28])


def test_a_rival_pixel_that_misses_is_not_charged_more_than_one_that_hits():
    """THE DEFECT, AS A TEST. The weight field is 1/(1 + local ink), so a pixel
    FAR from my ink scores ~0.94 and one ON it scores ~0.02. Weighting the
    union by that field charged every rival miss 45x what one of my own pixels
    was worth, and a plain overlap of 0.079 came back as 0.004.

    A miss is charged at MY AVERAGE RATE, so the weighted overlap agrees with
    the plain one whenever my ink is uniformly fine — and departs from it only
    where fineness varies WITHIN the ink, which is the whole point.
    """
    a = np.zeros((64, 64), dtype=bool)
    b = np.zeros((64, 64), dtype=bool)
    a[30, 10:50] = True
    b[30, 10:30] = True                     # half of it, same line, no bulk
    ra, rb = ex.ink_record(a.astype(np.float32)), ex.ink_record(b.astype(np.float32))
    w = ex.fine_weights(ra["c"].reshape(64, 64) >= 0.5, 3.0).ravel()
    got = ex.fine_overlap(ra, rb, w)
    # the plain grey overlap, min/max — what the weighting must reduce to when
    # the ink is uniformly fine
    inter = float(np.minimum(ra["c"], rb["c"]).sum())
    plain = inter / (ra["n"] + rb["n"] - inter)
    assert got == pytest.approx(plain, abs=0.05), (got, plain)


def test_finest_feature_reports_zero_structure_as_zero_not_as_one():
    """`max(best or 1.0, 1e-6)` reads a true 0.0 as falsy and returns the
    FALLBACK — so a figure with no fine structure came back claiming maximal
    fine structure. The sphere read 1.000000."""
    for f in ROSTER + ("sphere", "circle"):
        v = ex.finest_feature(f)
        assert 0.0 < v <= 1.01, (f, v)
    # A SEGMENT IS ITS OWN SMALLEST PART — its one edge spans its whole extent,
    # so the fraction is 1. A dense polytope's short edges are a small part of
    # its extent, and the ordering has to run the right way down the roster.
    got = [ex.finest_feature(f) for f in
           ("segment", "triangle", "cube", "hypercube5")]
    assert got == sorted(got, reverse=True), got
    assert got[0] > 5 * got[-1], got


# --------------------------------------------------------------------------
#  DETERMINISM — the law
# --------------------------------------------------------------------------

def test_the_curve_is_a_pure_function_of_its_inputs():
    a = ex.curve(FRAME, roster=("cube", "octahedron"), sides=[40.0, 200.0])
    b = ex.curve(FRAME, roster=("cube", "octahedron"), sides=[40.0, 200.0])
    assert a == b


def test_orientations_do_not_move_with_size():
    """The curve must measure SIZE and nothing else. Redrawing orientations per
    rung made it a fresh sample at every rung, and `contain` came out rising."""
    r1 = ex._rotations("cube", 12.0, 8, 271828)
    r2 = ex._rotations("cube", 9000.0, 8, 271828)
    assert all(np.array_equal(x, y) for x, y in zip(r1, r2))


# --------------------------------------------------------------------------
#  WHAT THE TRAINING PATH ACTUALLY USES
# --------------------------------------------------------------------------

def test_the_trained_band_is_the_measured_readable_band():
    """NOT A RATIO. It was floor x 10, and that decade ran past the ceiling for
    21 of the 23 figures — asking for training at sizes the dual had just
    proved unusable. The band is now what the dual measures."""
    t = ex.table(FRAME)["figures"]["cube"]
    lo, hi = ex.trained_band("cube", FRAME)
    assert lo == pytest.approx(t["floor_px"])
    assert hi == pytest.approx(min(t["ceiling_px"], FRAME))
    assert lo < hi


def test_no_figure_is_trained_past_where_it_stops_being_readable():
    """The defect that forced this change, as a test across the whole roster."""
    tab = ex.table(FRAME)["figures"]
    for f, d in tab.items():
        if d["floor_px"] is None:
            continue
        _lo, hi = ex.trained_band(f, FRAME)
        assert hi <= d["ceiling_px"] + 1e-6, (f, hi, d["ceiling_px"])
        assert hi <= FRAME, (f, hi)


def test_the_bands_are_different_widths_and_that_is_the_finding():
    """A segment is readable across octaves that a hypercube6 is not. Forcing
    one width onto both is what the fixed ratio did."""
    import math
    tab = ex.table(FRAME)["figures"]
    oct_ = {}
    for f in ("segment", "cube", "hypercube6"):
        lo, hi = ex.trained_band(f, FRAME)
        oct_[f] = math.log2(hi / lo)
    assert oct_["segment"] > oct_["cube"] > oct_["hypercube6"], oct_


def test_the_far_bands_are_unreachable_from_the_training_path():
    """"MEASURED, NEVER TRAINED" HAS TO BE A PROPERTY OF THE CODE. Band B
    starts at 20x the floor, where the figure is larger than the frame and the
    picture holds a fragment — a positive there would label one edge as the
    whole figure."""
    lo, hi = ex.trained_band("cube", FRAME)
    first_measured = ex.measured_bands(hi)[0]
    assert hi < first_measured[0], "no gap between trained and measured"
    src = (__import__("pathlib").Path(ex.__file__).parent / "motion.py"
           ).read_text(encoding="utf-8")
    assert "trained_band" in src or "floor_px" in src
    assert "measured_bands" not in src


def _stub_table(floors):
    """A stand-in table, so these tests measure the WIRING and not the half
    minute it takes to build the real one. The memo has to be cleared with it —
    a stubbed table behind a live cache would test the cache.

    `floors` maps figure -> (floor_px, ceiling_px)."""
    def fake(frame_px, roster=None, **kw):
        return {"figures": {k: {"floor_px": v[0], "ceiling_px": v[1]}
                            for k, v in floors.items()}}
    return fake


def test_scene_draws_each_figure_inside_its_own_band(monkeypatch):
    """The end-to-end check: a size drawn for a figure must land in that
    figure's band A, not in one global range."""
    cfg = SpotConfig()
    H = motion.canvas_side(cfg)
    monkeypatch.setattr(ex, "table", _stub_table(
        {"segment": (8.0, 300.0), "hypercube5": (120.0, 900.0)}))
    monkeypatch.setattr(ex, "_FLOOR", {})
    for fig, floor, ceil in (("segment", 8.0, 300.0),
                             ("hypercube5", 120.0, 900.0)):
        lo, hi = motion.size_bounds(cfg, figure=fig)
        assert lo * H == pytest.approx(floor, abs=0.5), fig
        # THE CANVAS CAPS IT, and nothing else does — no ratio.
        assert hi * H == pytest.approx(min(ceil, H), abs=0.5), fig
    # and the two figures really do get different ranges — the whole point
    assert motion.size_bounds(cfg, figure="segment") != \
        motion.size_bounds(cfg, figure="hypercube5")


def test_a_figure_with_no_readable_size_falls_back_and_is_named(monkeypatch):
    """A figure the curve cannot read must not silently train at some size.
    The fallback is used, and `anomalies` names the figure."""
    monkeypatch.setattr(ex, "table", _stub_table({"cube": (None, None)}))
    monkeypatch.setattr(ex, "_FLOOR", {})
    assert ex.floor_px("cube", FRAME, 16.0) == 16.0
    flat = [{"px": 2.0, "express": 0.1, "contain": 1.0, "capable": 0.1,
             "rung": "near"},
            {"px": 400.0, "express": 0.2, "contain": 1.0, "capable": 0.2,
             "rung": "near"}]
    kinds = {a["kind"] for a in ex.anomalies({"cube": flat})}
    assert "no_readable_size" in kinds


# --------------------------------------------------------------------------
#  THE ANOMALY RULE — "if something falls outside of expected account for"
# --------------------------------------------------------------------------

def test_a_planted_far_band_survivor_is_reported():
    """A figure that is STILL readable out where everything should have
    converged to indistinguishable. The measured bands start at twice the
    trained top, so the planted survivor has to sit past that."""
    pts = [{"px": 10.0, "express": 0.2, "contain": 1.0, "capable": 0.2,
            "rung": "near"},
           {"px": 100.0, "express": 0.9, "contain": 1.0, "capable": 0.9,
            "rung": "near"},
           {"px": 300.0, "express": 0.9, "contain": 1.0, "capable": 0.9,
            "rung": "near"},
           {"px": 500.0, "express": None, "contain": 0.2, "capable": 0.2,
            "rung": "fill"},
           # past 2x the trained top (which the canvas caps at 384) and still
           # unmistakably itself — the outcome the far search exists to find
           {"px": 2000.0, "express": None, "contain": 0.9, "capable": 0.9,
            "rung": "fill"}]
    kinds = {a["kind"] for a in ex.anomalies({"cube": pts}, frame_px=384)}
    assert "stays_capable" in kinds, kinds


def test_a_rising_containment_is_reported():
    pts = [{"px": 400.0, "express": None, "contain": 0.20, "capable": 0.20,
            "rung": "fill"},
           {"px": 800.0, "express": None, "contain": 0.35, "capable": 0.35,
            "rung": "fill"}]
    kinds = {a["kind"] for a in ex.anomalies({"cube": pts})}
    assert "contain_rises" in kinds


def test_a_healthy_roster_reports_nothing_for_the_dense_figures(curve):
    """The near figures may legitimately flag — a segment's floor is so small
    that 20x it is still inside the frame, so its "far" band is not fragment
    territory at all and the expectation does not apply there. Nothing on the
    dense end should fire."""
    bad = [a for a in ex.anomalies(curve)
           if a["figure"] in ("cube", "octahedron", "hypercube5")]
    assert not bad, bad


def test_render_names_every_figure_and_every_anomaly(curve):
    figs = {}
    for f in ROSTER:
        cr = ex.crossing(curve[f])
        figs[f] = {**cr, "critical_px": ex.critical_px(f),
                   "bands": ex.bands(cr["floor_px"], cr["ceiling_px"], FRAME),
                   "counts": solids.counts(f)}
    t = {"frame_px": FRAME, "distinct_floor": ex.DISTINCT_FLOOR, "key": "x",
         "figures": figs, "anomalies": ex.anomalies(curve, frame_px=FRAME)}
    text = ex.render(t)
    for f in ROSTER:
        assert f in text
    assert "TRAINED" in text and "anomalies:" in text
    # THE BAND WIDTH IS A COLUMN, because the widths are unequal by
    # construction now and that is the finding rather than something to be
    # worked out from two other numbers.
    assert "oct" in text


# --------------------------------------------------------------------------
#  THE CACHE CANNOT OUTLIVE THE DEFINITION THAT MADE IT
#
#  Andrew 2026-08-02: "The data has changed and none of that means shit all of
#  that data should be arcived or reset."
#
#  This session moved the band definition three times and left five cached
#  tables on disk, each with real numbers in it and no way to tell which run
#  used which. That is the stale-checkpoint failure this project has already
#  had once, one level down.
# --------------------------------------------------------------------------

def test_the_cache_key_covers_every_constant_that_changes_the_answer():
    """If a constant can move the numbers, moving it must move the key. A key
    that ignores a constant hands back yesterday's table for today's code."""
    import importlib
    base = ex._key(FRAME, ROSTER, ex.CURVE_FILL, 271828)
    moved = {}
    for name, value in (("CURVE_VERSION", ex.CURVE_VERSION + 1),
                        ("DISTINCT_FLOOR", 0.6),
                        ("BAND_SEAM", 3.0),
                        ("FALLBACK_BAND_RATIO", 5.0),
                        ("FINE_RADIUS_STROKES", 4.0),
                        ("CURVE_STROKE_PX", 2.0),
                        ("NEAR_RUNGS", 20),
                        ("NEAR_TOP_FRAMES", 3.0),
                        ("LADDER_MIN_PX", 3.0),
                        ("FILL_BASE", 8),
                        ("FILL_FADE", 0.5),
                        ("SETTLE_LEVEL", 0.02),
                        ("SETTLE_BANDS", 3),
                        ("OWN_POSES", 4),
                        ("RIVAL_POSES", 9),
                        ("CONTAIN_POSES", 25),
                        ("FINEST_POSES", 17)):
        old = getattr(ex, name)
        try:
            setattr(ex, name, value)
            moved[name] = ex._key(FRAME, ROSTER, ex.CURVE_FILL, 271828)
        finally:
            setattr(ex, name, old)
    same = [n for n, k in moved.items() if k == base]
    assert not same, f"these constants change the answer but not the key: {same}"
    assert ex._key(FRAME, ROSTER, ex.CURVE_FILL, 271828) == base


def test_a_superseded_table_is_deleted_not_left_lying_around(tmp_path,
                                                             monkeypatch):
    """A table whose key no longer matches is inert — nothing will load it —
    but it is still a file with plausible numbers in it, and a run directory
    holding five of them cannot say which one the run used."""
    monkeypatch.setenv("SPOT_RUN_DIR", str(tmp_path))
    old = tmp_path / f"expressible_v{ex.CURVE_VERSION - 1}_deadbeef.json"
    old.write_text("{}", encoding="utf-8")
    mine = tmp_path / ex._cache_name("0123456789abcdef")
    mine.write_text("{}", encoding="utf-8")
    # ANOTHER FRAME'S TABLE, same version. A different question, not a stale
    # answer — sweeping it was the first attempt and it made a 128px test and
    # the 384px run rebuild each other's work on every call.
    other_frame = tmp_path / ex._cache_name("fedcba9876543210")
    other_frame.write_text("{}", encoding="utf-8")
    ex._sweep_superseded("0123456789abcdef")
    assert not old.exists(), "a superseded table survived the sweep"
    assert mine.exists(), "the current table was swept"
    assert other_frame.exists(), "another frame's table was swept"


def test_the_table_records_which_definition_produced_it():
    """A number with no version on it is a number nobody can check later."""
    t = ex.table(FRAME, roster=ROSTER, use_cache=False)
    assert t["version"] == ex.CURVE_VERSION
    assert t["key"] == ex._key(FRAME, ROSTER, ex.CURVE_FILL, 271828)
    assert t["frame_px"] == FRAME
    assert t["distinct_floor"] == ex.DISTINCT_FLOOR
