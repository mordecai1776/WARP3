# WARP2/warp2/work/side/doctor.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/doctor.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/sweep/{work_sweep,kg_sweep}.py, warp2/make/ledger.py,
#              warp2/work/side/step.py.
#  Description:
#    The doctor's sweep, a turn in general training: every changed file the
#    loop made is checked by code (slop archived and made again), the KG's
#    echoes and orphans are taken out, and then one thing is judged by every
#    model — a made file and a batch of the newest concepts, taking turns.
#  User intention (Andrew, 2026-09-24): "we might need to have a doctor sweep of
#    the work and the kg to get rid of slop."
# ============================================================================
from __future__ import annotations

import json

from warp2.work.side.step import Step


class DoctorSweepStep(Step):
    """Slop out of the work and the KG, a turn at a time."""

    verb = "sweep_out_slop"
    target = "store:facts"
    produced = ("store:facts", "work:queue", "projects:files")
    learning = False

    def _turn_file(self):
        """Intention: whose turn it is to be judged by the models — a file or the KG."""
        return self.shared.state / "sweep" / "turn.json"

    def body(self) -> dict:
        """Intention: the code checks every turn; the models judge one thing, in turn."""
        from warp2.make.ledger import make_ledger
        from warp2.sweep import kg_sweep, work_sweep
        loop = self.shared.loop
        store, queue, fleet = loop.store, loop.queue, getattr(loop, "fleet", None)
        root, state = self.shared.root, self.shared.state
        said = {"work": work_sweep.by_code(root, state, store, queue),
                "kg": kg_sweep.by_code(store)}
        try:
            turn = int(json.loads(self._turn_file().read_text(encoding="utf-8"))["at"])
        except (OSError, ValueError, KeyError, TypeError):
            turn = 0
        if fleet is not None and fleet.names():
            ledger = make_ledger(state)
            if turn % 2 == 0:
                said["judged"] = work_sweep.by_models(root, state, store, queue, fleet, ledger, loop.projects)
            else:
                room = max((fleet.room_for_prompt(n) for n in fleet.names()), default=0) // 3
                said["judged"] = kg_sweep.by_models(state, store, fleet, ledger, room)
            ledger.save()
        self._turn_file().parent.mkdir(parents=True, exist_ok=True)
        self._turn_file().write_text(json.dumps({"at": turn + 1}), encoding="utf-8")
        swept = [s["path"] for s in said["work"]["slop"]]
        self.shared.tell(f"Doctor sweep: {len(swept)} slop file(s) archived and set to be made again; "
                         f"{len(said['kg']['echoes'])} echo and {len(said['kg']['orphans'])} orphan concept(s) "
                         f"taken out of the KG" + (f"; judged: {said['judged'].get('did')}" if "judged" in said else ""),
                         swept=swept)
        return said
