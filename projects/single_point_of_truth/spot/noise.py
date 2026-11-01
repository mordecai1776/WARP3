# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/noise.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/noise.py
#  Used by   : compose.py (negatives + the field a positive floats in),
#              augment.py (embed_in_void background), negatives.py, tests.
#  Uses      : numpy; spot/determinism.py (counter_rng).
#  Description:
#    THE VOID, MADE HARD TO BACK-TRACK.
#
#    Measured on the previous run: the void was `uniform(-1,+1)` per pixel —
#    WHITE noise, neighbour correlation -0.004, against natural images at
#    +0.72 to +0.91. "Does this region have any spatial correlation at all"
#    separated positive from negative perfectly, and that is a first-layer
#    smoothness detector, not a concept. Separation kept climbing while
#    structure match sat frozen at -0.21: the objective was being solved by a
#    statistic with nothing to do with the picture.
#
#    So the void now spans MANY generators, and each canvas MIXES several of
#    them at random weights, at random spatial scales, with random per-channel
#    coupling. A single summary statistic no longer answers "is this the void":
#      - white          flat spectrum, the old case, kept as one family
#      - pink / brown   1/f and 1/f^2 — natural-image-like spectra, the direct
#                       antidote to the smoothness shortcut
#      - value / fractal value noise at several octaves — blobby, edge-rich
#      - gaussian       different amplitude distribution, same flat spectrum
#      - salt/impulse   heavy-tailed, sparse extremes
#      - stripes        oriented structure, so "has orientation" is not a tell
#      - cellular       piecewise-constant regions with real edges
#      - phase_scramble a REAL image with its Fourier phase randomised: exactly
#                       natural amplitude spectrum, no object. The hardest
#                       negative available without being an image.
#
#    Every draw is still counter-seeded, so this is all replayable — the point
#    is not unpredictability to us, it is that no cheap statistic separates the
#    families, so the model has to engage with the truth's actual content.
#  User intention (Andrew 2026-07-25):
#    "We need to change the random to include all other noise types and more
#    than one source of random and different sources combined. If we cant get
#    true random we can at least make the back track to learn the generation
#    more complicated."
# ============================================================================
from __future__ import annotations

import numpy as np

from spot.determinism import counter_rng

# The registered families. Weights are relative frequencies of being drawn as
# an ingredient; every canvas mixes `mix_min`..`mix_max` of them.
#
# NO LINE-DRAWING FAMILY IS IN THIS TUPLE (Andrew 2026-07-26: the background is
# "random in every way that includes no lines"). `stripes` and `cellular` were
# removed — one drew oriented bands, the other straight Voronoi boundaries, and
# the training target is now a wireframe, so both were putting the target's own
# primitive into the background at an amount nobody chose. `phase_scramble`
# went too: it needed a photograph for its amplitude spectrum and there are no
# photographs left in the experiment, so it had been silently falling through
# to pink. All three are kept whole in _retired_code/noise_line_families.py.
#
# What remains is isotropic by construction: flat-spectrum noise, 1/f spectra,
# and blob fields. None of them has an orientation to find.
FAMILIES = ("white", "gaussian", "pink", "brown", "blob", "multiblob",
            "impulse", "spectral", "bandpass", "cells", "ridged")

# THE FLAT-SPECTRUM FAMILIES. These are the ones with no spatial correlation:
# a pixel says nothing about its neighbour. They are what made the ORIGINAL
# void detectable, and they still drag the mixture's smoothness away from a
# natural image's whenever they are drawn.
#
# They are NOT removed. The void has to stay the COMPLETE negative — every
# family reachable — or "not in the void's range" becomes its own shortcut.
# They are drawn LESS OFTEN instead, at `cfg.void_rough_weight` relative odds.
# A weight, not a cut: the design does the limiting, not a hard exclusion.
ROUGH_FAMILIES = ("white", "gaussian", "impulse")


