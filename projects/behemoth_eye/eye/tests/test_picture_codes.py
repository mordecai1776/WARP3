# WARP3/projects/behemoth_eye/eye/tests/test_picture_codes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_picture_codes.py
#  Used by   : pytest.
#  Uses      : eye/picture_codes.py, eye/warp_pictures.py.
#  Description:
#    A picture's code is the same every time and differs between pictures; it
#    is mixed in at the answer's own length; the painter is taught each
#    picture with its code and draws by the code of the picture its seed picks.
#  User intention (Andrew, 2026-10-04): "get back to the image things".
# ============================================================================
from __future__ import annotations

import numpy as np


def test_a_pictures_code_is_its_own_and_always_the_same():
    from behemoth_eye.eye.picture_codes import code_of, drawn_from, with_code
    a, b = code_of("a.png", 16), code_of("b.png", 16)
    assert np.allclose(a, code_of("a.png", 16)) and not np.allclose(a, b)
    assert abs(np.linalg.norm(a) - 1.0) < 1e-9
    answer = np.ones(16) * 3.0
    mixed = with_code(answer, "/x/a.png")
    assert abs(np.linalg.norm(mixed) - np.linalg.norm(answer)) < 0.2 * np.linalg.norm(answer)
    assert with_code(None, "a.png") is None and with_code(answer, None) is answer
    assert drawn_from(["p0", "p1", "p2"], 4) == "p1" and drawn_from([], 1) is None


def test_the_painter_is_taught_and_draws_with_each_pictures_code(tmp_path):
    from PIL import Image
    from behemoth_eye.eye.picture_codes import with_code
    from behemoth_eye.eye.warp_pictures import EyePictures
    pictures = EyePictures(tmp_path, longest=8)
    paths = []
    for k in range(2):
        img = np.zeros((8, 8, 3), np.uint8)
        img[..., k] = 220
        path = str(tmp_path / f"cat{k}.png")
        Image.fromarray(img).save(path)
        paths.append(path)
        pictures.train_example({"image_path": path, "tag": {"name": "cat"}, "score": 1}, paint=False)
    taught, drawn = [], []
    for painter in pictures.warp.painters.values():
        old_many, old_paint = painter.learn_many, painter.paint
        painter.learn_many = lambda items, most=0, old=old_many: (taught.extend(i["conditioning"] for i in items), old(items, most))[1]
        painter.paint = lambda *a, old=old_paint, **k: (drawn.append(k.get("conditioning")), old(*a, **k))[1]
    pictures.practice("cat", fresh=[[p, 1.0, 0.5] for p in paths])
    assert len(taught) >= 2 and not np.allclose(taught[0], taught[1]), "each picture its own code"
    pictures.generate({"name": "cat"}, tmp_path / "out.png", seed=1)
    base = pictures._draw_condition({"name": "cat"}, "cat")
    assert np.allclose(drawn[-1], with_code(base, pictures.seen["cat"][1]))
