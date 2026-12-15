# WARP3/warp2/work/side/assemble_webs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/assemble_webs.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/webs/builder.py (turn), warp2/webs/new_web_split.py (note_line),
#              warp2/work/side/step.py.
#  Description:
#    The general training phase's turn at the connection KG: the webs above
#    the base assembled again from use, meaning and task trees, code first,
#    and one web tested by the oracle. Said in the thread.
#  User intention (Andrew, 2026-09-24): "ok lets get it in there".
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


def progress_line(tags) -> str:
    """Intention: the web-tag note's progress this turn, in one line a reader mid-run can follow (muse-628)."""
    if not isinstance(tags, dict) or "webs_done" not in tags:
        return ""
    more = "more next turn" if tags.get("more_to_do") else "all written"
    return (f" Web tags this turn: {tags['webs_done']} of {tags['webs']} webs done, "
            f"{tags['joined']} joined, {tags['left']} left, {tags.get('waiting', 0)} still waiting; {more}.")


def held_note(said: dict, state_dir) -> str:
    """Intention (BUILD_LOG 2965, Muse 3796): the meaning webs' held line and across-restart points on the note."""
    from warp2.webs.new_web_split import note_line
    return note_line((said.get("meaning") or {}).get("new_webs"), state_dir)


class AssembleWebsStep(Step):
    """The connection KG assembled once more."""

    verb = "assemble_webs"
    target = "state:webs"
    produced = ("state:webs", "store:facts")
    learning = True

    def body(self) -> dict:
        """Intention: one builder turn with the loop's own store, tag network and models."""
        from warp2.webs.builder import turn
        loop = self.shared.loop
        said = turn(self.shared.state, loop.store, getattr(loop, "overgraph", None), getattr(loop, "fleet", None))
        if said.get("did") == "assembled":
            oracle = said["oracle"]
            tested = (f"; tested '{oracle['member']}' in {oracle['web']}: {oracle['answer']} ({oracle['why']})"
                      if oracle.get("did") == "tested" else "")
            self.shared.tell(f"Webs: {said['use']['webs']} use, {said['meaning']['webs']} meaning, "
                             f"{said['tasks']['trees']} task trees, "
                             f"{(said.get('practice') or {}).get('webs', 0)} practice webs; "
                             f"{said['seeded']['ideas']} ideas seeded, "
                             f"{said['patterns']['offered']} patterns offered{tested}." + progress_line(said.get("web_tags"))
                             + held_note(said, self.shared.state))
        elif said.get("why") != getattr(self, "_last_why", None):
            # Intention: why it waits, said once — not every turn.
            self.shared.tell(f"Webs: {said.get('why')}.")
        self._last_why = said.get("why")
        return said
