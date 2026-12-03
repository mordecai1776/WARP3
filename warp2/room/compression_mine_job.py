# WARP3/warp2/room/compression_mine_job.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/compression_mine_job.py
#  Used by   : warp2/room/odd_jobs.py (JOBS - the list of odd jobs).
#  Uses      : warp2/room/odd_job.py (OddJob); warp2/room/mine.py (my_room);
#              warp2/mines/compression/dig.py (one reading at a time);
#              (stdlib) time, pathlib.
#  Description:
#    THE COMPRESSION MINE, DUG LIKE THE VAULT'S. One reading after another
#    while there is spare memory: the next knob at the next value on its
#    ladder, read on the warp's own files against the best, and the best moved
#    when it is proven (warp2/mines/compression/). It stops at its next safe
#    place when the room is wanted - a reading is one knob on one set of
#    samples, so stopping between readings loses nothing, and every reading is
#    kept for ever.
#    It sizes itself: a reading is taken on the samples that fit a tenth of
#    what a lift may take now, so the mine cannot take the machine low.
#  User intention (Andrew, 2026-11-29 15:19): "There should also be a mine for
#    the internal compression." BUILD_LOG 2427.
# ============================================================================
"""The compression mine, dug by the warp a reading at a time in spare memory."""
from __future__ import annotations

import time
from pathlib import Path

from warp2.room.odd_job import OddJob

# Intention: how long one stretch of reading lasts before the job looks at the room and the stop again - pace
# only; what is read is the same whatever it is.
STRETCH = 120.0   # fault: ok seconds between two looks at the room and the stop file


class DigTheCompression(OddJob):
    """Intention: the warp's own search for better ways of writing what it writes, dug a reading at a time."""

    name = "dig_the_compression"
    # Intention: every reading is sized to the room at the moment it is taken, so whatever is spare is enough.
    adapts = True

    def waits(self, state) -> bool:
        """Intention: there is work while any knob has a value on its ladder it has not read on today's samples -
        asked without taking a reading, so asking costs one look at the record."""
        from warp2.mines.compression import best as best_file
        from warp2.mines.compression.dig import _on, _read_already, ceiling_now, rows
        from warp2.mines.compression.home import mine_home
        from warp2.mines.compression.knobs import KNOBS, ladder
        from warp2.mines.compression.samples import chosen
        home = mine_home(Path(state))
        # Intention (BUILD_LOG 2432): the same ceiling the reading itself would use - what the mine's own measured
        # pace can read in the seconds one reading may take.
        ceiling = ceiling_now(Path(state), home)
        picked = [(name, path, min(size, ceiling), stamp) for name, path, size, stamp in chosen(Path(state))]
        if not picked:
            return False
        on, seen = _on(picked), _read_already(rows(home))
        held = best_file.read(Path(state))
        return any((name, value, on) not in seen for name in KNOBS for value in ladder(name, held[name]))

    def work(self, state, stop, say) -> None:
        """Intention: readings until there is nothing left to read or the stop is asked."""
        from warp2.mines.compression.dig import main
        while not stop():
            done = main(Path(state), self._stretch(), say=say)
            if not done or done[-1]["kind"] == "nothing left":
                return

    @staticmethod
    def _stretch() -> float:
        """Intention: how long the next stretch reads - a whole stretch with a gigabyte of room, proportionally
        shorter with less, never under a second, so the job looks at the room sooner when there is little of it."""
        from warp2.room.mine import my_room
        try:
            room = float(my_room())
        except Exception:  # fault: ok - the room cannot be read here; one plain stretch and it looks again
            return STRETCH
        return max(1.0, min(STRETCH, STRETCH * room / float(2 ** 30)))
