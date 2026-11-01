# WARP2/warp2/work/side/tests/test_shares_follow_measured_progress.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_shares_follow_measured_progress.py
#  Used by   : pytest.
#  Uses      : warp2/work/loop.py (Loop), warp2/work/side/{turns,step}.py,
#              warp2/work/cadence.py.
#  Description:
#    Fix 6.1 (check E4). A side step's share of the machine follows the
#    learning progress it was measured to make, worked out again every time
#    it is read. An "ok" with nothing measured is not progress, and a step
#    never measured keeps the ordinary share, so it is still tried.
#  User intention (Andrew, 2026-10-09):
#    "Lets make a plan to correct and improve everything" — fix plan 6.1:
#    "Shares worked out again every turn from measured learning progress,
#    not 'any ok = 1.0'." Smooth, weighted, measured (Graves et al. 2017).
# ============================================================================
from __future__ import annotations

import json

from warp2.work.cadence import Cadence
from warp2.work.loop import Loop
from warp2.work.side import turns as turns_mod
from warp2.work.side.step import Step
from warp2.work.side.turns import SideTurns


def _tree(tmp_path):
    """Intention: the smallest tree a Loop will run on."""
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text(
        "# Intention: hold the shrink guard.\ndef hold(n):\n    return max(1, n)\n",
        encoding="utf-8")
    return root


# Intention: a learning stand-in that only says it ran, so these tests are
# about the shares and not about any real training.
class _Learns(Step):
    verb, target, produced = "learns_a", "practice:a", ("practice:a",)
    learning = True

    def body(self) -> dict:
        """Intention: say it ran."""
        return {"ran": self.verb}


# Intention: a second learning stand-in, so shares can differ between two.
class _LearnsToo(_Learns):
    verb, target, produced = "learns_b", "practice:b", ("practice:b",)


# Intention: a stand-in that reads its own progress from what it returned,
# the hook a real step uses when its answer has its own words for progress.
class _Reports(_Learns):
    verb, target, produced = "learns_c", "practice:c", ("practice:c",)

    def progress(self, value):
        """Intention: the share of pieces newly right is this step's progress."""
        return float(value.get("newly_right", 0)) / float(value.get("pieces", 1))


def _turns(tmp_path, monkeypatch, order=(_Learns, _LearnsToo)):
    """Intention: a loop and its side turns with only the stand-ins hooked in."""
    monkeypatch.setattr(turns_mod, "ORDER", order)
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="progress")
    return machine, SideTurns(machine, score=200)


def _kept(side) -> dict:
    """Intention: the record of progress as it is on disk."""
    try:
        return json.loads(side._gain_path.read_text(encoding="utf-8"))
    except OSError:
        return {}


def test_an_ok_with_nothing_measured_is_not_progress(tmp_path, monkeypatch):
    """Intention (E4): "ok" was counted as a gain of 1.0, so steps that did
    nothing measurable took the biggest shares (wise men 0.749, Eye 0.025)."""
    machine, side = _turns(tmp_path, monkeypatch)
    try:
        step = side.steps[0]
        side._record_gain(step, {"outcome": "ok", "seconds": 1.0, "value": {"ran": step.verb}})
        assert step.verb not in _kept(side)
        assert side._observations.get(step.verb, {}).get("count", 0) == 0
    finally:
        machine.close()


def test_a_measured_gain_moves_the_score_and_never_past_it(tmp_path, monkeypatch):
    """Intention: the update's weights add to one. They added to 1.2, so every
    live score had climbed to the 2.0 cap whatever the step did."""
    machine, side = _turns(tmp_path, monkeypatch)
    try:
        step = side.steps[0]
        for _ in range(60):
            side._record_gain(step, {"outcome": "ok", "seconds": 2.0, "value": {"gain": 0.5}})
        score = _kept(side)[step.verb]["score"]
        assert 0.45 < score <= 0.5
    finally:
        machine.close()


def test_a_score_counts_by_how_much_it_changed(tmp_path, monkeypatch):
    """Intention: a score is a level, not progress. Progress is the rise from
    the step's last score (learning progress, Graves et al. 2017)."""
    machine, side = _turns(tmp_path, monkeypatch)
    try:
        step = side.steps[0]
        side._record_gain(step, {"outcome": "ok", "seconds": 1.0, "value": {"score": 0.4}})
        assert side._observations.get(step.verb, {}).get("count", 0) == 0
        side._record_gain(step, {"outcome": "ok", "seconds": 1.0, "value": {"score": 0.6}})
        obs = side._observations[step.verb]
        assert obs["count"] == 1 and abs(obs["mean"] - 0.2) < 1e-9
    finally:
        machine.close()


