# WARP3/warp2/tags/media/flower_signature.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/media/flower_signature.py
#  Used by   : warp2/tags/media/door.py (MediaDoor), warp2/tags/media/tests/.
#  Uses      : projects/behemoth_eye/eye/ladder/flower_areas.py (FlowerPicture,
#              THREE_ANGLES, FIVE_ANGLES, ANGLES); numpy, hashlib, math.
#  Description:
#    FLOWER-OF-LIFE MEDIA SIGNATURE AND ROTATION-AWARE TAGS. Reads a 2-D
#    picture (or 2-D projection of a 3-D / video tensor) from its centre using
#    the Flower of Life at 3 and 5 angles (0, 20, 40 deg and 6, 18, 30, 42, 54
#    deg). Produces:
#      - radial ring area averages from the centre out (rotation-invariant
#        across any turn about the centre);
#      - the 8-angle flower circle summary and canonical orientation angle
#        `angle_deg` (measured from the first radial dipole relative to the
#        centre);
#      - a rotation-invariant `<fl:...>` flower tag (quantized radial rings
#        from the centre) so a rotated or scaled view of the same centred
#        pattern shares its flower base tag and differs only in its `angle_deg`
#        and `scale` tags;
#      - optional FlowerPicture 8-angle circle-average read and reconstruction.
#  User intention (Andrew, 2026-10-26; 2026-11-11 22:27-22:48): "and how does
#    that handle a rotated image" - the flower of life read from a centre at 3
#    and 5 angles, each value carrying its angle, scale and offset.
#    BUILD_LOG 679; BUILD_LOG 1582.
# ============================================================================
"""Flower-of-life 3+5 angle descriptors and rotation-invariant tags for images and spatial media."""
from __future__ import annotations

import hashlib
import math
import numpy as np

from projects.behemoth_eye.eye.ladder.flower_areas import ANGLES, FIVE_ANGLES, THREE_ANGLES, FlowerPicture

RING_EDGES = (0.0, 0.25, 0.5, 0.75, 1.0)


def _to_chw(array: np.ndarray) -> np.ndarray:
    """Intention: normalize a 2-D or higher spatial array to a 2-D (C, H, W) float64 view by averaging extra axes."""
    arr = np.asarray(array, dtype=np.float64)
    if arr.ndim == 1:
        side = max(1, int(math.isqrt(arr.size)))
        padded = np.zeros(side * side, dtype=np.float64)
        padded[:min(arr.size, padded.size)] = arr.ravel()[:padded.size]
        return padded.reshape(1, side, side)
    if arr.ndim == 2:
        return arr[None, ...]
    while arr.ndim > 3:
        arr = arr.mean(axis=-1)
    return arr


CANONICAL_SIDE = 48


def _canonical_chw(chw: np.ndarray) -> np.ndarray:
    """Intention: reduce large spatial arrays to at most CANONICAL_SIDE per axis by stride averaging so FlowerPicture
    circle reads run in milliseconds at any image resolution."""
    _c, h, w = chw.shape
    sh = max(1, h // CANONICAL_SIDE)
    sw = max(1, w // CANONICAL_SIDE)
    if sh == 1 and sw == 1:
        return chw
    return chw[:, ::sh, ::sw]


def flower_signature(array: np.ndarray, radius: float = 0.0) -> dict:
    """Intention: compute the Flower-of-Life radial-ring and 3+5 angle descriptor from the image's centre."""
    full_chw = _to_chw(array)
    channels, orig_high, orig_wide = full_chw.shape
    orig_cy, orig_cx = (orig_high - 1) / 2.0, (orig_wide - 1) / 2.0
    orig_max_r = max(1.0, min(orig_high, orig_wide) / 2.0)

    chw = _canonical_chw(full_chw)
    _, high, wide = chw.shape
    cy, cx = (high - 1) / 2.0, (wide - 1) / 2.0
    max_r = max(1.0, min(high, wide) / 2.0)
    yy, xx = np.mgrid[0:high, 0:wide]
    dy, dx = yy - cy, xx - cx
    norm_r = np.hypot(dy, dx) / max_r
    grey = chw.mean(axis=0)

    # 1. Concentric radial ring averages inside the Inscribed Circle (norm_r <= 1.0) — invariant to rotation!
    radial_rings = []
    for r0, r1 in zip(RING_EDGES[:-1], RING_EDGES[1:]):
        mask = (norm_r >= r0) & (norm_r < r1)
        val = float(grey[mask].mean()) if np.any(mask) else float(grey.mean())
        radial_rings.append(round(val, 4))

    # 2. Dominant canonical angle from the centre (first circular moment inside norm_r <= 0.9):
    disc = norm_r <= 0.9
    if np.any(disc):
        weights = grey[disc] - float(grey[disc].mean())
        angles = np.arctan2(dy[disc], dx[disc])
        vx = float(np.sum(weights * np.cos(angles)))
        vy = float(np.sum(weights * np.sin(angles)))
        angle_rad = math.atan2(vy, vx) if (abs(vx) + abs(vy)) > 1e-9 else 0.0
    else:
        angle_rad = 0.0
    angle_deg = round((math.degrees(angle_rad) + 360.0) % 360.0, 2)

    # 3. Flower-of-Life 8-angle (3 + 5) circle averages:
    rad = float(radius) if radius > 0 else max(2.0, min(high, wide) / 6.0)
    fp = FlowerPicture(rad, angles=ANGLES)
    reads = fp.read(chw)
    three_means = [round(float(vals.mean()), 4) if vals.size else 0.0 for _c, vals in reads[:len(THREE_ANGLES)]]
    five_means = [round(float(vals.mean()), 4) if vals.size else 0.0 for _c, vals in reads[len(THREE_ANGLES):]]

    # 4. Rotation-invariant flower tag `<fl:...>` built from quantized radial rings + channel count:
    # Quantize radial ring profile (normalized to 0..1 range of the image) so 90/180/270 rotations hash identically.
    lo, hi = float(grey.min()), float(grey.max())
    span = max(hi - lo, 1e-6)
    quant_rings = [int(round(((v - lo) / span) * 16.0)) for v in radial_rings]
    fl_payload = f"{channels}|{'|'.join(map(str, quant_rings))}".encode("utf-8")
    fl_hash = hashlib.blake2b(fl_payload, digest_size=6).hexdigest()

    return {
        "flower_tag": f"<fl:{fl_hash}>",
        "centre": [round(orig_cy, 2), round(orig_cx, 2)],
        "scale": round(orig_max_r, 2),
        "radius": round(rad, 2),
        "angle_deg": angle_deg,
        "radial_rings": radial_rings,
        "three_angles": three_means,
        "five_angles": five_means,
    }


def flower_reconstruct(array: np.ndarray, radius: float = 0.0) -> tuple[list, np.ndarray]:
    """Intention: read a 2-D picture into 8-angle (3+5) flower-of-life circle averages and reconstruct it."""
    chw = _to_chw(array)
    _, high, wide = chw.shape
    rad = float(radius) if radius > 0 else max(2.0, min(high, wide) / 8.0)
    fp = FlowerPicture(rad, angles=ANGLES)
    read_sections = fp.read(chw)
    reconstructed = fp.made(read_sections, high, wide)
    return read_sections, reconstructed
