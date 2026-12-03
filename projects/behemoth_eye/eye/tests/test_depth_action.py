# WARP3/projects/behemoth_eye/eye/tests/test_depth_action.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_depth_action.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/depth_painter.py, eye/eye.py, eye/warp_eye.py; numpy, PIL, torch.
#  Description:
#    The depth map is an action pair of the Eye that learns by matching
#    values: on pictures whose colour tells their depth, after a few lessons
#    it draws an unseen picture's depth closer than a flat guess; depth is
#    kept on its log scale exactly; the warp's Eye has the "depth" action
#    and keeps the pair through a save. Per-pixel correction (BUILD_LOG 666):
#    drawn first, then each pixel taught by its error, once per photo.
#  User intention (Andrew, 2026-10-25): "have the depth map as a action
#    network pair"; "it should be just a matter of matching values".
#    BUILD_LOG 659.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.depth_painter import DepthPainter, depth_to_unit, unit_to_depth  # noqa: E402
from behemoth_eye.eye.eye import Eye  # noqa: E402


def _scene(tmp_path, k: int, size: int = 32):
    """Intention: a picture whose colour tells its depth — red is 1 m away, blue 6 m — split at a different place each time."""
    rng = np.random.default_rng(k)
    cut = int(rng.integers(8, size - 8))
    photo = np.zeros((size, size, 3), dtype=np.uint8)
    metres = np.full((size, size), 6.0)
    if k % 2:
        photo[:, :cut] = (220, 30, 30); photo[:, cut:] = (30, 30, 220); metres[:, :cut] = 1.0
    else:
        photo[:cut] = (30, 30, 220); photo[cut:] = (220, 30, 30); metres[cut:] = 1.0
    path = tmp_path / f"scene_{k}.png"
    Image.fromarray(photo).save(path)
    return path, metres


def test_depth_is_kept_on_its_scale_exactly():
    """Intention: metres to 0..1 and back is the same metres, inside the range."""
    m = np.array([0.5, 1.0, 3.7, 20.0])
    assert np.allclose(unit_to_depth(depth_to_unit(m)), m)


def test_the_depth_pair_learns_by_matching_values(tmp_path):
    """Intention: taught pictures and their depth, it draws an unseen picture's depth closer than a flat guess."""
    torch.manual_seed(0)
    eye, depth = Eye(device="cpu"), DepthPainter("cpu")
    for k in range(1, 9):
        path, metres = _scene(tmp_path, k)
        taken = eye.heads.take("picture", *eye.heads.readers["picture"].read(str(path)))
        depth.learn_depth(eye, taken, metres, passes=6)
    path, metres = _scene(tmp_path, 41)
    taken = eye.heads.take("picture", *eye.heads.readers["picture"].read(str(path)))
    drawn = depth.draw_depth(eye, taken)
    assert drawn.shape == metres.shape
    off, flat = float(np.abs(drawn - metres).mean()), float(np.abs(metres - metres.mean()).mean())
    assert off < flat, f"off by {off:.3f} m, a flat guess by {flat:.3f} m"


def test_the_warp_eye_has_the_depth_action_and_keeps_it(tmp_path):
    """Intention: the depth map is one of the Eye's actions, and its pair comes back from a save as it was."""
    from behemoth_eye.eye.warp_eye import WarpEye
    warp = WarpEye.for_state(tmp_path / "state", "cpu")
    assert "depth" in warp.eye.actions.pairs
    path, metres = _scene(tmp_path, 3)
    taken = warp.eye.heads.take("picture", *warp.eye.heads.readers["picture"].read(str(path)))
    warp.depth.learn_depth(warp.eye, taken, metres, passes=1)
    warp.save(force=True)
    back = WarpEye(warp.home, "cpu") if hasattr(WarpEye, "__call__") else None
    before = {k: v.clone() for k, v in warp.depth.pair.normal.model.state_dict().items()}
    after = back.depth.pair.normal.model.state_dict()
    assert all(torch.equal(before[k], after[k]) for k in before)


def test_per_pixel_correction_draws_first_then_learns_going_through_the_set(tmp_path):
    """Intention (BUILD_LOG 666): each photo is drawn, then corrected pixel by pixel by its error, once; frames it has not learned are drawn closer as it goes, and an unseen one ends closer than a flat guess."""
    torch.manual_seed(0)
    eye, depth = Eye(device="cpu"), DepthPainter("cpu")
    offs = []
    for k in range(1, 25):
        path, metres = _scene(tmp_path, k)
        taken = eye.heads.take("picture", *eye.heads.readers["picture"].read(str(path)))
        offs.append(depth.correct_depth(eye, taken, metres)["off_m"])
    assert sum(offs[-6:]) / 6 < sum(offs[:6]) / 6, offs
    path, metres = _scene(tmp_path, 41)
    taken = eye.heads.take("picture", *eye.heads.readers["picture"].read(str(path)))
    drawn = depth.draw_depth(eye, taken)
    assert float(np.abs(drawn - metres).mean()) < float(np.abs(metres - metres.mean()).mean())
