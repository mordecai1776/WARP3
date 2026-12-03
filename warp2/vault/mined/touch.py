# WARP3/warp2/vault/mined/touch.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/mined/touch.py
#  Used by   : warp2/pieces_book/warp_turn.py; warp2/corpus/convert/state_text.py; warp2/corpus/kinds/keep.py;
#              warp2/work/loop.py (quiet - a pass that closed nothing, 2026-11-21); tests/.
#  Uses      : warp2/vault/mined/{dig,home,points}.py; warp2/pieces_book/ledger.py (Ledger).
#  Description:
#    EVERY SAVE AND EVERY BRINGING BACK ADDS A LITTLE TO THE VAULT: A FEW
#    ROWS OF A RUN. A keeper calls `touched`; the mine runs the next few rows
#    of the starter it is at (dig.few) and puts their paying numbers in the
#    vault. Nothing is timed and nothing waits: a save and a reading do the
#    same small thing, so neither is slowed by more than those rows. When
#    the mining goes on to a new permutation, a line is written in the
#    vault's ledger (ledger.jsonl): when, where the mining now is, and the
#    points and bytes the vault then held - how the vault has grown can be
#    read from it.
#  User intention (Andrew, 2026-11-20 03:35): "each time something is saved or brought back it
#    should be adding a bit more to the vault". (06:19): "It should just run
#    a few lines of a box each time". BUILD_LOG 0345v, 0650c.
# ============================================================================
"""A save or a bringing back told to the mine: a few rows of the run it is at, added to the vault."""
from __future__ import annotations

from warp2.vault.mined import points
from warp2.vault.mined.dig import few
from warp2.vault.mined.home import mined_home

SAVED, BACK, QUIET = "saved", "brought back", "a quiet pass"
FEW = 3  # fault: ok Andrew 2026-11-20 06:19: "a few lines of a box each time" - a row for each of the three boxes


def touched(state, took: float, saved: bool) -> dict:
    """Intention: one save (or one bringing back) told to the mine - a few rows run; what was done. `took` (how
    long the keeper's own work took) is not used to decide anything now; keepers still hand it over."""
    return _rows(state, SAVED if saved else BACK)


def quiet(state) -> dict:
    """Intention (Andrew 2026-11-21 18:24, "do it all" - Claude's list, "the mine moves in quiet stretches too"): a
    pass of the loop that closed nothing is told to the mine like a save - the same few rows, never a long dig - so
    the vault grows while nothing is being saved."""
    return _rows(state, QUIET)


def _rows(state, why: str) -> dict:
    """Intention: the few rows run and the ledger told when the mining moved on to a new permutation."""
    home = mined_home(state)
    got = dict(few(home, FEW), why=why)
    if got["rows"] and got["at"]["setting"] != got["ran"]["setting"]:
        from warp2.pieces_book.ledger import Ledger
        Ledger(home).add({"why": "the mining went on to a new permutation", "mining_at": got["at"], "points_in_all": points.count(home),
                          "bytes_in_all": points.room(home)})
    return got
