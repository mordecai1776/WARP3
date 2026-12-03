# WARP3/warp2/pieces_book/choose.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/choose.py
#  Used by   : warp2/pieces_book/by_cut.py; tests/.
#  Uses      : warp2/pieces_book/{cuts,kept,state,named}.py; (stdlib) math, time.
#  Description:
#    WHICH CUT A FILE IS KEPT BY - PROVEN, NOT CHOSEN. Every cut that fits the
#    file is tried on a stretch from its start (a fresh book, the miner given a
#    share of the time), and what the stretch took against its plain size is
#    the cut's cost. The cheapest is the file's cut. The byte cut fits any file,
#    so every file has a way in. The stretch grows with the file the same way
#    the miner's does (the fourth root), so there is no set size.
#  User intention (Andrew, 2026-11-18 17:45): "it also covers itself and the kg ... all parts
#    of the warp." (04:03): "No one is able to chose just prove." BUILD_LOG 1800c.
# ============================================================================
"""Each fitting cut tried on a stretch; the cheapest is the file's cut."""
from __future__ import annotations

import math
import time

from warp2.pieces_book.cuts import CUTS, bytes_by, fields_by
from warp2.pieces_book.kept import write_file
from warp2.pieces_book.named import ORDER
from warp2.pieces_book.state import State


def _quiet(*said, **how) -> None:
    """Intention: a trial says nothing line by line; its one result is said by best_cut."""


def stretch_cost(name: str, fields, seconds) -> float:
    """Intention: what the start of a file takes by this cut, as a share of those fields' plain bytes."""
    part = fields[:max(fields.size // max(math.isqrt(math.isqrt(fields.size)), 1), 1)]
    got = write_file(part, part, 0, State(ORDER), _quiet, seconds)
    return (len(got["coded"]) + len(got["tails"])) / len(bytes_by(name, part))


def best_cut(raw: bytes, seconds: float, say=print) -> tuple:
    """Intention: (the cheapest fitting cut's name, each fitting cut's cost) - each tried in an even share of the time."""
    began, costs = time.time(), {}
    fits = {name: f for name in CUTS if (f := fields_by(name, raw)) is not None}
    for at, (name, f) in enumerate(fits.items()):
        share = max(seconds - (time.time() - began), 0) / (len(fits) - at)
        costs[name] = stretch_cost(name, f, share)
    best = min(costs, key=costs.get)
    say("   cuts tried: " + ", ".join(f"{n} {c * 100:.1f}%" for n, c in costs.items()) + f" -> {best}", flush=True)
    return best, costs
