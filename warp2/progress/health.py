# WARP3/warp2/progress/health.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/progress/health.py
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
#    BUILD_LOG 3002: it also says how many vault look-ups were found broken
#    and made again (warp2/progress/vault_remakes.py). BUILD_LOG 3004: and
#    the last shelf re-read - files checked, how many not the same
#    (warp2/progress/shelf_reread.py).
# ============================================================================
from __future__ import annotations

import re
import time
from pathlib import Path

from warp2.progress import files
from warp2.progress.shelf_reread import shelf_reread
from warp2.progress.vault_remakes import vault_remakes

# Intention: the runner's own words about memory. `_TIGHT` is what it says now (BUILD_LOG 2439): the room is
# short, so the pass runs work that sizes itself - it is NOT waiting and must not be shown as paused. `_LOW` is
# what it said while it still waited, kept so a log from before this reads right. `_BACK` and `_MADE` are the room
# coming back.
_TIGHT = re.compile(r"Room is tight \((\d+) MB free")
_LOW = re.compile(r"Low free (?:RAM|commit headroom) \((\d+) MB\)")
_BACK = re.compile(r"(?:RAM|Commit headroom) recovered \((\d+) MB free\)")
_MADE = re.compile(r"Room was tight \((\d+) MB free")
# Intention (BUILD_LOG 2295): the line a lane writes when it starts. A wait said before it was said by a lane that
# has since been started again - that wait ended with that process, whatever its last line was.
_STARTED = re.compile(r"lane running:")
# Intention: a beat older than this is a lane that stopped beating — the same
# 120 s the cockpit's snapshot uses (warp2/ui/snapshot.py).
FRESH_SECONDS = 120.0


def _memory_said(log: str) -> dict:
    """Intention: how often the runner waited for memory, and the last free figure it said. Only what the lane
    that is running now has said counts as its last word: a lane stopped while it waited never writes that the
    memory came back, and its "waiting" stood in the window for hours after the restart (measured 2026-11-26:
    "Paused for memory" from a line written at 16:13, shown at 21:24 with the runner working)."""
    lows = _LOW.findall(log) + _TIGHT.findall(log)
    last = None
    for line in reversed(log.splitlines()):
        if _STARTED.search(line):
            break
        found = _TIGHT.search(line) or _LOW.search(line) or _BACK.search(line) or _MADE.search(line)
        if found:
            # Intention (BUILD_LOG 2439): tight and waiting are not the same thing. Tight means the room is short
            # and the pass is running the work that fits it; waiting only ever comes from a log written before the
            # warp stopped waiting at all.
            last = {"free_mb": int(found.group(1)), "waiting": bool(_LOW.search(line)),
                    "tight": bool(_TIGHT.search(line))}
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
                                    "when": str(status.get("when") or "")},
                "vault_remakes": vault_remakes(self.state),
                "shelf_reread": shelf_reread(self.state)}
