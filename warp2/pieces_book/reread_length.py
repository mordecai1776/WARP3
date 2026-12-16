# WARP3/warp2/pieces_book/reread_length.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/reread_length.py
#  Used by   : warp2/pieces_book/reread.py (_finish writes read_seconds; due() rests by it);
#              warp2/progress/shelf_reread.py (the card's "took" and "stale" words).
#  Uses      : (nothing outside the standard library).
#  Description:
#    THE LENGTH OF A FINISHED SHELF RE-READ, two numbers never mixed into one:
#    its wall time (first answer to its end, waits for other work included)
#    and its reading time (the summed seconds each file took to read back -
#    the work's own cost). The rest before the next re-read and the "stale"
#    line are set from the reading time. When the reading time was not
#    measured for every answer, the wall time is used and the basis SAYS so;
#    it is never swapped in silently. Read only: numbers from a record.
#  User intention (Andrew's protocol: measure it, show it; temperatures, not
#    bars; Muse 3859 on BUILD_LOG 3006, her own view): "Rest between re-reads:
#    set from summed read seconds ... Wall time still goes on the face, apart
#    ... If summed read seconds are missing, say 'not measured'."
# ============================================================================
"""A finished re-read's wall time and reading time, and which one sets its rest."""
from __future__ import annotations

# Intention: the words naming which length a rest or stale line was set from.
READING, WALL = "reading", "wall time (reading not measured)"


def read_seconds_of(rows) -> float | None:
    """Intention: the summed seconds every answer took to read back; None when any answer has no measured seconds
    (a partial sum would understate the work and make the rest too short)."""
    rows = list(rows)
    if not rows or any(not isinstance(r.get("seconds"), (int, float)) for r in rows):
        return None
    return round(sum(float(r["seconds"]) for r in rows), 3)


def wall_seconds_of(record: dict) -> float | None:
    """Intention: the record's wall length, ended_at less began_at; None when either is missing."""
    began, ended = record.get("began_at"), record.get("ended_at")
    if not isinstance(began, (int, float)) or not isinstance(ended, (int, float)):
        return None
    return max(float(ended) - float(began), 0.0)


def base_of(record: dict) -> tuple:
    """Intention: (seconds, basis) the rest and the stale line are set from - the reading time when measured, else
    the wall time named as such, else (None, "not measured")."""
    reading = record.get("read_seconds")
    if isinstance(reading, (int, float)):
        return max(float(reading), 0.0), READING
    wall = wall_seconds_of(record)
    if wall is not None:
        return wall, WALL
    return None, "not measured"
