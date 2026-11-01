# WARP2/projects/image_video_to_blender/tests/test_batch_pace.py
#
# ============================================================================
#  Pathway   : WARP2/projects/image_video_to_blender/tests/test_batch_pace.py
#  Used by   : pytest.
#  Uses      : projects/image_video_to_blender/batch_pace.py,
#              projects/image_video_to_blender/bounded_run.py,
#              projects/image_video_to_blender/random_training.py.
#  Description:
#    The Blender batch grows smoothly and shrinks after a time-out; Blender's
#    wait is learned (RFC 6298) and doubles after time-outs; a run past its
#    time is ended with everything it started, and the call returns.
#  User intention (Andrew): no fixed limits — learned ones that grow when
#    things fail; found 2026-10-09: one Blender render held the warp ~10 hours.
# ============================================================================
from __future__ import annotations

import json
import sys
import time

import pytest

from projects.image_video_to_blender.batch_pace import FIRST_BATCH, BatchPace
from projects.image_video_to_blender.bounded_run import run_bounded


def _log(path, *rows):
    with path.open("a", encoding="utf-8") as out:
        for row in rows:
            out.write(json.dumps({"project": "p", **row}) + "\n")


def test_a_long_gap_never_asks_for_thousands_of_scenes(tmp_path):
    log = tmp_path / "log.jsonl"
    pace = BatchPace(log, "p")
    assert pace.size(36000.0) == FIRST_BATCH
    _log(log, {"rendered": 4, "of": 4, "seconds_each": 1.3, "render_each": 1.0})
    assert pace.size(36000.0) == 8          # ten hours earned, still only double


def test_a_time_out_halves_the_next_batch_and_doubles_the_wait(tmp_path):
    log = tmp_path / "log.jsonl"
    pace = BatchPace(log, "p")
    _log(log, {"rendered": 8, "of": 8, "seconds_each": 2.0, "render_each": 2.0})
    first = pace.wait(8, unmeasured=60.0)
    assert first == pytest.approx(8 * (2.0 + 4 * 1.0))
    _log(log, {"rendered": 0, "of": 16, "timed_out": True})
    assert pace.size(1000.0) == 8
    assert pace.wait(8, unmeasured=60.0) == pytest.approx(2 * first)
    _log(log, {"rendered": 8, "of": 8, "seconds_each": 2.0, "render_each": 2.0})
    assert pace.timeouts_in_a_row() == 0


def test_nothing_measured_uses_the_callers_learned_wait(tmp_path):
    assert BatchPace(tmp_path / "none.jsonl", "p").wait(4, unmeasured=45.0) == 45.0


@pytest.mark.skipif(sys.platform == "win32", reason="the tree here is made with a POSIX shell")
def test_a_run_past_its_time_ends_with_everything_it_started():
    began = time.monotonic()
    said, timed_out = run_bounded(["sh", "-c", "sleep 30 & echo started; sleep 30"], 1.0)
    assert timed_out and "started" in said
    assert time.monotonic() - began < 15


def test_a_run_inside_its_time_says_what_it_said():
    said, timed_out = run_bounded([sys.executable, "-c", "print('drawn')"], 30.0)
    assert not timed_out and "drawn" in said


def test_a_turn_that_ran_out_of_time_is_written_down(tmp_path, monkeypatch):
    from projects.image_video_to_blender import random_training as rt
    monkeypatch.setattr(rt.BlenderTrainingBridge, "render_scenes",
                        lambda self, scenes, seconds: {"rendered": [], "why": "late", "timed_out": True})
    training = rt.RandomTraining(tmp_path)
    said = training.turn(seconds=10.0, wait=5.0, seed=1)
    assert said["timed_out"]
    rows = [json.loads(l) for l in training.log.read_text().splitlines()]
    assert rows[-1]["timed_out"] and rows[-1]["of"] == FIRST_BATCH
