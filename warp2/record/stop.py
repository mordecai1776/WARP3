# WARP2/warp2/record/stop.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/stop.py
#  Used by   : warp2/record/pathway.py (checked before every action),
#              warp2/record/supervisor.py (a raised STOP kills the child).
#  Uses      : warp2/util.py (atomic_write_bytes, ensure_dir, now_iso); stdlib
#              json, os, pathlib.
#  Description:
#    The stop state, and only the state. Lives OUTSIDE the synced tree, with a
#    small visible mirror inside it so a person can see — or drop — a halt by
#    hand. Knows nothing about processes; terminating them is the supervisor's
#    job.
#  User intention (Andrew):
#    "Stop is a kill switch, never a cooperative flag." Two measured lessons
#    from WARP are built in. (1) The runtime state must not live in the synced
#    folder — locks written into OneDrive were an incident of their own.
#    (2) The suite itself once raised the REAL stop three times and Andrew was
#    told he had done it; so the runtime home is resolved from one function that
#    a test harness can point somewhere else, and nowhere else.
# ============================================================================
from __future__ import annotations

import json
import os
from pathlib import Path

from warp2.util import atomic_write_bytes, ensure_dir, now_iso

RUNTIME_ENV = "WARP2_RUNTIME_DIR"


# Intention: the ONE resolver for volatile runtime state. Everything that is not
# a durable record — stop, process ownership, leases — resolves through here, so
# there is exactly one thing to point elsewhere in a test and exactly one place
# that can put runtime state somewhere it must never be.
def runtime_dir() -> Path:
    override = os.environ.get(RUNTIME_ENV)
    if override:
        return ensure_dir(Path(override))
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return ensure_dir(Path(local) / "WARP2")
    return ensure_dir(Path(os.path.expanduser("~")) / ".local" / "state" / "warp2")


class Stop:
    """Is the warp halted, who halted it, and when.

    Intention: state, not action. `raised()` is the only question the pathway
    asks, and it is asked before every single action — a stop that is checked
    once at the top of a loop is a stop that arrives after the damage.
    """

    def __init__(self, mirror: Path | None = None) -> None:
        """Intention: the stop flag lives in the runtime folder; an optional mirror sits where a person can see it."""
        self.path = runtime_dir() / "STOP.json"
        # Intention: the deliberate in-tree exception. A tiny flag a person can
        # SEE beside the workspace it stops, and delete with a mouse. It is a
        # mirror of the authority, never the authority itself.
        if mirror:
            m = Path(mirror)
            self.mirror = (m / "STOP.json") if (m.is_dir() or not m.suffix) else m
        else:
            self.mirror = None

    def raised(self) -> bool:
        """Intention: is the stop raised, in the runtime flag or the mirror."""
        return (self.path.is_file() if self.path else False) or (self.mirror.is_file() if self.mirror else False)

    def record(self) -> dict:
        """Intention: what the raised stop flag says (reason, time), or empty if it is not raised."""
        for candidate in (self.path, self.mirror):
            if candidate and candidate.is_file():
                try:
                    return json.loads(candidate.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    return {"reason": "unreadable stop flag", "ts": ""}
        return {}

    # Intention: raise the halt BEFORE anything is terminated, so a process that
    # dies and restarts comes back to a raised stop instead of racing back into
    # the work it was killed for.
    def raise_stop(self, reason: str, by: str = "user") -> dict:
        record = {"reason": reason, "by": by, "ts": now_iso()}
        raw = json.dumps(record, sort_keys=True).encode("utf-8")
        atomic_write_bytes(self.path, raw)
        if self.mirror:
            atomic_write_bytes(self.mirror, raw)
        return record

    # Intention: resuming is explicit and attributed. A launcher that clears the
    # stop silently on start would undo the only control that always works.
    def clear(self, by: str = "user") -> dict:
        record = self.record()
        for candidate in (self.path, self.mirror):
            if candidate and candidate.exists():
                try:
                    candidate.unlink()
                except OSError:
                    # Some filesystems refuse the delete. Retire it instead of
                    # leaving a live stop that nobody can lift.
                    candidate.rename(candidate.with_suffix(candidate.suffix + ".cleared"))
        return {"cleared": record, "by": by, "ts": now_iso()}


# Every place a halt is mirrored inside the tree. One list, here.
#
# Intention: TWO MIRRORS GREW AND NOBODY OWNED BOTH. `Stop` mirrors the halt to
# whichever single path its caller names, and two callers named different ones:
# the cockpit `state/STOP.json`, the pathway and the image rounds
# `state/locks/stop.flag`. Raising is safe either way, because every raise also
# writes the one authority outside the tree. LIFTING IS NOT. `clear()` unlinks
# only its own mirror, so the cockpit's RESUME button left the pathway's mirror
# lying there and the machine stayed stopped with nothing on screen saying so.
# `warp2/run.py` already had to clear both by hand, one line each, which is the
# duplication that says the knowledge belongs somewhere.
MIRRORS = ("STOP.json", "locks/stop.flag")


class Halt:
    """The stop as a person uses it: raised everywhere, lifted everywhere.

    Intention: one button, one meaning. Anything a person can press to stop the
    machine, and anything they can press to start it again, goes through this —
    so a Resume that leaves the machine stopped is not possible to write.
    """

    def __init__(self, state: Path | str) -> None:
        """Intention: one Stop for each place the stop flag is kept, so raise and lift reach all of them."""
        self.state = Path(state)
        self.flags = [Stop(mirror=self.state / where) for where in MIRRORS]

    def raised(self) -> bool:
        """Whether the machine is halted, by any mirror or the authority."""
        return any(flag.raised() for flag in self.flags)

    def record(self) -> dict:
        """Why it was halted and by whom, if it is."""
        for flag in self.flags:
            found = flag.record()
            if found:
                return found
        return {}

    def raise_stop(self, reason: str, by: str = "user") -> dict:
        """Halt the machine, and leave the reason where a person will find it."""
        record = {}
        for flag in self.flags:
            record = flag.raise_stop(reason, by=by)
        return record

    def clear(self, by: str = "user") -> dict:
        """Lift the halt from every mirror, not just the one this caller knows."""
        record = self.record()
        for flag in self.flags:
            flag.clear(by=by)
        return {"cleared": record, "by": by, "ts": now_iso()}

    def says(self) -> str:
        """Where the machine stands, in the words a person would use."""
        if not self.raised():
            return ""
        record = self.record()
        why = str(record.get("reason") or "somebody stopped it")
        return f"stopped — {why}"
