# WARP2/warp2/train/tests/test_training_steps_past_are_named_apart.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_training_steps_past_are_named_apart.py
#  Used by   : RUN_TESTS.bat, the start-up tests, the hourly check's tiny runner.
#  Uses      : stdlib ast, pathlib.
#  Description:
#    Each error that TrainingRunner.run_training steps past is said by
#    noted() under a place name, and that name is what lands on the step's
#    journal entry. Two calls sharing one name made the record unable to say
#    which one failed (rounds of 2026-10-18 stepped past a ValueError that
#    was either the Eye's grow or centroid training). This checks every
#    noted() place in run_training is its own.
#  User intention (Andrew, defect rule 7): no silent degradation.
# ============================================================================
from __future__ import annotations

import ast
from pathlib import Path

RUNNER = Path(__file__).resolve().parents[1] / "runner.py"


def _places_in(function_name: str) -> list:
    """Intention: the literal place names given to noted() inside one method."""
    tree = ast.parse(RUNNER.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == function_name:
            return [call.args[0].value for call in ast.walk(node)
                    if isinstance(call, ast.Call) and getattr(call.func, "id", "") == "noted"
                    and call.args and isinstance(call.args[0], ast.Constant)]
    return []


def test_each_stepped_past_call_in_run_training_has_its_own_place():
    """Intention: fails on the old code (two calls, one name); passes when each is named apart."""
    places = _places_in("run_training")
    assert len(places) >= 2
    assert len(places) == len(set(places))
