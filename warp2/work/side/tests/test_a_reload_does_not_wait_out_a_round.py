# WARP3/warp2/work/side/tests/test_a_reload_does_not_wait_out_a_round.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_reload_does_not_wait_out_a_round.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/loop.py (Loop), warp2/work/side/{turns,step}.py, warp2/work/cadence.py,
#              warp2/control/reload_waiting.py.
#  Description:
#    A round of side steps ends between its steps when a reload is asked for, once for each asking; with no
#    asking the round takes every step as before; and the look never takes the flag (the reload door does).
#    Before BUILD_LOG 2537 the round ran every due step with the flag there (measured: a reload waited from
#    21:41 to past 22:05 UTC on 2026-12-02 behind a round begun at 19:59).
#  User intention (Andrew, 2026-12-02 16:40): "can you improve it" - a reload should not wait hours.
# ============================================================================
from __future__ import annotations

from warp2.control.reload_waiting import ReloadWaiting
from warp2.work.cadence import Cadence
from warp2.work.loop import Loop
from warp2.work.side import turns as turns_mod
from warp2.work.side.step import Step
from warp2.work.side.turns import SideTurns


class _One(Step):
    """Intention: a plain step that asks for a reload while it runs, as a builder does mid-round."""
    verb, target, produced = "side_one", "practice:one", ("practice:one",)
    asks = False

    def body(self) -> dict:
        """Intention: write the reload flag when told to, and say it ran."""
        if type(self).asks:
            flag = self.shared.state / "locks" / "reload.flag"
            flag.parent.mkdir(parents=True, exist_ok=True)
            flag.write_text("asked in the round\n", encoding="utf-8")
        return {"ran": self.verb}


class _Two(Step):
    """Intention: a second plain step."""
    verb, target, produced = "side_two", "practice:two", ("practice:two",)

    def body(self) -> dict:
        """Intention: say it ran."""
        return {"ran": self.verb}


class _Three(_Two):
    """Intention: a third plain step."""
    verb, target, produced = "side_three", "practice:three", ("practice:three",)


def _machine(tmp_path, monkeypatch, name):
    """Intention: a small warp with only the three steps above."""
    monkeypatch.setattr(turns_mod, "ORDER", (_One, _Two, _Three))
    monkeypatch.setattr(turns_mod, "FOCUS_FIRST", ())
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text("# Intention: a file.\nX = 1\n", encoding="utf-8")
    return Loop(root, tmp_path / "state", run_id=name)


def _round(side) -> list:
    """Intention: one round with every step due; the verbs that ran."""
    cadence = Cadence(share=1.0)
    cadence.due = lambda verb: True
    return [str(done.get("verb")) for done in side.take_round(cadence, occurrence="r")]


def test_with_no_reload_asked_the_round_takes_every_step(tmp_path, monkeypatch):
    monkeypatch.setattr(_One, "asks", False)
    machine = _machine(tmp_path, monkeypatch, "no_reload")
    try:
        side = SideTurns(machine, score=200)
        ran = _round(side)
        assert sorted(ran) == ["side_one", "side_three", "side_two"], ran
        assert side.made_way_for_reload is False
    finally:
        machine.close()
    print("\n  [OK] no reload asked: all three steps ran")


def test_a_reload_asked_in_the_round_ends_it_and_the_flag_is_left_for_the_door(tmp_path, monkeypatch):
    monkeypatch.setattr(_One, "asks", True)
    machine = _machine(tmp_path, monkeypatch, "reload_asked")
    try:
        side = SideTurns(machine, score=200)
        ran = _round(side)
        flag = machine.state / "locks" / "reload.flag"
        assert "side_one" in ran, ran
        assert len(ran) < len(turns_mod.ORDER), ran
        assert ran.index("side_one") == len(ran) - 1, ran
        assert side.made_way_for_reload is True
        assert flag.exists(), "the round must not take the flag; warp2/run.py _Reload does"
        # Intention: the same asking, still there (a held reload), does not shorten the next round.
        monkeypatch.setattr(_One, "asks", False)
        again = _round(side)
        assert sorted(again) == ["side_one", "side_three", "side_two"], again
        assert side.made_way_for_reload is False
    finally:
        machine.close()
    print("\n  [OK] the round ended after the step that asked; the flag was left; the next round ran whole")


def test_each_asking_ends_a_round_once(tmp_path):
    waiting = ReloadWaiting(tmp_path)
    assert waiting.asked() is False and waiting.ends_the_round() is False
    flag = tmp_path / "locks" / "reload.flag"
    flag.parent.mkdir(parents=True)
    flag.write_text("one\n", encoding="utf-8")
    assert waiting.asked() is True
    assert waiting.ends_the_round() is True
    assert waiting.ends_the_round() is False
    import os
    stamp = flag.stat().st_mtime_ns
    os.utime(flag, ns=(stamp + 10 ** 9, stamp + 10 ** 9))
    assert waiting.ends_the_round() is True
    print("\n  [OK] one asking, one round ended; a new asking ends one more")