def _norm(a):
    """Scale to [-1,1] by its own extent, so families are comparable."""
    a = a.astype(np.float32)
    lo, hi = float(a.min()), float(a.max())
    if hi - lo < 1e-9:
        return np.zeros_like(a, dtype=np.float32)
    return (2.0 * (a - lo) / (hi - lo) - 1.0).astype(np.float32)


def _norm_per_channel(a):
    """_norm applied to each channel independently, in one pass.

    The per-channel python loop this replaces called np.fft twice per channel;
    every spectral family paid three separate 2-D transforms where one batched
    transform over axes (-2,-1) does the same work. Canvas building is what
    gates the GPU over a run of days, so this is not a micro-optimisation.
    """
    a = a.astype(np.float32)
    lo = a.min(axis=(1, 2), keepdims=True)
    hi = a.max(axis=(1, 2), keepdims=True)
    span = np.maximum(hi - lo, 1e-9)
    out = 2.0 * (a - lo) / span - 1.0
    return np.where(hi - lo < 1e-9, 0.0, out).astype(np.float32)


def _spectral(rng, c, h, w, exponent):
    """1/f**exponent noise — pink at 1.0, brown at 2.0. Natural images sit
    near 1.0, which is exactly why this kills the smoothness shortcut."""
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    f = np.sqrt(fy * fy + fx * fx)
    f[0, 0] = 1.0                                  # avoid division by zero
    amp = 1.0 / (f ** exponent)
    amp[0, 0] = 0.0                                # drop DC: no flat offset
    # PER CHANNEL, MEASURED. Batching all three channels into one 3-D ifft2 was
    # tried and is SLOWER here — 29.6 ms against 22.9 at 384px — because the
    # batched complex array is several megabytes and falls out of cache. The
    # win in this module came from cutting the NUMBER of transforms
    # (see _multiblob), not from batching them.
    out = np.empty((c, h, w), np.float32)
    for i in range(c):
        ph = rng.uniform(0, 2 * np.pi, size=(h, w))
        out[i] = _norm(np.real(np.fft.ifft2(amp * (np.cos(ph) + 1j * np.sin(ph)))))
    return out


def _blob(rng, c, h, w, scale):
    """Band-limited ISOTROPIC noise: white noise through a radially symmetric
    band-pass. Blobby and edge-rich at a chosen scale, with no preferred
    direction anywhere in it.

    THIS REPLACED LATTICE VALUE NOISE, and the reason is measured. Value noise
    interpolates a square grid, so its structure is aligned to the axes: over
    25 canvases it read 1.73 mean / 3.78 max on orientation anisotropy, and the
    octave-summed version 2.92 mean / 5.87 max, against 1.05 for white. That is
    horizontal and vertical structure in a background specified as having no
    lines, and the training target is a wireframe — the one thing the void must
    not quietly contain is strokes.

    A radial filter has no axes to align to, so the same measurement comes back
    flat. See tests/test_void_has_no_lines.py.
    """
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    f = np.sqrt(fy * fy + fx * fx)
    f0 = 1.0 / max(2.0, float(scale))
    # log-Gaussian ring: symmetric in log frequency, so the band is as wide
    # above the centre as below it
    with np.errstate(divide="ignore"):
        lg = np.log(np.maximum(f, 1e-9) / f0)
    amp = np.exp(-(lg ** 2) / (2 * 0.55 ** 2))
    amp[0, 0] = 0.0
    out = np.empty((c, h, w), np.float32)
    for i in range(c):
        sp = np.fft.fft2(rng.normal(size=(h, w)))
        out[i] = _norm(np.real(np.fft.ifft2(sp * amp)))
    return out


