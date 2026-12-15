# WARP3/projects/behemoth_eye/eye/hierarchy/carry.py
#  Pathway   : projects/behemoth_eye/eye/hierarchy/carry.py
#  Used by   : eye/warp_eye.py; eye/tests/test_nested_saves_release_each_relation.py,
#          eye/tests/test_carry_keeps_each_names_looks.py, eye/tests/test_carry_trusts_its_own_file_by_stat.py.
#  Uses      : warp2/record/kept_file.py, eye/save_pace.py, eye/key_receipt.py (gap); os, pathlib.
#  Description: Carry prior mixes and deferred space without rereading all relation rows.
#  User intention: Andrew, 2026-11-11: save memory in the moment, in smaller parts.
"""A small carry record, valid only for the exact hierarchy bytes that produced it."""
import os
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept
from ..key_receipt import gap
from ..save_pace import ChangedFiles


def _stat_of(path: Path):
    """Intention: the file's size and change time to the nanosecond - any rewrite of it moves one of them."""
    seen = os.stat(path)
    return [int(seen.st_size), int(seen.st_mtime_ns)]


class Carry:
    """Preserve summary's prior-state inputs; never trust a stale or unreadable carry file."""

    # Intention: the hierarchy file and its carry beside it, in this Eye home; nothing learned about the stat yet.
    def __init__(self, home):
        self.source = Path(home) / "hierarchy.json"
        self.path = Path(home) / "hierarchy_carry.json"
        # Intention (BUILD_LOG 2216): what this save's read learned about trusting the stat - clean checks in a
        # row and saves trusted since the last check - carried into this save's write.
        self.learned = {"clean": 0, "since": 0}
        self.how = "none"

    def read(self, fallback):
        """Use the small record only when the source is the one it was written with, otherwise read the source.

        Intention (BUILD_LOG 2216; save_phases.jsonl 2026-11-23: "hierarchy_before" 6-7 s a save, hashing the
        454 MB hierarchy.json): when the file's size and change time are still the ones written with the record,
        the record is trusted without hashing - but the full hash still runs as a cross-check after a gap earned
        by clean checks (key_receipt.gap: 1, doubled by each clean check, back to 1 after a miss)."""
        record = read_kept(self.path, None)
        if record is None or not self.source.is_file():
            self.how = "no record"
            return fallback()
        clean = int(record.get("clean", 0) or 0)
        since = int(record.get("since", 0) or 0)
        same_stat = record.get("stat") is not None and list(record["stat"]) == _stat_of(self.source)
        if same_stat and since < gap(clean):
            self.learned = {"clean": clean, "since": since + 1}
            self.how = "trusted by stat"
            return record["before"]
        if ChangedFiles._digest_of_file(self.source) == record["sha256"]:
            self.learned = {"clean": clean + 1 if same_stat else clean, "since": 0}
            self.how = "checked clean" if same_stat else "hashed"
            return record["before"]
        self.learned = {"clean": 0, "since": 0}
        self.how = "missed" if same_stat else "stale"
        return fallback()

    def standing(self, how: str) -> dict:
        """What a save that did not read the carry says of it: its own "how" and the record's clean/since as they stand.

        Intention (BUILD_LOG 2978; BUILD_LOG 2219's line shape, Codex 583 via Muse 2273): since BUILD_LOG 2847 a save
        whose hierarchy is kept or waited never reads the carry, and its line had only "how" - so the line lost the
        learned "clean"/"since" it promised. This reads the small record only (no hash of hierarchy.json) and leaves
        the record untouched; no record reads as nought, nought."""
        record = read_kept(self.path, None) if self.path.is_file() else None
        record = record if isinstance(record, dict) else {}
        return {"how": how, "clean": int(record.get("clean", 0) or 0), "since": int(record.get("since", 0) or 0)}

    def write(self, summary, digest):
        """Keep exactly what summary uses from its prior version, bound to the writer's own digest and the
        file's stat as it stands just after being written."""
        before = {}
        # Intention (BUILD_LOG 2207; save_phases.jsonl 2026-11-23 16:20/16:43: all 4081 mixes came due, 110 s a save):
        # "mixes_looks" is kept too - without it every name looked unseen, so whenever the sets moved, every mix came
        # due again and BUILD_LOG 1721's "only the names whose own looks moved" never held after the first save.
        # "mixes_own_looks" too (BUILD_LOG 2738): the own counts that now decide which mixes are due.
        for name in ("concepts", "actions"):
            before[name] = {key: value for key, value in summary[name].items()
                            if key in ("mixes", "mixes_sets", "mixes_left", "mixes_ended", "mixes_looks",
                                       "mixes_own_looks", "sets",
                                       "space")}
        stat = _stat_of(self.source) if self.source.is_file() else None
        write_kept(self.path, {"sha256": digest, "stat": stat, "clean": self.learned["clean"],
                               "since": self.learned["since"], "before": before}, ensure_ascii=False)
