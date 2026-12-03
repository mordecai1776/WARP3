# WARP3/warp2/work/side/tests/test_a_round_takes_what_was_asked_between_its_steps.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_round_takes_what_was_asked_between_its_steps.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/loop.py (Loop, take_what_was_asked), warp2/work/side/{turns,step}.py,
#              warp2/work/cadence.py, warp2/research/carried.py (through the real taking step).
#  Description:
#    A general training round takes what a person asked for after each of
#    its steps - so research put in the inbox while the round runs is in the
#    KG before the round ends, and each take is its own attempt through the
#    one door. The web lane takes none between its steps.
#  User intention (Andrew, 2026-11-13 17:27): "ok make sure it all goes in the
#    kg and keep going". BUILD_LOG 1614c: one round ran from 17:01 past 18:20
#    while the day's research waited in the inbox.
# ============================================================================
from __future__ import annotations

import json
from types import SimpleNamespace

from warp2.work.cadence import Cadence
from warp2.work.loop import Loop
from warp2.work.side import turns as turns_mod
from warp2.work.side.step import Step
from warp2.work.side.turns import SideTurns


class _First(Step):
    """Intention: a stand-in step that only says it ran."""
    verb, target, produced = "side_first", "practice:first", ("practice:first",)

    def body(self) -> dict:
        """Intention: say it ran."""
        return {"ran": self.verb}


class _Second(_First):
    """Intention: a second stand-in, so the round has a between."""
    verb, target, produced = "side_second", "practice:second", ("practice:second",)


def _tree(tmp_path):
    """Intention: the smallest tree a Loop will run on."""
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text("# Intention: a file.\nX = 1\n", encoding="utf-8")
    return root


def _cadence():
    """Intention: every step due, so the round takes both."""
    cadence = Cadence(share=1.0)
    cadence.due = lambda verb: True
    return cadence


def test_a_round_takes_what_was_asked_after_each_step(tmp_path, monkeypatch):
    """Intention: two steps ran, and what was asked for was taken after each - each take its own attempt."""
    monkeypatch.setattr(turns_mod, "ORDER", (_First, _Second))
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="asked_between")
    try:
        took = []
        machine.taking = SimpleNamespace(take=lambda: took.append(1) or {"took": 0, "became": []})
        ran = SideTurns(machine, score=200).take_round(_cadence(), occurrence="r")
        assert [done["verb"] for done in ran] == ["side_first", "side_second"], ran
        assert len(took) == len(ran)
    finally:
        machine.close()


def test_research_put_in_while_a_round_runs_is_carried_before_it_ends(tmp_path, monkeypatch):
    """Intention: the real taking step carries a packet put in the research inbox by the round's first step."""
    state = tmp_path / "state"
    packet = {"from": "a test", "findings": [{
        "question": "is a packet put in mid-round carried before the round ends",
        "summary": "a finding written while the round was running",
        "sources": [{"url": "https://example.org/round", "title": "a round", "source_type": "web"}]}]}

    class _Writes(_First):
        """Intention: the round's first step puts a research packet in the inbox, as a person would."""
        def body(self) -> dict:
            inbox = state / "research_inbox"
            inbox.mkdir(parents=True, exist_ok=True)
            (inbox / "mid-round.json").write_text(json.dumps(packet), encoding="utf-8")
            return {"ran": self.verb}

    monkeypatch.setattr(turns_mod, "ORDER", (_Writes, _Second))
    machine = Loop(_tree(tmp_path), state, run_id="carried_between")
    try:
        SideTurns(machine, score=200).take_round(_cadence(), occurrence="r")
        assert (state / "research_inbox" / "mid-round.carried").exists()
    finally:
        machine.close()


def test_the_web_lane_takes_nothing_between_its_steps(tmp_path, monkeypatch):
    """Intention: what was asked for is the card lane's to take; the web lane's round only runs its steps."""
    monkeypatch.setattr(turns_mod, "ORDER", (_First, _Second))
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="web_between")
    try:
        took = []
        machine.taking = SimpleNamespace(take=lambda: took.append(1) or {})
        turns = SideTurns(machine, score=200)
        real = machine.lane
        machine.lane = SimpleNamespace(web=True, card=False, takes_step=lambda verb: True)
        try:
            turns.take_round(_cadence(), occurrence="r")
        finally:
            machine.lane = real
        assert took == []
    finally:
        machine.close()
