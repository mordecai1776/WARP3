# WARP3/projects/behemoth_eye/eye/tests/test_the_held_tally_shows_both_writes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_held_tally_shows_both_writes.py
#  Used by   : run_tests.py, CHECK_FIXES.bat.
#  Uses      : eye/held_tally.py, eye/kg_hold.py; numpy.
#  Description:
#    The tally written at each Eye save shows the two hold writes: parts.json's counters agree with its keys (check
#    1), a piece held twice is seen as a repeat (2a), and a rise in kg_held with no new piece is caught (2b). The old
#    code wrote no tally at all.
#  User intention (Andrew, 2026-11-01): held-back pieces judge training; nothing is thrown away.
# ============================================================================
"""The held tally sees both hold writes."""
from __future__ import annotations

import json
from collections import deque
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from projects.behemoth_eye.eye.held_tally import REPEAT_RULE, HeldTally
from projects.behemoth_eye.eye.kg_hold import KgHold


def _piece(v: float):
    """Intention: a small stand-in held piece."""
    return SimpleNamespace(modality="web", data=np.full(4, v, dtype=np.float32))


class _Eye:
    """Intention: just the held set and the name lookup the tally reads."""

    def __init__(self) -> None:
        self.held = {}

    def named(self, name):
        return name

    def hold(self, name, taken, is_it):
        self.held.setdefault(name, deque(maxlen=32)).append((taken, bool(is_it)))


def _part(eye, parts, name="blocks: text"):
    """Intention: a part as KgHold sees it."""
    parts.setdefault(name, {"classes": ["right", "wrong"]})
    warp = SimpleNamespace(parts=parts, piece=lambda tags, modality: _piece(float(len(tags))))
    return SimpleNamespace(name=name, warp=warp, eye=eye, seen=0, classes=["right", "wrong"],
                           concept=lambda c: f"{name}: {c}")


def test_a_true_run_passes_check_1_and_2b(tmp_path: Path):
    eye, parts = _Eye(), {}
    part = _part(eye, parts)
    hold = KgHold(5, "web", 32)
    tally = HeldTally(tmp_path)
    tally.write(eye, parts)
    for i in range(10):
        hold.held_back(part, "x" * (i + 1), "right", f"k{i}")
    t = tally.write(eye, parts)["parts"]["blocks: text"]
    assert t["check_1"] and t["kg_counted"] == 10 and t["kg_held"] == 2
    row = t["concepts"]["blocks: text: right"]
    assert row["pieces"] == 2 and row["repeats"] == 0
    assert t["concepts"]["blocks: text: wrong"]["pieces"] == 2
    saved = json.loads((tmp_path / "held_tally.json").read_text())
    assert saved["rule"] == REPEAT_RULE
    assert len((tmp_path / "held_tally.jsonl").read_text().splitlines()) == 2


def test_a_piece_held_twice_is_a_repeat_and_kept(tmp_path: Path):
    eye, parts = _Eye(), {"blocks: math": {"classes": ["right"], "kg_counted": 10, "kg_held": 2,
                                          "kg_kept_keys": list("abcdefgh")}}
    eye.hold("blocks: math: right", _piece(1.0), True)
    eye.hold("blocks: math: right", _piece(1.0), True)
    row = HeldTally(tmp_path).write(eye, parts)["parts"]["blocks: math"]["concepts"]["blocks: math: right"]
    assert row["pieces"] == 2 and row["distinct"] == 1 and row["repeats"] == 1
    assert len(eye.held["blocks: math: right"]) == 2


def test_keys_saved_with_no_new_piece_fail_2b(tmp_path: Path):
    eye, parts = _Eye(), {"blocks: chat": {"classes": ["right"], "kg_counted": 5, "kg_held": 1,
                                          "kg_kept_keys": list("abcd")}}
    eye.hold("blocks: chat: right", _piece(1.0), True)
    tally = HeldTally(tmp_path)
    tally.write(eye, parts)
    parts["blocks: chat"].update(kg_counted=10, kg_held=2, kg_kept_keys=list("abcdefgh"))
    row = tally.write(eye, parts)["parts"]["blocks: chat"]["concepts"]["blocks: chat: right"]
    assert row["added"] == 0 and row["check_2b"] is False


def test_the_save_writes_the_tally():
    text = (Path(__file__).resolve().parents[1] / "warp_eye.py").read_text(encoding="utf-8")
    assert "HeldTally(self.home, HELD_PIECES).write_safely(self.eye, self.parts)" in text
