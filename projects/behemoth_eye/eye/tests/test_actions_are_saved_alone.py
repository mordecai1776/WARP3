# WARP3/projects/behemoth_eye/eye/tests/test_actions_are_saved_alone.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_actions_are_saved_alone.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/warp_eye.py (WarpEye.save_actions, answer_a_photo), eye/actions_kept.py; numpy, PIL, torch.
#  Description:
#    The Eye's actions, taught by a photo the WARP made a depth map of, are written alone (save_actions) without the
#    whole Eye's save, and an Eye opened afterwards has the taught depth action pair as it was and answers.json shows
#    "did" for depth. Fails on the old code: there was no save_actions, and a child's held-back save lost them.
#  User intention (Andrew, 2026-11-22 16:50): "we need to get the action side fixed". Muse 2200; BUILD_LOG 2195.
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))


def _photo(tmp_path) -> Path:
    """Intention: a small made-up photo to look at."""
    rng = np.random.default_rng(5)
    path = tmp_path / "photo.png"
    Image.fromarray(rng.integers(0, 255, (32, 32, 3), dtype=np.uint8)).save(path)
    return path


def test_the_actions_and_their_answers_are_written_alone_and_come_back(tmp_path):
    from behemoth_eye.eye.warp_eye import WarpEye
    warp = WarpEye.for_state(tmp_path / "state", "cpu")
    taken = warp.eye.heads.take("picture", *warp.eye.heads.readers["picture"].read(str(_photo(tmp_path))))
    warp.answer_a_photo(taken, "depth")
    assert warp.save_actions()
    answers = json.loads((warp.home / "answers.json").read_text(encoding="utf-8"))
    assert answers["depth"]["did"] == 1
    before = {k: v.clone() for k, v in warp.eye.actions.pairs["depth"].pair.normal.model.state_dict().items()}
    back = WarpEye(warp.home, "cpu")
    after = back.eye.actions.pairs["depth"].pair.normal.model.state_dict()
    assert all(torch.equal(before[k], after[k]) for k in before)
    assert back.answers["depth"]["did"] == 1
