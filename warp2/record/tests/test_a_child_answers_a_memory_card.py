# WARP2/warp2/record/tests/test_a_child_answers_a_memory_card.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_a_child_answers_a_memory_card.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/record/supervisor.py (Supervisor.run, _child),
#              warp2/record/child_card.py,
#              warp2/record/tests/test_supervisor.py (_supervisor).
#  Description:
#    A step running in a child process answers state/control/memory.child.request
#    with memory.child.json, as the runner answers memory.card.request.
#  User intention (Andrew, 2026-10-02): "Then do so" — find what fills the
#    memory. Muse-1028 (2026-11-01): the child side of the probe-shape test
#    stays open until a child writes a card.
# ============================================================================
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from warp2.record.supervisor import Supervisor
from warp2.record.tests.test_supervisor import _supervisor


def _wait_for_the_card(control: str, seconds: float):
    """Intention: a child step that runs until its own card is written (or time is up)."""
    card = Path(control) / "memory.child.json"
    end = time.time() + seconds
    while time.time() < end:
        if card.exists():
            return os.getpid()
        time.sleep(0.1)
    return -1


def test_a_child_writes_its_card_when_asked(tmp_path, monkeypatch):
    """Intention: the fix — before it, a request sat unanswered and no child card was ever written."""
    sup, deadlines, stop = _supervisor(tmp_path, monkeypatch, late=30, cancel_multiple=10)
    # Intention: spawn, the way Windows starts every child.
    sup = Supervisor(deadlines, stop, tmp_path / "diagnostics", start_method="spawn")
    control = tmp_path / "control"
    control.mkdir()
    (control / "memory.child.request").write_bytes(b"")
    got = sup.run("asks_memory", _wait_for_the_card, args=(str(control), 40.0), isolate=True)
    assert got["outcome"] == "ok", got
    child = got["value"]
    assert child > 0 and child != os.getpid()
    said = json.loads((control / "memory.child.json").read_text(encoding="utf-8"))
    assert said.get("pid") == child
    assert not (control / "memory.child.request").exists()


def test_no_request_no_card(tmp_path):
    """Intention: costs nothing until asked — no request, no card."""
    from warp2.record.child_card import ChildCard
    control = tmp_path / "control"
    control.mkdir()
    assert ChildCard(control).look() is False
    assert not (control / "memory.child.json").exists()
