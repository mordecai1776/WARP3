# WARP3/warp2/control/turn_given.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/turn_given.py
#  Used by   : warp2/work/side/turns.py (SideTurns._run writes it as a step
#              starts), warp2/control/overdue.py (step_in_flight reads it).
#  Uses      : warp2/record/kept_file.py (read_kept, write_kept); stdlib time,
#              pathlib.
#              Kept in warp2/control (an empty package) so the status reads it
#              without loading the side lane.
#  Description:
#    The turn the side lane gave the step it is running now: which step, when
#    it began and how many seconds its turn clock was set to. One small file,
#    state/work/side_turn_given.json, overwritten at each step's start. It lets
#    a reader in another process (the status, the supervisor) time a step that
#    has no measured usual time yet against the turn it was actually given.
#  User intention (Andrew, 2026-10-31: "I want you to fix everything that is
#    wrong"). Measured 2026-12-02 (BUILD_LOG 2516): write_notes_on_the_sources,
#    on its first turn ever, held the runner 4,220 s while status said
#    "healthy" - an unmeasured step was never called overdue.
# ============================================================================
"""The turn the side lane gave the step it is running now."""
from __future__ import annotations

import time
from pathlib import Path

# Intention: the file's name under the state folder.
RELATIVE = Path("work") / "side_turn_given.json"


def note_turn_given(state, verb: str, turn_seconds: float, now: float | None = None) -> None:
    """Intention: say which step began and the seconds its turn was given. Never stops the step: a file that will
    not write only leaves the readers without this word."""
    from warp2.record.kept_file import write_kept
    row = {"verb": str(verb), "since": float(time.time() if now is None else now),
           "turn_seconds": round(float(turn_seconds), 3)}
    try:
        write_kept(Path(state) / RELATIVE, row)
    except OSError:  # fault: ok - a reader without this word times the step as before; the step itself goes on
        return


def turn_given(state) -> dict:
    """Intention: the last word written - {verb, since, turn_seconds} - or {} when there is none. An unreadable word
    is no word: the step is then timed as before, never called overdue on a guess."""
    from warp2.record.kept_file import UnreadableKept, read_kept
    try:
        row = read_kept(Path(state) / RELATIVE, {})
    except UnreadableKept:  # fault: ok - no word, so the status times the step as it did before this file existed
        return {}
    if not isinstance(row, dict) or not row.get("verb"):
        return {}
    return {"verb": str(row["verb"]), "since": float(row.get("since") or 0.0),
            "turn_seconds": float(row.get("turn_seconds") or 0.0)}
