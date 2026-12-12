# WARP3/warp2/capability/tests/test_a_trials_pictures_go_to_the_eye_as_changes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/capability/tests/test_a_trials_pictures_go_to_the_eye_as_changes.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/capability/{trial,notes}.py, warp2/work/side/change_form.py (AsChanges); torch, PIL, numpy.
#  Description:
#    A picture task on an Eye that takes only the dehydrated form is taught and scored as picture changes
#    (BUILD_LOG 2842): each picture is one (form bytes, door) input from AsChanges.lessons, to the task's own
#    "as changes" part. BUILD_LOG 2882: the trial called AsChanges.from_data, which never existed, so every such
#    try broke with AttributeError before its lesson.
#  User intention (Andrew, 2026-12-08: dehydration as the universal input; 2026-12-09 16:21: "yes lets get them all
#    done").
# ============================================================================
"""A trial's pictures go to a dehydrated-only Eye as picture changes."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

torch = pytest.importorskip("torch")
np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")

from warp2.capability.notes import TaskNotes  # noqa: E402
from warp2.capability.trial import EyeTrial  # noqa: E402
from warp2.work.side import change_form  # noqa: E402


class _Rows:
    """Intention: twenty small pictures on disk, light ones and dark ones."""

    def __init__(self, folder) -> None:
        """Intention: where the pictures are written."""
        self.folder = folder

    def read(self, dataset, wanted, seed):
        """Intention: the hub's rows for the stand-in set."""
        rows = []
        for i in range(20):   # fault: ok twenty stand-in pictures, as the other trial tests use
            path = self.folder / f"p{i}.png"
            Image.fromarray(np.full((8, 8, 3), 230 if i % 2 else 20, dtype=np.uint8)).save(path)
            rows.append({"image": {"path": str(path)}, "label": i % 2})
        return {"features": [{"name": "image", "type": {"_type": "Image"}},
                             {"name": "label", "type": {"_type": "ClassLabel", "names": ["dark", "light"]}}],
                "rows": rows, "split": "default/train"}


class _Book:
    """Intention: a stand-in dehydrated-only Eye book that writes down what it was taught and answers from the form."""

    def __init__(self) -> None:
        """Intention: nothing taught yet."""
        self.warp = SimpleNamespace(dehydrated_only=True)
        self.taught, self.read_parts = [], []

    def learn(self, part, x, y, classes, kind):
        """Intention: keep the lesson."""
        self.taught.append((part, list(x), list(y), kind))

    def read(self, part, x, measure=False):
        """Intention: answer each input from its own form bytes."""
        self.read_parts.append(part)
        return [{"light": 1.0, "dark": 0.0} if row[0] == b"light" else {"light": 0.0, "dark": 1.0} for row in x]

    def save(self):
        """Intention: nothing to save."""


def test_a_picture_task_is_taught_and_scored_as_picture_changes(tmp_path, monkeypatch):
    """Intention: each picture reaches the Eye as one (form, door) input on its "as changes" part, and is scored."""
    def lessons(self, data):
        """Intention: a stand-in form - the picture's tone as its bytes, under the picture-changes door."""
        return [(b"light" if float(np.asarray(data).mean()) > 127 else b"dark", "picture changes")]   # fault: ok middle of a byte
    monkeypatch.setattr(change_form.AsChanges, "lessons", lessons)
    book = _Book()
    note = EyeTrial(tmp_path, TaskNotes(tmp_path), rows=_Rows(tmp_path), book=book).run(
        {"id": "image-classification"}, "d", 20, 1)
    part, rows, labels, kind = book.taught[-1]
    assert part == "task: image-classification as changes" and kind == "picture changes"
    assert len(rows) == len(labels) == 16 and all(isinstance(r, tuple) and r[1] == "picture changes" for r in rows)
    assert all(r[0] == (b"light" if label == "light" else b"dark") for r, label in zip(rows, labels))
    assert set(book.read_parts) == {"task: image-classification as changes"}
    assert note["right"] == 1.0 and note["unseen"] == 4


def test_a_picture_not_smaller_as_changes_is_left_out(tmp_path, monkeypatch):
    """Intention: a picture whose form is refused (lessons gives none) is not taught; none at all is said."""
    monkeypatch.setattr(change_form.AsChanges, "lessons", lambda self, data: [])
    book = _Book()
    note = EyeTrial(tmp_path, TaskNotes(tmp_path), rows=_Rows(tmp_path), book=book).run(
        {"id": "image-classification"}, "d", 20, 1)
    assert book.taught == [] and "compressed smaller" in note["said"]
