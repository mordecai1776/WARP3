# WARP3/projects/behemoth_eye/eye/tests/test_a_kept_training_says_why_it_was_kept.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_kept_training_says_why_it_was_kept.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/keep_if_better.py (said_why, share_noise); eye/eye.py and eye/warp_eye.py read as text (ast).
#  Description:
#    BUILD_LOG 2658. Codex 792 (carried by Muse 3137): a gate_accepts class went from .8125 to .78125 on 32
#    held-back pieces and was KEPT; the receipt said "kept" and the noise, but not the reason. Now every class
#    the gate judges says why in plain words (`held_out_why`), from the very numbers it compared: the two
#    shares, the rows, how far it fell, and the noise it was held to.
#  User intention (Andrew, 2026-11-01): "If there is no improvement from training there is a problem. It means we
#    need better training." The receipt exists so nothing rests on trust.
# ============================================================================
from __future__ import annotations

import ast
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE.parents[1]))

from behemoth_eye.eye.keep_if_better import said_why, share_noise  # noqa: E402


def test_codexs_kept_class_says_it_fell_inside_its_noise():
    """Intention: .8125 to .78125 on 32 rows - one piece of 32 - is inside the noise of about .07, and says so."""
    noise = share_noise(0.8125, 32)
    said = said_why("kept", 0.8125, 0.78125, noise, 32)
    assert said.startswith("kept: ") and "down 0.0312" in said and "(1 of 32 held-back pieces)" in said
    assert f"inside its noise {noise:.4f}" in said and 0.06 < noise < 0.08


def test_a_fall_past_the_noise_says_past_and_a_rise_says_it_did_not_fall():
    """Intention: a rolled-back class names the fall past its noise; a rise says it did not fall."""
    assert "past its noise" in said_why("rolled_back", 1.0, 0.0, share_noise(1.0, 1), 1)
    assert "did not fall" in said_why("kept", 0.5, 0.75, share_noise(0.5, 4), 4)


def test_no_reading_says_there_was_nothing_to_judge_by():
    """Intention: an unmeasured gate says why it could not judge."""
    assert "nothing to judge by" in said_why("unmeasured", None, None, None, 0)


def _dicts_with(path: Path, key: str) -> list:
    """Intention: every dict literal in a file that has `key`."""
    return [n for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))) if isinstance(n, ast.Dict)
            and any(isinstance(k, ast.Constant) and k.value == key for k in n.keys)]


def test_the_training_and_the_block_and_the_class_receipt_carry_the_reason():
    """Intention: train_set writes knowledge["held_out_why"]; block_set returns it; the class entry carries it."""
    eye_text = (HERE / "eye.py").read_text(encoding="utf-8")
    assert 'knowledge["held_out_why"] = said_why(' in eye_text
    blocks = [d for d in _dicts_with(HERE / "eye.py", "held_out_gate")
              if any(isinstance(k, ast.Constant) and k.value == "held_out_why" for k in d.keys)]
    assert blocks, "block_set's return says why"
    entries = [d for d in _dicts_with(HERE / "warp_eye.py", "where_the_time_went")
               if any(isinstance(k, ast.Constant) and k.value == "held_out_gate" for k in d.keys)]
    assert entries and all(any(isinstance(k, ast.Constant) and k.value == "held_out_why" for k in d.keys)
                           for d in entries)
