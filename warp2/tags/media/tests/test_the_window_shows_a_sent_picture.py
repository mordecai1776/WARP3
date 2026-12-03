# WARP3/warp2/tags/media/tests/test_the_window_shows_a_sent_picture.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/media/tests/test_the_window_shows_a_sent_picture.py
#  Used by   : pytest.
#  Uses      : warp2/tags/media/pictures.py (where_file_is, bytes_of),
#              originals.py, door.py; warp2/app/parts/thumbs.py
#              (get_thumbnail) when PySide6 is here; numpy, PIL.
#  Description:
#    A picture whose original went to deep storage is still shown by the
#    window: its thumbnail is made from its own bytes, and a person's viewer
#    is handed the file from where it lies in deep storage - it is not
#    brought back into the warp to be looked at.
#  User intention (Andrew, 2026-11-13): "everything should run from dehydrated
#    forms". BUILD_LOG 1597c.
# ============================================================================
"""Intention: the window shows a sent picture, and looking at it brings nothing back."""
import os
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from warp2.tags.media import pictures
from warp2.tags.media.door import media_door_of, media_home
from warp2.tags.media.originals import MediaOriginals


def _one_sent(tmp_path: Path):
    """Intention: one picture kept small and its original sent (1653c: taken out, its very bytes in the book); (its path,
    where its original would lie in deep storage, the door)."""
    state = tmp_path / "state"
    picture = state / "visual_learning" / "real_world" / "hypersim" / "a.png"
    picture.parent.mkdir(parents=True)
    Image.fromarray(np.tile(np.arange(64, dtype=np.uint8)[:, None, None], (1, 64, 3)), mode="RGB").save(picture)
    assert pictures.where_file_is(picture) == picture
    door = media_door_of(media_home(state))
    door.keep_picture(picture, subject="hypersim")
    originals = MediaOriginals(door, state)
    originals.set(folder=tmp_path / "deep", ready=["real_world:hypersim"])
    assert originals.send_ready()["sent"] == 1 and not picture.exists()
    return picture, originals.where(picture), door


def test_a_viewer_is_handed_the_file_from_where_it_lies(tmp_path: Path):
    """Intention: where_file_is names the original where it lies and moves nothing; (1653c) one taken out with no copy
    - the book holds its very bytes - is handed over as a viewing copy outside the warp."""
    picture, deep, door = _one_sent(tmp_path)
    shown = pictures.where_file_is(picture)
    assert not deep.exists() and shown is not None and shown.read_bytes() == pictures.bytes_of(picture)
    assert not shown.is_relative_to(tmp_path / "state"), "the viewing copy is outside the warp"
    assert not picture.exists(), "looking at it brought nothing back"
    assert pictures.where_file_is(picture.with_name("never.png")) is None
    door.close()


def test_the_thumbnail_of_a_sent_picture_is_made_from_its_own_bytes(tmp_path: Path):
    """Intention: the window's thumbnail maker shows a picture that has no file in the warp."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("qfluentwidgets")
    held = widgets.QApplication.instance() or widgets.QApplication([])
    from warp2.app.parts import thumbs
    picture, _deep, door = _one_sent(tmp_path)
    shown = thumbs.get_thumbnail(picture, 32)
    assert held is not None and not shown.isNull() and max(shown.width(), shown.height()) == 32
    assert thumbs.get_thumbnail(picture.with_name("never.png"), 32).isNull()
    door.close()
