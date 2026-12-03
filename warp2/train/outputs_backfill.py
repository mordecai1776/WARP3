# WARP3/warp2/train/outputs_backfill.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/outputs_backfill.py
#  Used by   : warp2/work/side/keep_outputs.py (KeepOutputsStep — once, the
#              first time it runs).
#  Uses      : warp2/train/outputs.py (the record of everything), the
#              journals under state/journals/; stdlib json, pathlib.
#  Description:
#    What was kept before the record of everything existed, taken into it:
#    every write the gate judged — refused or accepted — with the code that
#    was written and every fault the gate named, from the journals. Which
#    model wrote them was never recorded, so they are kept as "unknown".
#    Done once; a marker says so.
#  User intention (Andrew, 2026-09-25): "Nothing should ever be just gone
#    from after creation." Measured that night: 339 refused writes were in
#    the journals with their code and faults, used by nothing.
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.train.outputs import Outputs

# Intention: the name for a writer the record never kept.
UNKNOWN = "unknown (before 2026-09-25)"

# Intention: the journals that hold writes, oldest first.
JOURNALS = ("run.jsonl", "continuous.jsonl")


def faults_of(error: str) -> list:
    """Intention: the gate's complaint as its faults, one a line ("- ..."), or the whole complaint when it has no lines."""
    lines = [line.strip()[2:] for line in str(error or "").splitlines() if line.strip().startswith("- ")]
    return lines or ([str(error).strip()] if str(error or "").strip() else [])


class Backfill:
    """The journals' judged writes, taken into the record once."""

    def __init__(self, state_dir) -> None:
        """Intention: the record, the journals and the marker."""
        self.state_dir = Path(state_dir)
        self.outputs = Outputs.for_state(self.state_dir)
        self.marker = self.state_dir / "training" / "outputs_backfilled.json"

    def done(self) -> bool:
        """Intention: whether this has already run."""
        return self.marker.is_file()

    def writes(self):
        """Intention: every judged write in the journals, as (entry), oldest journal first."""
        for name in JOURNALS:
            path = self.state_dir / "journals" / name
            if not path.is_file():
                continue
            with path.open(encoding="utf-8", errors="replace") as stream:
                for line in stream:
                    if '"write_file"' not in line:
                        continue
                    try:
                        entry = json.loads(line)
                    except ValueError:
                        continue
                    if entry.get("verb") == "write_file" and entry.get("content") and \
                            entry.get("outcome") in ("ok", "refused", "failed"):
                        yield entry

    def run(self) -> dict:
        """Take every judged write in; how many, and how many were refused."""
        if self.done():
            return {"did": "nothing", "why": "already taken in"}
        taken = refused = 0
        for entry in self.writes():
            model = str((entry.get("stamp") or {}).get("model") or "") or UNKNOWN
            passed = entry.get("outcome") == "ok"
            oid = self.outputs.keep(model, "", str(entry["content"]), kind=str(entry.get("work_kind") or ""),
                                    about=str(entry.get("target") or ""))
            self.outputs.graded(oid, passed=passed, faults=[] if passed else faults_of(entry.get("error")),
                                how="gate, from the journal", kind=str(entry.get("work_kind") or ""),
                                about=str(entry.get("target") or ""))
            taken += 1
            refused += int(not passed)
        from warp2.util import atomic_write_bytes
        self.marker.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(self.marker, json.dumps({"taken": taken, "refused": refused}).encode("utf-8"))
        return {"did": "taken in", "taken": taken, "refused": refused}
