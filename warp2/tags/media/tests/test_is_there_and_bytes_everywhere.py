# WARP3/warp2/tags/media/tests/test_is_there_and_bytes_everywhere.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/media/tests/test_is_there_and_bytes_everywhere.py
#  Used by   : pytest.
#  Uses      : warp2/tags/media/pictures.py, originals.py, door.py;
#              warp2/ask/visual.py (_digest), warp2/ask/dedup.py,
#              warp2/train/dataset_curator.py (compute_image_quality),
#              projects/behemoth_eye/eye/picture_files.py, painter_training.py;
#              numpy, PIL.
#  Description:
#    After a picture's original has gone to deep storage, the parts that used
#    to ask the disk still find it and still get the file's own bytes: the
#    approval digest, the duplicate hashes, the curator's quality read, and
#    the Eye's own question and its grouping of pictures by their bytes. A
#    picture kept small as pixels only (its file was larger than its pixels)
#    gives its bytes from its original.
#  User intention (Andrew, 2026-11-13): "do not stop until it all runs through
#    dehydrated tags". BUILD_LOG 1596c.
# ============================================================================
"""Intention: a sent picture is there, with its own bytes, to every part that asked the disk before."""
import hashlib
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from warp2.tags.media import pictures
from warp2.tags.media.door import media_door_of, media_home
from warp2.tags.media.originals import MediaOriginals


def _sent(tmp_path: Path, arrays: list):
    """Intention: these pictures kept small and their originals sent; (the paths, the bytes each file had, the door)."""
    state = tmp_path / "state"
    folder = state / "visual_learning" / "real_world" / "hypersim"
    folder.mkdir(parents=True)
    paths = []
    for number, array in enumerate(arrays):
        paths.append(folder / f"p{number:02d}.png")
        Image.fromarray(array, mode="RGB").save(paths[-1])
    was = [path.read_bytes() for path in paths]
    door = media_door_of(media_home(state))
    for path in paths:
        door.keep_picture(path, subject="hypersim")
    originals = MediaOriginals(door, state)
    originals.set(folder=tmp_path / "deep", ready=["real_world:hypersim"])
    assert originals.send_ready()["sent"] == len(paths) and not any(path.exists() for path in paths)
    return paths, was, door


def _plain(shade: int):
    """Intention: a picture whose file is smaller than its pixels (its packed bytes are what is kept)."""
    return np.tile(((np.arange(64) + shade) % 256).astype(np.uint8)[:, None, None], (1, 64, 3))


def test_a_picture_kept_as_pixels_only_gives_its_bytes_from_its_original(tmp_path: Path):
    """Intention: noise packs larger than its pixels, so only pixels are kept small; its bytes are its original's."""
    noise = np.random.default_rng(3).integers(0, 255, (64, 64, 3), dtype=np.uint8)
    (picture,), (was,), door = _sent(tmp_path, [noise])
    assert pictures.is_there(picture) and pictures.bytes_of(picture) == was
    door.close()


def test_the_parts_that_asked_the_disk_still_find_a_sent_picture(tmp_path: Path):
    """Intention: the approval digest, the duplicate hashes and the curator's read are the same after sending."""
    from warp2.ask import dedup
    from warp2.ask.visual import _digest
    from warp2.train.dataset_curator import compute_image_quality
    (picture,), (was,), door = _sent(tmp_path, [_plain(0)])
    digest = hashlib.sha256(was).hexdigest()
    assert _digest(picture) == digest
    assert dedup.content_hash(picture) == digest and dedup.dhash(picture) != ""
    assert compute_image_quality(picture).get("reason") != "file not found"
    with pytest.raises(FileNotFoundError):
        _digest(picture.with_name("never.png"))
    assert dedup.content_hash(picture.with_name("never.png")) == ""
    door.close()


def test_the_eye_groups_sent_pictures_by_their_own_bytes(tmp_path: Path):
    """Intention: ten different sent pictures are ten groups, so a round still holds a fifth of them out."""
    from projects.behemoth_eye.eye import picture_files
    from projects.behemoth_eye.eye.painter_training import validation_paths
    paths, was, door = _sent(tmp_path, [_plain(9 * number) for number in range(10)])
    assert all(picture_files.is_there(path) for path in paths)
    assert [picture_files.digest_of(path) for path in paths] == [hashlib.sha256(raw).hexdigest() for raw in was]
    assert picture_files.digest_of(paths[0].with_name("never.png")) is None
    assert len(validation_paths([str(path) for path in paths], round_no=0)) == 2
    door.close()
