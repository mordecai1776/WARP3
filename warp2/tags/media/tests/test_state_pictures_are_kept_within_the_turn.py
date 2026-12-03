# WARP3/warp2/tags/media/tests/test_state_pictures_are_kept_within_the_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/media/tests/test_state_pictures_are_kept_within_the_turn.py
#  Used by   : pytest.
#  Uses      : warp2/tags/media/door.py (MediaDoor.ingest_state_media),
#              warp2/tags/media/state_walk.py (StatePictures, WalkPlace);
#              numpy, PIL.
#  Description:
#    The state's pictures are kept small as far as the turn's seconds go, and
#    the next turn carries on after the last picture reached: no picture is
#    kept twice, none is passed over, and no count of pictures is set.
#  User intention (Andrew, 2026-11-12 19:44): "start on the refinements".
#    Project rule: no hard limits; nothing done in chunks. BUILD_LOG 1584.
# ============================================================================
"""Intention: the picture walk goes as far as its seconds, carries on where it stopped, and has no set count."""
from pathlib import Path

import numpy as np
from PIL import Image

from warp2.tags.media.door import MediaDoor
from warp2.tags.media.state_walk import StatePictures, WalkPlace


class Ticks:
    """Intention: a clock that moves one second each time it is read, so a test sets how far a turn goes."""

    def __init__(self) -> None:
        """Intention: begins at nought."""
        self.now = 0.0

    def __call__(self) -> float:
        """Intention: the time, then one second on."""
        self.now += 1.0
        return self.now


def _state(tmp_path: Path) -> tuple:
    """Intention: a state folder with five small pictures in four collections, one of them loose beside a folder; the folder and the pictures."""
    state = tmp_path / "state"
    made = []
    for folder, names in (("visual_learning/needs/apple", ("a.png", "b.png")),
                          ("visual_learning/needs/boat", ("c.png",)),
                          ("datasets/local", ("d.png", "deep/e.png"))):
        for index, name in enumerate(names):
            target = state / folder / name
            target.parent.mkdir(parents=True, exist_ok=True)
            pixels = np.full((12, 12, 3), 20 * (len(made) + 1), dtype=np.uint8)
            pixels[index, :, 0] = 255
            Image.fromarray(pixels, mode="RGB").save(target)
            made.append(target)
    return state, made


def test_the_walk_gives_every_picture_once_in_a_steady_order_and_carries_on_after_a_place(tmp_path: Path):
    """Intention: all five, the same order each time; after a place only what comes after it."""
    state, made = _state(tmp_path)
    walk = StatePictures(state)
    first = [(name, inside) for name, _subject, _folder, inside in walk.after({})]
    assert first == [("visual_needs:apple", "a.png"), ("visual_needs:apple", "b.png"), ("visual_needs:boat", "c.png"),
                     ("local_datasets", "d.png"), ("local_datasets:deep", "e.png")]
    assert first == [(name, inside) for name, _subject, _folder, inside in walk.after(None)]
    rest = [(name, inside) for name, _subject, _folder, inside in walk.after({"collection": "visual_needs:apple", "after": "a.png"})]
    assert rest == first[1:]
    assert len(list(walk.after({"collection": "gone", "after": "zzz"}))) == len(made)


def test_a_turn_keeps_as_far_as_its_seconds_and_the_next_turn_carries_on(tmp_path: Path, monkeypatch):
    """Intention: two pictures a turn on this clock, then two, then the last - each kept once - and then nothing."""
    state, made = _state(tmp_path)
    door = MediaDoor(tmp_path / "media_small")
    kept = []
    real = door.keep_picture
    monkeypatch.setattr(door, "keep_picture", lambda path, **more: (kept.append(Path(path)), real(path, **more))[1])
    turns = [door.ingest_state_media(state, seconds=2.5, clock=Ticks()) for _turn in range(3)]
    assert [turn["pictures_kept"] for turn in turns] == [2, 2, 1]
    assert [turn["round_done"] for turn in turns] == [False, False, True]
    assert sorted(kept) == sorted(made) and len(set(kept)) == len(made)
    assert all(door.has(picture) for picture in made)
    assert WalkPlace(door.home).read() == {"rounds": 1}
    again = door.ingest_state_media(state, seconds=2.5, clock=Ticks())
    assert again["pictures_kept"] == 0 and again["already_kept"] == 2 and len(kept) == len(made)
    for name in ("visual_needs:apple", "visual_needs:boat", "local_datasets", "local_datasets:deep"):
        assert len(door.read_dataset(name)["samples"]) == (2 if name.endswith("apple") else 1)
    door.close()


def test_with_no_seconds_every_picture_is_kept_in_one_turn_and_there_is_no_count(tmp_path: Path):
    """Intention: nothing but the clock ends a turn - with no seconds given all five are kept at once."""
    state, made = _state(tmp_path)
    door = MediaDoor(tmp_path / "media_small")
    said = door.ingest_state_media(state)
    assert said["pictures_kept"] == len(made) and said["round_done"] and said["failed"] == 0
    door.close()


def test_a_picture_that_cannot_be_read_is_counted_and_the_rest_are_kept(tmp_path: Path):
    """Intention: one bad file does not stop the walk, and it is said, not hidden."""
    state, made = _state(tmp_path)
    (state / "visual_learning" / "needs" / "apple" / "broken.png").write_bytes(b"not a picture")
    door = MediaDoor(tmp_path / "media_small")
    said = door.ingest_state_media(state)
    assert said["failed"] == 1 and said["pictures_kept"] == len(made)
    door.close()
