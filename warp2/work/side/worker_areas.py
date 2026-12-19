# WARP3/warp2/work/side/worker_areas.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/worker_areas.py
#  Used by   : warp2/work/side/turns.py (ORDER); warp2/work/side/tests/.
#  Uses      : warp2/work/side/step.py (Step); warp2/builders/owners.py
#              (Owners - who answers for which part), warp2/builders/brief.py
#              (Brief - the words a worker is handed), warp2/builders/keeping.py
#              (Keeping - a part read against its own headers);
#              stdlib time, pathlib.
#  Description:
#    THE TURN THAT GIVES OUT THE PARTS AND LOOKS AT ONE OF THEM. Nine workers
#    build this tree and none had a part of its own, so the same part was
#    rebuilt by three hands and nobody answered for it. Each turn this step:
#      * gives every part the record names to whoever has HELD the most work
#        in it, writing state/builders/owners.json (re-measured every turn, so
#        an owner another worker has passed hands the part over);
#      * reads ONE part against its own headers - the part looked at longest
#        ago - and says how many of its files say less than they use. One part
#        a turn, so a turn's work does not grow with the tree.
#    It says what it did in plain words on the loop's line, so whoever is
#    watching sees who answers for what without opening a file.
#  User intention (Andrew, 2026-12-17 21:58): "segregate models to continuous
#    task such as one for the gui one for model research and one for another
#    part and so on where when we build that model makes sure the parts of
#    that part it is looking into is the best that can be there and follows
#    the intentions of why it is there. We need to get to a continuous
#    improvement cycle."
# ============================================================================
"""The turn that gives out the parts of the tree and reads one of them against its own headers."""
from __future__ import annotations

import time
from pathlib import Path

from warp2.work.side.step import Step

# Intention: where the part looked at last is remembered, so each turn takes the next one and none is forgotten.
LOOKED = Path("builders") / "looked_at.json"


class WorkerAreasStep(Step):
    """Intention: the parts given out, and one of them read, each turn."""

    verb = "give_out_the_parts"
    target = "state:builders"
    produced = ("state:builders",)

    def _looked(self) -> dict:
        """Intention: which parts have been read and when; nothing read yet reads as nothing."""
        from warp2.record.kept_file import UnreadableKept, read_kept
        try:
            said = read_kept(Path(self.shared.state) / LOOKED, {})
        except UnreadableKept:  # fault: ok - an unreadable record is left as it is and this turn reads the first part
            return {}
        return said if isinstance(said, dict) else {}

    def _keep_looked(self, said: dict) -> None:
        """Intention: the parts read, kept whole through the one door kept files go through."""
        from warp2.record.kept_file import write_kept
        path = Path(self.shared.state) / LOOKED
        path.parent.mkdir(parents=True, exist_ok=True)
        write_kept(path, said, indent=1)

    def _next_part(self, areas: list, looked: dict) -> str:
        """Intention: the part looked at longest ago, and a part never looked at before any that has been."""
        if not areas:
            return ""
        return sorted(areas, key=lambda area: looked.get(area, ""))[0]

    def body(self) -> dict:
        """Intention: give out every part, then read one against its own headers."""
        from warp2.builders.brief import Brief
        from warp2.builders.keeping import Keeping
        from warp2.builders.owners import Owners
        root, state = Path(self.shared.root), Path(self.shared.state)
        owners = Owners(root, state)
        given = owners.give_out(time.strftime("%Y-%m-%d"))
        held = {area: row for area, row in given.items() if row.get("worker")}
        looked = self._looked()
        area = self._next_part(sorted(held), looked)
        said = Keeping(root).said(area) if area else {"area": "", "files": 0, "drifted": 0, "unsaid": 0}
        if area:
            looked[area] = time.strftime("%Y-%m-%d %H:%M:%S")
            self._keep_looked(looked)
        workers = sorted({row["worker"] for row in held.values()})
        self.shared.tell(f"Parts: {len(given)} named, {len(held)} answered for by {len(workers)} worker(s); "
                         f"read {area or 'nothing'} - {said['drifted']} of {said['files']} files say less than "
                         f"they use")
        return {"parts": len(given), "answered_for": len(held), "workers": workers,
                "read": said, "owner_of_read": owners.owner_of(area) if area else "",
                "brief_lines": len(Brief(owners).words(owners.owner_of(area)).splitlines()) if area else 0}
