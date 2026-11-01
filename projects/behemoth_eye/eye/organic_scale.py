# WARP2/projects/behemoth_eye/eye/organic_scale.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/organic_scale.py
#  Used by   : eye/warp_pictures.py, eye/reactive_policy.py.
#  Uses      : numpy, math; (stdlib) typing.
#  Description:
#    Organic multi-scale resolution scheduler for painter canvas training:
#      - Replaces monotonic / greedy size selection with harmonic breathing
#        waves that oscillate non-linearly across coarse (32, 48), mid (64, 80),
#        and fine (96, 112, 128, 160) canvas rungs.
#      - Dynamically modulates the scale target based on live canvas diagnostics:
#          * Blur reaction: surges upward into high-resolution detail rungs
#            (96, 112, 128, 160) when high-frequency spectral power is low.
#          * Uncertainty reaction: dives into coarse grounding rungs (32, 48)
#            when PopPair network disagreement or boundary ambiguity is high.
#          * Contrast/entropy collapse: balances into mid-scale (64, 80) where
#            color variance gradients exert maximum leverage.
#          * Curiosity exploration: incorporates UCB scale exploration so no
#            scale is starved, avoiding fixation on high pixel-count rungs.
#  User intention (Andrew, 2026-10-05):
#    "Can we have the resolution it trains on jump around as well in a sort
#     of organic pattern that fits the training"
# ============================================================================
"""Organic multi-scale resolution scheduler for painter canvas training."""
from __future__ import annotations

import math
from typing import Any
import numpy as np

# Canonical sweep ladder (guaranteed backward compatibility)
BASE_RUNGS = (32, 48, 64, 96, 128)

# Extended multi-scale ladder (coarse, mid, fine, ultra-fine)
EXTENDED_RUNGS = (32, 48, 64, 80, 96, 112, 128, 160)

# Normal and high resolution rungs (going all the way up to normal resolutions: 192, 224, 256, 320, 384, 448, 512)
NORMAL_RUNGS = (192, 224, 256, 320, 384, 448, 512)
ALL_RUNGS = EXTENDED_RUNGS + NORMAL_RUNGS


class OrganicScaleScheduler:
    """Non-linear harmonic breathing scheduler that dynamically chooses canvas training resolution."""

    def __init__(
        self,
        rungs: tuple[int, ...] = EXTENDED_RUNGS,
        base_rungs: tuple[int, ...] = BASE_RUNGS,
        all_rungs: tuple[int, ...] = ALL_RUNGS,
        curiosity: float = 0.65,
    ) -> None:
        self.rungs = tuple(rungs)
        self.base_rungs = tuple(base_rungs)
        self.all_rungs = tuple(all_rungs)
        self.curiosity = float(curiosity)
        self.last_choice: int = 64
        self.last_reason: str = "initial"

    def choose_size(
        self,
        trials: dict[str, int],
        errors: dict[str, float],
        step: int = 0,
        health: dict[str, Any] | None = None,
        allow_extended: bool = True,
        allow_normal: bool = False,
    ) -> int:
        """Pick the next canvas resolution based on harmonic wave and reactive diagnostics."""
        if allow_normal:
            candidates = self.all_rungs
        elif allow_extended:
            candidates = self.rungs
        else:
            candidates = self.base_rungs
        n = len(candidates)
        total_trials = sum(trials.values())

        # 1. Harmonic breathing wave: superposition of two coprime frequency waves (7 and 13)
        # Yields a quasi-periodic non-repeating natural oscillation in [-1.0, 1.0]
        # Negative: coarse / macro grounding; Positive: fine / micro detail.
        w1 = math.sin(2.0 * math.pi * step / 7.0)
        w2 = math.cos(2.0 * math.pi * step / 13.0)
        harmonic_bias = 0.5 * (w1 + w2)

        reasons = [f"harmonic wave {harmonic_bias:+.2f}"]

        # 2. Reactive diagnostic adjustments ("fits the training")
        diag_bias = 0.0
        if health:
            high_freq = float(health.get("high_freq", 0.12))
            uncertainty = float(health.get("uncertainty", 0.0))
            entropy = float(health.get("entropy", 0.80))
            std = float(health.get("contrast_std", 0.20))

            # Reaction 1: Blur / missing high frequencies -> push toward fine rungs
            if high_freq < 0.08:
                diag_bias += 0.45
                reasons.append(f"blur high_freq={high_freq:.3f} (+0.45 fine bias)")
            elif high_freq < 0.12:
                diag_bias += 0.20
                reasons.append(f"modest high_freq={high_freq:.3f} (+0.20 fine bias)")
            elif high_freq > 0.28:
                # Plenty of fine detail; consolidate coarse/mid structure
                diag_bias -= 0.15
                reasons.append(f"high edge density ({high_freq:.3f}) (-0.15 mid bias)")

            # Reaction 2: Ambiguity / PopPair disagreement / instability -> dive to coarse rungs
            if uncertainty > 0.35:
                diag_bias -= 0.50
                reasons.append(f"uncertainty={uncertainty:.3f} (-0.50 coarse dive)")

            # Reaction 3: Contrast / entropy collapse -> pull toward mid-scale (64/80)
            if entropy < 0.60 or std < 0.12:
                # Cancel extremes to anchor in mid-range
                diag_bias = -0.5 * harmonic_bias
                reasons.append(f"contrast collapse (std={std:.3f}) (center mid)")

        # Target continuous rung index [0 .. n-1]
        target_pos = (harmonic_bias + diag_bias + 1.0) / 2.0
        target_idx = float(np.clip(target_pos * (n - 1), 0.0, float(n - 1)))

        # 3. Multi-factor utility evaluation across candidate rungs
        scores = []
        for i, s in enumerate(candidates):
            key = str(s)
            s_trials = int(trials.get(key, 0))
            s_err = float(errors.get(key, 0.05))

            # Gaussian proximity to wave target
            dist = abs(i - target_idx)
            bandwidth = max(1.4, n / 6.0)
            wave_score = math.exp(-0.5 * (dist / bandwidth) ** 2)

            # UCB exploration bonus (counteracts scale starvation)
            curiosity_bonus = self.curiosity * math.sqrt(math.log(total_trials + 2) / (s_trials + 1))

            # Bounded error contribution
            err_score = min(1.0, s_err * 2.0)

            total_utility = wave_score + curiosity_bonus + 0.3 * err_score
            scores.append((s, total_utility))

        scores.sort(key=lambda x: x[1], reverse=True)
        chosen = int(scores[0][0])
        self.last_choice = chosen
        self.last_reason = "; ".join(reasons)
        return chosen
