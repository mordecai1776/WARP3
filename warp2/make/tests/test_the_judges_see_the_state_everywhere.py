# WARP3/warp2/make/tests/test_the_judges_see_the_state_everywhere.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/make/tests/test_the_judges_see_the_state_everywhere.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : warp2/make/{agent_review,final_eval,practice}.py.
#  Description:
#    BUILD_LOG 1713: the judges are given the warp's state wherever the make
#    side asks them (the agents' review, the whole-file evaluation, practice),
#    as staging already did - so each judge's sight (BUILD_LOG 1708) and the
#    Eye's own vote count there too. Without the state the judges cannot see
#    either. Each test records what the judges were given.
#  User intention (Andrew, 2026-10-16): "temperatures, not solid bars" - a
#    judge counts as far as it can tell true from false, everywhere it judges.
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

import warp2.make.agent_review as agent_review
import warp2.make.final_eval as final_eval
import warp2.make.judges as judges
import warp2.make.practice as practice

STATE = "the-state-folder"


class Recorder:
    """Intention: stands in for the judges and keeps what each was built with."""

    built: list = []

    def __init__(self, fleet, ledger, state_dir=None) -> None:
        """Intention: keep the state these judges were given."""
        Recorder.built.append(state_dir)

    def judge(self, *args, **kwargs) -> dict:
        """Intention: a verdict no judge could give, so nothing else is touched."""
        return {"score": 0.5, "passed": False, "by": {}, "wrong_items": []}


class Ledger:
    """Intention: a ledger that only takes what it is given."""

    def add(self, *args) -> None:
        """Intention: nothing to keep in a test."""


def _ctx() -> SimpleNamespace:
    """Intention: the smallest context the make side passes around."""
    return SimpleNamespace(fleet=object(), ledger=Ledger(), state=STATE, item={}, sliced={},
                           known=lambda node: "")


def test_the_agents_review_gives_the_judges_the_state(monkeypatch) -> None:
    """Intention: the agents' work is judged by judges who see the state."""
    Recorder.built = []
    monkeypatch.setattr(agent_review, "Judges", Recorder)
    node = {"level": "part", "what": "a part", "data": {}}
    agent_review.reviewer(_ctx(), node, "research")(["a question"], "m1")
    assert Recorder.built == [STATE]


def test_the_whole_file_evaluation_gives_the_judges_the_state(monkeypatch) -> None:
    """Intention: the whole file is judged by judges who see the state."""
    Recorder.built = []
    monkeypatch.setattr(final_eval, "Judges", Recorder)
    job = SimpleNamespace(row={"target": "x.py", "kind": "build"}, nodes={})
    final_eval.before_writing(_ctx(), job, "x = 1\n")
    assert Recorder.built == [STATE]


def test_practice_gives_the_judges_the_state(monkeypatch) -> None:
    """Intention: a practice answer is judged by judges who see the state."""
    Recorder.built = []
    monkeypatch.setattr(judges, "Judges", Recorder)
    monkeypatch.setattr(practice, "_passed_at", lambda state_dir, level: [
        {"asked": "say it", "library_id": "k", "what": "a thing"}])
    monkeypatch.setattr(practice, "_weakest", lambda ledger, fleet, level: "m1")
    monkeypatch.setattr(practice, "Library", lambda state_dir: SimpleNamespace(get=lambda key: {"answer": "it"}))
    fleet = SimpleNamespace(ask=lambda model, asked: "it")
    practice.models(STATE, fleet, Ledger(), "part")
    assert Recorder.built == [STATE]
