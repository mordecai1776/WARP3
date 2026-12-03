# WARP3/warp2/work/side/tests/test_tight_read_once.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_tight_read_once.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (TightReadOnce,
#              ReadBudget, TrueNought); numpy; (stdlib) json, pathlib.
#  Description:
#    A one-shot request (state/control/tight_read_budget.request) gives the
#    next true-nought reading no time past what the turn already spent: the
#    held-apart frame is still read, the taught frames are left unread and
#    named, and the "taught side not read" label shows. The request is taken
#    once (renamed, never deleted). No request changes nothing.
#  User intention: Andrew: put it in and judge it in place; keep everything.
#    Muse-1110 (its view): a one-turn tighter budget is a fair proof of the
#    path. BUILD_LOG 1130.
# ============================================================================
from __future__ import annotations

import json

import numpy as np

from warp2.work.side.true_image_lessons import ReadBudget, TightReadOnce, TrueNought


class Concept:
    """Intention: a concept whose correction moves every truth by a fixed amount."""

    def correct(self, truth, high, wide):
        """Intention: the truth moved by 0.1."""
        return truth + 0.1


def _budget():
    """Intention: a turn budget with plenty of time left, some already spent on the look-ahead."""
    budget = ReadBudget(1000.0)
    budget.took(100, 0.5)
    return budget


def _read(budget):
    """Intention: a held-apart frame then one taught frame, read under the budget, summed and labelled."""
    rows, start = [], len(budget.skipped)
    frames = [("held", np.zeros((3, 2, 2)), False), ("t1", np.zeros((3, 4, 5)), True)]
    for index, (name, truth, taught) in enumerate(frames):
        TrueNought().budgeted(budget, rows, Concept(), name, truth, taught, 0.2, first=index == 0)
    return TrueNought.unread(TrueNought().summed(rows, "1/8"), budget.skipped[start:], {"t1"})


def _ask(tmp_path):
    """Intention: the one-shot request written where the warp looks for it."""
    (tmp_path / "control").mkdir()
    (tmp_path / "control" / TightReadOnce.REQUEST).write_text(json.dumps({"why": "prove the path"}), encoding="utf-8")


def test_request_cuts_the_taught_side_and_labels_it(tmp_path):
    """Intention: with a request, the held-apart frame is read and the taught frame is left unread and named."""
    _ask(tmp_path)
    budget = _budget()
    taken = TightReadOnce(tmp_path).take(budget, 42)
    out = _read(budget)
    assert taken["why"] == "prove the path" and taken["turn"] == 42
    assert [r["frame"] for r in out["frames"]] == ["held"]
    assert out["left_unread"] == [{"frame": "t1", "part": "true nought", "shape": "3x4x5"}]
    assert out["taught_side_not_read"] is True


def test_request_is_taken_once_and_kept(tmp_path):
    """Intention: the request is renamed, not deleted, what was set is written, and a second preview is untouched."""
    _ask(tmp_path)
    TightReadOnce(tmp_path).take(_budget(), 1)
    control = tmp_path / "control"
    assert not (control / TightReadOnce.REQUEST).exists()
    assert json.loads((control / TightReadOnce.TAKEN).read_text(encoding="utf-8"))["why"] == "prove the path"
    assert json.loads((control / TightReadOnce.USED).read_text(encoding="utf-8"))["turn"] == 1
    again = _budget()
    assert TightReadOnce(tmp_path).take(again, 2) is None and again.seconds == 1000.0


def test_no_request_reads_everything(tmp_path):
    """Intention: with no request the reading is as before — both frames read, nothing unread."""
    budget = _budget()
    assert TightReadOnce(tmp_path).take(budget) is None
    out = _read(budget)
    assert out["left_unread"] == [] and out["taught_side_not_read"] is False
