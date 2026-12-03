# WARP3/warp2/house/residency.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/residency.py
#  Used by   : warp2/house/server.py (one line after every request it answers).
#  Uses      : warp2/house/keeper.py (own_bytes); stdlib json, os, time, pathlib.
#  Description:
#    THE HOUSE'S OWN RECORD OF WHAT IT HELD. After each request the house
#    writes one line to state/house/residency/<YYYY-MM-DD>.jsonl (UTC day):
#    when, what was asked (path and model), how it went (status), where the
#    model ran (the runner's own "where": CPU/GPU placement), every model
#    then held with its size and idle time, and the house process's working
#    set in MB. One file a day; nothing is ever overwritten or removed.
#    Each line also carries the house's own process id and the time the ask
#    came in beside the time it was answered, so a line can be tied to the
#    one house process and the one request it speaks for (BUILD_LOG 1974).
#    A line that cannot be written never stops the house from answering.
#    A failed ask's line keeps its reason ("why"), and a line whose asker
#    had hung up before the answer went says so ("asker_left") (BUILD_LOG 2138).
#    A failed ask's line also keeps its whole stack ("stack") (BUILD_LOG 2476).
#    A chat answer stopped at the asker's wait says so ("cut") (BUILD_LOG 2180).
#    The asker's id for one attempt, when it sent one, is kept unchanged as
#    "request_id", so a line is tied to its one ask by the id, never by the
#    nearest time; a line with no id says no id was sent (BUILD_LOG 2249).
#    "took" says the ask's seconds, split into loading and working (2268).
#    "run_small" says how the asked model was loaded - its small-fill counts
#    and whether FloatingLayerBuffer streamed it from disk (BUILD_LOG 2275).
#    line_for / house_said find the line for one id, or say "pending" while
#    the house has not written it yet (BUILD_LOG 2250).
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    The 17:57-18:55 UTC house growth to 15-20 GB on 2026-11-18 could not be
#    explained: no record said which model the house held, or where (Grok's
#    open question, carried by Muse-2021/2024). BUILD_LOG 1972.
# ============================================================================
"""One line per house request: what was asked, where it ran, what was held, how big the house was."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

# Intention (BUILD_LOG 2249): the header an asker names its one attempt by (warp2/house/client.py sends it,
# warp2/house/server.py reads it and hands it to the line).
REQUEST_ID_HEADER = "X-Warp-Request-Id"


class Residency:
    """Writes the house's residency line for each request it answers."""

    def __init__(self, state, own=None, clock=time.time, pid=None) -> None:
        """Intention: the folder the lines go in, how the house's size is read, the clock, and whose house this is."""
        if own is None:
            from warp2.house.keeper import own_bytes
            own = own_bytes
        self.folder = Path(state) / "house" / "residency"
        self.own, self.clock = own, clock
        self.pid = int(os.getpid() if pid is None else pid)

    def file_for(self, at: float) -> Path:
        """Intention: the day's file (UTC), so no file grows without end and none is overwritten."""
        return self.folder / (time.strftime("%Y-%m-%d", time.gmtime(at)) + ".jsonl")

    def note(self, path: str, model: str, status: int, where, held: list, asked_at=None, why=None, stack=None,
             asker_left: bool = False, cut: bool = False, request_id=None, took=None, run_small=None) -> bool:
        """Intention: one line for one answered request; False (and the house goes on) when it cannot be written.
        `at` is when it was answered, `asked_at` when the ask came in (None when not given), `pid` the house's own.
        Intention (BUILD_LOG 2138): `why` - the reason a failed ask failed, kept here too, since the asker may
        swallow it; `asker_left` - the asker had hung up before the answer could be sent.
        Intention (BUILD_LOG 2180): `cut` - the answer was stopped at the asker's wait (BUILD_LOG 2178), so a
        clean cut can be seen from the house's own record, apart from an asker who hung up.
        Intention (BUILD_LOG 2249): `request_id` - the id the asker minted for this one attempt, kept unchanged, so the
        asker's own record (a timeout, an error, an oracle line) is joined to this line by the id alone.
        Intention (BUILD_LOG 2268): `took` - the ask's seconds, and how many went to loading the model and to the answer.
        Intention (BUILD_LOG 2275, Codex 625): `run_small` - the asked model's own load record (layers run small or
        streamed from the book, and `floating_buffer`), so a timing is tied to the real loader path straight off."""
        at = self.clock()
        line = {"at": round(at, 3), "when": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at)),
                "asked_at": None if asked_at is None else round(float(asked_at), 3), "pid": self.pid,
                "path": str(path), "model": str(model or ""), "status": int(status),
                "where": where if isinstance(where, (str, int, float, list, dict, type(None))) else str(where),
                "held": list(held or []), "house_mb": round(int(self.own() or 0) / 2 ** 20, 1)}
        if why:
            # Intention (BUILD_LOG 2139b): the whole reason, as given - no set length cuts it (no hard caps).
            line["why"] = str(why)
        if stack:
            # Intention (BUILD_LOG 2476, Codex 724): a failed ask's whole stack (no locals, no prompt), kept whole,
            # so the place that failed is read from the house's own record, not only from an asker that may drop it.
            line["stack"] = str(stack)
        if asker_left:
            line["asker_left"] = True
        if cut:
            line["cut"] = True
        if request_id:
            line["request_id"] = str(request_id)
        if took:
            # Intention (BUILD_LOG 2268): the ask's time, and its split into loading the model and the answer itself.
            line["took"] = dict(took)
        if isinstance(run_small, dict) and run_small:
            line["run_small"] = dict(run_small)
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            with open(self.file_for(at), "a", encoding="utf-8") as out:
                out.write(json.dumps(line, default=str) + "\n")
            return True
        except Exception:  # fault: ok - a record that cannot be kept must not stop the house answering
            return False


# Intention (BUILD_LOG 2250): what an asker's record says when the house has not yet written the line for its id.
PENDING = "pending"


def line_for(state, request_id: str):
    """Intention (BUILD_LOG 2250): the house's residency line for this one attempt id, or None while none is written.

    Joined by the id alone - never by the nearest time (Codex 613/615). The newest day is read first, since an
    asker looks soon after its ask; a line that cannot be read is passed over.
    """
    if not request_id:
        return None
    wanted = str(request_id)
    folder = Path(state) / "house" / "residency"
    for day in sorted(folder.glob("*.jsonl"), reverse=True):
        try:
            text = day.read_text(encoding="utf-8", errors="replace")
        except OSError:  # fault: ok - a day being written is read again on the next look
            continue
        if wanted not in text:
            continue
        for row in text.splitlines():
            try:
                line = json.loads(row)
            except ValueError:  # fault: ok - a half-written last line is not this attempt's line
                continue
            if isinstance(line, dict) and line.get("request_id") == wanted:
                return line
    return None


def house_said(state, request_id: str) -> str:
    """Intention (BUILD_LOG 2250): how the house's line for this id went ("200", "500", "200 cut", ...) or "pending"."""
    line = line_for(state, request_id)
    if line is None:
        return PENDING
    said = str(line.get("status", ""))
    if line.get("cut"):
        said += " cut"
    if line.get("asker_left"):
        said += " asker_left"
    return said
