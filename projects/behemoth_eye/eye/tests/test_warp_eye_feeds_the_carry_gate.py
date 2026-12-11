# WARP3/projects/behemoth_eye/eye/tests/test_warp_eye_feeds_the_carry_gate.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_warp_eye_feeds_the_carry_gate.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/warp_eye.py (read as text; no torch needed).
#  Description:
#    The picture round hands each kept practice row its carry context, and
#    master practice is given the Eye's carry gate (BUILD_LOG 2841). The
#    2846 remake of warp_eye.py lost both; 2850 put them back. This test
#    keeps them from being lost again.
#  User intention (Andrew, 2026-12-09 16:04): "ok lets also build a system to
#    learn what it needs to carry to the master network"; 16:09 "go ahead".
# ============================================================================
from __future__ import annotations

import ast
from pathlib import Path

WARP_EYE = Path(__file__).resolve().parents[1] / "warp_eye.py"


def _keywords_of(tree, method: str) -> list:
    """Intention: the keyword names passed in every call to self.master_practice.<method>."""
    found = []
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == method
                and isinstance(node.func.value, ast.Attribute) and node.func.value.attr == "master_practice"):
            found.append([k.arg for k in node.keywords])
    return found


# Intention: practice rows keep their carry context.
def test_practice_rows_keep_their_carry_context():
    tree = ast.parse(WARP_EYE.read_text(encoding="utf-8"))
    calls = _keywords_of(tree, "add")
    assert calls and all("carry_context" in k for k in calls)


# Intention: master practice is given the carry gate.
def test_master_practice_is_given_the_carry_gate():
    tree = ast.parse(WARP_EYE.read_text(encoding="utf-8"))
    calls = _keywords_of(tree, "practice")
    assert calls and all("carry_gate" in k for k in calls)
