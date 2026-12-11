# WARP3/warp2/room/tests/test_the_warp_keeps_to_its_disk_limit_without_losing_anything.py
#
#  Pathway   : WARP3/warp2/room/tests/test_the_warp_keeps_to_its_disk_limit_without_losing_anything.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/room/footprint.py.
#  Description: the footprint steer measures, compresses cold folders over the limit, and loses no byte.
#  User intention (Andrew, 2026-12-10: "The warp should have a 200 gb limit it trys to stay at"): the footprint is
#  measured across the warp's folders; over the limit, the seldom-read folders are compressed in place and every
#  byte still reads back the same; under it, nothing is done.
from __future__ import annotations

import os
import time

import pytest

from warp2.room import footprint as fp


# Intention: the made-up stand-in's warp, giving the code under test only what this test needs.
def _warp(tmp_path):
    root = tmp_path / "WARP3"
    cold = root / "state" / "models" / "eye" / "pairs_small" / "book_kept_back"
    cold.mkdir(parents=True)
    data = bytes(4 << 20)   # zeros: compress to almost nothing
    (cold / "page-01.bin").write_bytes(data)
    (tmp_path / "WARP3_SEED" / "eye").mkdir(parents=True)
    (tmp_path / "WARP3_SEED" / "eye" / "page-02.bin").write_bytes(data)
    return root, data


# Intention: footprint counts the warp and its seed.
def test_footprint_counts_the_warp_and_its_seed(tmp_path, monkeypatch):
    monkeypatch.delenv("WARP3_SEED_DIR", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    root, data = _warp(tmp_path)
    got = fp.Footprint(root).measure()
    assert got["by_place"]["warp"] >= len(data) // 2 and got["by_place"]["seed"] > 0
    assert got["limit"] == 200 * 2**30 and got["over"] == 0


# Intention: under the limit nothing is done.
def test_under_the_limit_nothing_is_done(tmp_path, monkeypatch):
    monkeypatch.delenv("WARP3_SEED_DIR", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    root, _ = _warp(tmp_path)
    said = fp.Footprint(root).steer()
    assert said["compressed"] == [] and said["over"] == 0
    assert not fp.over_limit(root / "state") and not fp.due(root / "state")


# Intention: over the limit cold folders are compressed and read back the same.
@pytest.mark.skipif(os.name != "nt", reason="the disk's own compression is Windows'")
def test_over_the_limit_cold_folders_are_compressed_and_read_back_the_same(tmp_path, monkeypatch):
    monkeypatch.delenv("WARP3_SEED_DIR", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setenv(fp.LIMIT_SETTING, str(1 / 1024))   # 1 MB: over
    root, data = _warp(tmp_path)
    said = fp.Footprint(root).steer()
    assert len(said["compressed"]) == 2 and said["after"] < said["before"]
    cold = root / "state" / "models" / "eye" / "pairs_small" / "book_kept_back" / "page-01.bin"
    assert cold.read_bytes() == data and fp.on_disk(cold) < len(data)
    later = cold.parent / "page-03.bin"   # written after: compressed by the disk itself (its lazy writer, seconds)
    later.write_bytes(data)
    for _ in range(60):
        if fp.on_disk(later) < len(data):
            break
        time.sleep(0.5)
    assert later.read_bytes() == data and fp.on_disk(later) < len(data)
