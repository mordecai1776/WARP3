# WARP2/projects/photogrammetry_to_blender_adoption/utils.py
#
# ============================================================================
#  Pathway   : WARP2/projects/photogrammetry_to_blender_adoption/utils.py
#  Used by   : uncertainty_visualization.py, validation_and_roundtrip.py, tests.
#  Uses      : json, math, pathlib, typing.
#  Description:
#    Common utility functions for photogrammetry reconstruction data,
#    matrix transformations, confidence normalization, and inspection.
#  User intention:
#    Clean shared helpers across Blender photogrammetry adoption modules.
# ============================================================================
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def print_reconstruction(reconstruction: Any) -> None:
    """Print human-readable summary of a reconstruction dataset or object."""
    if reconstruction is None:
        print("  <Empty Reconstruction>")
        return

    if isinstance(reconstruction, dict):
        meshes = reconstruction.get("meshes", [])
        cameras = reconstruction.get("cameras", [])
        textures = reconstruction.get("textures", [])
        confidence = reconstruction.get("confidence", {})
        print(f"  Reconstruction Summary:")
        print(f"    Meshes   : {len(meshes)} meshes")
        print(f"    Cameras  : {len(cameras)} cameras")
        print(f"    Textures : {len(textures)} textures")
        if confidence:
            mean_conf = confidence.get("mean", "N/A")
            print(f"    Confidence: {mean_conf}")
        return

    # Handle class instance with attributes
    name = getattr(reconstruction, "name", "Reconstruction")
    meshes = getattr(reconstruction, "meshes", [])
    cameras = getattr(reconstruction, "cameras", [])
    print(f"  {name}: {len(meshes)} meshes, {len(cameras)} cameras")


def normalize_coordinates(vertices: List[Tuple[float, float, float]]) -> Tuple[List[Tuple[float, float, float]], Dict[str, float]]:
    """Center vertices at origin and scale within [-1.0, 1.0]."""
    if not vertices:
        return [], {"scale": 1.0, "offset_x": 0.0, "offset_y": 0.0, "offset_z": 0.0}

    xs = [v[0] for v in vertices]
    ys = [v[1] for v in vertices]
    zs = [v[2] for v in vertices]

    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)

    center_x = (min_x + max_x) / 2.0
    center_y = (min_y + max_y) / 2.0
    center_z = (min_z + max_z) / 2.0

    span = max(max_x - min_x, max_y - min_y, max_z - min_z)
    scale = (2.0 / span) if span > 1e-9 else 1.0

    normalized = [
        ((v[0] - center_x) * scale, (v[1] - center_y) * scale, (v[2] - center_z) * scale)
        for v in vertices
    ]

    metadata = {
        "scale": scale,
        "offset_x": center_x,
        "offset_y": center_y,
        "offset_z": center_z,
    }
    return normalized, metadata


def compute_coverage_ratio(depth_samples: List[float], valid_threshold: float = 0.01) -> float:
    """Calculate the valid coverage ratio of a depth map or point cloud."""
    if not depth_samples:
        return 0.0
    valid = sum(1 for d in depth_samples if d > valid_threshold)
    return float(valid) / len(depth_samples)


def euler_to_quaternion(roll: float, pitch: float, yaw: float) -> Tuple[float, float, float, float]:
    """Convert Euler angles (in radians) to quaternion (w, x, y, z)."""
    cr = math.cos(roll * 0.5)
    sr = math.sin(roll * 0.5)
    cp = math.cos(pitch * 0.5)
    sp = math.sin(pitch * 0.5)
    cy = math.cos(yaw * 0.5)
    sy = math.sin(yaw * 0.5)

    w = cr * cp * cy + sr * sp * sy
    x = sr * cp * cy - cr * sp * sy
    y = cr * sp * cy + sr * cp * sy
    z = cr * cp * sy - sr * sp * cy
    return (w, x, y, z)


def compare_reconstruction_data(original: Dict[str, Any], round_trip: Dict[str, Any]) -> Dict[str, Any]:
    """Compare two sets of reconstruction dictionaries and return metric diffs."""
    orig_meshes = len(original.get("meshes", []))
    rt_meshes = len(round_trip.get("meshes", []))
    orig_cams = len(original.get("cameras", []))
    rt_cams = len(round_trip.get("cameras", []))

    diff = {
        "mesh_count_match": orig_meshes == rt_meshes,
        "camera_count_match": orig_cams == rt_cams,
        "original_mesh_count": orig_meshes,
        "round_trip_mesh_count": rt_meshes,
        "match": (orig_meshes == rt_meshes) and (orig_cams == rt_cams),
    }
    return diff


def generate_unique_filename(base: str = "rendered_image.png") -> str:
    """Generate a timestamped or unique file path for rendered output."""
    import time
    p = Path(base)
    stem = p.stem
    suffix = p.suffix or ".png"
    stamp = int(time.time() * 1000)
    return f"{stem}_{stamp}{suffix}"