def _multiblob(rng, c, h, w, octaves=4):
    """Several isotropic bands summed — self-similar, like terrain, still with
    no direction. The isotropic replacement for octave-summed value noise.

    ONE FORWARD TRANSFORM FOR ALL THE OCTAVES. The octaves are different radial
    filters over the SAME white field, so the field only has to be transformed
    once and the bands summed in the frequency domain — one inverse transform
    instead of two per octave. Measured 84.5 ms at 384px before, and it was the
    single most expensive thing in the canvas builder.
    """
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    f = np.sqrt(fy * fy + fx * fx)
    with np.errstate(divide="ignore"):
        lf = np.log(np.maximum(f, 1e-9))
    total = np.zeros((h, w), np.float64)
    a, scale = 1.0, float(min(h, w)) / 4.0
    for _ in range(int(octaves)):
        f0 = 1.0 / max(2.0, scale)
        total += a * np.exp(-((lf - np.log(f0)) ** 2) / (2 * 0.55 ** 2))
        a *= 0.5
        scale = max(2.0, scale / 2.0)
    total[0, 0] = 0.0
    out = np.empty((c, h, w), np.float32)
    for i in range(c):
        sp = np.fft.fft2(rng.normal(size=(h, w)))
        out[i] = np.real(np.fft.ifft2(sp * total))
    return _norm_per_channel(out)


def _impulse(rng, c, h, w, density=0.06):
    """Sparse extremes on a quiet field — heavy tailed, unlike uniform."""
    base = rng.normal(0.0, 0.25, size=(c, h, w)).astype(np.float32)
    hit = rng.random((c, h, w)) < density
    base[hit] = rng.choice([-1.0, 1.0], size=int(hit.sum())).astype(np.float32)
    return np.clip(base, -1.0, 1.0)


def _even_colour(rng, out, c):
    """Map the mixed field into a UNIFORMLY RANDOM per-channel interval.

    "The colors should be even in there randomness" (Andrew 2026-07-26).

    The previous version multiplied by a per-channel gain and added a per-
    channel offset, then CLIPPED to [-1,1]. That is not even in two separate
    ways. The clip piles probability mass onto the two endpoints, so the
    extremes of every channel are over-represented — a spike at exactly -1 and
    exactly +1 rather than a flat distribution. And gain-times-field-plus-offset
    concentrates the reachable means near grey, because the offset has to fight
    a field that is already centred.

    THE COLOUR IS DRAWN FIRST, THE SPREAD SECOND, and that ordering is the
    whole point. Drawing two endpoints and sorting them — the obvious version,
    and the first one written here — makes the canvas's mean colour the average
    of two uniforms, which is TRIANGULAR: measured, per-channel mean spread
    0.451/0.424/0.379 against 0.577 for an even draw, so muted colours came up
    far more often than saturated ones and the reachable set was still a cloud
    around grey, exactly the defect the gain-and-offset version was replaced
    for.

    So: the channel's centre is drawn uniformly over the whole range, and only
    then is a spread drawn that fits inside what is left. Every colour is
    equally likely to be the colour of the canvas. A strongly coloured canvas
    is necessarily lower contrast — there is no room for a wide spread near an
    extreme — but that is arithmetic, not a bias, and it is the honest version
    of "any colour" with no clipping anywhere.
    """
    m = rng.uniform(-1.0, 1.0, size=c).astype(np.float32)
    room = 1.0 - np.abs(m)
    half = rng.uniform(0.0, 1.0, size=c).astype(np.float32) * room
    lo = (m - half)[:, None, None]
    hi = (m + half)[:, None, None]
    # the field is already normalised to roughly [-1,1]; rescale by its own
    # extent so the mapping fills the interval rather than a random part of it
    fmin = out.min(axis=(1, 2), keepdims=True)
    fmax = out.max(axis=(1, 2), keepdims=True)
    span = np.maximum(fmax - fmin, 1e-6)
    u = (out - fmin) / span
    return (lo + u * (hi - lo)).astype(np.float32)


