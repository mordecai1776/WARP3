# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/augment.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/augment.py
#  Used by   : train.py, negatives.py, evaluate.py, tests.
#  Uses      : (stdlib) itertools, math; numpy; spot/{config,determinism}.
#  Description:
#    The positive space: label-preserving transforms of the truth, then
#    "truth is present" compositing at variable scale/location on fresh void.
#    This teaches presence of the single north-star concept rather than only
#    whole-frame resemblance. Every choice is counter-seeded and replayable.
#  User intention (Andrew 2026-07-20):
#    "That picture and all possible augments ... an augmented image chosen at
#    random between all kinds of augments that keep said label."
# ============================================================================
from __future__ import annotations

from spot.determinism import counter_rng
import itertools
import math

import numpy as np

from spot.config import SpotConfig


def _affine(arr, angle_deg, scale, dx, dy):
    """Apply affine transformation to the input array."""
    c, h, w = arr.shape
    d = int(math.ceil(max(h, w) * math.sqrt(2.0))) + 1
    cy, cx = (d - 1) / 2.0, (d - 1) / 2.0
    sy, sx = (h - 1) / 2.0, (w - 1) / 2.0
    rad = math.radians(angle_deg)
    cos, sin = math.cos(rad) / scale, math.sin(rad) / scale
    ys, xs = np.mgrid[0:d, 0:d].astype(np.float32)
    xr = cos * (xs - cx) + sin * (ys - cy) + sx - dx
    yr = -sin * (xs - cx) + cos * (ys - cy) + sy - dy
    inside = (xr >= 0) & (xr <= w - 1) & (yr >= 0) & (yr <= h - 1)
    xc = np.clip(xr, 0, w - 1); yc = np.clip(yr, 0, h - 1)
    x0 = np.floor(xc).astype(int); y0 = np.floor(yc).astype(int)
    x1 = np.minimum(x0 + 1, w - 1); y1 = np.minimum(y0 + 1, h - 1)
    fx = (xc - x0)[None]; fy = (yc - y0)[None]
    p00 = arr[:, y0, x0]; p01 = arr[:, y0, x1]
    p10 = arr[:, y1, x0]; p11 = arr[:, y1, x1]
    out = (p00 * (1 - fx) * (1 - fy) + p01 * fx * (1 - fy)
           + p10 * (1 - fx) * fy + p11 * fx * fy).astype(np.float32)
    if dx != 0 or dy != 0:
        out = out[:, :, ::-1].copy()
    return out, inside.astype(np.float32)


_GRID_CACHE: dict = {}


def context_scales(cfg: SpotConfig):
    """Registered linear occupancy levels, smallest through full-frame."""
    return np.linspace(
        float(cfg.aug_context_min_scale),
        float(getattr(cfg, "aug_context_max_scale", 0.75)),
        max(1, int(cfg.aug_context_scales)))


def enumerate_grid(cfg: SpotConfig) -> list:
    """The fixed augment grid, CACHED by its defining parameters. Intention:
    the grid is deterministic from (rotations, scales, shifts, photometric,
    image_size) — rebuilding its ~75k entries per sample per step froze the
    sweep on one model. Build once, reuse."""
    key = (cfg.aug_rotations, cfg.aug_scales, cfg.aug_shifts,
           cfg.aug_photometric, cfg.image_size,
           getattr(cfg, "aug_rotation_degrees", 180.0))
    cached = _GRID_CACHE.get(key)
    if cached is not None:
        return cached
    grid = _build_grid(cfg)
    _GRID_CACHE[key] = grid
    return grid


def _build_grid(cfg: SpotConfig) -> list:
    _deg = float(getattr(cfg, "aug_rotation_degrees", 180.0))
    # endpoint excluded: +deg == -deg for a full turn, so it would duplicate
    angles = np.linspace(-_deg, _deg, cfg.aug_rotations, endpoint=False)
    scales = np.linspace(0.7, 1.3, cfg.aug_scales)
    shift = cfg.image_size * 0.10
    shifts = np.linspace(-shift, shift, cfg.aug_shifts)
    photo = np.linspace(-0.25, 0.25, cfg.aug_photometric)
    grid = []
    for a, s, dx, dy, flip, b in itertools.product(
            angles, scales, shifts, shifts, (False, True), photo):
        grid.append((float(a), float(s), float(dx), float(dy), bool(flip),
                     float(b), float(1.0 + b)))
    return grid


