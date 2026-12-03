# WARP3/warp2/vault/mined/run.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/mined/run.py
#  Used by   : started by hand: python -m warp2.vault.mined.run <state folder> <seconds>
#  Uses      : warp2/vault/mined/{dig,home,points}.py; (stdlib) sys, time, pathlib.
#  Description:
#    THE LONG DIG, BY HAND. The warp itself only ever runs a few rows of a
#    run at each save and each bringing back (touch.py). This is for when a
#    person wants the mine carried a long way at once: it digs for the
#    seconds given, a stretch at a time, and says after each stretch how far
#    the mining is and what the vault holds.
#  User intention (Andrew, 2026-11-20 06:19): "It should just run a few lines of a box each time"
#    - so the long dig is not the warp's; it is kept as a hand tool, with
#    progress shown as it runs (2026-11-09: "things like this need visuals as
#    they run"). BUILD_LOG 0650c.
# ============================================================================
"""The mine dug for a long time by hand, saying how far it is as it goes."""
from __future__ import annotations

import sys
import time
from pathlib import Path

from warp2.vault.mined import points
from warp2.vault.mined.dig import dig
from warp2.vault.mined.home import mined_home

# Intention: how often progress is said - pace only; what is mined is the same whatever it is.
STRETCH = 30.0  # fault: ok seconds between two lines of progress


def main(state, seconds: float, say=print) -> dict:
    """Intention: the mine dug for `seconds` in stretches, a line of progress after each; the last stretch's word.

    Intention (BUILD_LOG 2425): THE LINE IS SAID WITH THE LINE ALONE. These two calls used to pass `flush=True`,
    which print takes and a caller's own `say` need not. The odd job that digs the mine hands its own `say` down
    here, and the mine died on its FIRST line of progress every time it was started - 45 of 48 starts between
    2026-11-27 and 2026-11-29, so nothing was mined for two days. Whether a line is flushed is the business of
    whoever writes it (the odd job's voice always flushes); the mine only says what it has to say."""
    home, began, got = mined_home(state), time.monotonic(), {}
    while time.monotonic() - began < seconds:
        got = dig(home, min(STRETCH, seconds - (time.monotonic() - began)))
        say(f"{time.strftime('%H:%M:%S')}  {got['starters']:,} starters, {got['points']:,} points added; the mining is at "
            f"{got.get('at')}; the vault holds {points.count(home):,} points in {points.room(home) / 2 ** 20:.2f} MB")
        if not got["starters"]:
            say(f"stopped: {got['stopped']}")
            break
    return got


if __name__ == "__main__":
    main(Path(sys.argv[1]), float(sys.argv[2]))
