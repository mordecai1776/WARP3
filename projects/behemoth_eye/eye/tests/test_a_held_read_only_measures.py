# WARP3/projects/behemoth_eye/eye/tests/test_a_held_read_only_measures.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_held_read_only_measures.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/warp_eye.py (EyeBook.read, EyePart.read, EyePart.learn), eye/eye.py (Eye.readings); torch.
#  Description:
#    A part read with `measure` changes nothing in the Eye: no concept pair sets its reading aside for
#    self-training and the task's use count does not move - so a held-apart example read to score a part never
#    teaches it. A plain read still does both, as before. A lesson says whether it ended on a written save.
#  User intention (Andrew's standing law, as carried by Muse 2852): a self-test is a measure and a store, never a
#    direction and never a training input. BUILD_LOG 2489.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from behemoth_eye.eye.warp_eye import EyeBook  # noqa: E402

TASK = "task: held"


def _taught(tmp_path):
    """Intention: an Eye with one small picture part taught."""
    torch.manual_seed(0)
    classes = ["a", "b", "c"]
    inputs = torch.rand(len(classes), 3, 16, 16)
    book = EyeBook(tmp_path, device="cpu")
    book.learn(TASK, inputs, list(classes), classes, "image")
    return book, inputs


def _state(book) -> tuple:
    """Intention: what a read could change - each pair's set-aside readings (by identity) and the task use counts."""
    pairs = book.warp.eye.concepts.pairs
    aside = {n: [id(x) for x in getattr(p.pair, "set_aside", [])] for n, p in pairs.items()}
    used = {k: dict(v) for k, v in book.warp.eye.tasks.used.items()}
    return aside, used


def test_a_measuring_read_changes_nothing(tmp_path):
    book, inputs = _taught(tmp_path)
    before = _state(book)
    shares = book.read(TASK, inputs[:2], measure=True)
    assert len(shares) == 2 and all(abs(sum(s.values()) - 1.0) < 1e-6 for s in shares)
    assert _state(book) == before


def test_a_plain_read_still_notes_and_sets_aside(tmp_path):
    book, inputs = _taught(tmp_path)
    before = _state(book)
    book.read(TASK, inputs[:2])
    after = _state(book)
    assert after[0] != before[0] and after[1] != before[1]


def test_a_lesson_says_whether_it_ended_on_a_written_save(tmp_path):
    book, inputs = _taught(tmp_path)
    assert book.warp.lesson_ended_saved in (True, False)
    if book.warp.lesson_ended_saved:
        assert not book.warp.unsaved
