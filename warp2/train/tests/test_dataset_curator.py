# WARP2/warp2/train/tests/test_dataset_curator.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_dataset_curator.py
#  Used by   : pytest.
#  Uses      : warp2/train/dataset_curator.py.
#  Description:
#    Tests for autonomous dataset discovery, quality filtering, and creation.
#  User intention (Andrew, 2026-09-22):
#    "build a system to look for new datasets and keep the best of them and create new ones when needed"
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path
from PIL import Image
import pytest

from warp2.train.dataset_curator import (
    DatasetCurator,
    compute_image_quality,
)


def _make_dummy_image(path: Path, size: tuple[int, int] = (600, 600), color=(128, 128, 128)) -> Path:
    img = Image.new("RGB", size, color=color)
    # Add some variation so variance > 0
    for x in range(0, min(100, size[0])):
        for y in range(0, min(100, size[1])):
            img.putpixel((x, y), (255, 0, 0))
    img.save(path, "PNG")
    return path


def test_compute_image_quality(tmp_path):
    """Quality scoring accurately detects dimensions, variance, and non-corruption."""
    good_img = _make_dummy_image(tmp_path / "good.png", size=(800, 600))
    res = compute_image_quality(good_img)

    assert res["valid"] is True
    assert res["width"] == 800
    assert res["height"] == 600
    assert res["score"] > 0.4
    assert res["digest"] != ""

    # Test corrupted image
    bad_img = tmp_path / "corrupt.png"
    bad_img.write_bytes(b"garbage not an image")
    bad_res = compute_image_quality(bad_img)
    assert bad_res["valid"] is False
    assert bad_res["score"] == 0.0


def test_curate_and_filter_media(tmp_path, monkeypatch):
    """Media items are deduplicated by hash, scored, and filtered by minimum quality."""
    import readers

    # This check measures local quality/deduplication, not resident vision models.
    monkeypatch.setattr(readers, "test_searched_image",
                        lambda *a, **k: {"passed": False, "judged": False})
    curator = DatasetCurator(tmp_path, tmp_path / "state")

    img1 = _make_dummy_image(tmp_path / "img1.png", (640, 640), (100, 150, 200))
    img2 = _make_dummy_image(tmp_path / "img2.png", (800, 600), (50, 60, 70))
    # Duplicate of img1
    img3 = tmp_path / "img3.png"
    img3.write_bytes(img1.read_bytes())

    items = [
        {"path": str(img1), "title": "Image 1"},
        {"path": str(img2), "title": "Image 2"},
        {"path": str(img3), "title": "Image 3 (duplicate)"},
    ]

    curated = curator.curate_and_filter_media(items, min_quality=0.2)
    # img3 should be deduplicated
    assert len(curated) == 2
    assert curated[0]["score"] >= curated[1]["score"]


def test_build_visual_dataset(tmp_path):
    """Dataset builder partitions files into 80/20 train/test splits and writes manifest."""
    state_dir = tmp_path / "state"
    curator = DatasetCurator(tmp_path, state_dir)

    imgs = []
    for i in range(10):
        p = _make_dummy_image(tmp_path / f"sample_{i}.png", (550, 550), (i * 20, 100, 100))
        imgs.append({"path": str(p), "score": 0.8})

    manifest = curator.build_visual_dataset("red_apple", imgs, split_ratio=0.8)

    assert manifest["dataset_name"] == "red_apple"
    assert manifest["total_samples"] == 10
    assert len(manifest["train_samples"]) == 8
    assert len(manifest["test_samples"]) == 2

    manifest_file = state_dir / "datasets" / "red_apple" / "dataset_manifest.json"
    assert manifest_file.is_file()
    saved = json.loads(manifest_file.read_text(encoding="utf-8"))
    assert saved["dataset_name"] == "red_apple"
