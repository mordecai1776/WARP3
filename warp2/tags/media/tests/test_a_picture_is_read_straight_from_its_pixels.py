# WARP3/warp2/tags/media/tests/test_a_picture_is_read_straight_from_its_pixels.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/media/tests/test_a_picture_is_read_straight_from_its_pixels.py
#  Used by   : pytest.
#  Uses      : warp2/tags/media/{door,pictures}.py; projects/behemoth_eye/eye/
#              held_small/{book,forms}.py (form_at, Picture);
#              warp2/corpus/kinds/png.py (pixels_kept); numpy, PIL.
#  Description:
#    A picture the pictures book keeps in form 6 as its pixels is read
#    STRAIGHT FROM THEM - by the Eye's picture head (read_media) and by
#    open_picture - with no PNG made again: the same pixels as the file;
#    its file's very bytes still come back when asked (bytes_of).
#  User intention (Andrew, 2026-11-15 01:01): "also we should start working
#    more directly through the kg". BUILD_LOG 1653c.
# ============================================================================
"""Intention: a picture kept as its pixels is read straight from them, the same as from its file."""
from pathlib import Path

import numpy as np
from PIL import Image

from projects.behemoth_eye.eye.held_small.forms import Picture
from warp2.corpus.kinds import png as png_module
from warp2.tags.media import pictures
from warp2.tags.media.door import _tuple_place, media_door_of, media_home

SEED = 3


def _picture(state: Path) -> Path:
    """Intention: a picture as a camera gives one (shapes, a little grain), saved by Pillow."""
    y, x = np.mgrid[0:96, 0:128]
    grain = np.random.default_rng(SEED).normal(0, 1, (96, 128))
    base = np.sin(x / 11.0) * 60 + np.cos(y / 17.0) * 50 + 128 + grain
    pixels = np.stack([np.clip(base + 25 * k, 0, 255) for k in range(3)], axis=-1).astype(np.uint8)
    path = state / "visual_learning" / "needs" / "sky" / "a.png"
    path.parent.mkdir(parents=True)
    Image.fromarray(pixels).save(path)
    return path


def test_a_picture_in_form_6_is_read_straight_from_its_pixels(tmp_path, monkeypatch):
    state = tmp_path / "state"
    path = _picture(state)
    raw = path.read_bytes()
    with Image.open(path) as opened:
        from_file = np.asarray(opened)
    door = media_door_of(media_home(state))
    try:
        kept = door.keep_picture(path, subject="sky")
        place = _tuple_place(kept["codec_place"])
        said = door.separate_epoch(time_budget_s=60.0)
        assert said["by_form"][Picture.number] == 1
        form, _body = door.book.form_at(place)
        assert form == Picture.number
        assert pictures.bytes_of(path) == raw
        monkeypatch.setattr(png_module.Png, "back", lambda _self, _body: (_ for _ in ()).throw(AssertionError))
        arr, _kept = door.read_media(path)
        assert np.array_equal(np.moveaxis(arr, 0, -1), from_file)
        with pictures.open_picture(path) as image:
            assert image.mode == "RGB" and np.array_equal(np.asarray(image), from_file)
    finally:
        door.close()
