# WARP3/projects/behemoth_eye/eye/tests/test_the_masters_check_rows_are_held_back.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_masters_check_rows_are_held_back.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye/master_practice.py (MasterPractice).
#  Description:
#    Every fifth row kept for the master's practice is a check row: practice
#    never teaches it, and how apart the master keeps things is measured on
#    those rows — a held-back test, not a score on what it was drilled on.
#  User intention (Andrew): a held-back set must be held back. 2026-10-09,
#    "ok lets get it done" — fix 4.4 of claude/warp2_fix_plan_2026_10_09.md
#    (check C4).
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.master_practice import MasterPractice  # noqa: E402


class _Master:
    """Intention: a master that remembers every row it was taught."""

    def __init__(self):
        self.taught = []
        self.pair = type("P", (), {"normal": type("N", (), {"device": "cpu"})()})()

    def learn(self, x, y, weights=None, holdable=None):
        self.taught.extend(tuple(row.tolist()) for row in x)
        return {}

    def read(self, x):
        return x.clone()


def _kept(n=20):
    """Intention: n rows, two labels, each row its own input."""
    practice, held = MasterPractice(), []
    for i in range(n):
        row = torch.zeros(4)
        row[i % 4] = 1.0 + i
        held.append(practice.add(row, row, "cat" if i % 2 else "tree"))
    return practice, held


def test_practice_never_teaches_a_check_row():
    """Intention: check C4 — practice went over every kept row, check rows too."""
    practice, held = _kept()
    master = _Master()
    practice.practice(master, patience=2)
    checks = {tuple(practice.inputs[i].float().tolist()) for i, h in enumerate(held) if h}
    assert checks and not checks & set(master.taught)


def test_the_master_is_measured_on_its_check_rows():
    """Intention: the reading says it was measured on rows held back."""
    practice, _ = _kept()
    said = practice.practice(_Master(), patience=1)
    assert said["held back"] is True


def test_a_picture_lesson_never_teaches_the_master_a_check_row(tmp_path):
    """Intention: a picture and its words are kept first; the one that is a check row is not taught.

    Intention (BUILD_LOG 2677, 2026-12-05): checked by PLACE, not by value. In a fresh Eye every kept row is the
    same vector (nothing is known yet, so the picture and the words read alike: measured, six rows each summing
    to 1, all equal), so "no taught row is near a check row" failed on correct code. Each kept row's place is
    recorded as it is added; the master must be taught exactly the rows that are not check rows, in order.
    """
    import numpy as np
    from PIL import Image
    from behemoth_eye.eye.warp_pictures import EyePictures
    pictures = EyePictures(tmp_path, longest=8)
    practice = pictures.warp.master_practice
    added = []
    add = practice.add
    practice.add = lambda x, *a, **k: (added.append((len(practice.inputs), x.detach().reshape(-1).float().clone())),
                                       add(x, *a, **k))[1]
    taught = []
    learn = pictures.eye.master.learn
    pictures.eye.master.learn = lambda x, *a, **k: (taught.extend(r.detach().float().clone() for r in x),
                                                    learn(x, *a, **k))[1]
    for i in range(3):
        path = tmp_path / f"p{i}.png"
        Image.fromarray(np.full((8, 8, 3), 40 * i, np.uint8)).save(path)
        pictures.train_example({"image_path": str(path), "tag": {"name": "cat"}, "score": 1}, side=False)
    _, checks = practice._split()
    assert checks
    meant = [row for place, row in added if place not in checks]
    assert len(taught) == len(meant)
    assert all(torch.allclose(t, m) for t, m in zip(taught, meant))
