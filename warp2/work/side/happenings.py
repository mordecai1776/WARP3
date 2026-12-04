# WARP3/warp2/work/side/happenings.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/happenings.py
#  Used by   : warp2/work/side/eye_from_models.py (one_turn - the second source of lessons);
#              warp2/work/side/tests/test_everything_the_warp_does_becomes_a_lesson_once_it_has_its_standing.py.
#  Uses      : state/journals/continuous.jsonl (the warp's own record of every act, read forward, never written);
#              warp2/record/kept_file.py (read_kept, write_kept); (stdlib) json, pathlib.
#  Description:
#    EVERYTHING THAT HAPPENS IN THE WARP, AS LESSONS - ONCE IT HAS ITS STANDING. Every act the warp does goes
#    through one door and is written in its journal: what was done (the verb), to what (the target), on what
#    basis, what came of it (the value or the error), and HOW IT ENDED (the outcome). The outcome is the tag that
#    tells a model being trained where the act stands. So an entry is a lesson only when it carries one: an act
#    that went through ("ok", "already_done", "opened", "sealed", "noted", "done") is a pass, any other ending
#    (an error, a refusal, a cut) is a fail, and an entry with no outcome yet is not taken.
#    The journal is read forward from where the last reading stopped (state/training/eye_from_happenings.json),
#    a block at a time, so every act is offered once and nothing is read twice. Where it stopped is moved on
#    only by the caller, when every lesson of the block has been taught.
#  User intention (Andrew, 2026-12-03 21:03): "Everything that happens in the warp should become training data
#    after it has the tags to let the model being trained know where it stands". (20:49): "Everything that is done
#    by a model should train the eye on that task. EVERYTHING."
# ============================================================================
"""The warp's own journal read forward as lessons: each act that has its outcome, a pass or a fail."""
from __future__ import annotations

import json
from pathlib import Path

KEPT = "eye_from_happenings.json"
WENT_THROUGH = ("ok", "already_done", "opened", "sealed", "noted", "done")


def example_of(entry: dict):
    """Intention: one journal entry as a lesson, or None when it is not an entry, or has no verb or no outcome yet
    (no standing)."""
    if not isinstance(entry, dict):
        return None
    verb, outcome = str(entry.get("verb") or ""), str(entry.get("outcome") or "")
    if not verb or not outcome or "seq" not in entry:
        return None
    passed = outcome in WENT_THROUGH
    came_of_it = entry.get("value") if passed else {"error": entry.get("error"), "value": entry.get("value")}
    # Intention (BUILD_LOG 2602; Codex 771 via Muse 3056): the act's own receipt goes with its lesson, so what the Eye
    # was taught can be named receipt by receipt from the turn's result, not inferred from a cursor.
    return {"source": "journal", "output": f"journal:{entry['seq']}", "kind": f"did: {verb}", "model": "the warp",
            "passed": passed, "outcome": outcome, "receipt": str(entry.get("receipt") or ""),
            "instruction": f"{verb} on {entry.get('target', '')}\nbasis: {entry.get('basis', '')}",
            "response": json.dumps(came_of_it, sort_keys=True, default=str)}


class Happenings:
    """Intention: the journal read forward from where the last reading stopped, a block of lessons at a time."""

    def __init__(self, state) -> None:
        """Intention: the journal and the kept place in it; the place starts at the journal's beginning."""
        from warp2.record.kept_file import read_kept
        self.journal = Path(state) / "journals" / "continuous.jsonl"
        self.kept = Path(state) / "training" / KEPT
        self.at = int(read_kept(self.kept, lambda: {"at": 0})["at"])
        self.end = self.at

    def block(self, many: int) -> list:
        """Intention: the next `many` lessons from where the reading stands (fewer at the journal's end); where the
        block ends is remembered for `passed_by`."""
        found = []
        if not self.journal.is_file() or many <= 0:
            return found
        with self.journal.open("rb") as lines:
            lines.seek(self.at)
            while len(found) < many:
                line = lines.readline()
                if not line.endswith(b"\n"):
                    break   # Intention: the journal's end, or a line still being written - left for the next reading.
                self.end = lines.tell()
                try:
                    entry = json.loads(line)
                except ValueError:  # fault: ok - a line that is not an entry is passed by; the journal is not this file's to mend
                    continue
                made = example_of(entry)
                if made is not None:
                    found.append(made)
        return found

    def passed_by(self) -> None:
        """Intention: the block just read is done with - the next reading starts after it. Written whole."""
        from warp2.record.kept_file import write_kept
        self.at = self.end
        write_kept(self.kept, {"at": self.at})
