# WARP2/warp2/webs/part_times.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/webs/part_times.py
#  Used by   : warp2/webs/builder.py (turn), warp2/webs/tests/test_webs_turn_times_each_part.py.
#  Uses      : the standard library only.
#  Description:
#    The clock of one webs turn. Each part of the turn (catch-up, use,
#    tasks, patterns, terms, meaning, web tags, labelled, oracle ...) is
#    timed, and its seconds go on the turn's receipt, so the next fix goes
#    to the slow part, not a guess. While a part runs, a small note names
#    it (state/webs/part_now.json). If a restart or a failure cuts the
#    turn, the note is left naming that part, and the next turn's receipt
#    says which part was cut and when it began — the lost work is named.
#  User intention (Andrew, 2026-10-16): improve the warp, most valuable fix
#    by cost per return; asked of Claude by Muse-784 (timing) and its
#    question back (name the part a restart cut).
# ============================================================================
from __future__ import annotations

import json
import os
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


class PartClock:
    """Times each part of one webs turn and names the part now running."""

    def __init__(self, state_dir):
        """Intention: the note's place, and what a cut turn before this one left in it."""
        self.note = Path(state_dir) / "webs" / "part_now.json"
        self.seconds: dict = {}
        self.cut = self._left_by_last_turn()

    def _left_by_last_turn(self):
        """Intention: the part an earlier turn was running when it ended unfinished, or None."""
        try:
            left = json.loads(self.note.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(left, dict) or left.get("finished") or not left.get("part"):
            return None
        return {"part": left["part"], "started": left.get("started", ""), "pid": left.get("pid")}

    def _write(self, body: dict) -> None:
        """Intention: the note written whole (a temp file, then replaced), so it is never half a note."""
        self.note.parent.mkdir(parents=True, exist_ok=True)
        temp = self.note.with_suffix(".tmp")
        temp.write_text(json.dumps(body), encoding="utf-8")
        os.replace(temp, self.note)

    @contextmanager
    def part(self, name: str):
        """Intention: one part timed; the note names it while it runs."""
        self._write({"part": name, "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                     "pid": os.getpid(), "finished": False})
        began = time.monotonic()
        try:
            yield
        finally:
            self.seconds[name] = round(time.monotonic() - began, 3)

    def done(self) -> None:
        """Intention: the turn ended whole — the note says so, and names no running part."""
        self._write({"part": "", "finished": True,
                     "ended": datetime.now(timezone.utc).isoformat(timespec="seconds")})

    def told(self) -> dict:
        """Intention: what goes on the receipt — each part's seconds, the slowest, and any cut part."""
        said = {"seconds": dict(self.seconds)}
        if self.seconds:
            said["slowest"] = max(self.seconds, key=self.seconds.get)
        if self.cut:
            said["cut_last_time"] = self.cut
        return said
