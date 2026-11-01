# WARP2/warp2/work/side/tests/test_depth_leads_the_round.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_depth_leads_the_round.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/loop.py (Loop), warp2/work/side/{turns,step}.py,
#              warp2/work/cadence.py.
#  Description:
#    A general training round starts with the depth lessons, before the
#    steps that have waited longer and before the needs list.
#  User intention (Andrew, 2026-10-25): "focus on getting the depth map
#    going and then the eye will have a semi 3d view to work off of".
#    BUILD_LOG 669.
# ============================================================================
from __future__ import annotations

from warp2.work.cadence import Cadence
from warp2.work.loop import Loop
from warp2.work.side import turns as turns_mod
from warp2.work.side.step import Step
from warp2.work.side.turns import SideTurns


class _Other(Step):
    """Intention: a stand-in step that has waited longest and only says it ran."""
    verb, target, produced = "side_other", "practice:other", ("practice:other",)

    def body(self) -> dict:
        """Intention: say it ran."""
        return {"ran": self.verb}


class _Depth(_Other):
    """Intention: a stand-in carrying the depth lessons' verb."""
    verb, target, produced = "learn_depth", "eye:depth", ("state:visual_learning",)


def _tree(tmp_path):
    """Intention: the smallest tree a Loop will run on."""
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text("# Intention: a file.\nX = 1\n", encoding="utf-8")
    return root


def test_the_depth_lessons_lead_a_training_round(tmp_path, monkeypatch):
    """Intention: learn_depth runs first though another step waited longer and the needs name another."""
    monkeypatch.setattr(turns_mod, "ORDER", (_Other, _Depth))
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="depth_first")
    try:
        cadence = Cadence(share=1.0)
        cadence.due = lambda verb: True
        ran = SideTurns(machine, score=200).take_round(cadence, occurrence="r", first=("side_other",))
        assert [done["verb"] for done in ran][:2] == ["learn_depth", "side_other"], ran
    finally:
        machine.close()