def _region(out, mask):
    """The pixels that are actually the PICTURE, as [C, N].

    Rotation pads the box with background, and measuring a level over that
    padding measures the padding. Every normalisation below has to look only at
    what is actually in front of it.
    """
    if mask is None:
        return out.reshape(out.shape[0], -1)
    sel = mask > 0.5
    if not sel.any():
        return out.reshape(out.shape[0], -1)
    return out[:, sel]


def _contrast_to(out, target, mask=None):
    """Rescale spread so the RESULT has `target` contrast, measured on itself.

    Chroma was not the only photometric signature. With colour equalised, LOCAL
    CONTRAST still separated the truth from another photograph at AUC 0.359 —
    the truth is the FLATTER image — and the grid's +/-25% multiplier could
    never fix that, because it leaves each image's own level intact.

    MEASURED ON `out`, NOT ON THE SOURCE. The first version divided by the
    SOURCE's level, which is wrong as soon as anything ran before it: the
    contrast step had already rescaled the array, so the chroma step computed
    its factor against a level that no longer existed and made colour WORSE
    (hue AUC 0.599 -> 0.721). Each step normalises what is actually in front of
    it.
    """
    if target is None:
        return out
    cur = float(_region(out, mask).std())
    if cur < 1e-4:
        return out
    m = float(_region(out, mask).mean())
    return m + float(np.clip(target / cur, 0.05, 6.0)) * (out - m)


def _chroma(a):
    """Mean per-pixel colour extent — how colourful this image is."""
    return float(np.mean(a.max(axis=0) - a.min(axis=0)))


def _saturate_to(out, target, mask=None):
    """Rescale chroma so the RESULT has `target` colourfulness.

    NORMALISE, DO NOT JITTER. The first attempt multiplied chroma by a random
    factor around 1.0, which adds variance but leaves the MEAN untouched — so
    the truth stayed the more colourful image on average and the tell barely
    moved: hue-spread AUC 0.768 -> 0.705. Dividing out the current chroma and
    multiplying up to a SHARED random target makes the output distribution the
    same for the truth and for every pool negative, which is what actually
    removes colour as an identity cue.

    The factor is bounded: a nearly-grey source would otherwise need an
    enormous gain to reach a colourful target and would come back as amplified
    noise rather than as that picture.
    """
    if target is None:
        return out
    reg = _region(out, mask)
    cur = float(np.mean(reg.max(axis=0) - reg.min(axis=0)))
    if cur < 1e-4:
        return out
    lum = out.mean(axis=0, keepdims=True)
    return lum + float(np.clip(target / cur, 0.05, 6.0)) * (out - lum)


def _saturate(out, sat):
    """Scale chroma about each pixel's own luminance.

    WHY THIS EXISTS. Brightness and contrast were already randomised per
    sample; COLOURFULNESS was not, and it turned out to be the truth's
    signature. Measured on windows lying on the picture, truth vs another
    photograph: hue spread separated them at AUC 0.768 while smoothness,
    contrast and edge energy were all near chance. That is not a bad pool draw
    — t000 sits only 0.6 SD above the pool mean and 8 of 30 pool images are
    MORE colourful. It is structural: one fixed image measured against a spread
    of thirty will always be findable by SOME photometric statistic, so a model
    can win with a colour detector and never engage with shape.

    Randomising saturation on BOTH sides — the truth and the pool negatives go
    through this same call — removes colour as an identity cue and leaves
    spatial structure, which is what the premise is actually about.
    """
    if sat == 1.0:
        return out
    lum = out.mean(axis=0, keepdims=True)
    return lum + sat * (out - lum)


def _photometric(params):
    """(bright, contrast, saturation) from a 7- or 8-long params tuple.

    Grid entries are still 7-long; saturation is drawn continuously in
    pick_params and appended, exactly as the angle is. Accepting both lengths
    means an old checkpoint's params, a test's hand-built tuple, and the live
    path all keep working instead of raising a shape error deep in a run.
    """
    b = float(params[5]); contrast = float(params[6])
    sat = float(params[7]) if len(params) > 7 else 1.0
    return b, contrast, sat


def apply(arr, params):
    a, s, dx, dy, flip = params[0], params[1], params[2], params[3], params[4]
    b, contrast, sat, tstd = _photometric(params)
    out = _affine(arr, a, s, dx, dy)
    if flip:
        out = out[:, :, ::-1].copy()
    out = _contrast_to((out + b) * contrast, tstd)
    out = _saturate_to(out, sat)
    return np.clip(out, -1.0, 1.0).astype(np.float32)



