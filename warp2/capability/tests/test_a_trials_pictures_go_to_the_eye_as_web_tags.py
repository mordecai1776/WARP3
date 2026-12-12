# WARP3/warp2/capability/tests/test_a_trials_pictures_go_to_the_eye_as_web_tags.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/capability/tests/test_a_trials_pictures_go_to_the_eye_as_web_tags.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/capability/{trial,picture_as_tags,notes}.py; torch, PIL, numpy.
#  Description:
#    BUILD_LOG 2640. A picture task tried on an Eye that takes only the dehydrated form: every picture is taught
#    as its windows of web tags (never a tensor), each window with its picture's label; an unseen picture's
#    answer is its windows' answers added together. An Eye that does not say it takes only that form is given
#    the pictures as it always was.
#    BUILD_LOG 2655: the web-tag lessons go to the task's own dehydrated-form part ("task: <id> as web tags"), never
#    to the old array part, which is set aside and refuses lessons.
#  User intention (Andrew, 2026-09-24): "try to get the eye to do it and take notes on how it does";
#    2026-12-03 23:01: "do not leave things like that form not on".
# ============================================================================
"""A trial's pictures go to a dehydrated-only Eye as web tags."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

torch = pytest.importorskip("torch")
np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")

from warp2.capability import picture_as_tags  # noqa: E402
from warp2.capability.notes import TaskNotes  # noqa: E402
from warp2.capability.picture_as_tags import PictureAsTags  # noqa: E402
from warp2.capability.trial import EyeTrial  # noqa: E402


class _Form:
    """Intention: a stand-in web-tag book - a picture is two windows, each saying whether it is light or dark."""

    def __init__(self) -> None:
        self.kept = 0

    def lessons(self, array) -> list:
        tone = "light" if float(array.mean()) > 127 else "dark"   # fault: ok the middle of a byte's range
        return [[tone, "left"], [tone, "right"]]

    def keep(self):
        self.kept += 1
        return {}


class _Rows:
    """Intention: twenty small pictures on disk, light ones and dark ones."""

    def __init__(self, folder) -> None:
        self.folder = folder

    def read(self, dataset, wanted, seed):
        rows = []
        for i in range(20):   # fault: ok twenty stand-in pictures, as the other trial tests use
            path = self.folder / f"p{i}.png"
            Image.fromarray(np.full((8, 8, 3), 230 if i % 2 else 20, dtype=np.uint8)).save(path)
            rows.append({"image": {"path": str(path)}, "label": i % 2})
        return {"features": [{"name": "image", "type": {"_type": "Image"}},
                             {"name": "label", "type": {"_type": "ClassLabel", "names": ["dark", "light"]}}],
                "rows": rows, "split": "default/train"}


class _Book:
    """Intention: a stand-in Eye book that writes down what it was taught and answers from the window's own word."""

    def __init__(self, only_tags: bool) -> None:
        self.warp = SimpleNamespace(dehydrated_only=only_tags)
        self.taught = []

    def learn(self, part, x, y, classes, kind):
        self.taught.append((list(x), list(y), kind))

    def read(self, part, x, measure=False):
        return [{"light": 1.0, "dark": 0.0} if row[0] == "light" else {"light": 0.0, "dark": 1.0} for row in x]

    def save(self):
        pass


@pytest.mark.skip(reason="superseded by BUILD_LOG 2842: a dehydrated-only Eye takes a picture task as picture changes, not web tags; see test_a_trials_pictures_go_to_the_eye_as_changes.py (BUILD_LOG 2882)")
def test_a_picture_task_is_taught_and_scored_as_web_tags(tmp_path, monkeypatch):
    """Intention: windows, not tensors, reach the Eye; the part is a tag part; every unseen picture is answered."""
    form = _Form()
    monkeypatch.setattr(picture_as_tags.PictureAsTags, "__init__", lambda self, state, given=None: setattr(self, "form", form))
    book = _Book(only_tags=True)
    note = EyeTrial(tmp_path, TaskNotes(tmp_path), rows=_Rows(tmp_path), book=book).run(
        {"id": "image-classification"}, "d", 20, 1)
    rows, labels, kind = book.taught[-1]
    assert kind == "vector" and len(rows) == len(labels) == 2 * 16, "sixteen taught pictures, two windows each"
    assert not any(isinstance(row, torch.Tensor) for row in rows)
    assert all(row[0] == ("light" if label == "light" else "dark") for row, label in zip(rows, labels))
    assert note["right"] == 1.0 and note["unseen"] == 4 and form.kept == 1


def test_an_eye_that_still_takes_pictures_is_given_them_as_before(tmp_path):
    """Intention: nothing changes for an Eye that does not say it takes only the dehydrated form."""
    book = _Book(only_tags=False)
    book.read = lambda part, x, measure=False: [{"light": 1.0, "dark": 0.0} if float(row.mean()) > 0.5 else
                                                {"light": 0.0, "dark": 1.0} for row in x]   # fault: ok the middle of 0..1
    note = EyeTrial(tmp_path, TaskNotes(tmp_path), rows=_Rows(tmp_path), book=book).run(
        {"id": "image-classification"}, "d", 20, 1)
    rows, _labels, kind = book.taught[-1]
    assert kind == "image" and all(isinstance(row, torch.Tensor) for row in rows) and note["right"] == 1.0


def test_a_pictures_answer_is_its_windows_answers_added():
    """Intention: two windows for one class and one for another - the class with the larger sum is the answer."""
    assert PictureAsTags.answer([{"a": 0.6, "b": 0.4}, {"a": 0.2, "b": 0.8}, {"a": 0.9, "b": 0.1}]) == "a"
    assert PictureAsTags.answer([]) is None and PictureAsTags.answer([{}]) is None


@pytest.mark.skip(reason="superseded by BUILD_LOG 2842: a dehydrated-only Eye takes a picture task as picture changes, not web tags; see test_a_trials_pictures_go_to_the_eye_as_changes.py (BUILD_LOG 2882)")
def test_a_picture_task_as_web_tags_is_taught_to_its_own_part_not_the_set_aside_one(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 2655): the array part "task: <id>" is set aside and refuses a lesson; the web-tag
    lessons go to "task: <id> as web tags", and the unseen pictures are read back from that same part."""
    from projects.behemoth_eye.eye.set_aside import PartSetAside
    form = _Form()
    monkeypatch.setattr(picture_as_tags.PictureAsTags, "__init__", lambda self, state, given=None: setattr(self, "form", form))
    book = _Book(only_tags=True)
    parts_taught, parts_read = [], []
    plain_learn, plain_read = book.learn, book.read

    def learn(part, x, y, classes, kind):
        if part == "task: image-classification":
            raise PartSetAside("the Eye's part 'task: image-classification' is set aside")
        parts_taught.append(part)
        return plain_learn(part, x, y, classes, kind)

    def read(part, x, measure=False):
        parts_read.append(part)
        return plain_read(part, x, measure)

    book.learn, book.read = learn, read
    note = EyeTrial(tmp_path, TaskNotes(tmp_path), rows=_Rows(tmp_path), book=book).run(
        {"id": "image-classification"}, "d", 20, 1)
    assert parts_taught == ["task: image-classification as web tags"]
    assert set(parts_read) == {"task: image-classification as web tags"} and note["right"] == 1.0
