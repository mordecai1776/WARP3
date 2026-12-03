# WARP3/warp2/work/side/tests/test_a_behind_step_goes_first_once_a_round.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_behind_step_goes_first_once_a_round.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/loop.py (Loop), warp2/work/side/{turns,step}.py, warp2/work/cadence.py.
#  Description:
#    A step that stays behind is put first once a round, not every other
#    turn: in a round with a training step, a step that is always behind and
#    a plain step that has waited, the plain step gets its turn in the same
#    round (BUILD_LOG 2261). Before, the behind step took the slot again, the
#    round ended on the repeat, and the plain step never ran.
#  User intention (Andrew, 2026-10-29, BUILD_LOG 903): "It should constantly
#    train everything" - after a training turn the other steps get one each,
#    "so the machine's other work never starves".
# ============================================================================
from __future__ import annotations

from warp2.work.cadence import Cadence
from warp2.work.loop import Loop
from warp2.work.side import turns as turns_mod
from warp2.work.side.step import Step
from warp2.work.side.turns import SideTurns


class _Plain(Step):
    """Intention: a step that never falls behind."""
    verb, target, produced = "side_plain", "practice:plain", ("practice:plain",)

    def body(self) -> dict:
        """Intention: say it ran."""
        return {"ran": self.verb}


class _AlwaysBehind(_Plain):
    """Intention: a step whose upkeep is always behind (as the Eye's book and the shared feed were, measured)."""
    verb, target, produced = "side_always_behind", "practice:behind", ("practice:behind",)

    def behind(self) -> bool:
        """Intention: always behind."""
        return True


class _Training(_Plain):
    """Intention: a training step."""
    verb, target, produced = "side_training", "practice:training", ("practice:training",)
    learning = True


class _Training2(_Training):
    """Intention: a second training step, so the round has two training turns (a live round has about fifteen)."""
    verb, target, produced = "side_training2", "practice:training2", ("practice:training2",)


def test_a_plain_step_runs_in_the_round_a_behind_step_stays_behind(tmp_path, monkeypatch):
    monkeypatch.setattr(turns_mod, "ORDER", (_Plain, _AlwaysBehind, _Training, _Training2))
    monkeypatch.setattr(turns_mod, "FOCUS_FIRST", ())
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text("# Intention: a file.\nX = 1\n", encoding="utf-8")
    machine = Loop(root, tmp_path / "state", run_id="once_a_round")
    try:
        side = SideTurns(machine, score=200)
        picks = iter(["side_training", "side_training2"] + ["side_training"] * 8)
        side._worst_first = lambda training: next(picks)
        cadence = Cadence(share=1.0)
        cadence.due = lambda verb: True
        ran = [str(done.get("verb")) for done in side.take_round(cadence, occurrence="r1")]
        assert "side_plain" in ran, ran
        assert ran.count("side_always_behind") == 1, ran
    finally:
        machine.close()
    print("\n  [OK] the step that stays behind went first once; the plain step ran in the same round")
