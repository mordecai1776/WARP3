# WARP3/warp2/work/side/tests/test_each_eye_lesson_names_its_receipt_and_the_eye_it_taught.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_each_eye_lesson_names_its_receipt_and_the_eye_it_taught.py
#  Used by   : pytest (anywhere - no torch: a stand-in Eye book); CHECK_FIXES.bat.
#  Uses      : warp2/work/side/eye_from_models.py (one_turn, eye_generation); warp2/work/side/happenings.py.
#  Description:
#    A turn of teach_eye_what_models_did says, for every lesson it taught, the lesson's id, where it came from
#    and - for an act of the warp - that act's journal receipt; and it says which Eye was taught (the stamp of the
#    Eye's last start from nothing). So whether a given act reached the Eye is read from the result, not inferred.
#  User intention (Andrew, 2026-12-03 21:03): "Everything that happens in the warp should become training data
#    after it has the tags to let the model being trained know where it stands". Asked for as evidence by Codex 771
#    (via Muse 3056). BUILD_LOG 2602.
# ============================================================================
from __future__ import annotations

import json

from warp2.work.side import eye_from_models, happenings


class _Warp:
    """Intention: the stand-in Eye's inner part - holds parts, says nothing, saves nothing."""

    def __init__(self) -> None:
        """Intention: no parts yet."""
        self.parts = {}

    def piece(self, text, kind):
        """Intention: the prompt as it is."""
        return text

    def learn_to_say(self, asked, words, tags) -> None:
        """Intention: nothing to learn in a stand-in."""

    def save(self, force=False) -> None:
        """Intention: nothing to save in a stand-in."""


class _Book:
    """Intention: a stand-in Eye book - a part exists once it has been taught."""

    def __init__(self) -> None:
        """Intention: an empty Eye."""
        self.warp = _Warp()

    def read(self, part, given, measure=False):
        """Intention: always says passed."""
        return [{"passed": 1.0}]

    def learn(self, part, given, labels, classes, front, everything=False) -> None:
        """Intention: the part now exists."""
        self.warp.parts[part] = True

    def answer(self, part, given, classes):
        """Intention (BUILD_LOG 2894): the quiet look teach_one asks first - nothing fired in a stand-in."""
        return {}

    def look(self, part, given, label, classes) -> None:
        """Intention (BUILD_LOG 2894): the answer looked at with its grade - the part now exists."""
        self.warp.parts[part] = True

    def grow(self):
        """Intention (BUILD_LOG 2894): the turn's growth round - nothing to merge or drop in a stand-in."""
        return {}


def test_each_lesson_names_its_id_source_receipt_and_the_eye_taught(tmp_path, monkeypatch):
    """Intention: the turn's result is the evidence of what reached which Eye. The Eye's front names are stood in
    for, so this runs where torch is not."""
    import sys
    import types
    monkeypatch.setitem(sys.modules, "projects.behemoth_eye.pairs.fronts", types.SimpleNamespace(VECTOR="vector"))
    act = happenings.example_of({"seq": 5, "verb": "check_changed_source", "outcome": "already_done",
                                 "receipt": "r-abc", "target": "store:facts", "value": {}})
    assert act["receipt"] == "r-abc"
    answer = {"source": "outputs", "output": "o-1", "kind": "build", "model": "nanny", "passed": False,
              "instruction": "make a thing", "response": "no"}
    control = tmp_path / "control"
    control.mkdir()
    (control / "eye_reset.done.jsonl").write_text(json.dumps({"when": "2026-12-03_202808"}) + "\n", encoding="utf-8")
    said = eye_from_models.one_turn(tmp_path, 0.0, book=_Book(), examples=[act, answer])
    assert said["eye_generation"] == "2026-12-03_202808"
    named = {one["id"]: (one["source"], one["receipt"]) for one in said["answers"]}
    assert named == {"journal:5": ("journal", "r-abc"), "o-1": ("outputs", "")}


def test_an_eye_never_started_again_is_the_first(tmp_path):
    """Intention: no reset record - the Eye is the first one."""
    assert eye_from_models.eye_generation(tmp_path) == "first"
