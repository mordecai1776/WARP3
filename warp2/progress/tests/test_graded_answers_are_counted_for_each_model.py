# WARP3/warp2/progress/tests/test_graded_answers_are_counted_for_each_model.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/progress/tests/test_graded_answers_are_counted_for_each_model.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/progress/graded.py (by_model, whose, GradedByDay).
#  Description:
#    BUILD_LOG 2977: the graded answers by day are counted for each model apart, so the "Is it improving?" page can
#    draw one graph a model. An answer two models share counts for both; an answer that names nobody is its
#    kind's; the count for all of them together is unchanged.
#  User intention (Andrew, 2026-12-15 12:45): "the one graph I wanted you to split into several that showed how
#    each one was doing".
# ============================================================================
from __future__ import annotations

import json

from warp2.progress.graded import GradedByDay, both, by_day, by_model, whose


def _file(tmp_path):
    """Intention: four graded answers over two days - two by one model, one shared, one a judge's that names nobody."""
    rows = [{"e": "graded", "passed": True, "score": 1.0, "by": {"qwen": 1.0}, "kind": "note", "at": "2026-12-14T01:00:00"},
            {"e": "graded", "passed": False, "score": 0.0, "by": {"qwen": 0.0}, "kind": "note", "at": "2026-12-15T01:00:00"},
            {"e": "graded", "passed": True, "score": 0.5, "by": {"qwen": 1.0, "granite": 1.0}, "kind": "note", "at": "2026-12-15T02:00:00"},
            {"e": "graded", "passed": True, "score": 0.7, "kind": "judge:kg", "at": "2026-12-15T03:00:00"},
            {"e": "asked", "at": "2026-12-15T04:00:00"}]
    (tmp_path / "training").mkdir()
    path = tmp_path / "training" / "outputs.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return path


def test_whose_answer_a_row_is():
    """Intention: every name in `by`; with none, the first word of its kind in brackets."""
    assert whose({"by": {"a": 1.0, "b": 0.0}}) == ["a", "b"]
    assert whose({"kind": "judge:kg"}) == ["(judge)"] and whose({}) == ["(nobody named)"]


def test_each_model_has_its_own_days(tmp_path):
    """Intention: a model's days hold only its answers; a shared answer is in both; the judge's is its own."""
    got = by_model(_file(tmp_path))
    assert sorted(got) == ["(judge)", "granite", "qwen"]
    assert got["qwen"] == [{"day": "2026-12-14", "n": 1, "passed_share": 1.0, "mean_score": 1.0},
                           {"day": "2026-12-15", "n": 2, "passed_share": 0.5, "mean_score": 0.25}]
    assert got["granite"] == [{"day": "2026-12-15", "n": 1, "passed_share": 1.0, "mean_score": 0.5}]
    assert got["(judge)"][0]["n"] == 1


def test_the_reading_holds_both_the_whole_and_each_model(tmp_path):
    """Intention: the reading for all answers together is as before, with each model's beside it."""
    _file(tmp_path)
    read = GradedByDay(tmp_path).read()
    assert read["total"] == 4 and [d["n"] for d in read["days"]] == [1, 3]
    assert set(read["models"]) == {"(judge)", "granite", "qwen"}


def test_one_pass_gives_the_whole_and_each_model_busiest_first(tmp_path):
    """Intention (BUILD_LOG 2978): the file is read once for both counts, and the model that answered most is first."""
    path = _file(tmp_path)
    got = both(path)
    assert got["days"] == by_day(path) and got["models"] == by_model(path)
    assert list(got["models"]) == ["qwen", "(judge)", "granite"]
