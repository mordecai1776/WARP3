# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/compose.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/compose.py
#  Used by   : train.py (samples + per-pixel targets), gui.py (viz), tests.
#  Uses      : numpy; spot/{config,determinism,augment}.
#  Description:
#    Scene builder — a thin bridge onto the project's `embed_in_void` (which
#    floats the AUGMENTED truth at a random scale + position inside a genuinely
#    larger random-pixel canvas, 128x128 by default). A POSITIVE returns the
#    canvas AND the truth's footprint mask (from embed_in_void's metadata), so
#    the per-pixel target is +1 exactly on the truth and -1 on the noise. A
#    NEGATIVE is an all-random canvas of the same size (target -1 everywhere).
#    No double-embedding — one canvas, the real footprint.
#  User intention (Andrew 2026-07-24):
#    "Keep it training on the image floating in a bigger random image."
# ============================================================================
from __future__ import annotations

import numpy as np

from spot.config import SpotConfig
from spot.determinism import counter_rng


def _canvas_hw(cfg: SpotConfig):
    m = max(1, int(cfg.aug_context_canvas_multiplier))
    return cfg.image_size * m, cfg.image_size * m


def positive(truth_arr: np.ndarray, cfg: SpotConfig, counter: int, stream: str = "pos"):
    """The augmented truth floating in a bigger random field + its footprint
    mask (1 on the truth, 0 on the background)."""
    from spot.augment import apply_expand, pick_params, embed_in_void
    # rotate into a bigger box so no part of the picture is cut off, and carry
    # the rotated shape through as the footprint (Andrew 2026-07-25)
    transformed, alpha = apply_expand(truth_arr,
                                      pick_params(cfg, counter, stream + "-pick"))
    canvas, meta = embed_in_void(transformed, cfg, counter, stream,
                                 alpha=alpha, return_metadata=True)
    mask = meta.get("footprint")
    if mask is None:
        H, W = meta["canvas_height"], meta["canvas_width"]
        mask = np.zeros((H, W), dtype=np.float32)
        t, l = meta["top"], meta["left"]
        mask[t:t + meta["patch_height"], l:l + meta["patch_width"]] = 1.0
    return canvas, (mask > 0.5).astype(np.float32)


def grid_params(cfg: SpotConfig, counter: int, stream: str = "pos"):
    """The EXACT augment used for this counter: (angle, scale, dx, dy, flip,
    brightness, contrast). Same counter -> same answer, so the GUI can state in
    numbers what was done to the ONE truth image on screen (Andrew 2026-07-24:
    the display must show the single image being ALTERED, not look like a
    parade of different images)."""
    from spot.augment import pick_params
    return pick_params(cfg, counter, stream + "-pick")


def negative(cfg: SpotConfig, counter: int, stream: str = "neg"):
    """A canvas with no truth in it. Target is -1 everywhere.

    THREE KINDS, drawn per canvas (Andrew 2026-07-25). Every kind is
    counter-seeded, so each item in a batch gets its own draw and its own
    background — nothing is shared across a batch.

      IMAGE NEGATIVE (cfg.neg_image_fraction)
        A REAL photograph that is not the truth, augmented and floated in its
        own background exactly as a positive is. This is the important one.
        Every negative used to be noise of some kind, which meant "does this
        contain natural image content" answered the objective outright — a
        strictly easier question than "is this MY picture", and one the model
        could score perfectly on while knowing nothing about the truth. With
        real images on the negative side that route is closed, and the only
        remaining question is the one the paper asks.

      PLAIN WHITE NOISE (inside void(), cfg.void_white_fraction)
        The original flat-spectrum void, kept in the distribution rather than
        squeezed out by the mixture. Applied to positive backgrounds at the
        same rate, so it can never become a label.

      MIXED VOID (the remainder)
        The weighted family mixture — see spot/noise.py.

    The image negative gets the SAME augment and the SAME embedding as a
    positive on purpose. If it were placed or scaled differently, "how is this
    thing sitting in the frame" would replace the shortcut we just removed.
    """
    from spot.noise import void as _void
    H, W = _canvas_hw(cfg)
    frac = float(getattr(cfg, "neg_image_fraction", 0.0))
    if frac > 0.0:
        from spot import pool as _pool
        images = _pool.load_pool(cfg)
        # A missing or empty pool must not silently turn image negatives off —
        # it would look identical to them working. Fall through to void only
        # when there is genuinely nothing to draw, and say so in the families.
        if images and counter_rng(cfg.seed, counter, stream + "-kind").random() < frac:
            from spot.augment import apply_expand, pick_params, embed_in_void
            pick = counter_rng(cfg.seed, counter, stream + "-which")
            base = images[int(pick.integers(0, len(images)))]
            transformed, alpha = apply_expand(
                base, pick_params(cfg, counter, stream + "-img-pick"))
            canvas = embed_in_void(transformed, cfg, counter, stream + "-img",
                                   alpha=alpha)
            # -1 EVERYWHERE, including on the other image's own pixels: it is
            # not the truth, so no pixel of it is a positive.
            return canvas, np.zeros((H, W), dtype=np.float32)
    canvas, _fams = _void(cfg, counter, stream, (cfg.channels, H, W))
    return canvas, np.zeros((H, W), dtype=np.float32)


def negative_kind(cfg: SpotConfig, counter: int, stream: str = "neg") -> str:
    """Which kind this counter produces — for the GUI, tests and audits. Pure
    function of the counter, like everything else, so it can be asked without
    building the canvas."""
    from spot import pool as _pool
    frac = float(getattr(cfg, "neg_image_fraction", 0.0))
    if frac > 0.0 and _pool.load_pool(cfg):
        if counter_rng(cfg.seed, counter, stream + "-kind").random() < frac:
            return "image"
    r = counter_rng(cfg.seed, counter, stream + "-void").random()
    return "white_plain" if r < float(getattr(cfg, "void_white_fraction", 0.12)) \
        else "mixed_void"


def embed(img: np.ndarray, cfg: SpotConfig, counter: int, stream: str = "embed"):
    """Float an arbitrary image (e.g. a probe) in the canvas, no grid augment,
    with its footprint mask — so probes are scored in the same scene the model
    trained on."""
    from spot.augment import embed_in_void
    canvas, meta = embed_in_void(img, cfg, counter, stream, return_metadata=True)
    mask = meta.get("footprint")
    if mask is None:
        H, W = meta["canvas_height"], meta["canvas_width"]
        mask = np.zeros((H, W), dtype=np.float32)
        t, l = meta["top"], meta["left"]
        mask[t:t + meta["patch_height"], l:l + meta["patch_width"]] = 1.0
    return canvas, (mask > 0.5).astype(np.float32)


def target_map(mask: np.ndarray) -> np.ndarray:
    """Per-pixel target: +1 on the truth footprint, -1 on random background."""
    return mask * 2.0 - 1.0
