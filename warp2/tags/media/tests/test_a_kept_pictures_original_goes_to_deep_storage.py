# WARP3/warp2/tags/media/tests/test_a_kept_pictures_original_goes_to_deep_storage.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/media/tests/test_a_kept_pictures_original_goes_to_deep_storage.py
#  Used by   : pytest.
#  Uses      : warp2/tags/media/originals.py (MediaOriginals),
#              warp2/tags/media/pictures.py (open_picture, file_of,
#              pictures_in, SentNames), warp2/tags/media/door.py,
#              projects/behemoth_eye/eye/heads/readers.py; numpy, PIL.
#  Description:
#    A kept picture's original leaves the warp only when its collection is
#    said to be ready. (1653c) When the small form holds its very bytes (the
#    same sha256), it leaves with no copy anywhere; otherwise only after the
#    small form is shown to give the same picture and a copy in deep storage
#    to be the same file. Afterwards the folder still lists it, it still
#    opens with the same pixels, its bytes are the very bytes, and it can be
#    brought back byte for byte.
#  User intention (Andrew, 2026-11-12 09:38): "The small form ... should be the
#    only thing there"; 2026-10-30: the storage system must never delete
#    anything it stores - what is taken out is kept, to the byte, in the book.
#    2026-11-15 00:56: "if we have the old files ... in exact forms we can free
#    up at least disk space removing the originals". BUILD_LOG 1586, 1653c.
# ============================================================================
"""Intention: an original leaves the warp only checked, stays listed and openable, and can come back."""
import io
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from projects.behemoth_eye.eye.heads.readers import PictureReader
from warp2.tags.media.door import media_door_of, media_home
from warp2.tags.media.originals import ORIGINALS, MediaOriginals
from warp2.tags.media import pictures
from warp2.tags.media.pictures import SentNames, bytes_of, file_of, open_picture, pictures_in


class Ticks:
    """Intention: a clock that moves one second each time it is read."""

    def __init__(self) -> None:
        """Intention: begins at nought."""
        self.now = 0.0

    def __call__(self) -> float:
        """Intention: the time, then one second on."""
        self.now += 1.0
        return self.now


def _made(tmp_path: Path) -> tuple:
    """Intention: a state folder with three pictures in two collections, all kept small; and its originals' keeper."""
    state = tmp_path / "state"
    pictures = []
    for folder, name, shade in (("visual_learning/needs/apple", "a.png", 40), ("visual_learning/needs/apple", "b.jpg", 90),
                                ("datasets/local", "c.png", 150)):
        target = state / folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        pixels = np.full((16, 20, 3), shade, dtype=np.uint8)
        pixels[3:9, 4:12, 1] = 255 - shade
        Image.fromarray(pixels, mode="RGB").save(target)
        pictures.append(target)
    door = media_door_of(media_home(state))
    assert door.ingest_state_media(state)["pictures_kept"] == 3
    originals = MediaOriginals(door, state)
    return state, pictures, door, originals


def test_nothing_is_sent_until_deep_storage_is_said_and_a_collection_is_ready(tmp_path: Path):
    """Intention: with no folder said, or no ready collection, every file stays and the reason is said."""
    state, pictures, door, originals = _made(tmp_path)
    assert originals.send_ready()["why"] == "no deep storage has been said"
    originals.set(folder=tmp_path / "deep")
    said = originals.send_ready()
    assert said["sent"] == 0 and "none sends" in said["why"] and len(said["not_ready"]) == 3
    assert all(picture.is_file() for picture in pictures)
    door.close()


def test_a_ready_collections_originals_leave_checked_and_still_list_and_open_the_same(tmp_path: Path):
    """Intention: the file is in deep storage byte for byte, gone from the warp, and still listed and opened."""
    state, pictures, door, originals = _made(tmp_path)
    before = {picture: (picture.read_bytes(), np.asarray(PictureReader().read(picture)[0])) for picture in pictures}
    listed_before = pictures_in(state / "visual_learning" / "needs", deep=True)
    originals.set(folder=tmp_path / "deep", ready=["visual_needs:apple"])
    said = originals.send_ready()
    assert said["sent"] == 2 and said["stayed"] == 0 and said["round_done"]
    apple = [picture for picture in pictures if picture.parent.name == "apple"]
    for picture in apple:
        deep = tmp_path / "deep" / ORIGINALS / picture.relative_to(state)
        assert not picture.exists() and not deep.exists(), "the book holds its very bytes - no copy is made"
        assert bytes_of(picture) == before[picture][0]
        with open_picture(picture) as image:
            shown = np.asarray(image)
        assert np.array_equal(np.moveaxis(shown, -1, 0), before[picture][1])
        assert np.array_equal(np.asarray(PictureReader().read(picture)[0]), before[picture][1])
    assert pictures[2].is_file(), "a collection that is not ready keeps its file"
    assert pictures_in(state / "visual_learning" / "needs" / "apple") == sorted(apple)
    assert pictures_in(state / "visual_learning" / "needs", deep=True) == listed_before
    assert SentNames(door.home).of(apple[0].parent) == ["a.png", "b.jpg"]
    assert originals.send_ready()["sent"] == 0
    door.close()


