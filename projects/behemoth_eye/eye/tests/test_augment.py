# WARP3/projects/behemoth_eye/eye/tests/test_augment.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_augment.py
#  Used by   : pytest.
#  Uses      : eye/augment.py, eye/warp_pictures.py (block_lesson).
#  Description:
#    A made copy keeps its picture's size, says what was done, differs from
#    the picture, and the concept blocks teach a made copy of every picture.
#  User intention (Andrew, 2026-10-04): "we need augmentation for the training".
# ============================================================================
from __future__ import annotations

import numpy as np


def test_a_made_copy_keeps_the_size_says_how_and_differs():
    from behemoth_eye.eye.augment import made, name_of
    rng = np.random.default_rng(0)
    picture = np.zeros((16, 16, 3))
    picture[4:12, 4:12] = 1.0
    copy, how = made(picture, rng)
    assert copy.shape == picture.shape and 0.0 <= copy.min() and copy.max() <= 1.0
    assert set(how) == {"size", "turn", "halved"} and not np.allclose(copy, picture)
    assert name_of("cat.png", how).startswith("cat.png|size")


def test_the_concept_blocks_teach_a_made_copy_of_every_picture(tmp_path, monkeypatch):
    from PIL import Image
    from behemoth_eye.eye import concept_blocks
    from behemoth_eye.eye.warp_pictures import EyePictures
    pictures = EyePictures(tmp_path, longest=8)
    paths = {}
    for name, channel in (("cat", 0), ("dog", 2)):
        img = np.zeros((8, 8, 3), np.uint8)
        img[..., channel] = 220
        paths[name] = str(tmp_path / f"{name}.png")
        Image.fromarray(img).save(paths[name])
    blocks = []
    monkeypatch.setattr(concept_blocks, "fitted_block", lambda eye, name, block: (blocks.append((name, block)), {})[1])
    pictures.block_lesson({"cat": [paths["cat"]], "dog": [paths["dog"]]})
    cat = dict(blocks)["cat"]
    assert sum(1 for _, is_it in cat if is_it) == 2, "the picture and its made copy, as what it is"
    assert sum(1 for _, is_it in cat if not is_it) >= 2, "the dog and its made copy, as what it is not (and the random pictures)"
