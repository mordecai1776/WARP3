# WARP3/warp2/room/peaks.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/peaks.py
#  Used by   : warp2/record/supervisor.py (what a step needs before it starts;
#              its peak kept after).
#  Uses      : warp2/record/kept_file.py.
#  Description:
#    The most memory each step's child was measured to use, kept in
#    state/room/peaks.json. What a step needs next time is its last peak, or
#    more when it used more before - halfway between, so a step made smaller
#    (split into pieces) is believed after a few runs, and a step that grew is
#    believed at once. A step never measured needs nothing known yet.
#    Steps run inside the runner are kept as "inline:<verb>", with what they
#    grew the runner by (BUILD_LOG 1482).
#  User intention (Andrew, 2026-11-09 17:45): "get the ram use down to
#    reasonable levels and get it to be adaptive to what it has access to."
#    (BUILD_LOG 1481.)
# ============================================================================
"""The measured peak memory of each step, kept between runs."""
from __future__ import annotations

from pathlib import Path


class Peaks:
    """Each step's measured peak, and what it needs next time."""

    def __init__(self, path) -> None:
        """Intention: the file the peaks live in; read when asked."""
        self.path = Path(path)

    def _all(self) -> dict:
        """Intention: every step's record; nothing kept is a fresh start."""
        from warp2.record.kept_file import UnreadableKept, read_kept
        try:
            return dict(read_kept(self.path, {}))
        except UnreadableKept:  # fault: ok - an unreadable record is measured again
            return {}

    def need(self, verb: str) -> int:
        """Intention: the bytes this step is expected to need; nought when it was never measured."""
        return int((self._all().get(str(verb)) or {}).get("need", 0))

    def record(self, verb: str, peak: int, room: int = 0) -> dict:
        """Intention: one measured peak kept; the need moves to it, halfway down or all the way up."""
        from warp2.record.kept_file import write_kept
        peak = max(0, int(peak))
        everything = self._all()
        was = int((everything.get(str(verb)) or {}).get("need", 0))
        # Intention (BUILD_LOG 1482): a step that took nothing this time lowers what it needs halfway, as any smaller
        # peak does; one never measured and taking nothing is not written down.
        if peak <= 0 and was <= 0:
            return {}
        need = peak if peak >= was or was <= 0 else (was + peak) // 2
        row = {"need": need, "last": peak, "room": int(room), "runs": int((everything.get(str(verb)) or {}).get("runs", 0)) + 1}
        everything[str(verb)] = row
        try:
            write_kept(self.path, everything)
        except OSError:  # fault: ok - the peak is measured again next run
            pass
        return row
