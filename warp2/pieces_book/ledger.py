# WARP3/warp2/pieces_book/ledger.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/ledger.py
#  Used by   : warp2/pieces_book/run.py; tests/.
#  Uses      : warp2/pieces_book/shelf.py (lines_of); (stdlib) json, time, pathlib.
#  Description:
#    THE LEDGER: ONE LINE FOR EVERY KEEPING. The file, when, its plain size,
#    its kept size, xz on the same bytes, which kinds of way kept what share of
#    its fields, how many ways came from the book and how many were mined new,
#    the candidates the miner tried, the share of fields the first guess had,
#    ways tried a field, and the seconds. It is how the shape of the data as a
#    whole shows over time and how it is seen whether the work to take a file
#    in is falling (Andrew 02:26, 02:41).
#  User intention (Andrew, 2026-11-18 16:03): "have it mine a little each run and a little
#    each time it saves something ... keep track of what holds what fields or
#    parts of combinations of fields". (02:41): "cover as much of the
#    permutation space that we can at the start because we don't know what
#    will pay off." BUILD_LOG 1655p.
# ============================================================================
"""One line for every keeping: sizes, ways, what was tried."""
from __future__ import annotations

import json
import time
from pathlib import Path

from warp2.pieces_book.shelf import lines_of

NAME = "ledger.jsonl"


class Ledger:
    """Intention: the lines of every keeping on one shelf, only ever added to."""

    def __init__(self, folder) -> None:
        """Intention: the ledger beside the shelf's kept forms."""
        self.path = Path(folder) / NAME

    def add(self, row: dict) -> dict:
        """Intention: one keeping written down with the time it was kept."""
        line = dict(row, at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        with open(self.path, "a", encoding="utf-8") as out:
            out.write(json.dumps(line) + "\n")
        return line

    def lines(self) -> list:
        """Intention: every keeping so far, oldest first."""
        return lines_of(self.path)
