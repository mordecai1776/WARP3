# WARP2/projects/behemoth_eye/eye/tests/test_master_practice_fit.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_master_practice_fit.py
#  Used by   : pytest.
#  Uses      : eye/master_practice.py (MasterPractice, fit, apart), eye/space_pair.py; torch.
#  Description:
#    With one thing kept the master's practice is measured by its fit (how
#    close its answers are to what it was taught) and keeps going while the
#    fit improves; with two different things it is measured by how apart it
#    keeps them, as before.
#  User intention (Andrew, 2026-10-02): "we need to make sure that everything
#    does steady improvements".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.master_practice import MasterPractice, fit  # noqa: E402
from behemoth_eye.eye.space import SPACE_WIDTH  # noqa: E402
from behemoth_eye.eye.space_pair import SpacePair  # noqa: E402


def test_fit_is_one_when_answers_are_what_was_taught():
    wanted = torch.randn(4, 8)
    assert abs(fit(wanted, wanted) - 1.0) < 1e-6
    assert abs(fit(wanted, -wanted) + 1.0) < 1e-6


def test_one_thing_kept_is_practised_by_its_fit_and_the_fit_rises():
    torch.manual_seed(0)
    master = SpacePair("master test", 16, "cpu")
    practice = MasterPractice()
    for _ in range(6):
        practice.add(torch.randn(16), torch.tanh(torch.randn(SPACE_WIDTH)), "cat")
    assert practice.by() == "fit"
    said = practice.practice(master, patience=5)
    assert said["by"] == "fit" and "fit" in said and "apart" not in said
    assert said["fit"] > said["fit before"]


def test_two_things_kept_are_practised_by_how_apart_they_are():
    practice = MasterPractice()
    practice.add(torch.randn(16), torch.randn(SPACE_WIDTH), "cat")
    practice.add(torch.randn(16), torch.randn(SPACE_WIDTH), "tree")
    assert practice.by() == "apart"


def test_a_practice_given_a_time_stops_between_batches():
    """Intention (2026-10-04, found live: round 101's master practice ran over three hours)."""
    import time as _time
    from behemoth_eye.eye.master_practice import MasterPractice
    kept = MasterPractice()
    for i in range(400):
        kept.add(torch.randn(8), torch.randn(4), "a" if i % 2 else "b")

    class Slow:
        pair = type("P", (), {"normal": type("N", (), {"device": "cpu"})()})()
        taught = 0

        def learn(self, x, y, **kwargs):  # Intention (2026-10-09, fix 4.4): practice passes holdable
            Slow.taught += 1
            _time.sleep(0.02)

        def read(self, x):
            return torch.randn(x.shape[0], 4)
    began = _time.monotonic()
    said = kept.practice(Slow(), seconds=0.05, batch=8)
    assert _time.monotonic() - began < 1.0 and Slow.taught < 50, "stopped inside the first round, not after 50 batches"
    assert said["rounds"] == 1
