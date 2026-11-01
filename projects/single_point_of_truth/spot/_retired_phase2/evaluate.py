# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/evaluate.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/evaluate.py
#  Used by   : run.py, tests.
#  Uses      : torch (guarded); spot/{truth,config}; numpy.
#  Description:
#    Single-detector similarity spectrum — score a probe folder with the one
#    ratio, grouped by filename prefix. Kept for single-run inspection; the
#    battery uses triangulate.cross_score for the ensemble picture.
# ============================================================================
from __future__ import annotations

from pathlib import Path

import numpy as np

from spot.config import SpotConfig
from spot.truth import load_truth


def spectrum(net, cfg: SpotConfig, probe_dir, *, device: str = "cpu") -> dict:
    import torch
    groups = {}
    for p in sorted(Path(probe_dir).glob("*")):
        if p.suffix.lower() not in (".png", ".jpg", ".jpeg", ".bmp", ".webp"):
            continue
        arr = load_truth(p, cfg.image_size, cfg.channels)["array"]
        with torch.no_grad():
            score = float(net(torch.from_numpy(arr[None]).to(device)).item())
        groups.setdefault(p.stem.split("_")[0], []).append(round(score, 4))
    return {g: {"mean": round(float(np.mean(v)), 4), "n": len(v)}
            for g, v in groups.items()}
