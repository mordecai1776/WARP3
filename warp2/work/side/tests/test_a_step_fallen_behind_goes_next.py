# WARP3/warp2/work/side/tests/test_a_step_fallen_behind_goes_next.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_step_fallen_behind_goes_next.py
#  Used by   : pytest.
#  Uses      : warp2/work/loop.py (Loop), warp2/work/side/{turns,step}.py, warp2/work/cadence.py.
#  Description:
#    A side step whose upkeep has fallen behind (Step.behind) is given the
#    next turn that is not training, ahead of the steps that have waited
#    longer; once it is no longer behind the steps take turns as before.
#  User intention (Andrew, 2026-11-22 14:31: "look for more ways to improve
#    the program" - the knowledge graph's fold waited 36 hours for its turn
#    while every process held its newer facts as plain rows).
# ============================================================================
from __future__ import annotations

from warp2.work.cadence import Cadence
from warp2.work.loop import Loop
from warp2.work.side import turns as turns_mod
from warp2.work.side.step import Step
from warp2.work.side.turns import SideTurns

BEHIND = {"now": True}


class _Other(Step):
    """Intention: a step that cannot fall behind."""
    verb, target, produced = "side_other", "practice:other", ("practice:other",)

    def body(self) -> dict:
        """Intention: say it ran."""
        return {"ran": self.verb}


class _Upkeep(_Other):
    """Intention: a step whose upkeep is behind while BEHIND says so."""
    verb, target, produced = "side_upkeep", "practice:upkeep", ("practice:upkeep",)

    def behind(self) -> bool:
        """Intention: behind while the test says so."""
        return BEHIND["now"]


def test_a_step_that_has_fallen_behind_goes_next(tmp_path, monkeypatch):
    monkeypatch.setattr(turns_mod, "ORDER", (_Other, _Upkeep))
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text("# Intention: a file.\nX = 1\n", encoding="utf-8")
    machine = Loop(root, tmp_path / "state", run_id="behind")
    try:
        side = SideTurns(machine, score=200)
        cadence = Cadence(share=1.0)
        cadence.due = lambda verb: True
        BEHIND["now"] = True
        # Intention (BUILD_LOG 2481): THE BEHIND STEP GOES FIRST, AND THEN THE ONE THAT HAS NEVER RUN GOES.
        # This test used to assert ["side_upkeep", "side_upkeep"] - behind twice over a step that had never had a
        # turn at all. Being behind is now a claim weighed the same way as waiting (how many of its own waits a
        # step has waited), and a step that has never run has waited forever, so it outranks one that ran a moment
        # ago however behind that one is. Measured 2026-12-01, which is why: the five KG-keeping steps that are
        # behind by nature had all run within the hour while fourteen others had waited 33 to 65 hours.
        said = [side.take(cadence, occurrence=str(n))["value"]["ran"] for n in range(2)]
        assert said == ["side_upkeep", "side_other"]
        # Intention: and while it is behind it keeps coming back - now that both have run once, the behind one's
        # claim is the one that stands.
        said = side.take(cadence, occurrence="2")["value"]["ran"]
        assert said == "side_upkeep"
        BEHIND["now"] = False
        said = [side.take(cadence, occurrence=str(n + 3))["value"]["ran"] for n in range(2)]
        assert said == ["side_other", "side_upkeep"]
    finally:
        machine.close()
    print("\n  [OK] a step that had fallen behind went next; then the steps took turns again")
