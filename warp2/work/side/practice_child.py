# WARP3/warp2/work/side/practice_child.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/practice_child.py
#  Used by   : warp2/work/side/practice.py (PracticeStep.child),
#              warp2/work/side/tests/test_practice_runs_the_eye_in_a_child.py.
#  Uses      : warp2/make/practice.py (eye, _passed_at), warp2/make/ledger.py
#              (make_ledger), warp2/make/training_needs.py (needs),
#              warp2/make/{eye_lessons,lessons}.py, warp2/makers/practise_skill.py.
#  Description:
#    The Eye's practice (practice_what_is_weakest, when the Eye's part is what
#    needs training most) as a callable a child process runs: the levels to
#    try, in the order of need, as plain values. The child opens the Eye, tries
#    each level until one is practised, saves its own ledger, and hands back
#    what it did. The Eye's memory ends with the child.
#    EyeLevels picks those levels in the runner without opening the Eye: the
#    needs in order, while they are the Eye's and it has passed work at that
#    level to practise on.
#    JudgeLevel (BUILD_LOG 1466) picks the level whose judgement part is the
#    biggest need in the skills table, the same way, for judge_replay.py.
#  User intention (Andrew): 2026-11-01, "fix everything that is wrong" (the
#    picture steps moved to children that day, BUILD_LOG 1046-1050);
#    2026-11-05 02:02, "Let's do them all" — measured that night: this step
#    loaded the whole Eye inside the runner, ran ~48 min against its usual 8,
#    and the runner grew 1.75 -> 4.19 GB (restart by the hourly run, 01:58).
# ============================================================================
"""The Eye's practice turn, run in a child process."""
from __future__ import annotations


class EyeLevels:
    """Intention: the Eye's levels to practise this turn, in order of need, found without opening the Eye."""

    @staticmethod
    def leading(state, store, fleet, ledger) -> list:
        """Intention: [(level, need, area)] — the leading needs while they are the Eye's parts with passed work;
        empty when the biggest need with something to practise is not the Eye's (the runner does it as before)."""
        from warp2.make.practice import _passed_at
        from warp2.make.training_needs import needs
        out = []
        for row in needs(state, store, fleet, ledger):
            if row["kind"] == "eye" and row["maker"] == "eye:parts":
                if _passed_at(state, row["level"]):
                    out.append((str(row["level"]), float(row["need"]), str(row["area"])))
                continue
            if row["kind"] in RUNNER_KINDS or _runner_skill(row):
                break
        return out


# Intention: the kinds of need the runner practises itself; a need of these kinds ahead ends the child's turn to lead.
RUNNER_KINDS = ("models", "gate")


def _runner_skill(row: dict) -> bool:
    """Intention: a skill the runner practises (a game played or made, a coding task) - BUILD_LOG 1466."""
    from warp2.makers.practise_skill import HERE
    return str(row.get("kind", "")).startswith("skill:") and row.get("skill_kind") in HERE


class JudgeLevel:
    """Intention: the level whose judgement part is the biggest need to practise, found without opening the Eye."""

    @staticmethod
    def leading(state, store, fleet, ledger) -> str:
        """Intention: the level when the first need with something to practise is the Eye's judge there; "" otherwise.

        Intention (BUILD_LOG 1466): the skills table names the part `judge: <level>`; the level is read back from the
        lessons, so a level that no longer has lessons is passed over.
        """
        from warp2.make.eye_lessons import judge_name
        from warp2.make.lessons import Lessons
        from warp2.make.training_needs import needs
        levels = None
        for row in needs(state, store, fleet, ledger):
            if row["kind"] in RUNNER_KINDS or _runner_skill(row):
                return ""
            if row["kind"] != "skill:judge":
                continue
            if levels is None:
                levels = {judge_name(str(r.get("level"))): str(r.get("level")) for r in Lessons(state).rows()
                          if r.get("level") and r.get("eye_tags")}
            if row["skill"] in levels:
                return levels[row["skill"]]
        return ""


class PracticeEyeInChild:
    """Intention: the Eye's practice, made only of paths and plain values, so it crosses into a spawned child."""

    def __init__(self, state, levels: list) -> None:
        """Intention: the state folder and the levels to try, [(level, need, area)]."""
        self.state = str(state)
        self.levels = [tuple(level) for level in levels]

    def __call__(self) -> dict:
        """Intention: each level tried in order until one is practised; the ledger saved; what it did handed back."""
        from warp2.make.ledger import make_ledger
        from warp2.make.practice import eye
        ledger = make_ledger(self.state)
        tried = []
        for level, need, area in self.levels:
            said = eye(self.state, ledger, level)
            if said.get("did") == "practised":
                ledger.save()
                return dict(said, need=need, area=area, in_child=True)
            tried.append({"level": level, "why": said.get("why", "")})
        ledger.save()
        return {"did": "nothing", "why": "the Eye had nothing to practise at its leading levels",
                "tried": tried, "in_child": True}
