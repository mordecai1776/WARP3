# WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_lane_reads_under_either_import_name.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_lane_reads_under_either_import_name.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : eye/held_small/zipf_lane.py; numba (skipped without it); numpy; pytest; (stdlib) subprocess.
#  Description:
#    BUILD_LOG 2260: zipf_lane is imported as projects.behemoth_eye.* by the runner's children and as behemoth_eye.*
#    by others. numba's disk cache keeps the name it was made under, so a child that imported the file the other way
#    died with "No module named 'behemoth_eye'" (keep_eye_book_small, learn_videos, 2026-11-26). One process makes
#    the cache under one name, a second reads a lane under the other name: it must give the same bits back.
#  User intention (Andrew, 2026-10-25): the Eye's pairs are kept in its tensor book and retrained round after round;
#    a book that cannot be written stops that.
# ============================================================================
"""A lane is written and read whichever name the module was imported under, whatever the cache holds."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("numba")

WARP3 = Path(__file__).resolve().parents[5]
NAMES = {"short": ("behemoth_eye.eye.held_small.zipf_lane", WARP3 / "projects"),
         "long": ("projects.behemoth_eye.eye.held_small.zipf_lane", WARP3)}
SCRIPT = """
import sys, hashlib, importlib
sys.path.insert(0, {root!r})
import numpy as np
z = importlib.import_module({name!r})
lane = (np.random.default_rng(7).zipf(1.6, 40000) % 256).astype(np.uint8)
kept = z.pack(lane, np.bincount(lane, minlength=256))
assert np.array_equal(np.asarray(z.unpack(kept), dtype=np.uint8), lane)
print(hashlib.sha256(bytes(kept)).hexdigest())
"""


def _run(which: str, cache: Path) -> str:
    """Intention: one fresh process that writes and reads a lane with the module under one import name."""
    name, root = NAMES[which]
    env = dict(os.environ, NUMBA_CACHE_DIR=str(cache), PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, "-I", "-c", SCRIPT.format(root=str(root), name=name)], cwd=str(cache),
                       env=env, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    return r.stdout.strip().splitlines()[-1]


@pytest.mark.parametrize("first,second", [("short", "long"), ("long", "short")])
def test_a_lane_made_cached_under_one_name_reads_under_the_other(tmp_path, first, second):
    assert _run(first, tmp_path) == _run(second, tmp_path)
