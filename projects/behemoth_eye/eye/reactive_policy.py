# WARP3/projects/behemoth_eye/eye/reactive_policy.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/reactive_policy.py
#  Used by   : eye/warp_pictures.py, pairs/value_loss.py, eye/painter.py,
#              warp2/ask/picture_round.py.
#  Uses      : numpy, json; stdlib pathlib.
#  Description:
#    Closed-loop reactive controller that continuously inspects vision
#    telemetry (spectral sharpness, color entropy, PopPair uncertainty,
#    generalization gap) and dynamically adapts:
#      - Loss weights: Laplacian sharpness, edge gradients, texture variance,
#        chromatic saturation.
#      - Refinement passes: increases fine-look refinement passes when blur is high.
#      - Curriculum ratio: mines harder references when generalization gap widens.
#      - Master flip invariance: tightens concept clustering when separation lags.
#  User intention (Andrew, 2026-10-05):
#    "we need to get the system to react to all of the analsis and to use all the
#     training meathods in the best ways we can combine them."
# ============================================================================
"""Closed-loop reactive policy controller for adaptive vision training."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import logging


class ReactivePolicy:
    """Dynamically adapts training hyperparameters based on live analysis feedback."""

    _instance: ReactivePolicy | None = None

    def __init__(
        self,
        high_weight: float = 0.25,
        edge_weight: float = 0.25,
        var_weight: float = 0.25,
        chroma_weight: float = 0.20,
        refinement_passes: int = 1,
        hard_ratio: float = 0.50,
        flip_weight: float = 0.50,
    ) -> None:
        self.high_weight = float(high_weight)
        self.edge_weight = float(edge_weight)
        self.var_weight = float(var_weight)
        self.chroma_weight = float(chroma_weight)
        self.refinement_passes = int(refinement_passes)
        self.hard_ratio = float(hard_ratio)
        self.flip_weight = float(flip_weight)
        self.last_adaptation: dict[str, Any] = {}
        self.last_health: dict[str, float] = {}
        self.perceptual_enabled: bool = False

    @classmethod
    def current(cls) -> "ReactivePolicy":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def adapt(
        self,
        health: dict[str, float],
        train_error: float | None = None,
        val_error: float | None = None,
        master_apart: float | None = None,
    ) -> dict[str, Any]:
        """Inspect analytical metrics and adjust training/rendering hyperparameters."""
        self.perceptual_enabled = True
        self.last_health = {str(k): float(v) for k, v in health.items() if v is not None}
        high_freq = float(health.get("high_freq", 0.0))
        entropy = float(health.get("entropy", 0.0))
        std = float(health.get("contrast_std", 0.0))

        reasons = []

        # 1. Blur reaction: if high frequencies are lacking, ramp up edge & Laplacian loss
        if high_freq < 0.06:
            self.high_weight = 0.40
            self.edge_weight = 0.35
            self.refinement_passes = 2
            reasons.append(f"blur detected (high_freq {high_freq:.3f}) -> boosted sharpness to 0.40 and passes to 2")
        elif high_freq < 0.12:
            self.high_weight = 0.28
            self.edge_weight = 0.28
            self.refinement_passes = 1
            reasons.append(f"moderate sharpness (high_freq {high_freq:.3f}) -> set sharpness to 0.28")
        else:
            self.high_weight = 0.20
            self.edge_weight = 0.20
            self.refinement_passes = 1

        # 2. De-greying reaction: if contrast or entropy is depressed, boost variance and chroma
        if std < 0.12 or entropy < 0.55:
            self.var_weight = 0.40
            self.chroma_weight = 0.35
            reasons.append(f"flat grey detected (std {std:.3f}, entropy {entropy:.3f}) -> boosted variance to 0.40, chroma to 0.35")
        elif std < 0.20 or entropy < 0.75:
            self.var_weight = 0.28
            self.chroma_weight = 0.25
            reasons.append(f"recovering contrast (std {std:.3f}) -> set variance to 0.28, chroma to 0.25")
        else:
            self.var_weight = 0.20
            self.chroma_weight = 0.15

        # 3. Overfitting reaction: if validation error lags behind training error, mine harder references
        if train_error is not None and val_error is not None:
            gap = float(val_error - train_error)
            if gap > 0.025:
                self.hard_ratio = 0.70
                reasons.append(f"generalization gap ({gap:.3f}) -> raised hard reference mining to 70%")
            elif gap < 0.005:
                self.hard_ratio = 0.40
            else:
                self.hard_ratio = 0.50

        # 4. Master separation reaction: if concept cluster is diffuse, force spatial invariance
        if master_apart is not None:
            if float(master_apart) < 0.35:
                self.flip_weight = 0.80
                reasons.append(f"diffuse master apart ({master_apart:.3f}) -> raised flip invariance to 80%")
            else:
                self.flip_weight = 0.50

        self.last_adaptation = {
            "high_weight": round(self.high_weight, 3),
            "edge_weight": round(self.edge_weight, 3),
            "var_weight": round(self.var_weight, 3),
            "chroma_weight": round(self.chroma_weight, 3),
            "refinement_passes": self.refinement_passes,
            "hard_ratio": round(self.hard_ratio, 2),
            "flip_weight": round(self.flip_weight, 2),
            "reasons": reasons,
        }
        return self.last_adaptation

    def loss_weights(self) -> dict[str, float]:
        """Active loss weighting dictionary."""
        return {
            "high": self.high_weight,
            "edge": self.edge_weight,
            "var": self.var_weight,
            "chroma": self.chroma_weight,
        }

    def save(self, path: Path | str) -> None:
        """Persist policy state."""
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "high_weight": self.high_weight,
            "edge_weight": self.edge_weight,
            "var_weight": self.var_weight,
            "chroma_weight": self.chroma_weight,
            "refinement_passes": self.refinement_passes,
            "hard_ratio": self.hard_ratio,
            "flip_weight": self.flip_weight,
            "last_adaptation": self.last_adaptation,
            "last_health": self.last_health,
            "perceptual_enabled": self.perceptual_enabled,
        }
        from warp2.record.kept_file import write_kept
        write_kept(p, data, indent=2)  # whole, under a temporary name (2026-11-07)

    def load(self, path: Path | str) -> None:
        """Restore policy state; a file that cannot be read stops here (never the defaults saved over it)."""
        from warp2.record.kept_file import read_kept
        p = Path(path)
        if not p.is_file():
            return
        data = read_kept(p, dict)
        try:
            self.high_weight = float(data.get("high_weight", self.high_weight))
            self.edge_weight = float(data.get("edge_weight", self.edge_weight))
            self.var_weight = float(data.get("var_weight", self.var_weight))
            self.chroma_weight = float(data.get("chroma_weight", self.chroma_weight))
            self.refinement_passes = int(data.get("refinement_passes", self.refinement_passes))
            self.hard_ratio = float(data.get("hard_ratio", self.hard_ratio))
            self.flip_weight = float(data.get("flip_weight", self.flip_weight))
            self.last_adaptation = dict(data.get("last_adaptation", {}))
            self.last_health = dict(data.get("last_health", {}))
            self.perceptual_enabled = bool(data.get("perceptual_enabled", self.perceptual_enabled))
        except Exception as exc:
            logging.getLogger(__name__).warning("load: %s: %s", type(exc).__name__, exc)
