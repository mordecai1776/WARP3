# WARP2/projects/behemoth_eye/eye/carried_tally.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/carried_tally.py
#  Used by   : eye/warp_eye.py (WarpEye._now, after every "look" moment).
#  Uses      : (stdlib) json, time, pathlib.
#  Description:
#    The live count muse-617 asked for before any change to the cascade:
#    of the sub-concepts that fired on a look, how many had a parent fire
#    in the same cycle or earlier, and how many had EVERY parent fire that
#    early (parent-unserved: no parent can read them in that cascade). Each
#    look adds one short line to state/models/eye/carried_tally.jsonl, with
#    the names, so one concrete parent and sub-concept pair can be picked
#    to try a later read on. Observation only: nothing reads this file to
#    decide, learn or fire. Kept, never trimmed (Andrew: keep everything).
#  User intention (Andrew, muse-464, 2026-10-23): "We also need to make sure
#    that the subconcept network systems connects in a way that works."
# ============================================================================
"""One line per look: how many sub-concepts fired, and how many no parent could read."""
from __future__ import annotations

import json
import time
from pathlib import Path

NAME = "carried_tally.jsonl"


def count(now: dict) -> dict:
    """Intention: a look moment's carried book turned into plain counts, with the names behind them."""
    carried = now.get("carried") or {}
    fired = sorted(n for n, r in carried.items() if r.get("fired"))
    early = {n: list(carried[n].get("parents_fired_first") or []) for n in fired
             if carried[n].get("parents_fired_first")}
    unserved = sorted(n for n in (now.get("parent_unserved") or []) if n in fired)
    silent = sorted(n for n in fired if not carried[n].get("carries"))
    return {"at": float(now.get("at") or time.time()), "piece": now.get("piece"),
            "quiet": bool(now.get("quiet")), "fired": len(fired), "parent_first": len(early),
            "parent_unserved": len(unserved), "silent": len(silent),
            "early": early, "unserved": unserved, "silent_names": silent}


class CarriedTally:
    """The kept list of per-look counts, beside the Eye."""

    def __init__(self, home) -> None:
        """Intention: the file lives in the Eye's own folder; with no folder nothing is kept."""
        self.path = (Path(home) / NAME) if home is not None else None

    def add(self, now: dict) -> None:
        """Intention: a look with at least one fired sub-concept adds one line; anything else adds nothing."""
        if self.path is None or now.get("kind") != "look":
            return
        line = count(now)
        if not line["fired"]:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as out:
            out.write(json.dumps(line, ensure_ascii=False) + "\n")

    def share(self) -> dict:
        """Intention: over every kept look, the share of fired sub-concepts that were parent-unserved."""
        fired = unserved = first = looks = 0
        if self.path is not None and self.path.is_file():
            for raw in self.path.read_text(encoding="utf-8").splitlines():
                try:
                    row = json.loads(raw)
                except ValueError:
                    continue
                looks += 1
                fired += int(row.get("fired", 0))
                first += int(row.get("parent_first", 0))
                unserved += int(row.get("parent_unserved", 0))
        return {"looks": looks, "fired": fired, "parent_first": first, "parent_unserved": unserved,
                "share_unserved": (unserved / fired) if fired else None}