def test_an_original_comes_back_byte_for_byte_and_leaves_the_sent_list(tmp_path: Path):
    """Intention: nothing is lost - the book holds the very bytes, and bring_back makes the file again from them."""
    state, pictures, door, originals = _made(tmp_path)
    was = pictures[0].read_bytes()
    originals.set(folder=tmp_path / "deep", ready=["visual_needs:apple"])
    assert originals.send(pictures[0]) == "" and not pictures[0].exists()
    assert not (tmp_path / "deep" / ORIGINALS / pictures[0].relative_to(state)).exists()
    assert file_of(pictures[0]) == pictures[0] and pictures[0].read_bytes() == was
    assert originals.bring_back(pictures[0])
    assert SentNames(door.home).of(pictures[0].parent) == []
    door.close()


def test_a_picture_kept_as_its_pixels_alone_still_goes_to_deep_storage_checked(tmp_path: Path, monkeypatch):
    """Intention: with only the pixels in the book, the file's bytes are only in the file - it is copied to deep
    storage and checked before it leaves, as before 1653c."""
    state, pictures, door, originals = _made(tmp_path)
    was = pictures[0].read_bytes()
    originals.set(folder=tmp_path / "deep", ready=["visual_needs:apple"])
    monkeypatch.setattr(originals, "_kept_bytes", lambda _picture: None)
    assert originals.send(pictures[0]) == "" and not pictures[0].exists()
    assert (tmp_path / "deep" / ORIGINALS / pictures[0].relative_to(state)).read_bytes() == was
    door.close()


def test_an_original_stays_when_it_is_not_kept_small_or_its_small_form_is_not_the_picture(tmp_path: Path, monkeypatch):
    """Intention: every check that fails leaves the file where it is and says why."""
    state, pictures, door, originals = _made(tmp_path)
    originals.set(folder=tmp_path / "deep", ready=["visual_needs:apple"])
    new = pictures[0].with_name("new.png")
    Image.fromarray(np.zeros((8, 8, 3), dtype=np.uint8), mode="RGB").save(new)
    assert originals.send(new) == "it is not kept small yet" and new.is_file()
    real = door.read_media
    monkeypatch.setattr(originals, "_kept_bytes", lambda _picture: None)
    monkeypatch.setattr(door, "read_media", lambda path: (np.zeros_like(real(path)[0]), real(path)[1]))
    assert originals.send(pictures[0]) == "the small form does not give back the same picture" and pictures[0].is_file()
    assert not (tmp_path / "deep" / ORIGINALS / pictures[0].relative_to(state)).exists()
    door.close()


def test_sending_goes_as_far_as_its_seconds_and_carries_on(tmp_path: Path):
    """Intention: one original a turn on this clock, then the next; no count is set."""
    state, pictures, door, originals = _made(tmp_path)
    originals.set(folder=tmp_path / "deep", ready=["visual_needs:apple", "local_datasets"])
    turns = [originals.send_ready(seconds=1.5, clock=Ticks()) for _turn in range(4)]
    assert [turn["sent"] for turn in turns] == [1, 1, 1, 0]
    assert [turn["round_done"] for turn in turns] == [False, False, True, True]
    assert not any(picture.exists() for picture in pictures)
    door.close()


def test_what_is_not_a_path_opens_as_before_and_a_picture_that_never_was_is_still_missing(tmp_path: Path):
    """Intention: open_picture changes nothing for bytes in memory, and gives the usual error for no such file."""
    held = io.BytesIO()
    Image.fromarray(np.zeros((4, 4, 3), dtype=np.uint8), mode="RGB").save(held, format="PNG")
    held.seek(0)
    with open_picture(held) as image:
        assert image.size == (4, 4)
    with pytest.raises(FileNotFoundError):
        open_picture(tmp_path / "nowhere.png")
    assert file_of(tmp_path / "nowhere.png") is None and file_of("") is None and pictures_in(tmp_path / "no_folder") == []


def test_a_kept_picture_is_opened_from_its_small_form_first_and_each_way_is_counted(tmp_path: Path, monkeypatch):
    """Intention (Andrew, 2026-11-12 23:38: training through dehydrated tags): with the file still there, the picture
    comes from the tensor book. BUILD_LOG 1610c: one not kept small yet, or changed since it was kept, is KEPT AS IT
    IS OPENED and comes from the tensor book too (it used to come from its file); each way is counted."""
    state, made, door, originals = _made(tmp_path)
    from PIL import Image as pil
    from_file = []
    real = pil.open
    monkeypatch.setattr(pil, "open", lambda source, *more, **named: (from_file.append(source), real(source, *more, **named))[1])
    with open_picture(made[0]) as image:
        small = np.asarray(image)
    assert not any(isinstance(source, (str, Path)) for source in from_file), "the file was not opened"
    with real(made[0]) as image:
        assert np.array_equal(small, np.asarray(image))
    new = made[0].with_name("not_kept.png")
    pil.fromarray(np.zeros((8, 8, 3), dtype=np.uint8), mode="RGB").save(new)
    with open_picture(new) as image:
        assert image.size == (8, 8)
    pil.fromarray(np.full((16, 20, 3), 7, dtype=np.uint8), mode="RGB").save(made[2])
    with open_picture(made[2]) as image:
        assert int(np.asarray(image)[0, 0, 0]) == 7, "a file changed since it was kept is kept anew, as it is now"
    pictures.write_counts()
    assert pictures.read_counts(door.home) == {"from_small": 3, "from_files": 0}
    assert pictures.kept_as_opened(door.home) == 2 and door.has(new)
    door.close()
