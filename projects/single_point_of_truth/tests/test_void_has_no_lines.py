# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_void_has_no_lines.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_void_has_no_lines.py
#  Used by   : the test suite.
#  Uses      : numpy; spot/{config,noise,solids}.
#  Description:
#    THE VOID MUST NOT CONTAIN STROKES, and the colour draw must be even.
#
#    The training target is now a wireframe. If the background draws lines of
#    its own, the target's primitive is present in the negative at an amount
#    nobody chose, and every per-pixel claim is contaminated by it. This is the
#    guard on that, and it is a measurement, not an inspection.
#
#    THE LINE TEST IS A MATCHED FILTER, not an FFT statistic. A steep 1/f^2
#    field looks directional to a spectral measure because it is a smooth
#    gradient, and a gradient is not a stroke. What matters operationally is
#    whether a stroke-shaped detector fires on the void, so that is what is
#    measured: a 3-pixel ridge kernel at twelve orientations, taking the max.
#  User intention (Andrew 2026-07-26):
#    "the background that should be random in every way that includes no lines
#    and the colors should be even in there randomness."
# ============================================================================
from __future__ import annotations

import numpy as np

from spot.config import SpotConfig
from spot import noise
from spot.solids import project, random_rotation, stroke_mask

RETIRED_LINE_FAMILIES = ("stripes", "cellular")


def _ridge_kernels(n=12, L=9):
    ks = []
    y, x = np.mgrid[-(L // 2):L // 2 + 1, -(L // 2):L // 2 + 1].astype(np.float32)
    for a in np.linspace(0, np.pi, n, endpoint=False):
        d = -x * np.sin(a) + y * np.cos(a)      # across the ridge
        t = x * np.cos(a) + y * np.sin(a)       # along it
        k = np.exp(-(d ** 2) / (2 * 0.9 ** 2)) * np.exp(-(t ** 2) / (2 * 2.6 ** 2))
        k -= k.mean()
        k /= np.sqrt((k ** 2).sum())
        ks.append(k)
    return ks


def _conv(g, k):
    L = k.shape[0]
    r = L // 2
    gp = np.pad(g, r, mode="edge")
    out = np.zeros_like(g)
    for dy in range(L):
        for dx in range(L):
            if k[dy, dx] != 0.0:
                out += k[dy, dx] * gp[dy:dy + g.shape[0], dx:dx + g.shape[1]]
    return out


def _line_response(img, kernels):
    g = img.mean(0)
    return np.max([np.abs(_conv(g, k)) for k in kernels], axis=0)


def test_no_line_drawing_family_is_registered():
    """The families that drew lines are gone from the registry, not merely
    down-weighted. A weight can be tuned back up by accident; absence cannot."""
    for f in RETIRED_LINE_FAMILIES:
        assert f not in noise.FAMILIES, f"{f} draws lines and is back in the void"


def test_a_stroke_detector_does_not_fire_on_the_void():
    """A real stroke must stand far above anything the void produces."""
    cfg = SpotConfig()
    ks = _ridge_kernels()
    void99, voidmax, onstroke = [], [], []
    for i in range(8):
        c, _f = noise.void(cfg, i, "guard", (3, 128, 128))
        r = _line_response(c, ks)
        void99.append(np.percentile(r, 99))
        voidmax.append(r.max())
        pts, edges = project("cube", random_rotation(np.random.default_rng(i), 3),
                             128, 0.80)
        m = stroke_mask(pts, edges, 128, 3.0)
        c2 = c.copy()
        c2[:, m] = np.float32([0.9, 0.9, 0.9])[:, None]
        onstroke.append(np.median(_line_response(c2, ks)[m]))
    # Measured at build time: 8.4x over the void's 99th percentile and 5.5x
    # over its absolute max, with no overlap. The floors are set well under
    # those so ordinary variation does not trip the guard, but a void that
    # started drawing strokes would fail long before it reached parity.
    assert np.mean(onstroke) / np.mean(void99) > 4.0
    assert np.mean(onstroke) / np.mean(voidmax) > 2.5


def test_the_colour_draw_is_even():
    """Every colour equally likely, and no pile-up at the ends of the range."""
    cfg = SpotConfig()
    means, vals = [], []
    for i in range(60):
        c, _f = noise.void(cfg, 5000 + i, "guard-colour", (3, 96, 96))
        means.append(c.mean(axis=(1, 2)))
        vals.append(c.reshape(3, -1)[:, ::29])
    means = np.asarray(means)
    vals = np.concatenate(vals, axis=1).ravel()

    # An even draw over [-1,1] has sd 1/sqrt(3) = 0.577. The sorted-endpoints
    # version this replaced measured 0.451/0.424/0.379 — muted colours far more
    # often than saturated ones.
    for s in means.std(axis=0):
        assert 0.48 < s < 0.66, f"mean-colour spread {s:.3f} is not even"

    # No clip spike. The gain-and-offset version clipped, which put a hard
    # spike on exactly -1 and +1; the histogram must stay flat instead.
    h, _e = np.histogram(vals, bins=10, range=(-1.0, 1.0))
    h = h / h.sum()
    assert h.max() / h.min() < 2.0, f"colour histogram is uneven: {h.round(3)}"
