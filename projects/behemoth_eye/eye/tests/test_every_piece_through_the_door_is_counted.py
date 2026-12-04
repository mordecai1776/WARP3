# WARP3/projects/behemoth_eye/eye/tests/test_every_piece_through_the_door_is_counted.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_every_piece_through_the_door_is_counted.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/door_count.py; eye/warp_eye.py (WarpEye.piece, WarpEye.save - where torch is, on the PC).
#  Description:
#    Every piece that comes through the warp's door to the Eye is counted, by its kind of input, as dehydrated
#    or not; the count is added to what is kept beside the Eye and starts again from nothing; the share that
#    came dehydrated is said; and - with the Eye itself - a formed tag counts as dehydrated, a picture let
#    through with `not_dehydrated=True` counts as not, and a picture refused at the door is not counted at all.
#  User intention (Andrew, 2026-12-01 21:46): "the eye should only be able to learn on dehydrated tags".
#    (2026-12-03 16:45): "TAKE IN AND GIVE DEHYDRATED FORMS TO INCLUDE WEB TAGS".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye import door_count  # noqa: E402


def test_the_count_is_kept_by_kind_added_to_and_started_again(tmp_path):
    count = door_count.DoorCount()
    for _ in range(3):
        count.seen("web", True)
    count.seen("picture", False)
    count.seen("sound samples", False)
    kept = count.write(tmp_path)
    assert kept == {"dehydrated": {"web": 3}, "not_dehydrated": {"picture": 1, "sound samples": 1}}
    assert count.fresh == {"dehydrated": {}, "not_dehydrated": {}}
    count.seen("picture", False)
    assert count.write(tmp_path)["not_dehydrated"]["picture"] == 2
    assert door_count.read(tmp_path)["dehydrated"] == {"web": 3}
    assert door_count.share_dehydrated(door_count.read(tmp_path)) == 3 / 6


def test_nothing_through_yet_reads_as_nothing_and_has_no_share(tmp_path):
    assert door_count.read(tmp_path) == {"dehydrated": {}, "not_dehydrated": {}}
    assert door_count.share_dehydrated(door_count.read(tmp_path)) is None
    count = door_count.DoorCount()
    count.seen("web", True)
    assert count.write(None) == {"dehydrated": {"web": 1}, "not_dehydrated": {}}, "an Eye never saved keeps its count"


def test_the_eyes_own_door_counts_what_it_lets_through_and_not_what_it_refuses():
    pytest.importorskip("torch")
    import numpy as np
    from projects.behemoth_eye.eye.warp_eye import WEB, WarpEye
    warp = WarpEye(None)
    warp.piece({"name": "a tag", "says": "what it says", "why": "why it is so", "weight": 1.0, "holds": []}, WEB)
    picture = np.zeros((3, 8, 8), dtype=np.uint8)
    warp.piece(picture, "picture", not_dehydrated=True)
    with pytest.raises(ValueError):
        warp.piece(picture, "picture")
    assert warp.door.fresh == {"dehydrated": {WEB: 1}, "not_dehydrated": {"picture": 1}}
