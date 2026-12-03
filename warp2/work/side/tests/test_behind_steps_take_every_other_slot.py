# WARP3/warp2/work/side/tests/test_behind_steps_take_every_other_slot.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_behind_steps_take_every_other_slot.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/loop.py (Loop), warp2/work/side/{turns,step}.py, warp2/work/cadence.py.
#  Description:
#    Several steps that stay behind no longer fill every slot that is not
#    training (BUILD_LOG 2274). Three rounds with two training steps, three
#    steps that are always behind and two plain steps: the plain steps get
#    turns, and the behind steps still get theirs. Before, each round had two
#    slots, both went to behind steps, and the plain steps never ran - as live
#    on 2026-11-26, when 20 steps had waited 59 to 64 hours.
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
    verb, target, produced = "side_plain_a", "practice:plain_a", ("practice:plain_a",)

    def body(self) -> dict:
        """Intention: say it ran."""
        return {"ran": self.verb}


class _Plain2(_Plain):
    """Intention: a second plain step."""
    verb, target, produced = "side_plain_b", "practice:plain_b", ("practice:plain_b",)


class _Behind(_Plain):
    """Intention: a step whose upkeep is always behind."""
    verb, target, produced = "side_behind_a", "practice:behind_a", ("practice:behind_a",)

    def behind(self) -> bool:
        """Intention: always behind."""
        return True


class _Behind2(_Behind):
    """Intention: a second always-behind step."""
    verb, target, produced = "side_behind_b", "practice:behind_b", ("practice:behind_b",)


class _Behind3(_Behind):
    """Intention: a third always-behind step."""
    verb, target, produced = "side_behind_c", "practice:behind_c", ("practice:behind_c",)


class _Training(_Plain):
    """Intention: a training step."""
    verb, target, produced = "side_train_a", "practice:train_a", ("practice:train_a",)
    learning = True


class _Training2(_Training):
    """Intention: a second training step."""
    verb, target, produced = "side_train_b", "practice:train_b", ("practice:train_b",)


def test_plain_steps_get_slots_beside_several_behind_steps(tmp_path, monkeypatch):
    monkeypatch.setattr(turns_mod, "ORDER", (_Plain, _Plain2, _Behind, _Behind2, _Behind3, _Training, _Training2))
    monkeypatch.setattr(turns_mod, "FOCUS_FIRST", ())
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text("# Intention: a file.\nX = 1\n", encoding="utf-8")
    machine = Loop(root, tmp_path / "state", run_id="every_other_slot")
    try:
        side = SideTurns(machine, score=200)
        picks = iter(["side_train_a", "side_train_b"] * 20)
        side._worst_first = lambda training: next(picks)
        cadence = Cadence(share=1.0)
        cadence.due = lambda verb: True
        ran = []
        for n in range(3):
            ran += [str(done.get("verb")) for done in side.take_round(cadence, occurrence=f"r{n}")]
        plain = [verb for verb in ran if verb.startswith("side_plain")]
        behind = [verb for verb in ran if verb.startswith("side_behind")]
        assert {"side_plain_a", "side_plain_b"} <= set(plain), ran
        assert behind, ran
    finally:
        machine.close()
    print("\n  [OK] plain steps had turns beside three steps that stay behind")
