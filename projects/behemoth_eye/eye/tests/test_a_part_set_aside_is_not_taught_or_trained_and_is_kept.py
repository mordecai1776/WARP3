# WARP3/projects/behemoth_eye/eye/tests/test_a_part_set_aside_is_not_taught_or_trained_and_is_kept.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_part_set_aside_is_not_taught_or_trained_and_is_kept.py
#  Used by   : pytest (the Eye tests run on the PC; the list's own test runs anywhere); CHECK_FIXES.bat.
#  Uses      : eye/set_aside.py (SetAside, PartSetAside), eye/warp_eye.py (EyeBook); torch.
#  Description:
#    A part set aside is named beside the Eye with why and when, and keeps its first record. A lesson for it is
#    refused with the reason. The Eye's training turn passes it over. Its kept examples and its place among the
#    parts are untouched, another part is taught as before, and taking the name out brings the part back.
#  User intention (Andrew, 2026-12-03 17:16): "GET RID OF EVERYTHING THAT HAS NOT BEEN TRAINED IN THAT FORM IN THE
#    EYE". Standing rule: nothing is thrown away.
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from behemoth_eye.eye.set_aside import FILE, PartSetAside, SetAside  # noqa: E402


def test_the_list_is_kept_beside_the_eye_and_a_part_keeps_its_first_record(tmp_path):
    """Intention: why and when are kept; setting a part aside twice does not rewrite its record; no folder, no list."""
    aside = SetAside(tmp_path)
    assert aside.names() == set()
    aside.put(["pictures"], "taught on arrays", {"pictures": {"kept_examples": {"picture": 3}}})
    aside.put(["pictures", "sounds: esc50"], "another reason")
    said = json.loads((tmp_path / FILE).read_text(encoding="utf-8"))["parts"]
    assert said["pictures"]["why"] == "taught on arrays" and said["pictures"]["kept_examples"] == {"picture": 3}
    assert said["sounds: esc50"]["why"] == "another reason" and SetAside(tmp_path).names() == {"pictures", "sounds: esc50"}
    with pytest.raises(PartSetAside, match="taught on arrays"):
        aside.refuse("pictures")
    aside.refuse("some other part")
    assert SetAside(None).names() == set() and SetAside(None).put(["x"], "y") == {}


class _SeenEnough(Exception):
    """Intention: raised by the test's stand-in once the training turn has said which parts it would train."""


def test_a_part_set_aside_is_refused_its_lessons_passed_over_in_training_and_kept(tmp_path, monkeypatch):
    """Intention: not taught, not trained, nothing of it gone - and it comes back when its name is taken out."""
    import torch
    from behemoth_eye.eye.warp_eye import EyeBook
    torch.manual_seed(0)
    book = EyeBook(tmp_path, device="cpu")
    rows, labels, classes = torch.rand(6, 3, 16, 16), ["dress", "bag"] * 3, ["bag", "dress"]
    book.learn("task: old", rows, labels, classes, "image", everything=False)
    book.learn("task: kept on", rows, labels, classes, "image", everything=False)
    held = len(book.warp.pending["task: old"])
    book.warp.set_aside.put(["task: old"], "taught on arrays, not the dehydrated form")
    with pytest.raises(PartSetAside, match="dehydrated"):
        book.learn("task: old", rows, labels, classes, "image", everything=False)
    # Intention: the training turn is stopped at the moment it has chosen which parts to train (the training
    # itself is long and is not what is being checked) - the part set aside is not among them, the other is.
    chosen = {}

    def chosen_then_stop(parts):
        chosen["parts"] = list(parts)
        raise _SeenEnough()
    monkeypatch.setattr(book.warp, "_in_order", chosen_then_stop)
    with pytest.raises(_SeenEnough):
        book.warp.train_pending(made=1, limit=1)
    monkeypatch.undo()
    assert "task: old" not in chosen["parts"] and "task: kept on" in chosen["parts"], chosen
    assert len(book.warp.pending["task: old"]) == held and "task: old" in book.warp.parts
    book.learn("task: kept on", rows, labels, classes, "image", everything=False)
    (Path(tmp_path) / "models" / "eye" / FILE).write_text(json.dumps({"parts": {}}), encoding="utf-8")
    book.learn("task: old", rows, labels, classes, "image", everything=False)
