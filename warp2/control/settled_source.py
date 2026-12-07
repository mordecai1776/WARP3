# WARP3/warp2/control/settled_source.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/settled_source.py
#  Used by   : warp2/run.py (_Reload.asked between passes, _Reload.look from the card beat during a pass),
#              warp2/control/tests/test_a_settled_source_change_is_taken_up.py.
#  Uses      : stdlib time only.
#  Description:
#    WHEN A SOURCE CHANGE HAS SETTLED. The runner takes up a change to its own package only once the change has
#    stopped (BUILD_LOG 914: "unchanged between two pass ends"). With builders editing about hourly and passes of
#    up to 12.7 hours, that rule held tested changes one or two whole passes (BUILD_LOG 2779). This adds one more
#    way for a change to count as settled, and takes nothing away from the old one: no changed file was written
#    for QUIET_SECONDS.
#    The number comes from the record (Andrew's rule: limits come from what is measured). Measured 2026-12-07 over
#    the last 7 days of warp2 edits (edits within 5 minutes counted as one burst): a gap of 60 minutes came 7.7
#    times a day, 90 minutes 3.3, 120 minutes 1.9, 180 minutes 0.1. 120 minutes is a real lull that still comes
#    once or twice a day. Muse 3318 also offered a 6-hour cap; it is left out - it was a set number with no
#    measurement behind it, and the quiet time already comes daily.
#  User intention (Andrew, 2026-10-16): the warp reloads itself when its source changes. Project rule "smooth":
#    nothing waits in one big piece when it can go between the parts.
# ============================================================================
"""Says whether a change to the runner's own source has settled enough to reload for."""
from __future__ import annotations

import time

# Intention: measured from 7 days of edit gaps (see the header); re-measure if the builders' rhythm changes.
QUIET_SECONDS = 120 * 60


class SettledSource:
    """Intention: one rule - a change counts as settled once it has been quiet. It only says; the reload door in
    warp2/run.py decides what to do with what it says."""

    def __init__(self, quiet_seconds: float = QUIET_SECONDS) -> None:
        """Intention: the quiet time, given so a test can use a small one."""
        self.quiet_seconds = float(quiet_seconds)

    def why(self, loaded: tuple, now_snapshot: tuple, first_seen: float | None = None,
            now: float | None = None) -> str:
        """Intention: "" while the change is not settled (or there is none); otherwise the reason, in words.
        `loaded` and `now_snapshot` are warp2/run.py _source_snapshot tuples (path, mtime_ns, size); `first_seen`
        (when the runner first saw the change) goes into the words, so the record says how long it waited."""
        if tuple(loaded) == tuple(now_snapshot):
            return ""
        now = time.time() if now is None else float(now)
        written = [entry[1] / 1e9 for entry in set(now_snapshot) - set(loaded)]
        if not written:
            return ""  # fault: ok only files were removed - the burst rule in warp2/run.py still takes that up
        quiet = now - max(written)
        if quiet < self.quiet_seconds:
            return ""
        waited = f", first seen {(now - float(first_seen)) / 3600:.1f} hours ago" if first_seen else ""
        return f"the source changed and has been quiet for {int(quiet // 60)} minutes{waited}"
