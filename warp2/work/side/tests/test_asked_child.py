# WARP3/warp2/work/side/tests/test_asked_child.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_asked_child.py
#  Used by   : pytest.
#  Uses      : warp2/work/side/asked_child.py, warp2/work/side/asked.py,
#              warp2/work/side/turns.py, warp2/record/supervisor.py.
#  Description:
#    The asked picture's body crosses into a spawned child (as on Windows) and
#    comes back; what the child noted reaches the runner's mistakes; the turn
#    runs a step with a child body isolated, letting go before and taking back
#    after; a step without one still runs here.
#  User intention (Andrew, 2026-10-08): "go on with 3".
# ============================================================================
from __future__ import annotations

import pickle
from types import SimpleNamespace

from warp2.record import deadline as deadline_mod
from warp2.record import stop as stop_mod
from warp2.record.deadline import Deadlines
from warp2.record.supervisor import Supervisor
from warp2.work.side.asked_child import AskedInChild, MistakeNotes, replay


def test_the_child_body_is_only_paths_and_pickles(tmp_path):
    """Intention: what Windows' spawn needs — the body sent whole."""
    body = AskedInChild(tmp_path, tmp_path / "state", "")
    again = pickle.loads(pickle.dumps(body))
    assert again.state == str(tmp_path / "state")


def test_the_body_runs_in_a_spawned_child_and_comes_back(tmp_path, monkeypatch):
    """Intention: with nothing asked, the child says so — through a real spawned process."""
    import multiprocessing
    if "spawn" not in multiprocessing.get_all_start_methods():
        return
    monkeypatch.setenv(stop_mod.RUNTIME_ENV, str(tmp_path / "runtime"))
    monkeypatch.setattr(deadline_mod, "UNMEASURED_SECONDS", 60)
    sup = Supervisor(Deadlines(tmp_path / "d.json"), stop_mod.Stop(mirror=tmp_path / "stop.flag"),
                     tmp_path / "diag", start_method="spawn")
    (tmp_path / "state").mkdir()
    got = sup.run("make_asked_image", AskedInChild(tmp_path, tmp_path / "state", ""), isolate=True)
    assert got["outcome"] == "ok", got
    assert got["value"]["why"] == "nothing asked for" and got["value"]["in_child"] is True


def test_what_the_child_noted_reaches_the_runners_mistakes():
    """Intention: the child keeps notes; the runner writes them into its own store."""
    notes = MistakeNotes()
    notes.note("subject:cat", "the reader said no")
    notes.note_accepted()
    written = []
    runner = SimpleNamespace(note=lambda t, s: written.append((t, s)), note_accepted=lambda: written.append("ok"))
    assert replay({"mistake_notes": notes.notes, "accepted_notes": notes.accepted}, runner) == 1
    assert written == [("subject:cat", "the reader said no"), "ok"]


class _Pathway:
    """Intention: catches how the turn asked the pathway to run the body."""

    def __init__(self) -> None:
        self.calls = []

    def act(self, verb, fn, **kw):
        self.calls.append((verb, fn, kw.get("isolate")))
        return {"outcome": "ok", "value": {"from": "child"}}


class _Step:
    """Intention: a step that hands back a child body, recording what the turn did around it."""

    verb, target, produced = "make_asked_image", "asked:images", ()

    def __init__(self, body) -> None:
        self.body, self.seen = body, []

    def child(self):
        return self.body

    def before_child(self):
        self.seen.append("before")

    def after_child(self, value):
        self.seen.append(("after", value))


def test_the_turn_runs_a_child_body_isolated_and_lets_go_around_it():
    """Intention: isolate=True with the child body; before, then after with the child's value."""
    from warp2.work.side.turns import SideTurns
    turns = SideTurns.__new__(SideTurns)
    turns.loop = SimpleNamespace(pathway=_Pathway())
    turns.score = 1
    turns.turns_given = 0
    turns.book = SimpleNamespace(ran=lambda verb: None)
    turns._learn_from = lambda step, done, spent: None
    cadence = SimpleNamespace(took_its_turn=lambda v: None, that_took=lambda v: 0.0)
    body = object()
    step = _Step(body)
    turns._run(step, cadence, "1")
    # Intention (BUILD_LOG 1499): the child body goes through inside its step's turn (warp2/work/side/clocked_child.py).
    assert turns.loop.pathway.calls[-1][1].body is body and turns.loop.pathway.calls[-1][2] is True
    assert turns.loop.pathway.calls[-1][1].seconds > 0
    assert step.seen == ["before", ("after", {"from": "child"})]
    plain = _Step(None)
    turns._run(plain, cadence, "2")
    assert turns.loop.pathway.calls[-1][1] is plain and turns.loop.pathway.calls[-1][2] is False
    assert plain.seen == []
