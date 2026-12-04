# WARP3/projects/behemoth_eye/eye/tests/test_an_eye_started_again_takes_only_tags.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_an_eye_started_again_takes_only_tags.py
#  Used by   : pytest (on the PC - it opens an Eye); CHECK_FIXES.bat.
#  Uses      : eye/dehydrated_only.py (MARK, marked, hold), eye/warp_eye.py (EyeBook), eye/heads; torch, numpy.
#  Description:
#    An Eye whose folder carries the mark refuses a picture at the warp's door even when it is called a kept
#    example, refuses a lesson of pictures, and refuses a picture, a sound and plain text at its own heads - while
#    tags go through and are learned, and its own actions are still read. An Eye with no mark is as it was.
#  User intention (Andrew, 2026-12-03 20:16): "any place they are left in will poision the network".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from behemoth_eye.eye import dehydrated_only  # noqa: E402


def _marked_book(tmp_path):
    """Intention: an Eye opened on a folder that carries the mark."""
    from behemoth_eye.eye.warp_eye import EyeBook
    home = Path(tmp_path) / "models" / "eye"
    home.mkdir(parents=True)
    (home / dehydrated_only.MARK).write_text("{}", encoding="utf-8")
    return EyeBook(tmp_path, device="cpu")


def test_a_marked_eye_refuses_arrays_at_the_door_and_at_its_own_heads(tmp_path):
    """Intention: no way in for an array - not as a new lesson, not as a "kept example", not through the Eye's own
    picture or sound reading."""
    import torch
    book = _marked_book(tmp_path)
    warp = book.warp
    assert warp.dehydrated_only
    picture = np.random.default_rng(0).random((3, 16, 16)).astype(np.float32)
    with pytest.raises(ValueError, match="dehydrated form"):
        warp.piece(picture, "picture", not_dehydrated=True)
    with pytest.raises(ValueError, match="dehydrated"):
        book.learn("task: t", torch.rand(4, 3, 16, 16), ["a", "b"] * 2, ["a", "b"], "image", everything=False)
    for kind, data in (("picture", picture), ("sound samples", np.zeros((1, 800), dtype=np.float32)),
                       ("text", np.zeros((1, 8), dtype=np.float32))):
        with pytest.raises(ValueError, match="only the dehydrated form"):
            warp.eye.heads.take(kind, data, None)   # refused before its record is looked at
    assert "previous actions" not in warp.eye.heads.refused and "web" not in warp.eye.heads.refused


def test_a_marked_eye_still_learns_from_tags(tmp_path):
    """Intention: the dehydrated form goes through and is taught, as before."""
    book = _marked_book(tmp_path)
    tags = [[{"name": f"t{i}", "weight": 1.0, "holds": [{"name": "x", "weight": float(i % 2), "holds": []}]}]
            for i in range(6)]
    book.learn("task: tags", tags, ["a", "b"] * 3, ["a", "b"], "vector", everything=False)
    assert "task: tags" in book.warp.parts
    assert book.warp.door.fresh["dehydrated"].get("web", 0) > 0 and not book.warp.door.fresh["not_dehydrated"]


def test_an_eye_with_no_mark_is_as_it_was(tmp_path):
    """Intention: only an Eye started again on the dehydrated form is held to it; nothing else changes."""
    from behemoth_eye.eye.warp_eye import EyeBook
    book = EyeBook(tmp_path, device="cpu")
    assert not book.warp.dehydrated_only and book.warp.eye.heads.refused == set()
    assert not dehydrated_only.marked(None) and not dehydrated_only.marked(tmp_path)
