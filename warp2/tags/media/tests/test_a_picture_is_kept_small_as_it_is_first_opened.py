# WARP3/warp2/tags/media/tests/test_a_picture_is_kept_small_as_it_is_first_opened.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/media/tests/test_a_picture_is_kept_small_as_it_is_first_opened.py
#  Used by   : pytest.
#  Uses      : warp2/tags/media/{door,pictures,originals,state_walk}.py;
#              projects/behemoth_eye/eye/heads/readers.py; PIL, numpy.
#  Description:
#    Proves:
#      - a new picture in a folder the warp keeps is kept small THE FIRST
#        TIME IT IS OPENED by a part that carries the Eye's reader, and is
#        opened from the small form that time and every time after - it is
#        not opened from its file while it waits for the keeping walk;
#      - a part that does not carry the Eye's reader pays nothing: it opens
#        the file as before and the walk keeps the picture later;
#      - a picture in a folder the warp does not keep is opened from its file
#        and not kept;
#      - the next keeping turn JOINS a picture kept so (said to the knowledge
#        graph, added to its collection's dataset) and keeps it no second
#        time;
#      - a picture kept so whose file was then removed is LET GO by the next
#        keeping turn - its record and its tensors - and until then nothing
#        says it is still there;
#      - a kept picture whose file is gone IS still there when its original
#        was sent to deep storage (the list of sent names says so);
#      - a picture whose file was written again since it was kept is kept
#        anew when it is opened, and the old small form is let go.
#  User intention (Andrew, 2026-11-13 09:59): "rebuilt everything to take and
#    use and produce the dehydrated tags"; 02:16: "do not stop until it all
#    runs through dehydrated tags". Measured live 2026-11-13 14:56: 76
#    pictures opened from files and 0 from the small form since the start -
#    every one a new picture the keeping walk (about twice a day) had not
#    reached. BUILD_LOG 1610c.
# ============================================================================
"""Intention: a new picture is read from its file once - to be kept small - and from the small form ever after."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

import projects.behemoth_eye.eye.heads.readers as eye_readers  # noqa: E402,F401  (a part that carries the Eye's reader)
from warp2.tags.media import pictures  # noqa: E402
from warp2.tags.media.door import AS_OPENED, media_door_of, media_home  # noqa: E402
from warp2.tags.media.pictures import SentNames  # noqa: E402

READERS = "projects.behemoth_eye.eye.heads.readers"


def _picture(path: Path, shade: int) -> bytes:
    """Intention: a small picture file with its own content; its bytes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    grid = (np.arange(48 * 48 * 3).reshape(48, 48, 3) * (shade + 3) % 251).astype(np.uint8)
    Image.fromarray(grid).save(path)
    return path.read_bytes()


def _counts(home) -> tuple:
    """Intention: (opened from the small form, opened from files, kept as they were opened), as written down."""
    pictures.write_counts()
    said = pictures.read_counts(home)
    return said["from_small"], said["from_files"], pictures.kept_as_opened(home)


class _Graph:
    """Intention: a stand-in for the knowledge graph that only remembers what it was told."""

    def __init__(self) -> None:
        self.said = []

    def assert_fact(self, subject, relation, attr="", value=None, **_more) -> None:
        self.said.append((str(subject), str(attr)))


def test_a_new_picture_is_kept_small_the_first_time_it_is_opened_and_joined_by_the_next_turn(tmp_path: Path):
    """Intention: opened three times, read from its file once (to keep it); the keeping turn then joins it and keeps
    nothing a second time."""
    state = tmp_path / "state"
    new = state / "curated_media" / "hub" / "hub_one.png"
    _picture(new, shade=1)
    door = media_door_of(media_home(state))
    door.book.count()
    before = _counts(door.home)
    for _ in range(3):
        with pictures.open_picture(new) as opened:
            assert opened.size == (48, 48)
    after = _counts(door.home)
    assert (after[0] - before[0], after[1] - before[1], after[2] - before[2]) == (3, 0, 1)
    assert door.has(new) and (door.home / AS_OPENED / (door.item_file(new).stem + ".json")).is_file()
    assert pictures.files_from(door.home) == {}, "no folder is named as still read from files"
    graph = _Graph()
    said = door.ingest_state_media(state, record_kg=graph)
    assert said["joined_after_opening"] == 1 and said["let_go_after_opening"] == 0 and said["pictures_kept"] == 0
    assert any(attr == "dehydrated_media" for _subject, attr in graph.said), "said in the knowledge graph"
    assert door.read_dataset("curated_hub")["count"] == 1, "and joined to its collection's dataset"
    assert not list((door.home / AS_OPENED).glob("*.json"))
    assert door.ingest_state_media(state, record_kg=graph)["joined_after_opening"] == 0
    door.close()


