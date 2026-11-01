# WARP2/warp2/work/side/tests/test_picture_needs.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_picture_needs.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/picture_needs.py, warp2/ask/all_pictures.py.
#  Description:
#    Each kind of the picture head asks the dataset generation system for the
#    pictures it shows best in, only when its step keeps losing, one topic at
#    a time and not too often; what comes is copied where the lessons take
#    pictures from, and the lessons' sources read it.
#  User intention (Andrew, 2026-10-28): "wiring the dataset generation system
#    to this part of the eye"; "go on and do so". BUILD_LOG 863.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.work.side import picture_needs
from warp2.work.side.picture_needs import ASK_EVERY, LINES, TEXTURE, PictureNeeds, topics_of


def _rows(helped: int, lost: int, kind="lens bending", strength=-0.05):
    """Intention: lesson rows of one step, so many helped and so many not."""
    rows = [{"why": "lesson", "kind": kind, "strength": strength, "off_shown": 0.02, "off_corrected": 0.01}] * helped
    return rows + [{"why": "lesson", "kind": kind, "strength": strength, "off_shown": 0.01, "off_corrected": 0.02}] * lost


class _Curator:
    """Intention: a stand-in dataset generation system that hands back pictures it was given."""

    def __init__(self, files):
        self.files, self.asked = files, []

    def discover_and_create_needed(self, topics, min_samples=15):
        self.asked.append((list(topics), min_samples))
        return [{"train_samples": [{"image_path": str(f)} for f in self.files[:-1]],
                 "test_samples": [{"image_path": str(self.files[-1])}]}]


def test_each_kind_has_the_pictures_it_shows_best_in():
    """Intention: lens bending in straight lines; every resize in fine texture; any other kind detailed photographs."""
    assert topics_of("lens bending") == LINES and topics_of("bicubic resize") == TEXTURE
    assert topics_of("upscaled lanczos") == TEXTURE and topics_of("something new")


def test_it_asks_only_when_the_step_keeps_losing_and_not_too_often():
    """Intention: enough lessons, helped less than half the time, not asked within ASK_EVERY; then the next topic."""
    needs = PictureNeeds(Path("."), Path("."), curator=None)
    assert needs.due({"results": _rows(10, 20)}, "lens bending", -0.05) is None, "too few to say"
    assert needs.due({"results": _rows(60, 40)}, "lens bending", -0.05) is None, "it is winning"
    losing = {"results": _rows(40, 60)}
    assert needs.due(losing, "lens bending", -0.05, now=1e9) == LINES[0]
    losing["needs"] = {"lens bending": {"at": 1e9, "next": 1}}
    assert needs.due(losing, "lens bending", -0.05, now=1e9 + 60) is None, "asked a minute ago"
    assert needs.due(losing, "lens bending", -0.05, now=1e9 + ASK_EVERY) == LINES[1]


def test_what_it_gathers_is_copied_where_the_lessons_take_pictures_from(tmp_path):
    """Intention: the topic asked of the dataset generation system; its pictures under needs/<kind>/<topic>/; how many
    kept in the progress; the lessons' "needs" source lists them."""
    from warp2.ask import all_pictures
    made = tmp_path / "curated"
    made.mkdir()
    files = []
    for i in range(3):
        files.append(made / f"p{i}.png")
        files[-1].write_bytes(b"x")
    curator = _Curator(files)
    state = tmp_path / "state"
    progress = {"results": _rows(40, 60)}
    said = PictureNeeds(tmp_path, state, curator=curator).ask(progress, "lens bending", "building facade", now=5.0)
    assert said == {"kind": "lens bending", "topic": "building facade", "pictures": 3}
    assert curator.asked == [(["building facade"], 15)]
    folder = state / picture_needs.FOLDER / "lens_bending" / "building_facade"
    assert sorted(p.name for p in folder.iterdir()) == ["p0.png", "p1.png", "p2.png"]
    assert progress["needs"]["lens bending"] == {"next": 1, "got": {"building facade": 3}, "at": 5.0}
    source = [s for s in all_pictures.SOURCES if s[0] == "needs"][0]
    listed = all_pictures.LocalSource(state, tmp_path / "home", *source).pictures()
    assert listed == ["lens_bending/building_facade/p0.png", "lens_bending/building_facade/p1.png",
                      "lens_bending/building_facade/p2.png"]