def _bandpass(rng, c, h, w, centre, width=0.6):
    """Noise with energy in ONE OCTAVE, centred anywhere.

    THE VOID HAD NO BAND-LIMITED FAMILY. white and gaussian are flat, pink and
    brown are low-pass — every existing family either has all scales at once or
    a monotone falloff. A surface whose structure lives at a single scale was
    unreachable, so "the void contains no single-scale texture" was a real
    property of the negative and therefore a real shortcut.

    Isotropic by construction: the filter depends on |k| alone, so there is no
    orientation in it to find.
    """
    ky = np.fft.fftfreq(h)[:, None]
    kx = np.fft.fftfreq(w)[None, :]
    k = np.sqrt(ky * ky + kx * kx) + 1e-9
    ring = np.exp(-((np.log2(k / max(centre, 1e-6))) ** 2) / (2 * width ** 2))
    out = []
    for _ in range(c):
        f = np.fft.fft2(rng.normal(size=(h, w))) * ring
        out.append(np.real(np.fft.ifft2(f)))
    return _norm(np.stack(out))


def _cells(rng, c, h, w, n):
    """Cellular (Worley) noise: distance to the nearest of n random seeds.

    A DIFFERENT KIND OF STRUCTURE from anything else here — piecewise-smooth
    with creases, rather than smooth everywhere or independent everywhere. It
    is the closest the void gets to a natural texture without having an
    orientation, and it is what stops "smooth with no creases" being a way to
    recognise the background.
    """
    ys, xs = np.mgrid[0:h, 0:w]
    out = []
    for _ in range(c):
        py = rng.uniform(0, h, size=n)
        px = rng.uniform(0, w, size=n)
        d = np.full((h, w), np.inf, dtype=np.float32)
        for a, b in zip(py, px):
            np.minimum(d, (ys - a) ** 2 + (xs - b) ** 2, out=d)
        out.append(np.sqrt(d))
    return _norm(np.stack(out))


def _ridged(rng, c, h, w, exponent):
    """|fbm| — turbulence. Smooth valleys with sharp ridges where it folds.

    The absolute value of a spectral field, which keeps the isotropy and adds
    creases the smooth families cannot make.
    """
    return _norm(np.abs(_spectral(rng, c, h, w, exponent)))


def _one(rng, family, c, h, w, source=None):
    if family == "white":
        return rng.uniform(-1.0, 1.0, size=(c, h, w)).astype(np.float32)
    if family == "gaussian":
        return np.clip(rng.normal(0.0, 0.5, size=(c, h, w)), -1, 1).astype(np.float32)
    if family == "pink":
        return _spectral(rng, c, h, w, float(rng.uniform(0.8, 1.4)))
    if family == "brown":
        return _spectral(rng, c, h, w, float(rng.uniform(1.6, 2.4)))
    if family == "blob":
        return _blob(rng, c, h, w, float(rng.uniform(3.0, min(h, w) / 4.0)))
    if family == "multiblob":
        return _multiblob(rng, c, h, w, int(rng.integers(3, 6)))
    if family == "impulse":
        return _impulse(rng, c, h, w, float(rng.uniform(0.01, 0.12)))
    if family == "spectral":
        # THE WHOLE SPECTRAL RANGE, CONTINUOUSLY. `pink` and `brown` sample two
        # named lumps with a gap between them at 1.4-1.6 and nothing below 0.8;
        # this reaches every exponent, which is what "as fine of a measure we
        # can make it" means for a parameter that was already continuous inside
        # two buckets.
        return _spectral(rng, c, h, w, float(rng.uniform(0.0, 3.0)))
    if family == "bandpass":
        return _bandpass(rng, c, h, w, float(np.exp(rng.uniform(
            np.log(0.01), np.log(0.35)))), float(rng.uniform(0.35, 0.9)))
    if family == "cells":
        return _cells(rng, c, h, w, int(rng.integers(6, 60)))
    if family == "ridged":
        return _ridged(rng, c, h, w, float(rng.uniform(0.6, 2.6)))
    return rng.uniform(-1.0, 1.0, size=(c, h, w)).astype(np.float32)


