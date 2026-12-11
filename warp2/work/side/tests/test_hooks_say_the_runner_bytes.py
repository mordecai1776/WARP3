# WARP3/warp2/work/side/tests/test_hooks_say_the_runner_bytes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_hooks_say_the_runner_bytes.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/work/side/turns.py (SideTurns._run), warp2/work/side/eye_debt.py (put_down, take_back),
#              warp2/room/inline.py (_own, stood in), warp2/work/cadence.py (Cadence).
#  Description:
#    (BUILD_LOG 2861; Codex 852 via Muse 3484) The runner's bytes are said on each side of a child step's put-down
#    (before_child, on its line) and take-back (after_child, kept in state/work/take_back.json), so a filing can tell
#    those hooks apart from the spawn/watch interval the supervisor brackets. Fails on the old eye_debt.py and
#    turns.py (no runner sizes on the put-down; no take-back kept).
#  User intention (Andrew, 2026-11-08 15:39): "We can't have the program taking up the entire RAM of the device."
# ============================================================================
"""Each child hook says the runner's bytes on each side of it."""
from __future__ import annotations

import json
from types import SimpleNamespace

import warp2.room.inline as inline
from warp2.work.cadence import Cadence
from warp2.work.side.turns import SideTurns

MB = 2**20


class _Costs:
    """Intention: every step costs 10 s, measured."""

    # Intention: the made-up stand-in's cost, giving the code under test only what this test needs.
    def cost(self, verb):
        return {"basis": "measured", "seconds": 10.0}


class _Pathway:
    """Intention: keeps what each act was handed; the runner grows by 100 MB while the child is watched."""

    # Intention: keeps what this made-up stand-in is given, for the test to read back.
    def __init__(self, sizes):
        self.calls, self.sizes = [], sizes

    # Intention: the made-up stand-in's act, giving the code under test only what this test needs.
    def act(self, verb, body, **kw):
        self.calls.append((verb, kw))
        self.sizes["now"] += 100 * MB
        return {"outcome": "ok", "seconds": 1.0, "value": {"x": 1}, "entry": {"outcome": "ok"}}


class _Child:
    """Intention: a child step whose put-down lets 1,000 MB go and whose take-back takes 50 MB."""
    verb, target, produced = "teach_eye_what_was_made", "eye", ()
    opens_its_turn = True

    # Intention: keeps what this made-up stand-in is given, for the test to read back.
    def __init__(self, sizes):
        self.sizes = sizes

    # Intention: the made-up stand-in's child, giving the code under test only what this test needs.
    def child(self):
        return lambda: None

    # Intention: the made-up stand-in's before child, giving the code under test only what this test needs.
    def before_child(self):
        self.sizes["now"] -= 1000 * MB

    # Intention: the made-up stand-in's after child, giving the code under test only what this test needs.
    def after_child(self, value):
        self.sizes["now"] += 50 * MB


def _turns(pathway, state):
    """Intention: a SideTurns with only what _run needs."""
    turns = SideTurns.__new__(SideTurns)
    turns.loop = SimpleNamespace(pathway=pathway)
    turns.shared = SimpleNamespace(state=state)
    turns.score, turns.turns_given = 1, 0
    turns.book = SimpleNamespace(ran=lambda verb: None)
    turns._learn_from = lambda step, got, spent: None
    return turns


# Intention: the made-up stand-in's run, giving the code under test only what this test needs.
def _run(monkeypatch, tmp_path):
    sizes = {"now": 4000 * MB}
    monkeypatch.setattr(inline, "_own", lambda: sizes["now"])
    pathway = _Pathway(sizes)
    turns = _turns(pathway, tmp_path)
    done = turns._run(_Child(sizes), Cadence(deadlines=_Costs(), share=0.05), "1")
    return pathway, done


def test_the_put_down_says_the_runner_bytes_on_each_side(monkeypatch, tmp_path):
    """Intention: the put-down's own drop (4,000 to 3,000 MB) is on the line, apart from the watched interval."""
    pathway, _ = _run(monkeypatch, tmp_path)
    said = pathway.calls[0][1]["put_down"]
    assert said["runner_before_mb"] == 4000 and said["runner_after_mb"] == 3000


def test_the_take_back_is_kept_with_the_runner_bytes(monkeypatch, tmp_path):
    """Intention: the take-back (3,100 to 3,150 MB) is kept on disk and on the turn's answer."""
    _, done = _run(monkeypatch, tmp_path)
    kept = json.loads((tmp_path / "work" / "take_back.json").read_text(encoding="utf-8"))
    back = kept["teach_eye_what_was_made"]
    assert back["runner_before_mb"] == 3100 and back["runner_after_mb"] == 3150 and back["at"]
    assert done["take_back"]["runner_after_mb"] == 3150


def test_an_unread_size_is_none_never_nought(monkeypatch, tmp_path):
    """Intention: a size that cannot be read is said as None."""
    monkeypatch.setattr(inline, "_own", lambda: 0)
    pathway = _Pathway({"now": 0})
    turns = _turns(pathway, tmp_path)
    child = _Child({"now": 0})
    turns._run(child, Cadence(deadlines=_Costs(), share=0.05), "1")
    assert pathway.calls[0][1]["put_down"]["runner_before_mb"] is None