def affine_expand(arr, angle_deg, scale, dx, dy, flip=False, bright=0.0,
                  contrast=1.0, sat=1.0, tstd=None):
    """Rotate into a BIGGER box so nothing is cut off, plus the true footprint."""
    out, inside = _affine(arr, angle_deg, scale, dx, dy)
    if flip:
        out = out[:, :, ::-1].copy()
    out = _contrast_to((out + bright) * contrast, tstd, inside)
    out = np.clip(_saturate_to(out, sat, inside), -1.0, 1.0).astype(np.float32)
    return out, inside.astype(np.float32)


def apply_expand(arr, params):
    """`apply` without cutting the picture off. Returns (image, alpha)."""
    b, contrast, sat, tstd = _photometric(params)


def _resize_bilinear(arr, out_h: int, out_w: int):
    """Small channel-first bilinear resize without another runtime library."""
    _, h, w = arr.shape
    if out_h == h and out_w == w:
        return arr.copy()
    ys = np.linspace(0, h - 1, out_h, dtype=np.float32)
    xs = np.linspace(0, w - 1, out_w, dtype=np.float32)
    y0 = np.floor(ys).astype(int)
    x0 = np.floor(xs).astype(int)
    y1 = np.minimum(y0 + 1, h - 1)
    x1 = np.minimum(x0 + 1, w - 1)
    fy = (ys - y0)[None, :, None]
    fx = (xs - x0)[None, None, :]
    top = arr[:, y0, :][:, :, x0] * (1 - fx) + arr[:, y0, :][:, :, x1] * fx
    bottom = arr[:, y1, :][:, :, x0] * (1 - fx) + arr[:, y1, :][:, :, x1] * fx
    return (top * (1 - fy) + bottom * fy).astype(np.float32)


def embed_in_void(img, cfg: SpotConfig, counter: int, stream: str,
                  *, scale: float | None = None, alpha: "np.ndarray | None" = None,
                  return_metadata: bool = False):
    """Place the full-color transformed truth inside a genuinely larger void."""
    from spot.determinism import counter_rng

    rng = counter_rng(cfg.seed, counter, f"{stream}-presence")
    levels = context_scales(cfg)
    chosen = (
        float(levels[int(rng.integers(0, len(levels)))])
        if scale is None else float(scale))
    _cap = float(getattr(cfg, "aug_context_max_scale", 0.75))
    chosen = min(_cap, max(float(cfg.aug_context_min_scale), chosen))
    c, h, w = img.shape
    multiplier = max(1, int(cfg.aug_context_canvas_multiplier))
    base = max(1, int(cfg.image_size))
    canvas_h = canvas_w = base * multiplier
    ph = min(canvas_h, max(base, int(round(canvas_h * chosen))))
    pw = min(canvas_w, max(base, int(round(canvas_w * chosen))))
    patch = _resize_bilinear(img, ph, pw)
    patch_alpha = None
    if alpha is not None:
        patch_alpha = _resize_bilinear(alpha[None], ph, pw)[0]
    top = int(rng.integers(0, canvas_h - ph + 1))
    left = int(rng.integers(0, canvas_w - pw + 1))
    from spot.noise import void as _void
    canvas, _fams = _void(cfg, counter, stream + "-bg", (c, canvas_h, canvas_w),
                          source=img)
    canvas = canvas.astype(np.float32)
    feather = min(
        ph // 2, pw // 2,
        max(0, int(round(
            min(ph, pw) * float(cfg.aug_context_feather_fraction)))))
    alpha = np.ones((ph, pw), dtype=np.float32)
    if feather:
        ramp = ((np.arange(feather, dtype=np.float32) + 1.0)
                / (feather + 1.0))
        alpha[:feather] *= ramp[:, None]
        alpha[-feather:] *= ramp[::-1, None]
        alpha[:, :feather] *= ramp[None, :]
        alpha[:, -feather:] *= ramp[None, ::-1]
    if patch_alpha is not None:
        a = patch_alpha
        soft = np.copy(a)
        soft[1:-1, 1:-1] = 0.25 * (a[:-2, 1:-1] + a[2:, 1:-1]
                                   + a[1:-1, :-2] + a[1:-1, 2:])
        alpha = np.minimum(a, 0.5 * (a + soft))   # 1px feather on the outline
    region = canvas[:, top:top + ph, left:left + pw]
    canvas[:, top:top + ph, left:left + pw] = (
        patch * alpha[None] + region * (1.0 - alpha[None]))
    footprint = np.zeros((canvas_h, canvas_w), dtype=np.float32)
    footprint[top:top + ph, left:left + pw] = (
        patch_alpha if patch_alpha is not None else 1.0)
    metadata = {
        "presence_scale": round(chosen, 6),
        "patch_height": ph, "patch_width": pw,
        "source_patch_height": h, "source_patch_width": w,
        "canvas_height": canvas_h, "canvas_width": canvas_w,
        "color_channels": c,
        "top": top, "left": left,
        "footprint": footprint,
        "background": (
            "covered" if ph == canvas_h and pw == canvas_w
            else "uniform_void_rgb"),
    }
    return (canvas, metadata) if return_metadata else canvas


