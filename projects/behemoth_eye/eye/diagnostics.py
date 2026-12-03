# WARP3/projects/behemoth_eye/eye/diagnostics.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/diagnostics.py
#  Used by   : eye/warp_pictures.py, eye/painter.py.
#  Uses      : numpy, torch; (stdlib) math.
#  Description:
#    Real-time vision telemetry and diagnostic analytics for the Eye & Painter:
#      1. 2D Spectral Decomposition (FFT) - tracks high-frequency detail vs blur.
#      2. Color Entropy & Dynamic Range - tracks de-greying and vividness.
#      3. PopPair Uncertainty Mapping - visualizes normal vs inverse disagreement.
#      4. Fisher Concept Ratio - measures concept cluster tightness.
#  User intention (Andrew, 2026-10-05):
#    "can we get all of that in there" - real-time analytical diagnostics.
# ============================================================================
"""Real-time vision telemetry and diagnostic analytics."""
from __future__ import annotations

import numpy as np
import torch


def spectral_analysis(img: np.ndarray) -> dict[str, float]:
    """2D Fast Fourier Transform power spectrum decomposed into radial frequency bands.

    Returns power ratio in:
      - low: macro silhouette & global mass (radius < 0.15)
      - mid: contours & limb structures (0.15 <= radius < 0.45)
      - high: fine textures, whiskers, sharp edges (radius >= 0.45)
    """
    arr = np.asarray(img, dtype=np.float32)
    if arr.ndim == 3 and arr.shape[0] == 3:
        arr = arr.transpose(1, 2, 0)
    # Luminance channel
    y = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    h, w = y.shape
    if min(h, w) < 4:
        return {"low": 1.0, "mid": 0.0, "high": 0.0}

    f = np.fft.fft2(y)
    fshift = np.fft.fftshift(f)
    mag = np.abs(fshift) ** 2

    cy, cx = h // 2, w // 2
    y_idx, x_idx = np.ogrid[:h, :w]
    r = np.sqrt((y_idx - cy) ** 2 + (x_idx - cx) ** 2)
    max_r = np.sqrt(cy ** 2 + cx ** 2) + 1e-9
    norm_r = r / max_r

    total = float(mag.sum()) + 1e-12
    low = float(mag[norm_r < 0.15].sum() / total)
    mid = float(mag[(norm_r >= 0.15) & (norm_r < 0.45)].sum() / total)
    high = float(mag[norm_r >= 0.45].sum() / total)
    return {"low": round(low, 4), "mid": round(mid, 4), "high": round(high, 4)}


def contrast_entropy(img: np.ndarray) -> dict[str, float]:
    """Shannon entropy and dynamic contrast of color channels to track de-greying."""
    arr = np.asarray(img, dtype=np.float32)
    std = float(arr.std())
    dyn = float(arr.max() - arr.min())

    hist, _ = np.histogram(arr.clip(0.0, 1.0), bins=32, range=(0.0, 1.0))
    p = hist / (hist.sum() + 1e-12)
    p = p[p > 0]
    entropy = float(-np.sum(p * np.log2(p)) / 5.0)  # normalized scale ~0..1
    return {"std": round(std, 4), "entropy": round(entropy, 4), "dynamic_range": round(dyn, 4)}


def measure_canvas_health(img: np.ndarray) -> dict[str, float]:
    """Unified telemetry summary for a finished canvas drawing."""
    spec = spectral_analysis(img)
    cont = contrast_entropy(img)
    return {
        "high_freq": spec["high"],
        "mid_freq": spec["mid"],
        "low_freq": spec["low"],
        "entropy": cont["entropy"],
        "contrast_std": cont["std"],
        "dynamic_range": cont["dynamic_range"],
    }


def pop_uncertainty(pair, rows: torch.Tensor) -> torch.Tensor:
    """Pixel-level disagreement between normal network and inverse network in PopPair.

    High values indicate ambiguous regions where the networks have high doubt.
    """
    if not hasattr(pair, "normal") or not hasattr(pair, "inverse"):
        return torch.zeros(rows.shape[0])
    with torch.inference_mode():
        normal = torch.tanh(pair.normal.logits(rows.float()))
        inverse = torch.tanh(pair.inverse.logits(rows.float()))
        disagreement = torch.abs(normal - (-inverse)).mean(dim=1)
    return disagreement.cpu()


def fisher_concept_ratio(class_reps: list[np.ndarray], other_reps: list[np.ndarray]) -> float:
    """Fisher's Discriminant Ratio: inter-concept distance / intra-concept variance.

    Higher indicates a tighter, more cohesive concept cluster that separates from others.
    """
    if not class_reps or not other_reps:
        return 0.0
    c_arr = np.asarray(class_reps, dtype=np.float32)
    o_arr = np.asarray(other_reps, dtype=np.float32)

    c_mean = np.mean(c_arr, axis=0)
    o_mean = np.mean(o_arr, axis=0)

    inter_dist = float(np.linalg.norm(c_mean - o_mean))
    intra_var = float(np.mean(np.linalg.norm(c_arr - c_mean, axis=1))) + 1e-6
    return round(inter_dist / intra_var, 4)
