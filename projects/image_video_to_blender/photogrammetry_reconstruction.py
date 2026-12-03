# WARP3/projects/image_video_to_blender/photogrammetry_reconstruction.py
#
# ============================================================================
#  Pathway   : WARP3/projects/image_video_to_blender/photogrammetry_reconstruction.py
#  Used by   : nothing yet; written for its work unit
#  Uses      : json
#              shutil
#              pathlib
#  Description:
#    Photogrammetry handoff and reconstruction planning.
#  User intention:
#    reconstruct a textured 3D object from images or video and export
#    geometry, cameras, and texture data (from: stated)
# ============================================================================
"""Photogrammetry handoff and reconstruction planning.

The heavy reconstruction backend is selected at runtime. This module makes
the stage useful before a backend is installed: it validates the input
manifest, records the chosen mode, and emits a reproducible job specification.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path


BACKENDS = ("meshroom", "colmap", "openmvg", "blender")


def available_backends() -> dict[str, str | None]:
    """Return the available backends with their executable paths."""
    return {name: shutil.which(name) for name in BACKENDS}


def plan(manifest: dict, output: Path, mode: str = "auto") -> dict:
    """Create a backend-neutral reconstruction plan from an input manifest."""
    if manifest.get("schema") != "warp2.media_manifest.v1":
        raise ValueError("unsupported or missing media manifest schema")
    media = list(manifest.get("media") or [])
    if not media:
        raise ValueError("reconstruction requires at least one media item")
    images = sum(row.get("kind") == "image" for row in media)
    videos = sum(row.get("kind") == "video" for row in media)
    if mode not in {"auto", "photogrammetry", "single_image"}:
        raise ValueError(f"unknown reconstruction mode: {mode}")
    selected = "single_image" if mode == "auto" and images + videos == 1 else (
        "photogrammetry" if mode == "auto" else mode)
    result = {
        "schema": "warp2.reconstruction_plan.v1",
        "mode": selected,
        "input_manifest": manifest.get("source"),
        "media_count": len(media),
        "image_count": images,
        "video_count": videos,
        "backend_candidates": available_backends(),
        "outputs": {
            "mesh": "reconstruction/mesh.glb",
            "texture_dir": "reconstruction/textures",
            "report": "reconstruction/report.json"
        },
        "status": "planned",
    }
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result