def test_the_eyes_picture_head_keeps_it_too(tmp_path: Path):
    """Intention: the Eye's picture head asks `read_small`; a new picture asked for there is kept and handed back."""
    state = tmp_path / "state"
    new = state / "visual_learning" / "real_world" / "fox" / "a.png"
    _picture(new, shade=2)
    door = media_door_of(media_home(state))
    door.book.count()   # the small form's folder is there, as in a warp that has kept anything
    got = pictures.read_small(new)
    assert got is not None and got[0].shape == (3, 48, 48) and door.has(new)
    door.close()


def test_a_part_without_the_eyes_reader_pays_nothing(tmp_path: Path, monkeypatch):
    """Intention: a part that only shows pictures (the window) does not load the Eye to keep one: the file is opened
    as before, counted as opened from a file, and the walk keeps the picture at its turn."""
    state = tmp_path / "state"
    new = state / "curated_media" / "hub" / "hub_two.png"
    _picture(new, shade=3)
    door = media_door_of(media_home(state))
    door.book.count()
    monkeypatch.delitem(sys.modules, READERS)
    before = _counts(door.home)
    with pictures.open_picture(new) as opened:
        assert opened.size == (48, 48)
    after = _counts(door.home)
    assert (after[0] - before[0], after[1] - before[1], after[2] - before[2]) == (0, 1, 0) and not door.has(new)
    assert READERS not in sys.modules, "and the Eye's reader was not loaded for it"
    door.close()


def test_a_picture_outside_the_kept_folders_is_not_kept(tmp_path: Path):
    """Intention: only the folders the keeping walk keeps (state_walk.py) are kept at opening; a working picture
    anywhere else is opened from its file."""
    state = tmp_path / "state"
    loose = state / "work" / "scratch" / "draft.png"
    _picture(loose, shade=4)
    door = media_door_of(media_home(state))
    door.book.count()
    with pictures.open_picture(loose) as opened:
        assert opened.size == (48, 48)
    assert not door.has(loose)
    door.close()


def test_a_picture_kept_at_opening_and_then_removed_is_let_go(tmp_path: Path):
    """Intention: a render the Eye already knew is removed after its lesson. Nothing says it is still there once its
    file is gone, and the next keeping turn lets its record and its tensors go."""
    state = tmp_path / "state"
    render = state / "datasets" / "local" / "blender" / "image_video_to_blender" / "random_000.png"
    _picture(render, shade=5)
    door = media_door_of(media_home(state))
    empty = door.book.count()
    with pictures.open_picture(render) as opened:
        assert opened.size == (48, 48)
    assert door.has(render) and door.book.count() > empty
    render.unlink()
    assert not pictures.is_there(render), "its file is gone and it was never sent to deep storage: it is not there"
    said = door.ingest_state_media(state)
    assert said["let_go_after_opening"] == 1 and said["joined_after_opening"] == 0
    assert not door.has(render) and door.book.count() == empty, "its tensors have left the book"
    assert not list((door.home / AS_OPENED).glob("*.json"))
    door.close()


def test_a_kept_picture_whose_original_was_sent_is_still_there(tmp_path: Path):
    """Intention: gone from the warp and named in the list of sent names is deep storage, not removal."""
    state = tmp_path / "state"
    sent = state / "visual_learning" / "real_world" / "owl" / "b.png"
    _picture(sent, shade=6)
    door = media_door_of(media_home(state))
    door.keep_picture(sent, subject="owl")
    SentNames(door.home).add(sent)
    sent.unlink()
    assert pictures.is_there(sent) and pictures.read_small(sent, counted=False) is not None
    SentNames(door.home).take_out(sent)
    assert not pictures.is_there(sent), "taken out of the list with no file: removed"
    door.close()


def test_a_picture_written_again_is_kept_anew_when_it_is_opened(tmp_path: Path):
    """Intention: a file changed since it was kept used to be read from the file for ever (the walk passes over a
    picture it has). Opened, it is kept anew and the small form it had is let go."""
    state = tmp_path / "state"
    drawn = state / "images" / "references" / "ref.png"
    _picture(drawn, shade=7)
    door = media_door_of(media_home(state))
    door.keep_picture(drawn, subject="ref")
    held = door.book.count()
    first = door.read_media(drawn)[1]["media_tag"]
    grid = np.full((80, 80, 3), 9, dtype=np.uint8)
    Image.fromarray(grid).save(drawn)
    with pictures.open_picture(drawn) as opened:
        assert opened.size == (80, 80)
    assert door.read_media(drawn)[1]["media_tag"] != first and door.book.count() == held, "the old tensors were let go"
    before = _counts(door.home)
    with pictures.open_picture(drawn) as opened:
        assert opened.size == (80, 80)
    after = _counts(door.home)
    assert (after[0] - before[0], after[1] - before[1]) == (1, 0)
    door.close()