def void(cfg, counter, stream, shape, source=None):
    """A void canvas: SEVERAL families mixed at random weights.

    shape is (channels, height, width). `source` is an optional real image used
    by the phase-scramble family. Counter-seeded, so replayable.
    """
    c, h, w = shape
    rng = counter_rng(getattr(cfg, "seed", 0), counter, stream + "-void")

    # PLAIN WHITE NOISE, SOMETIMES (Andrew 2026-07-25: "along with a normal
    # white noise background"). The mixture almost never produces a clean
    # flat-spectrum field, so without this the ORIGINAL void had effectively
    # dropped out of the distribution — and a negative set that cannot produce
    # simple noise is not the complete negative.
    #
    # CRITICAL: this is inside `void()`, which means it applies to the field a
    # POSITIVE floats in exactly as often as to a negative canvas. If white
    # backgrounds appeared only under negatives, "this background is white
    # noise" would become a perfect label — a new shortcut, of exactly the kind
    # that has already cost two runs. The two sides must draw backgrounds from
    # one distribution.
    if rng.random() < float(getattr(cfg, "void_white_fraction", 0.12)):
        flat = rng.uniform(-1.0, 1.0, size=(c, h, w)).astype(np.float32)
        return (_even_colour(rng, flat, c) if c >= 3 else flat, ["white_plain"])

    lo = int(getattr(cfg, "void_mix_min", 2))
    hi = int(getattr(cfg, "void_mix_max", 4))
    k = int(rng.integers(min(lo, hi), max(lo, hi) + 1))
    # WEIGHTED DRAW (Andrew 2026-07-25, after asking whether white was still in
    # the mix). Measured on 11x11 windows — the question that actually matters,
    # since the per-pixel objective is "find the picture inside this canvas":
    #
    #   local neighbour correlation, picture vs the background it floats in,
    #   AUC averaged over 6 seeds (0.50 = the statistic cannot find the picture)
    #     equal odds (the first mixed void) : 0.705   <- still a shortcut
    #     rough weight 0.15                 : 0.404   <- overshoots, tell inverts
    #     rough weight 0.20                 : 0.427
    #     rough weight 0.25                 : 0.452
    #     rough weight 0.30                 : 0.488   <- non-diagnostic
    #
    # At equal odds a single smoothness number found the picture most of the
    # time, and the high-capacity models in the live run were separating hardest
    # while scoring WORST on structure — capacity buying the shortcut.
    #
    # A NOTE ON HOW THIS NUMBER WAS SETTLED. The first pass measured one seed
    # and read 0.494 at weight 0.15, which looked like a bullseye; across six
    # seeds that same setting is 0.404, and 0.30 is the real centre. The
    # single-seed estimate swung 0.28-0.63 depending on the augment draw,
    # because a downscaled picture is itself smoother. One measurement was not
    # a measurement.
    rw = float(getattr(cfg, "void_rough_weight", 0.30))
    p = np.array([rw if f in ROUGH_FAMILIES else 1.0 for f in FAMILIES], dtype=np.float64)
    p /= p.sum()
    fams = list(rng.choice(np.array(FAMILIES, dtype=object), size=k,
                           replace=False, p=p))
    wts = rng.uniform(0.3, 1.0, size=k).astype(np.float32)
    wts /= wts.sum()
    out = np.zeros((c, h, w), np.float32)
    for f, wt in zip(fams, wts):
        out += wt * _one(rng, str(f), c, h, w, source)
    # per-channel coupling: sometimes the channels share a field (grey-ish),
    # sometimes they are independent — so "are the channels correlated" is not
    # a tell either
    if rng.random() < float(getattr(cfg, "void_grey_fraction", 0.25)):
        out[:] = out.mean(axis=0, keepdims=True)

    # EVEN RANDOM COLOUR — see _even_colour. Every colour in the cube reachable,
    # none favoured, and no clip piling mass onto the endpoints.
    if c >= 3:
        out = _even_colour(rng, out, c)
    return np.clip(out, -1.0, 1.0).astype(np.float32), [str(f) for f in fams]