def presence_probe_set(img, cfg: SpotConfig, count: int, *,
                       counter_start: int = 10_000,
                       stream: str = "presence-probe",
                       return_metadata: bool = False):
    """Held positives that cover every registered occupancy level.

    Memorization/mastery therefore means accepting the truth as a small,
    relocated presence as well as accepting its full-frame form.
    """
    from spot.determinism import counter_rng

    grid = enumerate_grid(cfg)
    scales = context_scales(cfg)
    images, metadata = [], []
    for i in range(max(0, int(count))):
        counter = counter_start + i
        rng = counter_rng(cfg.seed, counter, f"{stream}-transform")
        transformed = apply(
            img, grid[int(rng.integers(0, len(grid)))])
        placed, record = embed_in_void(
            transformed, cfg, counter, stream,
            scale=float(scales[i % len(scales)]),
            return_metadata=True)
        images.append(placed)
        metadata.append(record)
    return (images, metadata) if return_metadata else images


def pick_params(cfg: SpotConfig, counter: int, stream: str):
    """One augment: grid pick for scale/shift/flip/photometric, CONTINUOUS angle.

    THE ANGLE IS DRAWN, NOT CHOSEN FROM A LIST (Andrew 2026-07-25: "rotations of
    all degrees and not just quarter turns"). Enumerating every degree would
    multiply the grid past a million entries for no benefit; drawing the angle
    uniformly over the full turn makes EVERY angle reachable — including the
    fractional ones a grid can never contain — at no cost. Still counter-seeded,
    so it remains exactly replayable.
    """
    from spot.determinism import counter_rng
    grid = enumerate_grid(cfg)
    rng = counter_rng(cfg.seed, counter, stream)
    a, s_, dx, dy, flip, b, contrast = grid[int(rng.integers(0, len(grid)))]
    deg = float(getattr(cfg, "aug_rotation_degrees", 180.0))
    angle = float(rng.uniform(-deg, deg))          # every degree, continuously
    # SATURATION, drawn continuously like the angle rather than gridded — the
    # grid already has ~75k entries and multiplying it buys nothing. See
    # _saturate() for why colourfulness has to be randomised at all.
    # A TARGET colourfulness, not a multiplier — see _saturate_to. Drawn from
    # one distribution for the truth and for pool negatives alike, so the
    # colourfulness of a patch says nothing about which image it came from.
    lo = float(getattr(cfg, "aug_saturation_min", 0.10))
    hi = float(getattr(cfg, "aug_saturation_max", 0.60))
    sat = float(rng.uniform(lo, hi))
    clo = float(getattr(cfg, "aug_contrast_min", 0.15))
    chi = float(getattr(cfg, "aug_contrast_max", 0.45))
    tstd = float(rng.uniform(clo, chi))
    return (angle, s_, dx, dy, flip, b, contrast, sat, tstd)


def random_augment(img, cfg: SpotConfig, counter: int, stream: str):
    """One counter-seeded augment from the grid — random in distribution,
    replayable in fact. Serves positives and non-void negatives alike."""
    from spot.determinism import counter_rng
    transformed = apply(img, pick_params(cfg, counter, stream))
    return embed_in_void(transformed, cfg, counter, stream)


def positive_stream(truth, cfg: SpotConfig, *, mode: str = "random"):
    grid = enumerate_grid(cfg)
    if mode == "cycle":
        step = 0
        for params in itertools.cycle(grid):
            yield embed_in_void(
                apply(truth, params), cfg, step, "augment-cycle")
            step += 1
    else:
        from spot.determinism import counter_rng
        step = 0
        while True:
            rng = counter_rng(cfg.seed, step, "augment-pick")
            transformed = apply(
                truth, grid[int(rng.integers(0, len(grid)))])
            yield embed_in_void(
                transformed, cfg, step, "augment-stream")
            step += 1
