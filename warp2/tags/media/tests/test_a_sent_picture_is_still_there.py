# WARP3/warp2/tags/media/tests/test_a_sent_picture_is_still_there.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/media/tests/test_a_sent_picture_is_still_there.py
#  Used by   : pytest.
#  Uses      : warp2/tags/media/pictures.py (is_there, bytes_of),
#              warp2/tags/media/originals.py, warp2/tags/media/door.py,
#              warp2/ask/depth_frames.py (HypersimFrames); numpy, PIL.
#  Description:
#    After a picture's original has gone to deep storage it is still there to
#    every part that asks: is_there says so, bytes_of gives the very bytes
#    the file had, and the depth frames do not fetch it from the hub again.
#  User intention (Andrew, 2026-11-13 03:42): "if things are still not done in
#    dehydrated forms why did you stop keep going". BUILD_LOG 1594c.
# ============================================================================
"""Intention: a picture whose original was sent is still there, byte for byte, and is not fetched again."""
from pathlib import Path

import numpy as np
from PIL import Image

from warp2.tags.media import pictures
from warp2.tags.media.door import media_door_of, media_home
from warp2.tags.media.originals import MediaOriginals


def test_a_sent_picture_is_there_and_gives_the_files_own_bytes(tmp_path: Path):
    """Intention: is_there and bytes_of answer the same before and after the original leaves."""
    state = tmp_path / "state"
    picture = state / "visual_learning" / "real_world" / "hypersim" / "a.png"
    picture.parent.mkdir(parents=True)
    Image.fromarray(np.tile(np.arange(64, dtype=np.uint8)[:, None, None], (1, 64, 3)), mode="RGB").save(picture)
    was = picture.read_bytes()
    assert pictures.is_there(picture) and pictures.bytes_of(picture) == was
    assert not pictures.is_there(picture.with_name("never.png")) and pictures.bytes_of(picture.with_name("never.png")) is None
    door = media_door_of(media_home(state))
    door.keep_picture(picture, subject="hypersim")
    originals = MediaOriginals(door, state)
    originals.set(folder=tmp_path / "deep", ready=["real_world:hypersim"])
    assert originals.send_ready()["sent"] == 1 and not picture.exists()
    assert pictures.is_there(picture) and pictures.bytes_of(picture) == was
    door.close()


def test_a_depth_frame_whose_originals_were_sent_is_not_fetched_again(tmp_path: Path):
    """Intention: the hub is asked once for a frame; after its files leave the warp it is not asked again."""
    from warp2.ask.depth_frames import HypersimFrames
    state = tmp_path / "state"
    asked = []

    def fetch(url):
        """Intention: a small picture for any file asked for, and a note that it was asked."""
        import io
        asked.append(url)
        held = io.BytesIO()
        Image.fromarray(np.full((40, 40, 3), len(asked) * 9 % 255, dtype=np.uint8), mode="RGB").save(held, format="PNG")
        return held.getvalue()
    frames = HypersimFrames(state, fetch=fetch)
    first = list(frames.fetched("train", "ai_001_001", "0000"))[:2]
    assert len(asked) == 2 and all(Path(p).is_file() for p in first)
    door = media_door_of(media_home(state))
    for path in first:
        door.keep_picture(path, subject="hypersim")
    originals = MediaOriginals(door, state)
    originals.set(folder=tmp_path / "deep", ready=[name for name, _s, _f, _d in __import__("warp2.tags.media.state_walk", fromlist=["StatePictures"]).StatePictures(state).collections()])
    assert originals.send_ready()["sent"] == 2 and not any(Path(p).exists() for p in first)
    again = list(frames.fetched("train", "ai_001_001", "0000"))[:2]
    assert len(asked) == 2 and [str(p) for p in again] == [str(p) for p in first]
    door.close()
