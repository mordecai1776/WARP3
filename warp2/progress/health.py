# WARP2/warp2/progress/health.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/progress/health.py
#  Used by   : warp2/progress/gather.py.
#  Uses      : warp2/progress/files.py; reads state/control/{watcher.beat,
#              restart.last.json, status.json}, state/lanes/{card.beat,
#              web.beat, web.log}.
#  Description:
#    Is the machine well: is the runner beating, is the watcher there, when
#    and why it last restarted, and how much memory is free — the last free
#    figure the runner said (web.log) and the last the watcher measured
#    (status.json), each with how old it is. Read only; it asks nothing.
#  User intention (Andrew, 2026-10-16): tonight's 381 MB and the restart that
#    left no window were invisible — "is the gui fit for the program".
# ============================================================================
from __future__ import annotations

import re
import time
from pathlib import Path

from warp2.progress import files

# Intention: the runner's own words when it waits for memory and when it has it back.
_LOW = re.compile(r"Low free (?:RAM|commit headroom) \((\d+) MB\)")
_BACK = re.compile(r"(?:RAM|Commit headroom) recovered \((\d+) MB free\)")
# Intention: a beat older than this is a lane that stopped beating — the same
# 120 s the cockpit's snapshot uses (warp2/ui/snapshot.py).
FRESH_SECONDS = 120.0


def _memory_said(log: str) -> dict:
    """Intention: how often the runner waited for memory, and the last free figure it said."""
    lows = _LOW.findall(log)
    last = None
    for line in reversed(log.splitlines()):
        found = _LOW.search(line) or _BACK.search(line)
        if found:
            last = {"free_mb": int(found.group(1)), "waiting": bool(_LOW.search(line))}
            break
    return {"waits": len(lows), "lowest_mb": min((int(x) for x in lows), default=None), "last": last}


def _watcher(beat: str, age) -> dict:
    """Intention: the watcher's state from its beat file ("pid time state"), and whether the beat is fresh."""
    parts = beat.split()
    return {"state": parts[2] if len(parts) > 2 else "", "beat_age": age,
            "alive": age is not None and age <= FRESH_SECONDS}


class Health:
    """How the machine is, from the files it writes about itself."""

    def __init__(self, state, clock=time.time) -> None:
        """Intention: where the control and lane files are, and the clock to age them by."""
        self.state = Path(state)
        self.clock = clock

    def read(self) -> dict:
        """Intention: runner, lanes, watcher, last restart and memory, each with its age."""
        now = self.clock()
        control, lanes = self.state / "control", self.state / "lanes"
        card, web = files.age_seconds(lanes / "card.beat", now), files.age_seconds(lanes / "web.beat", now)
        restart = files.json_file(control / "restart.last.json") or {}
        status = files.json_file(control / "status.json") or {}
        from warp2.work.memory_gate import free_commit_bytes, free_physical_bytes
        ram, commit = free_physical_bytes(), free_commit_bytes()
        samples = files.tail_rows(self.state / "work" / "picture_device.jsonl", 65536)
        image = next((row for row in reversed(samples) if row.get("event") == "size"), {})
        image_age = max(0.0, now - image["t"]) if isinstance(image.get("t"), (int, float)) else None
        return {"runner_alive": card is not None and card <= FRESH_SECONDS, "runner_beat_age": card,
                "memory_current": {"free_mb": ram // 2**20 if ram is not None else None,
                                   "commit_free_mb": commit // 2**20 if commit is not None else None,
                                   "at": now},
                "image_memory": {"private_mb": image.get("private_mb"), "age_seconds": image_age,
                                 "cascade_tags": image.get("cascade_tags")},
                "web_alive": web is not None and web <= FRESH_SECONDS,
                "watcher": _watcher(files.text(control / "watcher.beat"),
                                    files.age_seconds(control / "watcher.beat", now)),
                "restart": {"when": str(restart.get("when") or ""), "why": str(restart.get("why") or ""),
                            "outcome": str(restart.get("outcome") or ""), "seconds": restart.get("seconds")},
                "memory_said": _memory_said(files.text(lanes / "web.log")),
                "memory_measured": {"free_mb": status.get("memory_free_mb"),
                                    "total_mb": status.get("memory_total_mb"),
                                    "when": str(status.get("when") or "")}}
