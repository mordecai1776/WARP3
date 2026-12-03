# WARP3/warp2/work/side/lab_mine.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/lab_mine.py
#  Used by   : warp2/work/side/turns.py (ORDER), warp2/work/side/tests/test_side_turns.py (the step count),
#              warp2/work/side/tests/test_the_warp_mines_the_lab.py.
#  Uses      : warp2/work/side/step.py (Step); the warp's store through the loop (assert_fact: what was proven); projects/pop_growth_lab/lab/mine.py (main, CAP: the lab's mine) and
#              lab/best.py (read) - read in a child only; projects/behemoth_eye/eye/turn_clock.py (current: how much
#              of the turn is left); (stdlib) sys, pathlib.
#  Description:
#    THE WARP MINES THE LAB ITSELF. The lab (projects/pop_growth_lab) looks for better settings for the Eye's
#    concept pairs: one changed setting at a time is read against the current best on the Eye's own pairs, and
#    what is proven is written where the Eye reads it - a new pair is born with it, a living pair tries it for one
#    judged training (behemoth_eye/pairs/best_settings.py, eye/live_best.py). Until now the lab ran beside the
#    warp from a list a builder kept. This is the warp's own step: each turn it gets, in a child process (so its
#    memory ends with it, and it keeps off the graphics card - the lab says so itself), the mine does its next
#    readings for what is left of the turn. The mine works one reading at a time and keeps every reading, so a
#    turn of any length carries on exactly where the last one ended. When a setting is proven, or the mine reaches
#    the limit its data sets, the thread is told and it is written into the knowledge graph as facts about the Eye.
#  User intention (Andrew, 2026-11-27 23:02): "make this lab a continued space to mine for better configurations
#    the future continuous improvement"; 2026-11-28 13:09: "is the lab working with the warp and the eye" -
#    13:10: "so it is not done finish it".
# ============================================================================
"""The warp's own step that runs the lab's mine for the Eye's concept pairs."""
from __future__ import annotations

from pathlib import Path

from warp2.work.side.step import Step


class LabMineTurn:
    """Intention: one turn of the mine as a callable made of plain values (two folders), so it crosses into a
    spawned child."""

    def __init__(self, root, state) -> None:
        """Intention: the warp's folder and its state folder, kept as text."""
        self.root, self.state = str(root), str(state)

    def __call__(self) -> dict:
        """Intention: the lab is read from its own folders (it names the Eye's parts the way a project does), the
        mine works for what is left of this turn - one teaching never longer than that - and what it did is given
        back plain."""
        import sys
        for folder in (Path(self.root) / "projects" / "behemoth_eye", Path(self.root) / "projects"):
            if str(folder) not in sys.path:
                sys.path.insert(0, str(folder))
        from projects.behemoth_eye.eye.turn_clock import current
        from pop_growth_lab.lab import best, mine
        clock = current()
        left = clock.left() if clock is not None else None
        seconds = mine.CAP if left is None else max(float(left), 0.0)
        said = []
        done = mine.main(seconds, min(mine.CAP, seconds) if seconds > 0 else mine.CAP, say=said.append, steps=None, state=Path(self.state))
        held = best.read()
        return {"readings": sum(1 for row in done if row["kind"] in ("best", "reading")),
                "won": [f"{row['setting']} = {row['value']!r}" for row in done if row["kind"] == "won"],
                "nulls_won": sum(1 for row in done if row["kind"] == "null won"),
                "at_limit": done[-1]["why"] if done and done[-1]["kind"] == "limit" else "",
                "best": {name: got["value"] for name, got in held["settings"].items()}}


class MineTheLabStep(Step):
    """Intention: each turn, the lab's mine does its next readings for the Eye's concept pairs."""

    verb = "mine_the_lab"
    target = "component:eye"
    produced = ("state:models",)

    def turn_seconds(self) -> float:
        """Intention (BUILD_LOG 2388): the mine's turn is the one-turn cap the trainers share, whole. Without a
        measure of its own a step that is not learning gets that cap times its 0.05 share - 30 s - and the mine's
        cap on one teaching is the turn it runs in: every teaching would be cut at 30 s, never taught to rest, and
        readings cut by the clock measure the machine's load, not the setting (seen 2026-11-28 in the lab's sweep).
        The cadence still spaces the step by what its turn cost."""
        from warp2.work.side.true_image_lessons import UNTRAINED_TURN_SECONDS
        return float(UNTRAINED_TURN_SECONDS)

    def child(self):
        """Intention: the turn in a child; none for a stand-in with no state."""
        if getattr(self.shared, "state", None) is None:
            return None
        return LabMineTurn(getattr(self.shared, "root", "") or Path(self.shared.state).parent, self.shared.state)

    def body(self) -> dict:
        """Intention: run here only when no child was wanted (a stand-in loop); the same work."""
        value = LabMineTurn(getattr(self.shared, "root", "") or Path(self.shared.state).parent, self.shared.state)()
        self.after_child(value)
        return value

    def to_the_kg(self, value: dict) -> None:
        """Intention: what the mine found is written into the knowledge graph as facts about the Eye, so the warp's
        own reasoning and its record hold it, not only the thread: the settings proven so far, each new proof, and
        the limit when it is reached. Written only when the mine proved something or reached its limit. A stand-in
        with no store writes nothing."""
        store = getattr(getattr(self.shared, "loop", None), "store", None)
        if store is None or not (value.get("won") or value.get("at_limit")):
            return
        import json
        subject = "component:eye"
        store.assert_fact(subject, "has", attr="lab_best_settings", value=json.dumps(value.get("best", {}), sort_keys=True, default=str))
        for proved in value.get("won", []):
            store.assert_fact(subject, "has", attr="lab_proved_setting", value=str(proved))
        if value.get("at_limit"):
            store.assert_fact(subject, "has", attr="lab_mine_at_its_limit", value=str(value["at_limit"]))

    def after_child(self, value) -> None:
        """Intention: the thread is told only when something happened a person would want to know: a setting was
        proven, a setting that cannot matter passed as better (the measure let noise through), or the mine reached
        its limit."""
        if not isinstance(value, dict):
            return
        self.to_the_kg(value)
        if value.get("won"):
            self.shared.tell("The lab's mine proved a better setting for the Eye's concept pairs: " + "; ".join(value["won"])
                             + ". New pairs are born with it; living pairs try it at their next judged training.", best=value.get("best"))
        if value.get("nulls_won"):
            self.shared.tell(f"The lab's mine: {value['nulls_won']} setting(s) that cannot matter passed as better - noise got through its measure; none was made the best.")
        if value.get("at_limit"):
            self.shared.tell("The lab's mine is at its limit for the data it has: " + str(value["at_limit"]))