def test_the_level_is_kept_across_restarts(tmp_path, monkeypatch):
    """Intention: the last score is on disk, so the first turn after a
    restart is measured against it, not taken as a fresh start."""
    machine, side = _turns(tmp_path, monkeypatch)
    try:
        step = side.steps[0]
        side._record_gain(step, {"outcome": "ok", "seconds": 1.0, "value": {"score": 0.4}})
        again = SideTurns(machine, score=200)
        again._record_gain(again.steps[0], {"outcome": "ok", "seconds": 1.0, "value": {"score": 0.7}})
        assert abs(again._observations[step.verb]["mean"] - 0.3) < 1e-9
    finally:
        machine.close()


def test_a_failure_is_a_turn_with_no_progress(tmp_path, monkeypatch):
    """Intention: a failed turn spent its time and gained nothing; that is a
    real measure. A halt says nothing about the step and changes nothing."""
    machine, side = _turns(tmp_path, monkeypatch)
    try:
        step = side.steps[0]
        side._record_gain(step, {"outcome": "halted", "seconds": 0.0})
        assert side._observations.get(step.verb, {}).get("count", 0) == 0
        side._record_gain(step, {"outcome": "failed", "seconds": 3.0})
        obs = side._observations[step.verb]
        assert obs["count"] == 1 and obs["mean"] == 0.0
    finally:
        machine.close()


def test_a_step_can_say_what_its_own_progress_is(tmp_path, monkeypatch):
    """Intention: a step whose answer has its own words for progress reads
    them itself (`Step.progress`), so the turn book needs no list of words."""
    machine, side = _turns(tmp_path, monkeypatch, order=(_Reports,))
    try:
        step = side.steps[0]
        side._record_gain(step, {"outcome": "ok", "seconds": 1.0,
                                 "value": {"newly_right": 3, "pieces": 4}})
        assert abs(side._observations[step.verb]["mean"] - 0.75) < 1e-9
    finally:
        machine.close()


def test_shares_are_worked_out_again_every_time_they_are_read(tmp_path, monkeypatch):
    """Intention (E4): the shares were worked out once, at start-up, from the
    record as it was then; what was measured later never moved them."""
    machine, side = _turns(tmp_path, monkeypatch)
    try:
        cadence = Cadence(share=0.5, shares=side.shares(0.5))
        a, b = side.steps
        before = cadence.share_for(a.verb)
        side._record_gain(a, {"outcome": "ok", "seconds": 1.0, "value": {"gain": 0.9}})
        side._record_gain(b, {"outcome": "ok", "seconds": 1.0, "value": {"gain": 0.1}})
        assert cadence.share_for(a.verb) > before > cadence.share_for(b.verb)
    finally:
        machine.close()


def test_a_step_never_measured_keeps_the_ordinary_share(tmp_path, monkeypatch):
    """Intention: explore before exploit. A step with no measure yet gets the
    ordinary share, not the bottom one, so it is tried and measured."""
    machine, side = _turns(tmp_path, monkeypatch)
    try:
        cadence = Cadence(share=0.5, shares=side.shares(0.5))
        a, b = side.steps
        side._record_gain(a, {"outcome": "ok", "seconds": 1.0, "value": {"gain": 0.9}})
        assert abs(cadence.share_for(b.verb) - 0.5) < 1e-9
    finally:
        machine.close()


def test_a_step_measured_at_nothing_still_gets_a_little(tmp_path, monkeypatch):
    """Intention: every choice keeps a small turn (Exp3's exploration), one
    step's even part of the time, so a step that stalls can show it recovered."""
    machine, side = _turns(tmp_path, monkeypatch)
    try:
        cadence = Cadence(share=0.5, shares=side.shares(0.5))
        a, b = side.steps
        side._record_gain(a, {"outcome": "ok", "seconds": 1.0, "value": {"gain": 0.9}})
        side._record_gain(b, {"outcome": "failed", "seconds": 1.0})
        assert cadence.share_for(b.verb) > 0.0
        assert abs(cadence.share_for(b.verb) - 0.5 / len(side.steps)) < 1e-9
    finally:
        machine.close()
