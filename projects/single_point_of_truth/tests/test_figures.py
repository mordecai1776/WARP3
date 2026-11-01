# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_figures.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_figures.py
#  Used by   : pytest.
#  Uses      : spot/figures.py.
#  Description:
#    A FIGURE THAT DISAGREES WITH ITS DATA IS WORSE THAN NO FIGURE.
#
#    These plates go in a paper, so the failure that matters is not a crash —
#    it is a plate that renders beautifully and plots the wrong thing. Every
#    test here checks the MAPPING from numbers to coordinates, not that a file
#    appeared.
#
#    The load-bearing ones: y grows upward (an inverted axis would reverse every
#    conclusion), zero is drawn whenever it is in range (half these measures are
#    signed and an inversion IS the finding), and the same rows produce a
#    byte-identical file (a plate that changes when nothing changed cannot be
#    checked against its source).
#  User intention (Andrew 2026-08-01): "anything more we can improve to include
#    the paper."
# ============================================================================
from __future__ import annotations

import hashlib

import pytest

from spot import figures


def _plate(ys=(-0.5, 0.0, 0.5, 1.0), xs=(1, 2, 3, 4), **kw):
    return figures.Plate("t", "x", "y", xs, ys, **kw).axes()


# --------------------------------------------------------------------------
#  THE MAPPING — the part that can be silently wrong
# --------------------------------------------------------------------------

def test_y_grows_upward():
    """SVG y increases DOWNWARD. Getting this wrong flips every plate and each
    one still looks entirely plausible."""
    p = _plate()
    assert p._py(1.0) < p._py(0.0) < p._py(-0.5)


def test_x_grows_rightward_and_log_is_monotone():
    p = _plate()
    assert p._px(1) < p._px(4)
    q = figures.Plate("t", "x", "y", [100, 1000, 10000],
                      [0, 1], logx=True).axes()
    assert q._px(100) < q._px(1000) < q._px(10000)
    # A DECADE IS A DECADE. On a log axis the gap 100->1,000 must equal
    # 1,000->10,000, or the depth plates misstate how far apart the rungs are.
    assert (q._px(1000) - q._px(100)) == pytest.approx(
        q._px(10000) - q._px(1000), abs=0.6)


def test_points_stay_inside_the_frame():
    p = _plate()
    for v in (-0.5, 0.25, 1.0):
        assert figures.T - 0.5 <= p._py(v) <= figures.H - figures.B + 0.5


# --------------------------------------------------------------------------
#  ZERO — because an inversion is the finding
# --------------------------------------------------------------------------

def test_zero_line_drawn_when_the_range_spans_it():
    assert "stroke-dasharray" in "".join(_plate(ys=(-0.5, 0.5)).parts)


def test_no_zero_line_when_zero_is_outside_the_range():
    """Drawing a zero line off-scale would put a dashed rule at the axis edge
    that reads as a threshold."""
    p = figures.Plate("t", "x", "y", [1, 2], [3.0, 4.0]).axes()
    dashed = [s for s in p.parts
              if "stroke-dasharray" in s and figures.ZERO in s]
    assert not dashed


# --------------------------------------------------------------------------
#  ERROR BARS — the rule this project has broken before
# --------------------------------------------------------------------------

def test_error_bars_only_where_a_spread_exists():
    """A single seed has no spread. Drawing 0.0 would claim a precision never
    measured — the claim the v8 tables made 96 times."""
    p = _plate()
    before = len(p.parts)
    p.series([1, 2, 3], [0.1, 0.2, 0.3], "#000", "s", sd=[0.05, None, 0.05])
    caps = "".join(p.parts[before:]).count("stroke-width=\"1\"/>")
    # two capped bars = 3 line elements each; the middle point contributes none
    assert caps == 6


def test_a_missing_value_is_omitted_not_drawn_as_zero():
    p = _plate()
    before = len(p.parts)
    p.series([1, 2, 3], [0.5, None, 0.5], "#000", "s")
    assert "".join(p.parts[before:]).count("<circle") == 2


# --------------------------------------------------------------------------
#  DETERMINISM AND ROBUSTNESS
# --------------------------------------------------------------------------

def test_same_rows_give_a_byte_identical_file(tmp_path):
    rows = [{"step": 100, "reform_excess": 0.4, "smear_stroke_widths": 3.0},
            {"step": 100, "reform_excess": 0.6, "smear_stroke_widths": 2.0},
            {"step": 1000, "reform_excess": 0.8, "smear_stroke_widths": 1.0},
            {"step": 1000, "reform_excess": 0.7, "smear_stroke_widths": 1.4}]
    a = tmp_path / "a.svg"
    figures.plate_depth(a, rows)
    first = hashlib.sha256(a.read_bytes()).hexdigest()
    figures.plate_depth(a, rows)
    assert hashlib.sha256(a.read_bytes()).hexdigest() == first


def test_seeds_at_one_depth_become_the_error_bar(tmp_path):
    """Two cells at the same step are two SEEDS and their spread is a
    replicate spread — that is what the bar must be, and it must appear."""
    rows = [{"step": 100, "reform_excess": 0.2},
            {"step": 100, "reform_excess": 0.8},
            {"step": 1000, "reform_excess": 0.5},
            {"step": 1000, "reform_excess": 0.5}]
    steps, means, sds = figures._by_depth(rows, "reform_excess")
    assert steps == [100, 1000]
    assert means == pytest.approx([0.5, 0.5])
    assert sds[0] > 0.3 and sds[1] == pytest.approx(0.0)


def test_no_rows_produces_no_file_rather_than_an_empty_plate(tmp_path):
    out = tmp_path / "empty.svg"
    assert figures.plate_depth(out, []) is None
    assert not out.exists()


def test_write_all_never_raises(tmp_path):
    assert isinstance(figures.write_all(out_dir=tmp_path, rows=[],
                                        ens_rows=[]), list)


def test_the_svg_is_well_formed(tmp_path):
    import xml.etree.ElementTree as ET
    rows = [{"step": 100, "reform_excess": 0.4},
            {"step": 1000, "reform_excess": 0.8}]
    p = tmp_path / "x.svg"
    figures.plate_depth(p, rows)
    ET.fromstring(p.read_text(encoding="utf-8"))


def test_labels_are_escaped():
    p = _plate()
    p.series([1, 2], [0.1, 0.2], "#000", "a < b & c")
    assert "&lt;" in "".join(p.parts) and "&amp;" in "".join(p.parts)
