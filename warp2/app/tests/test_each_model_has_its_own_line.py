# WARP3/warp2/app/tests/test_each_model_has_its_own_line.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/app/tests/test_each_model_has_its_own_line.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/app/parts/model_rows.py (model_rows and its three readers), warp2/progress/steps.py
#              (StepProgress - a step's level). The page itself is drawn in test_the_improving_page.py.
#  Description:
#    BUILD_LOG 2976: on the "Is it improving?" page every model has its own line - the Eye's master and pairs, each
#    of its lesson kinds, each action model, each trained skill model - and the "Graded answers passed" card and
#    its chart by day are gone. A step that teaches no model has no line; a model nobody measured shows "—".
#  User intention (Andrew, 2026-12-15 12:25): "on the gui the did it improve tab lets have it seprate out all the
#    modles and get rid of the passed boundry one".
# ============================================================================
from __future__ import annotations

import json

from warp2.app.parts.model_rows import HEADERS, action_models, model_rows, skill_models, step_models

PROGRESS = {
    "steps": {"steps": [
        {"step": "learn_sounds", "measured": 4, "mean": 0.02, "level": 0.25, "seconds": 500.0},
        {"step": "train_pairs", "measured": 2, "mean": -0.01, "level": None, "seconds": 300.0},
        {"step": "train_eye", "measured": 0, "mean": None, "level": None, "seconds": None},
        {"step": "assemble_webs", "measured": 5, "mean": 0.0, "level": None, "seconds": 6000.0}]},
    "decisions": {"points": [{"point": "gate_accepts", "asked": 9, "settled": 6, "model_right": 0.5,
                              "rule_right": 0.25, "last_at": "2026-12-15T10:00:00"}]},
    "training": {"rounds": [{"skill": "a", "score": 0.4, "promoted": False, "at": "2026-10-01T00:00:00"},
                            {"skill": "b", "score": None, "promoted": False, "at": "2026-10-02T00:00:00"},
                            {"skill": "a", "score": 0.6, "promoted": True, "at": "2026-10-03T00:00:00"}]},
}


def test_every_kind_of_model_is_there_once_and_a_step_that_teaches_none_is_not():
    """Intention: master, pairs, lesson kind, action model and both skills each have one row; a step that only
    keeps the warp (assemble_webs) has none."""
    rows, _ = model_rows(PROGRESS)
    assert [r[0] for r in rows] == ["train_eye", "train_pairs", "learn_sounds", "gate_accepts", "a", "b"]
    assert [r[1] for r in rows] == ["the Eye's master", "the Eye's pairs", "an Eye lesson kind", "an action model",
                                    "a trained skill model", "a trained skill model"]
    assert all(len(r) == len(HEADERS) for r in rows)


def test_each_row_says_where_the_model_stands_and_which_way_it_went():
    """Intention: a lesson kind shows its level and its mean progress; an action model its lead on its rule; a
    skill its newest rate against its first; what nobody measured is a dash and has no colour."""
    from warp2.app import theme
    rows, colours = model_rows(PROGRESS)
    by = {r[0]: r for r in rows}
    assert by["learn_sounds"][3] == "25%" and by["learn_sounds"][4] == "0.020" and colours[(2, 4)] == theme.GOOD
    assert by["train_pairs"][3] == "—" and colours[(1, 4)] == theme.BAD
    assert by["train_eye"][3:5] == ["—", "—"] and (0, 4) not in colours
    assert by["gate_accepts"][3] == "50%" and by["gate_accepts"][4] == "+25% on its rule" and colours[(3, 4)] == theme.GOOD
    assert by["a"][3] == "60%" and by["a"][4] == "+20% since its first round" and "1 promoted" in by["a"][5]
    assert by["b"][3:5] == ["—", "—"] and (5, 4) not in colours
    assert step_models({}) == [] and action_models({}) == [] and skill_models({}) == []


def test_a_steps_level_is_read_with_its_progress(tmp_path):
    """Intention: the step reader hands on the level a step says of itself, and None where it says none."""
    from warp2.progress.steps import StepProgress
    (tmp_path / "work").mkdir()
    (tmp_path / "work" / "side_progress.json").write_text(json.dumps({
        "learn_sounds": {"level": 0.25, "score": 0.1, "observations": {"count": 2, "mean": 0.1, "variance": 0.0}},
        "train_pairs": {"level": None, "score": 0.0, "observations": {"count": 1, "mean": 0.0, "variance": 0.0}}}))
    got = {s["step"]: s["level"] for s in StepProgress(tmp_path).read()["steps"]}
    assert got == {"learn_sounds": 0.25, "train_pairs": None}
