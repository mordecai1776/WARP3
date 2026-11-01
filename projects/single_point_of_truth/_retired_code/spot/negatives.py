# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/negatives.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/negatives.py
#  Used by   : train.py, evaluate.py, tests.
#  Uses      : numpy; spot/{config,determinism}.
#  Description:
#    The negative space. VOID with probability cfg.void_fraction (fresh random
#    pixels — the rawest not-this, maximum entropy), else a NON-VOID real image
#    from the pool padded with its own augment. Every draw is counter-seeded
#    (replayable). Void is a system-wide factor, never a triangulation variable.
#  User intention (Andrew 2026-07-20):
#    "The void ... just a factor that affected the entire system" · "new each
#    time randomly generated pixels."
# ============================================================================
from __future__ import annotations

import numpy as np

from spot.config import SpotConfig
from spot.determinism import counter_rng


def generate(cfg: SpotConfig, truth, counter: int, nonvoid_pool=None):
    if nonvoid_pool and cfg.void_fraction < 1.0:
        if counter_rng(cfg.seed, counter, "neg-kind").random() >= cfg.void_fraction:
            idx = int(counter_rng(cfg.seed, counter, "neg-pool").integers(
                0, len(nonvoid_pool)))
            base = nonvoid_pool[idx]
            if cfg.nonvoid_augment:
                from spot.augment import random_augment
                return random_augment(base, cfg, counter, "neg-nonvoid-aug")
            from spot.augment import embed_in_void
            return embed_in_void(
                base.astype(np.float32), cfg, counter, "neg-nonvoid-context",
                scale=cfg.aug_context_min_scale)
    family = cfg.neg_families[counter % len(cfg.neg_families)]
    rng = counter_rng(cfg.seed, counter, f"neg:{family}")
    c, source_h, source_w = truth.shape
    multiplier = max(1, int(cfg.aug_context_canvas_multiplier))
    h, w = source_h * multiplier, source_w * multiplier
    if family == "uniform":
        return rng.uniform(-1.0, 1.0, size=(c, h, w)).astype(np.float32)
    if family == "gaussian":
        return np.clip(rng.normal(0.0, 0.5, size=(c, h, w)), -1, 1).astype(np.float32)
    if family == "shuffled_truth":
        ph = source_h // 8
        pw = source_w // 8
        patches = [truth[:, i*ph:(i+1)*ph, j*pw:(j+1)*pw]
                   for i in range(8) for j in range(8)]
        order = rng.permutation(len(patches))
        rows = [np.concatenate([patches[order[i*8+j]] for j in range(8)], axis=2)
                for i in range(8)]
        scrambled = np.concatenate(rows, axis=1).astype(np.float32)
        from spot.augment import _resize_bilinear
        return _resize_bilinear(scrambled, h, w)
    return rng.uniform(-1.0, 1.0, size=(c, h, w)).astype(np.float32)
