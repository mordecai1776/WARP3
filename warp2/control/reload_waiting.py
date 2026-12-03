# WARP3/warp2/control/reload_waiting.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/reload_waiting.py
#  Used by   : warp2/work/side/turns.py (SideTurns.take_round ends a round early for it).
#  Uses      : stdlib pathlib only. Reads state/locks/reload.flag (written by warp2/run.py reload_runner, by the
#              runner itself, and by builders). It never takes the flag - warp2/run.py _Reload does that.
#  Description:
#    Says whether a reload has been asked for and this round has not yet made way for it. A training round takes
#    every due side step and the reload door is only looked at between passes, so a reload asked during a round
#    waited the whole round. The round asks here between its steps and ends early, once for each asking.
#  Seen (2026-12-02): a reload asked at 21:41 UTC was still waiting at 22:05 behind a round that began at 19:59.
#  User intention (Andrew, 2026-12-02 16:40, after being told a reload can wait hours behind a training round):
#    "can you improve it". Project rule "smooth": nothing waits in one big piece when it can go between the parts.
# ============================================================================
"""Whether a round should make way for a reload that has been asked for."""
from __future__ import annotations

from pathlib import Path


class ReloadWaiting:
    """Intention: one look at the reload flag for the side turns, which remembers which asking it has already
    made way for - so a reload that is being held (warp2/control/watcher_alive.py) shortens one round, not all."""

    def __init__(self, state) -> None:
        """Intention: where the flag is; nothing made way for yet."""
        self.flag = Path(state) / "locks" / "reload.flag"
        self._made_way_for = None

    def asked(self) -> bool:
        """Intention: True while a reload is asked for and not yet taken."""
        return self.flag.exists()

    def ends_the_round(self) -> bool:
        """Intention: True once for each asking (told apart by when the flag was written); False when there is no
        flag, or this asking has already ended a round."""
        if not self.flag.exists():
            return False
        # Intention: a flag taken between the two looks raises here; the round's own look says it and goes on.
        written = self.flag.stat().st_mtime_ns
        if written == self._made_way_for:
            return False
        self._made_way_for = written
        return True
