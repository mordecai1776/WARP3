# WARP3/projects/behemoth_eye/eye/tests/test_checkpoint_save_and_graduation_and_depth_changes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_checkpoint_save_and_graduation_and_depth_changes.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : the Eye checkpoint save, graduation and depth lessons (BUILD_LOG 2846).
#  Description:
#    Checks that a checkpoint save skips the derived web/hierarchy, that
#    graduation is evidence-gated, and that depth lessons read photos
#    through the lossless picture-changes door.
#  User intention (Andrew, project standard): "Each file will also have a
#    header that will have all files that are using said file and what files
#    it uses."
# ============================================================================
"""Tests for Build 2845: checkpoint save skipping derived web/hierarchy, evidence-gated graduation, and depth
lessons reading Hypersim photos through the lossless `picture changes` door."""
from __future__ import annotations

import numpy as np
from PIL import Image


# Intention: checkpoint save writes weights and skips derived web and hierarchy.
def test_checkpoint_save_writes_weights_and_skips_derived_web_and_hierarchy(tmp_path):
    from projects.behemoth_eye.eye.warp_eye import WarpEye

    warp = WarpEye.for_state(tmp_path)
    try:
        warp.save(checkpoint=True)
        assert (warp.home / "parts.json").is_file()
        assert not (warp.home / "hierarchy.json").exists()
        assert not (warp.home / "concept_web.json").exists()

        warp.save(force=True)
        assert (warp.home / "hierarchy.json").is_file()
        assert (warp.home / "concept_web.json").is_file()
    finally:
        WarpEye.forget(tmp_path)


# Intention: eye from models graduation requires beating chance with evidence.
def test_eye_from_models_graduation_requires_beating_chance_with_evidence(tmp_path):
    from warp2.work.side.eye_from_models import Progress, can_eye_judge, graduated_kinds, standing_of

    # Fewer than 2 trials never graduates (no variance).
    assert not standing_of({"asked": 0, "right": 0})["graduated"]
    assert not standing_of({"asked": 1, "right": 1})["graduated"]
    # Chance (50%) never graduates.
    assert not standing_of({"asked": 20, "right": 10})["graduated"]
    # Clearly beating chance graduates.
    strong = standing_of({"asked": 10, "right": 9})
    assert strong["graduated"] and strong["lower_bound"] > strong["chance"]

    prog = Progress(tmp_path)
    prog.said["kinds"] = {
        "code": {"taught": 10, "asked": 10, "right": 9},
        "chat": {"taught": 10, "asked": 10, "right": 5},
    }
    prog.keep()
    grad = graduated_kinds(prog.said["kinds"])
    assert list(grad.keys()) == ["code"]
    assert can_eye_judge(tmp_path, "code") is True
    assert can_eye_judge(tmp_path, "chat") is False
    assert can_eye_judge(tmp_path, "unseen") is False


# Intention: depth lessons take photo uses picture changes on dehydrated eye.
def test_depth_lessons_take_photo_uses_picture_changes_on_dehydrated_eye(tmp_path):
    from projects.behemoth_eye.eye.heads.picture_changes_reader import PICTURE_CHANGES
    from projects.behemoth_eye.eye.warp_eye import WarpEye
    from warp2.work.side.depth_lessons import take_photo

    # Smooth gradient PNG so lossless change form is much smaller than raw bytes.
    arr = np.zeros((64, 64, 3), dtype=np.uint8)
    arr[:, :, 0] = np.arange(64, dtype=np.uint8)[None, :]
    arr[:, :, 1] = np.arange(64, dtype=np.uint8)[:, None]
    photo = tmp_path / "sample.png"
    Image.fromarray(arr).save(photo)

    warp = WarpEye.for_state(tmp_path)
    try:
        warp.dehydrated_only = True
        taken = take_photo(warp, photo)
        assert taken is not None
        assert taken.modality == PICTURE_CHANGES
    finally:
        WarpEye.forget(tmp_path)
