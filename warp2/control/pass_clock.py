# WARP3/warp2/control/pass_clock.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/pass_clock.py
#  Used by   : warp2/control/status.py (status.json's workload "pass"),
#              warp2/control/supervisor.py (supervision.json "pass_slow"),
#              warp2/control/tests/test_a_long_pass_reads_slow.py, test_a_slow_pass_names_its_steps.py.
#  Uses      : state/work/phase_choices.jsonl (one row as each pass begins: its phase and when),
#              state/journals/continuous.jsonl (the last open_session, and each step's end and seconds, from its tail),
#              state/lanes/continuous.now.json via warp2/record/doing_now.py read_now (the step running now),
#              warp2/record/deadline.py (SPREAD_MULTIPLE, the same margin a step is given); stdlib only.
#  Description:
#    WHETHER THE PASS IN FLIGHT HAS RUN FAR PAST ITS OWN USUAL LENGTH. A step clock could not see a long pass:
#    on 2026-12-07 do_work ended clean under its usual time (3,846 s against 4,030) while the pass around it ran
#    12.7 hours, and status said "healthy" all along (BUILD_LOG 2779/2781). A pass is one phase of the action cycle
#    (warp2/work/phases.py), and the phases cost very different amounts (measured over 320 passes, Nov 22 - Dec 7:
#    wiring usual 10 min, improve 15, research 22, work 67, training 2.9 h), so each phase is timed against its OWN
#    past passes, never against one number set here.
#    Usual = the middle (median) of that phase's last RECENT passes, so it follows the work as it shifts (Muse 3319).
#    Line  = usual + SPREAD_MULTIPLE x the median distance from it - the same "spread times four" a step gets.
#    Read back over the record, this line calls 7-21% of each phase's passes slow: a temperature to read, not an
#    alarm. Read only; it changes nothing, ends nothing and restarts nothing.
#    A pass that reads slow also says what it spent its time on (Muse 3321, BUILD_LOG 2782): its NAMED longest steps
#    with their seconds (the step running now among them), the seconds inside steps, and the longest gap between
#    steps - so the note carries its own cause and no reader has to look it up again.
#  User intention (Andrew, 2026-10-31: "I want you to fix everything that is wrong"; project rule: limits come
#    from what is measured; temperatures, not bars).
# ============================================================================
"""Is the pass in flight far past its own usual length."""
from __future__ import annotations

import json
import statistics
import time
from pathlib import Path

# Intention: how many of a phase's own last passes make its usual length (recent enough to follow a change of work,
# enough to hold a middle). The fewest it needs before it says anything.
RECENT = 20
FEWEST = 3  # fault: ok - the same three runs warp2/record/deadline.py asks before it calls a verb "measured"
# Intention (Muse 3321: "the top 3 steps, each with its time"): how many of a slow pass's longest steps are named.
NAMED = 3
# Intention: how much of the journal's end is searched for the last open_session (as warp2/control/overdue.py reads).
TAIL_BYTES = 4 * 1024 * 1024


class PassBook:
    """Intention: the passes as the record already keeps them - each phase choice starts a pass, the next one ends it.
    Nothing new is written; state/work/phase_choices.jsonl keeps everything."""

    def __init__(self, state) -> None:
        """Intention: where the record lives."""
        self.state = Path(state)

    def rows(self) -> list:
        """Intention: (phase, began) for every pass, oldest first; a broken line is skipped."""
        out = []
        try:
            text = (self.state / "work" / "phase_choices.jsonl").read_text(encoding="utf-8")
        except OSError:  # fault: ok - no record is no passes; the reader says nothing
            return out
        for line in text.splitlines():
            try:
                row = json.loads(line)
                out.append((str(row["chosen"]), float(row["when"])))
            except (ValueError, KeyError, TypeError):
                continue
        return out

    def lengths(self, phase: str) -> list:
        """Intention: the lengths of this phase's finished passes, oldest first (a pass ends when the next begins)."""
        rows = self.rows()
        return [later - began for (name, began), (_, later) in zip(rows, rows[1:]) if name == phase and later > began]


class PassLine:
    """Intention: a phase's usual length and the line past it, from its own recent passes only."""

    def __init__(self, lengths: list, recent: int = RECENT) -> None:
        """Intention: the recent passes this line is drawn from."""
        self.recent = [float(x) for x in lengths[-int(recent):]]

    def known(self) -> bool:
        """Intention: too few passes say nothing."""
        return len(self.recent) >= FEWEST

    def usual(self) -> float:
        """Intention: the middle of the recent passes."""
        return float(statistics.median(self.recent))

    def line(self) -> float:
        """Intention: usual plus the step's spread multiple of the median distance from usual (deadline.py)."""
        from warp2.record.deadline import SPREAD_MULTIPLE
        middle = self.usual()
        spread = float(statistics.median([abs(x - middle) for x in self.recent]))
        return middle + float(SPREAD_MULTIPLE) * spread


