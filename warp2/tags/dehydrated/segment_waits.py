# WARP3/warp2/tags/dehydrated/segment_waits.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/segment_waits.py
#  Used by   : warp2/work/side/keep_kg_small.py (KeepKgSmallStep.body - the upkeep's receipt); tests.
#  Uses      : (stdlib) time, pathlib, re, datetime; the runner's journal (state/journals/continuous.jsonl) to
#              find when the warp itself was down.
#  Description:
#    HOW LONG EACH CLOSED SEGMENT OF THE KG'S LANE WAITED FOR ITS PAGE. A
#    segment closes (it is moved into the lane's archive and never written
#    again, so its file's last-written time is when it closed); the upkeep
#    (keep_the_kg_small) later writes it small and puts its page down. While
#    it waits, the KG's live small form cannot follow (live_small.py,
#    BUILD_LOG 2814) and the newer facts are held as plain rows. This says,
#    in the upkeep's receipt, each segment it paged and how many seconds it
#    had waited since it closed, and the one still waiting longest - so the
#    cost of the wait is seen before anyone changes the order of the work
#    (Muse 3379: "file the wait"; the protocol: measure first).
#    Nothing here changes what the upkeep does or when it runs.
#    BUILD_LOG 2819 (Muse 3390): each wait is said twice - the raw wait
#    (wall clock since close) and the warp-only wait (the same less the time
#    the runner was down: from its last journal line before an open_session
#    to that open_session). The raw number stays so the subtraction can be
#    checked; the warp-only number is the one to judge the warp by.
#    BUILD_LOG 2821 (Muse 3394): the receipt itself says "past_one_spacing"
#    for a warp-only wait longer than the upkeep's own measured spacing (the
#    middle of its last warp-only gaps between passes, read from the same
#    journal) - so a missed pass is flagged where the numbers live, not left
#    to a second read by hand. With no measured spacing nothing is flagged.
#    BUILD_LOG 2822 (Muse 3396): the flag is judged against a FIXED line
#    (upkeep_spacing_line.json beside this file: its seconds, the date it was
#    set and why), moved only by a stated decision - a line that moves with
#    what it measures cannot catch every pass slowing together. The measured
#    median stays in the receipt beside it (spacing_seconds). With no line
#    file the measured median is the line, as before.
#  User intention (Andrew, 2026-11-10 18:30): "The graph itself should be all
#    dehydrated. All of it." BUILD_LOG 2815.
# ============================================================================
"""How long each closed segment of the lane waited for its page."""
from __future__ import annotations

import re
import time
from datetime import datetime
from pathlib import Path

_STAMP = re.compile(r'"ts":"([^"]+)"')


class DownWindows:
    """Intention: the spans of time the runner was down, read from its own journal: each runs from the last
    line the old run wrote before an open_session to that open_session. A journal that cannot be read gives none, so the
    warp-only wait is then the raw wait (nothing is taken out that was not seen)."""

    def __init__(self, journal) -> None:
        """Intention: read the journal once, keeping only the times on either side of each open_session."""
        self.spans = []
        try:
            handle = open(journal, "r", encoding="utf-8", errors="replace")
        except OSError:  # fault: ok no journal (a new state, a test) means no down time seen
            return
        with handle:
            before = None
            for line in handle:
                # Intention: a new runner notes what the last one left unconfirmed BEFORE its open_session line
                # (journal 12-09: noted 05:08:52, opened 05:16:13). That note is the opening, not the old run.
                if '"unconfirmed_from_earlier_run"' in line:
                    continue
                stamp = _STAMP.search(line)
                if stamp is None:
                    continue
                at = _epoch(stamp.group(1))
                if at is None:
                    continue
                if '"open_session"' in line and before is not None and at > before:
                    self.spans.append((before, at))
                before = at

    def within(self, start: float, end: float) -> float:
        """Intention: how many seconds of start..end the runner was down."""
        return sum(max(0.0, min(end, hi) - max(start, lo)) for lo, hi in self.spans)


def _epoch(text: str):
    """Intention: a journal ts (ISO, with its zone) as seconds since the epoch; None when it is not one."""
    try:
        return datetime.fromisoformat(text).timestamp()
    except ValueError:  # fault: ok a line whose ts is not a time is skipped, not guessed
        return None


