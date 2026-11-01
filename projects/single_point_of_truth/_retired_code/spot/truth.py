# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/truth.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/truth.py
#  Used by   : augment.py, train.py, evaluate.py, triangulate.py, tests.
#  Uses      : (stdlib) hashlib, pathlib; numpy; PIL (guarded).
#  Description:
#    THE single point of truth: one image, sha-bound to its source bytes,
#    resized and normalized to [-1,1]. The sha rides every checkpoint and
#    metric so no run can silently swap its truth.
#  User intention (Andrew 2026-07-20):
#    "A single image with a single label" — everything positive descends here.
# ============================================================================
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np


def load_truth(path, image_size: int, channels: int = 3) -> dict:
    p = Path(path)
    raw = p.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("PIL required — py -3.11 -m pip install pillow") from exc
    img = Image.open(p).convert("RGB" if channels == 3 else "L")
    img = img.resize((image_size, image_size), Image.LANCZOS)
    arr = np.asarray(img, dtype=np.float32) / 127.5 - 1.0
    arr = arr.transpose(2, 0, 1) if channels == 3 else arr[None, :, :]
    return {"array": arr, "sha256": sha, "path": str(p)}
