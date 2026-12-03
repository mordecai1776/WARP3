# WARP3/projects/image_video_to_blender/environment_and_compute_probe.py
#
# ============================================================================
#  Pathway   : WARP3/projects/image_video_to_blender/environment_and_compute_probe.py
#  Used by   : pipeline runners, diagnostics, and build checks.
#  Uses      : os, pathlib, platform, psutil, shutil, subprocess, sys.
#  Description:
#    Detect Blender, FFmpeg, reconstruction tools, GPU, VRAM, storage, and
#    available degraded execution paths across Windows and cross-platform.
#  User intention:
#    Honest capability assessment of host environment so workloads are routed
#    to GPU or CPU fallbacks appropriately.
# ============================================================================
from __future__ import annotations

import glob
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from typing import Any, Dict, List, Optional

try:
    import psutil
except ImportError:
    psutil = None

try:
    import torch
    HAS_TORCH = True
except ImportError:
    torch = None
    HAS_TORCH = False


def detect_blender() -> Optional[str]:
    """Detect Blender executable across system PATH and standard Windows/Linux locations."""
    # 1. System PATH
    found = shutil.which("blender")
    if found:
        return str(Path(found).resolve())

    # 2. Windows standard installation locations
    if platform.system() == "Windows":
        candidates = [
            r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe",
            r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe",
            r"C:\Program Files\Blender Foundation\Blender 4.0\blender.exe",
        ]
        for c in candidates:
            if os.path.isfile(c):
                return c
        # Wildcard fallback for any version
        wildcard_matches = glob.glob(r"C:\Program Files\Blender Foundation\*\blender.exe")
        if wildcard_matches:
            return wildcard_matches[0]

    # 3. macOS standard locations
    elif platform.system() == "Darwin":
        mac_app = "/Applications/Blender.app/Contents/MacOS/Blender"
        if os.path.isfile(mac_app):
            return mac_app

    # 4. Linux standard locations
    elif platform.system() == "Linux":
        linux_paths = ["/usr/bin/blender", "/snap/bin/blender", "/usr/local/bin/blender"]
        for p in linux_paths:
            if os.path.isfile(p):
                return p

    return None


def detect_ffmpeg() -> Optional[str]:
    """Detect FFmpeg command across system PATH."""
    found = shutil.which("ffmpeg")
    return str(Path(found).resolve()) if found else None


def detect_reconstruction_tools() -> List[str]:
    """Detect presence of known 3D/photogrammetry command tools."""
    tools = ["MeshLab", "Open3D", "colmap", "meshroom_photogrammetry"]
    detected = []
    for tool in tools:
        if shutil.which(tool) or shutil.which(tool.lower()):
            detected.append(tool)
    if detect_blender():
        detected.append("Blender")
    return detected


def detect_gpu() -> Optional[int]:
    """Return count of available CUDA GPU devices."""
    if HAS_TORCH and torch.cuda.is_available():
        return torch.cuda.device_count()
    return None


def detect_vram() -> Optional[float]:
    """Return total VRAM in GB for primary CUDA device."""
    if HAS_TORCH and torch.cuda.is_available() and torch.cuda.device_count() > 0:
        return round(torch.cuda.get_device_properties(0).total_memory / (1024 ** 3), 2)
    return None


def detect_storage() -> Optional[float]:
    """Return free disk space in GB on the active workspace drive."""
    if not psutil:
        return None
    try:
        drive_anchor = Path.cwd().anchor or "."
        return round(psutil.disk_usage(drive_anchor).free / (1024 ** 3), 2)
    except Exception:
        return None


def detect_degraded_execution_paths() -> List[str]:
    """Determine fallbacks if high-tier hardware or engines are missing."""
    paths = []
    if not (HAS_TORCH and torch.cuda.is_available()):
        paths.append("CPU fallback (No CUDA GPU detected)")
    if not detect_blender():
        paths.append("Software mesh-only fallback (Blender not installed)")
    if not detect_ffmpeg():
        paths.append("Frame extraction limited (FFmpeg not on PATH)")
    free_gb = detect_storage()
    if free_gb is not None and free_gb < 10.0:
        paths.append("Limited disk storage fallback (<10 GB free)")
    return paths


def main() -> Dict[str, Any]:
    blender = detect_blender()
    ffmpeg = detect_ffmpeg()
    reconstruction_tools = detect_reconstruction_tools()
    gpu = detect_gpu()
    vram = detect_vram()
    storage = detect_storage()
    degraded_paths = detect_degraded_execution_paths()

    result = {
        "Blender": blender,
        "FFmpeg": ffmpeg,
        "Reconstruction Tools": reconstruction_tools,
        "GPU": gpu,
        "VRAM (GB)": vram,
        "Storage (GB)": storage,
        "Degraded Execution Paths": degraded_paths,
        "Platform": platform.system(),
        "Python": sys.version.split()[0],
    }
    return result


if __name__ == "__main__":
    res = main()
    for k, v in res.items():
        print(f"{k:26s}: {v}")