def _journal_tail(state: Path) -> bytes:
    """Intention: the journal's last TAIL_BYTES (b"" when it cannot be read)."""
    journal = state / "journals" / "continuous.jsonl"
    try:
        with journal.open("rb") as handle:
            size = handle.seek(0, 2)
            handle.seek(max(0, size - TAIL_BYTES))
            return handle.read()
    except OSError:  # fault: ok - unreadable journal: nothing known from it
        return b""


class PassSteps:
    """Intention (Muse 3321; BUILD_LOG 2782): what a pass spent its time on, read from the journal it already keeps -
    each finished step since the pass began (it ends at its "ts", after its "seconds") and the step running now
    (lanes/continuous.now.json). Read only."""

    def __init__(self, state) -> None:
        """Intention: where the record lives."""
        self.state = Path(state)

    def done(self, since: float) -> list:
        """Intention: (verb, began, ended) of each step finished since the pass began, oldest first; a broken line
        is skipped. A step that began before the pass counts only its part inside it."""
        from datetime import datetime
        out = []
        for line in _journal_tail(self.state).splitlines():
            if b'"seconds"' not in line:
                continue
            try:
                row = json.loads(line)
                ended = datetime.fromisoformat(row["ts"]).timestamp()
                seconds, verb = float(row["seconds"]), str(row["verb"])
            except (ValueError, KeyError, TypeError):
                continue
            if ended > since:
                out.append((verb, max(since, ended - seconds), ended))
        return out

    def running(self, since: float, now: float):
        """Intention: (verb, began, now) of the step running now, or None when no step is said to be running."""
        from warp2.record.doing_now import read_now
        from warp2.record.kept_file import UnreadableKept
        try:
            row = read_now(self.state, "continuous") or {}
            verb, began = str(row["doing"]), float(row["since"])
        except (UnreadableKept, KeyError, TypeError, ValueError):  # fault: ok - no lane reading is no step running
            return None
        if not verb or began >= now:
            return None
        return (verb, max(since, began), now)

    def said(self, since: float, now: float) -> dict:
        """Intention: the NAMED longest steps (longest first, the running one marked), the seconds spent inside
        steps, and the longest gap between them (a slow pass made of waiting says so plainly)."""
        steps = self.done(since)
        now_step = self.running(since, now)
        every = steps + ([now_step] if now_step else [])
        longest = sorted(every, key=lambda s: -(s[2] - s[1]))[:NAMED]
        named = []
        for step in longest:
            row = {"verb": step[0], "seconds": round(step[2] - step[1], 1)}
            if step is now_step:
                row["running"] = True
            named.append(row)
        edge, gap, gap_from = since, 0.0, since
        for _, began, ended in sorted(every, key=lambda s: s[1]):
            if began - edge > gap:
                gap, gap_from = began - edge, edge
            edge = max(edge, ended)
        if now - edge > gap:
            gap, gap_from = now - edge, edge
        return {"longest_steps": named, "in_steps_seconds": round(sum(s[2] - s[1] for s in every), 1),
                "longest_gap": {"seconds": round(gap, 1), "from": round(gap_from, 3)}}


def _last_open(state: Path) -> float:
    """Intention: when the newest sitting opened (0.0 when none is in the journal's tail) - a pass chosen before it
    belongs to a runner that is gone, so no pass is in flight yet."""
    journal = state / "journals" / "continuous.jsonl"
    try:
        with journal.open("rb") as handle:
            size = handle.seek(0, 2)
            handle.seek(max(0, size - TAIL_BYTES))
            raw = handle.read()
    except OSError:  # fault: ok - unreadable journal: no sitting known, so the pass row stands as read
        return 0.0
    from datetime import datetime
    for line in reversed(raw.splitlines()):
        if b'"open_session"' not in line:
            continue
        try:
            return datetime.fromisoformat(json.loads(line)["ts"]).timestamp()
        except (ValueError, KeyError, TypeError):
            continue
    return 0.0


def pass_in_flight(state, now: float | None = None) -> dict:
    """Intention: the pass in flight - its phase, since, running seconds, its usual and line, how many times its
    usual it has run (the temperature) and whether it is past its line ("slow"); {} when no pass is in flight."""
    state = Path(state)
    now = time.time() if now is None else float(now)
    book = PassBook(state)
    rows = book.rows()
    if not rows:
        return {}
    phase, since = rows[-1]
    if since < _last_open(state):
        return {}
    out = {"phase": phase, "since": round(since, 3), "running_seconds": round(max(0.0, now - since), 1)}
    line = PassLine(book.lengths(phase))
    if not line.known():
        out["basis"] = "unmeasured"
        return out
    out.update({"basis": "measured", "passes": len(line.recent), "usual_seconds": round(line.usual(), 1),
                "line_seconds": round(line.line(), 1),
                "times_usual": round(out["running_seconds"] / max(line.usual(), 1e-9), 2)})
    out["slow"] = bool(out["running_seconds"] > out["line_seconds"])
    if out["slow"]:
        # Intention (Muse 3321; BUILD_LOG 2782): a slow pass names what took its time, only when it reads slow.
        out.update(PassSteps(state).said(since, now))
    return out
