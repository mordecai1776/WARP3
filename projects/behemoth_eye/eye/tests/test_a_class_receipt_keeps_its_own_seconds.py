# WARP3/projects/behemoth_eye/eye/tests/test_a_class_receipt_keeps_its_own_seconds.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_class_receipt_keeps_its_own_seconds.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/warp_eye.py read as text (ast) - no torch needed.
#  Description:
#    Codex 784 (carried by Muse 3102): a class entry on the train_eye receipt said seconds_used, which counts
#    from part_began - the part's seconds so far, all its classes - next to phase totals that cover only that
#    class's train_set. A class showing seconds_used 158.5 beside 0.2 s of phases read as 158 s of unseen work.
#    Each class entry now also says class_seconds, counted from class_began; seconds_used stays as it was for
#    whatever reads it. BUILD_LOG 2631.
#  User intention (Andrew, 2026-10-02): "long waits for a possible failure are not acceptable".
# ============================================================================
from __future__ import annotations

import ast
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]


def _train_pending() -> ast.FunctionDef:
    """Intention: WarpEye.train_pending's body (_train_pending since BUILD_LOG 2709), read from its file."""
    for node in ast.walk(ast.parse((HERE / "warp_eye.py").read_text(encoding="utf-8"))):
        if isinstance(node, ast.ClassDef) and node.name == "WarpEye":
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == "_train_pending":  # BUILD_LOG 2709: the body, inside train_pending's SidesOnce
                    return item
    raise AssertionError("WarpEye.train_pending not found")


def _class_entries() -> list[ast.Dict]:
    """Intention: the receipt entries written per class (the ones that say where the class's time went)."""
    return [n for n in ast.walk(_train_pending()) if isinstance(n, ast.Dict)
            and any(isinstance(k, ast.Constant) and k.value == "where_the_time_went" for k in n.keys)]


def _field(entry: ast.Dict, name: str) -> str | None:
    """Intention: the source of one field's value in an entry, or None when it is absent."""
    for key, value in zip(entry.keys, entry.values):
        if isinstance(key, ast.Constant) and key.value == name:
            return ast.unparse(value)
    return None


def test_every_class_entry_says_its_own_seconds_from_class_began():
    """Intention: both the taught and the out-of-time class entries count class_seconds from class_began."""
    entries = _class_entries()
    assert len(entries) == 2
    for entry in entries:
        said = _field(entry, "class_seconds")
        assert said is not None and "class_began" in said and "part_began" not in said


def test_the_old_part_seconds_field_is_kept_as_it_was():
    """Intention: seconds_used still counts from part_began, so nothing reading it today changes."""
    for entry in _class_entries():
        assert "part_began" in (_field(entry, "seconds_used") or "")
