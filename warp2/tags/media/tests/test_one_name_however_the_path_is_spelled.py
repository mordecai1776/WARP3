# WARP3/warp2/tags/media/tests/test_one_name_however_the_path_is_spelled.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/media/tests/test_one_name_however_the_path_is_spelled.py
#  Used by   : pytest.
#  Uses      : warp2/tags/media/door.py (MediaDoor.said_from_the_root,
#              item_file, has, keep_picture, ingest_state_media, _safe_key,
#              media_door_of, media_home), warp2/tags/media/pictures.py;
#              numpy, PIL.
#  Description:
#    A picture kept small under one spelling of its path is found under every
#    other: the whole path, the path from where the process stands, either
#    slash. The one name is the path as said from the warp's root - the
#    spelling the 75,803 live pictures were kept under - so they are found
#    as they are. Walking the state again under another spelling keeps
#    nothing twice. An id that is not a path keeps its own name.
#  User intention (Andrew, 2026-11-13): "everything should run from dehydrated
#    forms". Measured the same day: 0 pictures opened from the small form in
#    the running warp, because the name was the spelling. BUILD_LOG 1599c.
# ============================================================================
"""Intention: one name for a kept picture, however its path is spelled."""
import os
from pathlib import Path

import numpy as np
from PIL import Image

from warp2.tags.media import pictures
from warp2.tags.media.door import _safe_key, media_door_of, media_home

SAID = "state\\visual_learning\\real_world\\hypersim\\a.png"


def _picture(tmp_path: Path) -> Path:
    """Intention: one picture in a state folder under tmp_path; its whole path."""
    picture = tmp_path / "state" / "visual_learning" / "real_world" / "hypersim" / "a.png"
    picture.parent.mkdir(parents=True)
    Image.fromarray(np.tile(np.arange(64, dtype=np.uint8)[:, None, None], (1, 64, 3)), mode="RGB").save(picture)
    return picture


def test_kept_from_where_the_process_stands_and_found_by_the_whole_path(tmp_path: Path, monkeypatch):
    """Intention: the live case - kept as "state\\..." from the warp's root, asked for by the whole path."""
    whole = _picture(tmp_path)
    monkeypatch.chdir(tmp_path)
    door = media_door_of(media_home("state"))
    kept = door.keep_picture(Path("state") / "visual_learning" / "real_world" / "hypersim" / "a.png", subject="hypersim")
    assert kept["id"] == SAID
    assert door.item_file(whole).name == _safe_key(SAID) + ".json", "the name the live pictures were kept under"
    for spelled in (whole, str(whole), str(whole).replace("\\", "/"), "state/visual_learning/real_world/hypersim/a.png",
                    os.path.join("state", "visual_learning", "..", "visual_learning", "real_world", "hypersim", "a.png")):
        assert door.has(spelled), spelled
    assert media_door_of(media_home(tmp_path / "state")) is door, "one door for one folder"
    assert pictures._small(whole) is not None
    before = pictures.read_counts(door.home)["from_small"]
    with pictures.open_picture(whole) as opened:
        assert opened.size == (64, 64)
    pictures.write_counts()
    assert pictures.read_counts(door.home)["from_small"] == before + 1, "opened from the small form, and counted so"
    door.close()


def test_walking_the_state_under_another_spelling_keeps_nothing_twice(tmp_path: Path, monkeypatch):
    """Intention: the keeping turn, run with the state folder spelled two ways, keeps each picture once."""
    whole = _picture(tmp_path)
    monkeypatch.chdir(tmp_path)
    door = media_door_of(media_home("state"))
    first = door.ingest_state_media("state")
    again = door.ingest_state_media(tmp_path / "state")
    assert first["pictures_kept"] == 1 and again["pictures_kept"] == 0 and again["already_kept"] == 1
    assert len(list(door.items_dir.glob("*.json"))) == 1 and door.has(whole)
    door.close()


def test_an_id_that_is_not_a_path_keeps_its_own_name(tmp_path: Path):
    """Intention: a clip's id or a tag is not a path; and a path outside the warp is named as it was given."""
    door = media_door_of(media_home(tmp_path / "state"))
    assert door.said_from_the_root("clip_7") == "clip_7"
    assert door.item_file("clip_7").name == _safe_key("clip_7") + ".json"
    outside = tmp_path.parent / "elsewhere_not_under_this_warp" / "b.png"
    assert door.said_from_the_root(outside) == str(outside)
    door.close()
