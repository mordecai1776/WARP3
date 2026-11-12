# Pathway: projects/behemoth_eye/eye/hierarchy/carry.py
# Used by: eye/warp_eye.py; eye/tests/test_nested_saves_release_each_relation.py.
# Uses: warp2/record/kept_file.py, eye/save_pace.py; pathlib.
# Description: Carry prior mixes and deferred space without rereading all relation rows.
# User intention: Andrew, 2026-11-11: save memory in the moment, in smaller parts.
"""A small carry record, valid only for the exact hierarchy bytes that produced it."""
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept
from ..save_pace import ChangedFiles


class Carry:
    """Preserve summary's prior-state inputs; never trust a stale or unreadable carry file."""

    def __init__(self, home):
        self.source = Path(home) / "hierarchy.json"
        self.path = Path(home) / "hierarchy_carry.json"

    def read(self, fallback):
        """Use the small record only when the source's streamed digest agrees, otherwise read the source."""
        record = read_kept(self.path, None)
        if record is not None and self.source.is_file():
            if ChangedFiles._digest_of_file(self.source) == record["sha256"]:
                return record["before"]
        return fallback()

    def write(self, summary, digest):
        """Keep exactly what summary uses from its prior version, bound to the writer's own digest."""
        before = {}
        for name in ("concepts", "actions"):
            before[name] = {key: value for key, value in summary[name].items()
                            if key in ("mixes", "mixes_sets", "mixes_left", "mixes_ended", "sets", "space")}
        write_kept(self.path, {"sha256": digest, "before": before}, ensure_ascii=False)
