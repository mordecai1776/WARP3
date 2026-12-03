# WARP3/warp2/tags/media/tests/test_the_picture_head_reads_the_small_form_first.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/media/tests/test_the_picture_head_reads_the_small_form_first.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye/heads/readers.py (PictureReader),
#              warp2/tags/media/door.py, warp2/tags/media/pictures.py;
#              numpy, PIL.
#  Description:
#    The Eye's picture head reads a picture that is kept small from the
#    tensor book - the same values and the same words beside them as the
#    file gives - without opening the file; a picture not kept small yet,
#    or changed since, is kept as it is read (BUILD_LOG 1610c) and comes from
#    the tensor book too; each way is counted.
#  User intention (Andrew, 2026-11-13 00:08): "Everything should be dehydrated
#    and everything should run from that". BUILD_LOG 1587.
# ============================================================================
"""Intention: the picture head runs from the dehydrated form, and gives what the file gave."""
from pathlib import Path

import numpy as np
from PIL import Image

from projects.behemoth_eye.eye.heads.readers import PictureReader
from warp2.tags.media import pictures
from warp2.tags.media.door import media_door_of, media_home


def _said(meta) -> dict:
    """Intention: everything a reading says beside the picture, as plain values, to be compared."""
    return meta.as_dict()


def _pictures(state: Path) -> list:
    """Intention: a colour picture, a grey one, one with see-through, and a packed photo - every kind the head reads."""
    folder = state / "visual_learning" / "references"
    folder.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    made = []
    for name, array, mode in (("colour.png", rng.integers(0, 255, (18, 24, 3), dtype=np.uint8), "RGB"),
                              ("grey.png", rng.integers(0, 255, (18, 24), dtype=np.uint8), "L"),
                              ("clear.png", rng.integers(0, 255, (18, 24, 4), dtype=np.uint8), "RGBA"),
                              ("photo.jpg", np.full((40, 40, 3), 120, dtype=np.uint8), "RGB")):
        Image.fromarray(array, mode=mode).save(folder / name)
        made.append(folder / name)
    return made


def test_a_kept_picture_is_read_from_the_tensor_book_with_the_same_values_and_words(tmp_path: Path, monkeypatch):
    """Intention: the file is not opened, and nothing the file gave is lost or changed."""
    state = tmp_path / "state"
    made = _pictures(state)
    from_file = {picture: PictureReader().read_file(picture) for picture in made}
    door = media_door_of(media_home(state))
    for picture in made:
        door.keep_picture(picture, subject="references")
    opened = []
    real = Image.open
    monkeypatch.setattr(Image, "open", lambda source, *more, **named: (opened.append(source), real(source, *more, **named))[1])
    for picture in made:
        data, meta = PictureReader().read(picture)
        assert data.dtype == from_file[picture][0].dtype and np.array_equal(data, from_file[picture][0])
        assert _said(meta) == _said(from_file[picture][1]), picture.name
    assert not any(isinstance(source, (str, Path)) for source in opened), "no file was opened"
    pictures.write_counts()
    assert pictures.read_counts(door.home)["from_small"] == len(made)
    door.close()


def test_a_picture_not_kept_small_or_changed_since_is_kept_as_it_is_read(tmp_path: Path):
    """Intention (BUILD_LOG 1610c): the small form is used only when it is the picture. One not kept yet, or changed
    since it was kept, is kept as the head reads it and handed back from the tensor book - it used to be read from
    its file at every reading until the keeping walk came round."""
    state = tmp_path / "state"
    made = _pictures(state)
    door = media_door_of(media_home(state))
    door.keep_picture(made[0], subject="references")
    assert np.array_equal(PictureReader().read(made[1])[0][0], np.asarray(Image.open(made[1])))
    assert door.has(made[1]), "kept as it was read"
    Image.fromarray(np.full((18, 24, 3), 9, dtype=np.uint8), mode="RGB").save(made[0])
    assert int(PictureReader().read(made[0])[0][0, 0, 0]) == 9, "the picture as it is now"
    pictures.write_counts()
    assert pictures.read_counts(door.home) == {"from_small": 2, "from_files": 0}
    assert pictures.kept_as_opened(door.home) == 2
    door.close()


def test_a_picture_kept_before_the_whole_record_was_kept_still_says_what_its_file_says(tmp_path: Path):
    """Intention: the 75,803 pictures kept with only their `extra` read back saying they are the captured picture."""
    from warp2.record.kept_file import read_kept, write_kept
    state = tmp_path / "state"
    made = _pictures(state)
    from_file = PictureReader().read_file(made[0])
    door = media_door_of(media_home(state))
    door.keep_picture(made[0], subject="references")
    kept = read_kept(door.item_file(made[0]), dict)
    kept["meta"] = {"extra": dict(kept["meta"].get("extra") or {})}
    write_kept(door.item_file(made[0]), kept)
    data, meta = PictureReader().read(made[0])
    assert np.array_equal(data, from_file[0]) and meta.as_dict() == from_file[1].as_dict()
    door.close()
