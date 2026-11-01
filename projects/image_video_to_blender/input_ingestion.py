"""Validated image/video input preparation for the reconstruction pipeline.

This first implementation is intentionally dependency-light. It records source
files and produces a deterministic frame manifest; actual video decoding can be
plugged in later without changing the handoff contract.
"""

from __future__ import annotations
import hashlib
import json
from pathlib import Path

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".bmp"}
VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}


def sha256(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def discover(source: Path) -> list[Path]:
    """Return supported media in stable order, accepting a file or folder."""
    source = Path(source)
    if source.is_file():
        candidates = [source]
    elif source.is_dir():
        candidates = [item for item in source.rglob("*") if item.is_file()]
    else:
        raise FileNotFoundError(source)
    return sorted(
        (item for item in candidates
         if item.suffix.lower() in IMAGE_SUFFIXES | VIDEO_SUFFIXES),
        key=lambda item: item.as_posix().lower(),
    )


def build_manifest(source: Path, output: Path) -> dict:
    """Write a provenance manifest and fail clearly when no media is present."""
    files = discover(source)
    if not files:
        raise ValueError(f"no supported image or video media found under {source}")
    root = Path(source).parent if Path(source).is_file() else Path(source)
    rows = [{
        "path": item.relative_to(root).as_posix() if item.is_relative_to(root) else str(item),
        "absolute_path": str(item.resolve()),
        "kind": "image" if item.suffix.lower() in IMAGE_SUFFIXES else "video",
        "suffix": item.suffix.lower(),
        "bytes": item.stat().st_size,
        "sha256": sha256(item),
    } for item in files]
    manifest = {"schema": "warp2.media_manifest.v1", "source": str(Path(source).resolve()),
                "media": rows, "count": len(rows)}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest
