# WARP3/warp2/work/side/tests/test_pictures_are_taught_as_web_tags_through_the_door.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_pictures_are_taught_as_web_tags_through_the_door.py
#  Used by   : pytest; bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : warp2/ask/picture_clips.py (PictureClips); warp2/work/side/media_lessons.py (lessons_by_web_tags - the web-tag lessons, BUILD_LOG 2829);
#              warp2/work/side/picture_lessons.py; warp2/work/side/turns.py; warp2/train/closeness.py; with torch:
#              projects/behemoth_eye/eye/warp_eye.py (EyeBook), the picture head, PIL.
#  Description:
#    The curated pictures are a list of lessons: a topic a label, only pictures that are here, the last picture of
#    a topic with several held apart and never taught. The picture lessons teach the "pictures: curated as web
#    tags" part with web tags through the door, and the step leads the round with the other dehydrated-form
#    lessons. With a real Eye that takes only the dehydrated form, a picture is taught and nothing but tags goes
#    through the door.
#  User intention (Andrew, 2026-12-03 23:01): "Then correct it and do not leave things like that form not on".
# ============================================================================
from __future__ import annotations

import json

import pytest

from warp2.ask.picture_clips import PictureClips


def _datasets(state, rows: list) -> None:
    """Intention: stand-in curated datasets - one folder a topic, a row a picture."""
    for topic, name in rows:
        folder = state / "datasets" / f"curated_{topic}"
        folder.mkdir(parents=True, exist_ok=True)
        row = {"topic": topic, "image_path": f"C:\\\\somewhere\\\\state\\\\curated_media\\\\incoming\\\\{name}"}
        with (folder / "train.jsonl").open("a", encoding="utf-8") as out:
            out.write(json.dumps(row) + "\n")
            out.write("not a row\n")


def test_the_curated_pictures_are_lessons_with_one_of_each_topic_held_apart(tmp_path):
    """Intention: a topic is the label; what is not here is left out; a topic with several holds its last apart."""
    _datasets(tmp_path, [("dog", "d1.png"), ("dog", "d2.png"), ("dog", "d3.png"), ("ship", "s1.png"),
                         ("ghost", "gone.png")])
    clips = PictureClips(tmp_path, present=lambda path: path.name != "gone.png")
    assert clips.make_list("taught") == [["curated_media/incoming/d1.png", "d1.png", "dog"],
                                         ["curated_media/incoming/d2.png", "d2.png", "dog"],
                                         ["curated_media/incoming/s1.png", "s1.png", "ship"]]
    assert clips.make_list("held") == [["curated_media/incoming/d3.png", "d3.png", "dog"]]
    assert clips.labels() == ["dog", "ship"]
    path, label, name = clips.next()
    assert path == tmp_path / "curated_media" / "incoming" / name and label in ("dog", "ship")
    assert PictureClips(tmp_path / "nothing here").make_list("taught") == []


def test_the_picture_lessons_are_in_the_dehydrated_form_and_lead_the_round(tmp_path):
    """Intention: the part is a new one taught from web tags; the step is the warp's own and in his focus."""
    from warp2.train.closeness import ring
    from warp2.work.side.media_lessons import lessons_by_web_tags as lessons_of
    from warp2.work.side.picture_lessons import PictureLessonsStep
    from warp2.work.side.turns import FOCUS_FIRST, ORDER
    lessons = lessons_of("picture", tmp_path)
    assert lessons.part == "pictures: curated as web tags" and lessons.modality == "picture" and lessons.as_web_tags
    assert PictureLessonsStep in ORDER and PictureLessonsStep.learning
    assert "learn_pictures" in FOCUS_FIRST and ring("learn_pictures") == ring("learn_sounds")
    assert lessons.body()["why"] == "no picture clip is here yet"


def test_a_real_eye_is_taught_a_picture_as_tags_only(tmp_path):
    """Intention: with an Eye that takes only the dehydrated form, a picture lesson teaches and gives it only tags."""
    pytest.importorskip("torch")
    image = pytest.importorskip("PIL.Image")
    import numpy as np
    from projects.behemoth_eye.eye import dehydrated_only, door_count
    from projects.behemoth_eye.eye.heads import WEB
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    from warp2.work.side.media_lessons import lessons_by_web_tags as lessons_of
    state = tmp_path / "state"
    pictures = state / "curated_media" / "incoming"
    pictures.mkdir(parents=True)
    rows = []
    for topic, shade in (("dark", 40), ("light", 210)):
        for n in range(2):
            grid = np.full((24, 24, 3), shade, dtype=np.uint8)
            grid[n::2, :, 0] = 255 - shade
            image.fromarray(grid).save(pictures / f"{topic}{n}.png")
            rows.append((topic, f"{topic}{n}.png"))
    _datasets(state, rows)
    home = state / "models" / "eye"
    home.mkdir(parents=True)
    (home / dehydrated_only.MARK).write_text("{}", encoding="utf-8")
    book = EyeBook(state, device="cpu")
    with turn(90.0):
        said = lessons_of("picture", state).body(book)
    assert said["taught"] >= 1 and said["form"] == "web tags through the door" and said["classes"] == 2
    # Intention (BUILD_LOG 2697): a picture's topic is the Eye's own concept, made by the look - no flat part.
    assert "pictures: curated as web tags" not in book.warp.parts
    assert any(name.startswith("pictures: curated as web tags: ") for name in book.warp.eye.concepts.pairs)
    kept, fresh = door_count.read(home), book.warp.door.fresh
    assert kept["dehydrated"].get(WEB, 0) + fresh["dehydrated"].get(WEB, 0) > 0
    assert not kept["not_dehydrated"] and not fresh["not_dehydrated"]
