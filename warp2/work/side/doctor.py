# WARP3/warp2/work/side/doctor.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/doctor.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/sweep/{work_sweep,kg_sweep}.py, warp2/make/ledger.py,
#              warp2/work/side/step.py.
#  Description:
#    The doctor's sweep, a turn in general training: every changed file the
#    loop made is checked by code (slop archived and made again), the KG's
#    echoes and orphans are taken out, and then BOTH are judged by every model
#    every turn — the files the loop made, and the newest concepts batch after
#    batch while the turn has time — each given half of what is left
#    (BUILD_LOG 2525). The step says when concepts are waiting unjudged, so the
#    loop gives it the turns to catch up.
#  User intention (Andrew, 2026-09-24): "we might need to have a doctor sweep of
#    the work and the kg to get rid of slop."
# ============================================================================
from __future__ import annotations

import time

from warp2.work.side.step import Step


class DoctorSweepStep(Step):
    """Slop out of the work and the KG, a turn at a time."""

    verb = "sweep_out_slop"
    target = "store:facts"
    produced = ("store:facts", "work:queue", "projects:files")
    learning = False

    def _seconds(self):
        """Intention: the seconds left of this turn, or None when no turn clock is set (a stand-in loop, or a run
        by hand) - in which case each sweep does exactly one thing, as it always did."""
        from projects.behemoth_eye.eye.turn_clock import current
        clock = current()
        return clock.left() if clock is not None else None

    def behind(self) -> bool:
        """Intention (2525): THE JUDGING IS WHAT EVERYTHING ELSE RESTS ON - the grade a fact carries, the
        confidence it is written at, and every judge's own score against reality - so when concepts are waiting
        unjudged this step says so, and the loop gives it the turns to catch up. It is behind when anything is
        waiting; with nothing waiting it is not behind, however long it has been.
        """
        # Intention (BUILD_LOG 2823): asked between steps, so it stops at the first concept waiting rather than
        # counting them all (the count was minutes of KG reads between steps, measured 2026-12-09).
        from warp2.sweep.kg_sweep import any_waiting_to_be_judged
        store = getattr(self.shared.loop, "store", None)
        if store is None:
            return False
        return any_waiting_to_be_judged(self.shared.state, store)

    def body(self) -> dict:
        """Intention: the code checks every turn; the models judge one thing, in turn."""
        from warp2.make.ledger import make_ledger
        from warp2.sweep import kg_sweep, work_sweep
        loop = self.shared.loop
        store, queue, fleet = loop.store, loop.queue, getattr(loop, "fleet", None)
        root, state = self.shared.root, self.shared.state
        # Intention (BUILD_LOG 2632, Codex 785): each part's own seconds, so the step's whole time divides into
        # the code checks, the two judgings (their model asks are in their receipts) and the rest.
        part_seconds, began = {}, time.monotonic()
        said = {"work": work_sweep.by_code(root, state, store, queue)}
        part_seconds["work_by_code"], began = round(time.monotonic() - began, 3), time.monotonic()
        said["kg"] = kg_sweep.by_code(store)
        part_seconds["kg_by_code"], began = round(time.monotonic() - began, 3), time.monotonic()
        # Intention (BUILD_LOG 2525, Andrew 2026-12-02 09:43: "Then speed it up"): BOTH ARE JUDGED EVERY TURN NOW,
        # EACH GIVEN HALF THE TIME THE TURN HAS LEFT - not one of them on alternate turns. The alternation made
        # sense while each did exactly one thing; measured 2026-12-02 it meant the KG's 2,407 concepts were judged
        # one batch at a time, every OTHER turn of a step that comes round about once a day, which is months to go
        # over the KG once. The time is shared the way the Eye's books share theirs, so neither starves the other
        # and neither is skipped. (The old alternating counter is archived with this change; a file nothing reads
        # is data left to interfere.)
        if fleet is not None and fleet.names():
            ledger = make_ledger(state)
            left = self._seconds()
            said["judged"] = work_sweep.by_models(root, state, store, queue, fleet, ledger, loop.projects)
            part_seconds["work_by_models"], began = round(time.monotonic() - began, 3), time.monotonic()
            room = max((fleet.room_for_prompt(n) for n in fleet.names()), default=0) // 3
            said["judged_kg"] = kg_sweep.by_models(state, store, fleet, ledger, room,
                                                  seconds=None if left is None else left / 2.0)
            part_seconds["kg_by_models"], began = round(time.monotonic() - began, 3), time.monotonic()
            ledger.save()
            part_seconds["ledger_save"] = round(time.monotonic() - began, 3)
        said["part_seconds"] = part_seconds
        swept = [s["path"] for s in said["work"]["slop"]]
        self.shared.tell(f"Doctor sweep: {len(swept)} slop file(s) archived and set to be made again; "
                         f"{len(said['kg']['echoes'])} echo and {len(said['kg']['orphans'])} orphan concept(s) "
                         f"taken out of the KG"
                         + (f"; the models judged {said['judged_kg'].get('judged', 0)} concept(s) in "
                            f"{said['judged_kg'].get('batches', 0)} batch(es)" if "judged_kg" in said else ""),
                         swept=swept)
        return said
