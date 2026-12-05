# WARP3/projects/behemoth_eye/eye/tests/test_kg_block_examples_are_held_back_too.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_kg_block_examples_are_held_back_too.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/kg_hold.py (KgHold) with a small stand-in part; eye/warp_eye.py read as text (ast) - no torch.
#  Description:
#    The blocks a training turn pulls from the KG (WarpEye.sync_from_kg_blocks) were kept straight into the
#    part's set, never counted and never held back, so 16 of 20 block parts had nothing to be measured on
#    (train_eye 2026-12-04 17:34 UTC: watched 0, gate "unmeasured"). Now every fifth KG example of a part is held
#    back for each of its classes, an example held once stays held, and the sync asks before it keeps.
#    BUILD_LOG 2633.
#  User intention (Andrew, 2026-11-01): the held-back pieces, never trained on, are how training is judged.
# ============================================================================
from __future__ import annotations

import ast
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]


class _Eye:
    """Intention: stands in for the Eye - records what is held."""

    def __init__(self) -> None:
        self.held = []

    def hold(self, name, piece, is_it) -> None:
        """Intention: the held piece, its concept and its verdict, written down."""
        self.held.append((name, piece, is_it))


class _Warp:
    """Intention: stands in for WarpEye - its parts record and its door."""

    def __init__(self) -> None:
        self.parts = {"blocks: text": {"classes": ["right", "wrong"], "kind": "vector"}}

    def piece(self, tags, modality):
        """Intention: the piece is the tags and their form, so the test can see what was held."""
        return (modality, tuple(sorted(tags)))


class _Part:
    """Intention: stands in for EyePart - its count lives in the warp's record, as the real one's does."""

    def __init__(self, warp) -> None:
        self.warp, self.name, self.classes, self.eye = warp, "blocks: text", ["right", "wrong"], _Eye()

    @property
    def seen(self) -> int:
        """Intention: the part's count, as EyePart.seen."""
        return int(self.warp.parts[self.name].get("seen", 0))

    @seen.setter
    def seen(self, value) -> None:
        """Intention: the count kept with the part's record."""
        self.warp.parts[self.name]["seen"] = int(value)

    def concept(self, label) -> str:
        """Intention: as EyePart.concept."""
        return f"{self.name}: {label}"


def test_every_fifth_kg_example_is_held_for_each_class_and_stays_held():
    from projects.behemoth_eye.eye.kg_hold import KgHold
    warp = _Warp()
    part = _Part(warp)
    holder = KgHold(5, "web", 32)
    said = [holder.held_back(part, {f"w{i}": 1.0}, "right", f"k{i}") for i in range(10)]
    assert said == [False, False, False, False, True] * 2
    assert warp.parts["blocks: text"]["seen"] == 10
    assert [(n, v) for n, _, v in part.eye.held] == [("blocks: text: right", True), ("blocks: text: wrong", False)] * 2
    # The same example pulled again stays held and is not counted again.
    assert holder.held_back(part, {"w4": 1.0}, "right", "k4") is True
    assert warp.parts["blocks: text"]["seen"] == 10
    assert len(part.eye.held) == 4


def test_the_sync_asks_the_hold_before_it_keeps():
    tree = ast.parse((HERE / "warp_eye.py").read_text(encoding="utf-8"))
    sync = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "sync_from_kg_blocks")
    calls = [n for n in ast.walk(sync) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)]
    asked = [c.lineno for c in calls if c.func.attr == "held_back"]
    kept = [c.lineno for c in calls if c.func.attr == "keep"]
    assert asked, "sync_from_kg_blocks keeps KG examples without the hold rule"
    assert kept and min(asked) < min(kept)
