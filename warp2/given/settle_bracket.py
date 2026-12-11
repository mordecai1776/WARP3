# WARP3/warp2/given/settle_bracket.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/given/settle_bracket.py
#  Used by   : warp2/given/giver.py (Giver._settle, Giver._keep_skill - each
#              Eye touch of a try's tickets is bracketed here).
#  Uses      : warp2/control/inside.py (_process_memory: this process's
#              private and working memory, Windows counters);
#              warp2/record/swallowed.py (noted); warp2/record/intent_now.py
#              (the intent key of the step this runs inside, BUILD_LOG 2878);
#              stdlib json, os, time,
#              pathlib.
#  Description:
#    A PASSIVE MEASURE AROUND EACH GIVER SETTLEMENT. For every ticket the
#    Giver settles (the action pair taught through the WARP's Eye, then the
#    Eye saved) and every skill kept, one line goes into
#    state/diagnostics/giver_brackets.jsonl: when, which process, which
#    ticket (id, sub-task key, part, model), what was done (settled, no
#    point, failed), private memory before and after, and the seconds.
#    It forces nothing: no teaching, no save, no replay - it only reads the
#    memory counters around the work the try already does. So the record
#    can say how many settlements one do_work made and what each one cost,
#    which the whole-step grew_mb (BUILD_LOG 2857) cannot split.
#    A failure to measure or to write is said (noted) and never stops the
#    settlement.
#    A line with no step intent (join "inferred_pid_time") also says who
#    called it ("caller": the nearest frames outside this file) and why no
#    intent was there ("why_no_intent": which thread, and whether it is the
#    main thread), so the first such line can be traced to its non-step
#    caller while it stays out of the exact total (BUILD_LOG 2879, Codex 871).
#  User intention (Andrew, 2026-10-16 standing grant; defect rule 7: no
#    silent degradation). Asked on the relay by Codex 868 (via Muse 3550,
#    2026-12-11): a passive, ticket-keyed bracket of private bytes around a
#    naturally reached Eye save, without forced teaching. BUILD_LOG 2877.
# ============================================================================
"""One line per Giver settlement: the ticket, what was done, private memory before and after."""
from __future__ import annotations

import json
import os
import threading
import time
import traceback
from pathlib import Path

from warp2.record.intent_now import current
from warp2.record.swallowed import noted

NAME = "giver_brackets.jsonl"


def _private_mb():
    """Intention: this process's private memory in MB, or None where the platform cannot say."""
    try:
        from warp2.control.inside import _process_memory
        return _process_memory().get("private_mb")
    except Exception as exc:
        noted("warp2/given/settle_bracket.py:_private_mb", exc)
        return None


def _caller(depth: int = 6) -> list:
    """Intention: the nearest frames that led here, outside this file and contextlib, as "file:line func" (newest last)."""
    try:
        frames = [f for f in traceback.extract_stack()[:-1]
                  if not f.filename.replace("\\", "/").endswith(("given/settle_bracket.py", "contextlib.py"))]
        return [f"{Path(f.filename).as_posix().split('WARP3/')[-1]}:{f.lineno} {f.name}" for f in frames[-depth:]]
    except Exception as exc:
        noted("warp2/given/settle_bracket.py:_caller", exc)
        return []


def _why_no_intent() -> str:
    """Intention: why no step intent was there - a thread with no step context, or the main thread outside any step body."""
    thread = threading.current_thread()
    if thread is threading.main_thread():
        return "main thread, outside any Resume.step body"
    return f"thread {thread.name!r} is not the main thread; a step's intent does not pass into a new thread"


class Bracket:
    """Measures one Eye touch of one ticket and writes it as a line; use with `with`."""

    def __init__(self, state, what: str, ticket: dict) -> None:
        """Intention: where the line goes (the state's diagnostics), what is being done, and to which ticket."""
        self.path = Path(state) / "diagnostics" / NAME
        self.what = str(what)
        self.ticket = ticket or {}
        self.done = ""
        self.before = None
        self.started = 0.0

    def __enter__(self) -> "Bracket":
        """Intention: memory and the clock read just before the work."""
        self.before = _private_mb()
        self.started = time.monotonic()
        return self

    def __exit__(self, kind, error, trace) -> bool:
        """Intention: memory read just after, the line written; an error inside is said on the line and let through."""
        after = _private_mb()
        # Intention (BUILD_LOG 2878, Codex 869): the intent key of the step this
        # ran inside, written before that step's body began; its journal line
        # carries the same key as "receipt". With it the join is exact; without
        # it only pid+time is left, and the line says the join is inferred.
        step = current()
        row = {"intent": step.get("intent", ""), "step": step.get("verb", ""),
               "join": "exact_by_intent" if step.get("intent") else "inferred_pid_time",
               "at": round(time.time(), 3), "pid": os.getpid(), "what": self.what,
               "ticket": str(self.ticket.get("id") or ""), "key": str(self.ticket.get("key") or ""),
               "part": str(self.ticket.get("part") or ""), "model": str(self.ticket.get("model") or ""),
               "done": self.done or ("failed" if kind else "ok"),
               "before_mb": self.before, "after_mb": after,
               "grew_mb": (after - self.before) if isinstance(after, int) and isinstance(self.before, int) else None,  # fault: ok a memory the platform cannot read stays unknown (None), never a made-up 0 (Codex 869: keep missing values)
               "seconds": round(time.monotonic() - self.started, 3),
               "error": f"{kind.__name__}: {error}" if kind else ""}
        if not step.get("intent"):
            row["caller"] = _caller()
            row["why_no_intent"] = _why_no_intent()
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as out:
                out.write(json.dumps(row) + "\n")
        except Exception as exc:
            noted("warp2/given/settle_bracket.py:Bracket.__exit__", exc)
        return False