class UpkeepSpacing:
    """Intention: how far apart the upkeep's own passes have been, read from the runner's journal: the middle
    (median) of its last gaps between one pass and the next, less any time the runner was down in the gap. Fewer
    than three gaps seen gives None - too few to call a spacing, so nothing is flagged."""

    def __init__(self, journal, verb: str = "keep_the_kg_small", down: "DownWindows | None" = None,
                 last: int = 10) -> None:
        """Intention: read the journal once for the verb's own lines and keep the warp-only gaps between them."""
        self.seconds = None
        marker = f'"verb":"{verb}"'
        times = []
        try:
            handle = open(journal, "r", encoding="utf-8", errors="replace")
        except OSError:  # fault: ok no journal means no spacing measured, so nothing is flagged
            return
        with handle:
            for line in handle:
                if marker not in line:
                    continue
                stamp = _STAMP.search(line)
                at = _epoch(stamp.group(1)) if stamp is not None else None
                if at is not None:
                    times.append(at)
        gaps = [max(0.0, b - a - (down.within(a, b) if down is not None else 0.0))
                for a, b in zip(times, times[1:])][-last:]
        if len(gaps) >= 3:
            ordered = sorted(gaps)
            middle = len(ordered) // 2
            self.seconds = round(ordered[middle] if len(ordered) % 2 else
                                 (ordered[middle - 1] + ordered[middle]) / 2.0, 1)


class SpacingLine:
    """Intention (BUILD_LOG 2822, Muse 3396): the fixed line a warp-only wait is flagged against, read from its record
    file: {"seconds", "set_on", ...}. It moves only when someone writes a new number and date there. A file missing,
    unreadable or without a positive number gives none (seconds None), and the measured median is used instead."""

    def __init__(self, path=None) -> None:
        """Intention: read the line's record once; keep its seconds and the date it was set."""
        import json
        self.seconds = None
        self.set_on = None
        path = Path(__file__).with_name("upkeep_spacing_line.json") if path is None else Path(path)
        try:
            held = json.loads(path.read_text(encoding="utf-8"))  # fault: ok small record; bad gives none
        except (OSError, ValueError):  # fault: ok no line record means the measured median is the line
            return
        seconds = held.get("seconds") if isinstance(held, dict) else None  # fault: ok no number: median used
        if isinstance(seconds, (int, float)) and not isinstance(seconds, bool) and seconds > 0:
            self.seconds = float(seconds)
            self.set_on = held.get("set_on")


class SegmentWaits:
    """Intention: the closed segments not yet paged when the upkeep began, with when each closed; asked again after
    the upkeep, it says which were paged and how long each had waited."""

    def __init__(self, segments, record: dict) -> None:
        """Intention: each closed segment not in the record, with the time its file was last written (its close).
        A segment whose file cannot be read now is left out - it is counted next turn."""
        self.closed_at = {}
        for path in segments:
            path = Path(path)
            if path.name in record:
                continue
            try:
                self.closed_at[path.name] = path.stat().st_mtime
            except OSError:  # fault: ok a segment file gone or locked now is not measured this turn
                continue

    def after(self, record: dict, now: float | None = None, down: DownWindows | None = None,
              spacing: float | None = None, line: "SpacingLine | None" = None) -> dict:
        """Intention: {"paged": [{segment, waited_seconds, warp_only_seconds}], "still_waiting": n,
        "longest_waiting_seconds": s, "longest_waiting_warp_only_seconds": s} - the segments this turn put down,
        how long each waited since it closed (raw, and less the runner's own down time), and the oldest still
        waiting. Given the upkeep's measured spacing (BUILD_LOG 2821), each paged segment also says
        past_one_spacing, and the receipt says spacing_seconds and longest_waiting_past_one_spacing. Given a fixed
        line with seconds (BUILD_LOG 2822), the flags are judged against the line, and the receipt also says
        line_seconds and line_set_on; spacing_seconds stays the measured median."""
        now = time.time() if now is None else float(now)

        def warp_only(closed: float) -> float:
            """Intention: the wait since close less the seconds the runner was down in it."""
            taken = down.within(closed, now) if down is not None else 0.0
            return round(max(0.0, now - closed - taken), 1)

        paged = [{"segment": name, "waited_seconds": round(max(0.0, now - closed), 1),
                  "warp_only_seconds": warp_only(closed)}
                 for name, closed in sorted(self.closed_at.items()) if name in record]
        waiting = [closed for name, closed in self.closed_at.items() if name not in record]
        oldest = min(waiting) if waiting else None
        said = {"paged": paged, "still_waiting": len(waiting),
                "longest_waiting_seconds": round(now - oldest, 1) if waiting else 0.0,
                "longest_waiting_warp_only_seconds": warp_only(oldest) if waiting else 0.0}
        # Intention (BUILD_LOG 2821, Muse 3394): a warp-only wait past one measured spacing is flagged in the receipt.
        # Intention (BUILD_LOG 2822, Muse 3396): a fixed line, when there is one, is what the wait is judged against.
        fixed = line.seconds if line is not None else None
        bar = fixed if fixed is not None else spacing
        if bar is not None:
            for row in paged:
                row["past_one_spacing"] = row["warp_only_seconds"] > bar
            said["spacing_seconds"] = spacing
            said["longest_waiting_past_one_spacing"] = said["longest_waiting_warp_only_seconds"] > bar
        if fixed is not None:
            said["line_seconds"] = fixed
            said["line_set_on"] = line.set_on
        return said
