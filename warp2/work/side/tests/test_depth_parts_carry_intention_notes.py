# WARP3/warp2/work/side/tests/test_depth_parts_carry_intention_notes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_depth_parts_carry_intention_notes.py
#  Used by   : CHECK_FIXES.bat; run_tests.py (full run).
#  Uses      : warp2/ask/depth_frames.py, warp2/work/side/depth_lessons.py
#              (read as text, never run); (stdlib) ast, pathlib.
#  Description:
#    Every class and function in the two depth files says what it is for.
#    The warp's own source check flagged four parts without a note
#    (HypersimFrames._read/_write, DepthLessonsStep._progress_file/_progress).
#  User intention (Andrew, standing rule): "an intention note on every part".
#    BUILD_LOG 663.
# ============================================================================
"""Every part of the depth files carries an intention note."""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
FILES = ("warp2/ask/depth_frames.py", "warp2/work/side/depth_lessons.py")


def _unnoted(relative: str) -> list:
    """Intention: the names of the parts in one file whose docstring does not begin with an intention note."""
    tree = ast.parse((ROOT / relative).read_text(encoding="utf-8"))
    missing = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            note = ast.get_docstring(node) or ""
            if "Intention:" not in note:
                missing.append(f"{relative}:{node.name}")
    return missing


def test_every_depth_part_says_what_it_is_for():
    """Intention: no class or function in the depth files is left without an intention note."""
    missing = [name for relative in FILES for name in _unnoted(relative)]
    assert missing == [], missing
