# WARP3/projects/pop_growth_lab/lab/mine_watch.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/mine_watch.py
#  Used by   : the lab chain (a line the mine leaves when it is at its limit:
#              python -m pop_growth_lab.lab.mine_watch <seconds> <share seconds>); tests.
#  Uses      : lab/mine.py (panel, Standing, lines, goes_on, RESULTS, STEPS, STATE), lab/best.py (read); stdlib
#              sys, time, pathlib.
#  Description:
#    THE MINE'S LIMIT IS WORKED OUT AGAIN WHEN NEW DATA IS FOUND. When the mine reaches its limit it stops mining
#    and leaves this watch in the chain's list. The watch works the limit out again from the mine's lines and the
#    panel as it now stands (every Eye pair that holds rows of both answers; a pair with more rows is a new seat).
#    When there is something not yet read, the limit no longer stands: it writes the mine's line back and ends.
#    IT GIVES WAY: if another line is waiting in the list, the watch writes itself in again after it and ends, so
#    nothing waits behind it.
#    IT COSTS A THOUSANDTH: between looks it rests a thousand times as long as the look took, so however slow or
#    fast a look is, the watch uses a thousandth of what the mine would. No set wait.
#  User intention (Andrew, 2026-11-27 23:41): "We need the math limit to reevaluate when datasets or more data
#    is found".
# ============================================================================
"""Wait at the mine's limit until the data it was found with has changed; then put the mine back."""
from __future__ import annotations

import sys
import time
from pathlib import Path

from . import best as best_file
from . import mine

RESTS = 1000   # fault: ok the watch's share of the machine: it rests this many times as long as a look takes


def still_at_limit(results: Path, best_path: Path | None, seats: list | None, state: Path | None) -> bool:
    """Intention: whether the mine is at its limit for the best and the data as they are now - worked out from
    its lines and the panel as it stands (a seat with more rows, or a new seat, is not yet read: not at the limit)."""
    panel = mine.panel(state, Path(results).parent / "mine_seats.json") if seats is None else list(seats)
    return mine.Standing(mine.lines(results), best_file.read(best_path), panel).next()["do"] == "limit"


def others_wait(steps: Path, done: Path) -> bool:
    """Intention: whether a line other than a watch's is waiting in the chain's list."""
    try:
        ran = set(Path(done).read_text(encoding="utf-8").splitlines())
    except OSError:  # fault: ok no line has been run yet
        ran = set()
    waiting = [line for line in Path(steps).read_text(encoding="utf-8").splitlines() if line and not line.startswith("#") and line not in ran]
    return any("|pop_growth_lab.lab.mine_watch|" not in line for line in waiting)


def main(seconds: float, share: float, say=print, results: Path | None = None, best_path: Path | None = None,
         steps: Path | None = None, done: Path | None = None, seats: list | None = None, state: Path | None = mine.STATE,
         rest=time.sleep) -> str:
    """Intention: look; while the limit still stands and nothing else waits, rest and look again. What ended the
    watch is said and given back: "the data changed" (the mine's line is written back) or "gave way" (the watch's
    own line is written again after the waiting one)."""
    results = mine.RESULTS if results is None else Path(results)
    steps = mine.STEPS if steps is None else Path(steps)
    done = steps.with_name("lab_chain_done.txt") if done is None else Path(done)
    while True:
        began = time.monotonic()
        if not still_at_limit(results, best_path, seats, state):
            mine.goes_on(steps, seconds, share, moved=False)
            say(f"{time.strftime('%H:%M:%S')} the data the limit was found with has changed - the mine is put back to work it out again")
            return "the data changed"
        if others_wait(steps, done):
            mine.goes_on(steps, seconds, share, moved=False, at_limit=True)
            say(f"{time.strftime('%H:%M:%S')} another run is waiting - the watch gives way and takes its place again after it")
            return "gave way"
        rest((time.monotonic() - began) * RESTS)


if __name__ == "__main__":
    main(float(sys.argv[1]), float(sys.argv[2]))
