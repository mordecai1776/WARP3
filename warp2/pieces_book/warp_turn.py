# WARP3/warp2/pieces_book/warp_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/warp_turn.py
#  Used by   : warp2/work/side/pieces_book.py (PiecesBookStep - the child body and the stand-in); tests/.
#  Uses      : warp2/pieces_book/{by_cut,cuts,turn,shelf,vault_way,timing}.py; warp2/store/store.py (store_home); warp2/record/kept_file.py
#              (read_kept, write_kept); warp2/vault/mined/{home,touch}.py; projects/behemoth_eye/eye/turn_clock.py (current);
#              (stdlib) lzma, math, time, pathlib.
#  Description:
#    THE PIECES BOOK'S TURN INSIDE THE WARP. Each turn, in the turn's time:
#    the next file of the KG's dehydrated folder that is on no shelf yet is
#    kept on the shelf of its proven cut (its ways mined, a little digging
#    after the save) and read back; when every file is on a shelf, one shelf
#    has its own turn - kept again when its book has grown, else dug into -
#    the shelves taking it in turn. The shelves are under the store
#    (pieces_book/). THE WARP'S OWN FILES ARE ONLY READ: nothing is held in
#    place of a file here (some readers of the KG's segments open them without
#    the door, so that waits). What was done is handed back for the journal.
#    The mining keeps to the turn's time; walking a big file does not stop
#    half way, so a turn can run past its time by that walk.
#    0345v - the files are kept against the vault's mine (a field that is a
#    number the vault holds is kept as its place), and every turn is told to
#    the mine, which then digs a little further and adds to the vault
#    (warp2/vault/mined/touch.py); what the vault gained is in the answer.
#  User intention (Andrew, 2026-11-18 16:03): "The idea is to have it mine a little each run and a
#    little each time it saves something and for it to try to do better when
#    it has not saved a file in a while." (17:45): "it also covers itself and
#    the kg". (2026-11-19 15:41): "well lets get the rest of it in there".
#    BUILD_LOG 1600w. (2026-11-20 03:35): "each time something is saved or
#    brought back it should be adding a bit more to the vault" (0345v).
# ============================================================================
"""One turn of the pieces book over the warp's own files: the next file kept, or a shelf's own turn."""
from __future__ import annotations

import lzma
import math
import time
from pathlib import Path

from warp2.pieces_book import vault_way
from warp2.pieces_book.by_cut import held_by, keep_any
from warp2.pieces_book.cuts import CUTS, alone_of, cut_of
from warp2.pieces_book.shelf import Shelf
from warp2.pieces_book.turn import current, edition, turn
from warp2.pieces_book.timing import TimedTurn, phase
from warp2.record.kept_file import read_kept, write_kept
from warp2.store.store import store_home
from warp2.vault.mined.home import mined_home
from warp2.vault.mined.touch import touched

HOME, SOURCE, TURNS = "pieces_book", ("tags", "dehydrated"), "turns.json"


class PiecesTurn:
    """Intention: one turn of it, as plain values (the state folder) so it crosses into a spawned child."""

    # Intention (BUILD_LOG 3028): THIS TURN NEVER TOUCHES THE GRAPHICS CARD, so it takes no turn on it. Every
    # isolated step used to take a mark on the card whatever it did, and a start gate waits for every mark before it
    # runs (1471) - measured 2026-12-16: this step held the card from 01:32 UTC for nearly three hours of pure
    # processor work (4,510 s of it in one child, 43 MB held), with a gate and every other step behind it. Nothing
    # under warp2/pieces_book/ imports torch, which a test holds, so there is nothing here for the card to serve.
    uses_card = False

    def __init__(self, state) -> None:
        """Intention: the state folder, kept as text."""
        self.state = str(state)

    def __call__(self) -> dict:
        """Intention: the turn done; what it did, handed back."""
        return one_turn(Path(self.state))


def _quiet(*said, **how) -> None:
    """Intention: the turn's lines are not printed inside the runner; its answer says what was done."""


def _seconds() -> float:
    """Intention: the seconds left of the turn this runs inside; with no turn or no end set there is no end here
    either - the miner then stops by its own rule (when a wider look finds nothing new)."""
    from projects.behemoth_eye.eye.turn_clock import current as clock
    left = clock().left() if clock() is not None else None
    return math.inf if left is None else float(left)


def waiting(state) -> list:
    """Intention: the files of the KG's dehydrated folder that are on no shelf yet, in name order."""
    root, folder = store_home(state) / HOME, store_home(state).joinpath(*SOURCE)
    files = sorted(p for p in folder.glob("*") if p.is_file()) if folder.is_dir() else []
    return [p for p in files if not held_by(root, p.name)]


def _shelf_turn(root: Path, seconds: float) -> dict:
    """Intention: with nothing new to keep, the next shelf in turn has its own turn (kept again, or dug into)."""
    shelves = [cut for cut in CUTS if (root / cut).is_dir()]
    if not shelves:
        return {"did": "nothing to keep yet"}
    count = int(read_kept(root / TURNS, {"turns": 0})["turns"])
    write_kept(root / TURNS, {"turns": count + 1})
    cut = shelves[count % len(shelves)]
    folder = edition(root / cut, current(root / cut))
    said = turn(root / cut, [], seconds, _quiet, cut_of(folder), alone_of(folder))
    return {"did": "a shelf's own turn", "shelf": cut, "what": "; ".join(said)}


def one_turn(state) -> dict:
    """Intention (0345v): the turn's keeping done against the vault's mine, then told to the mine so the vault is
    added to; what was done, with what the vault gained."""
    began = time.monotonic()
    with TimedTurn(state) as timing:
        with phase("turn"):
            with phase("vault_setup"):
                vault_way.use(mined_home(state))
            with phase("keeping"):
                did = _keeping(state)
            with phase("vault_touch"):
                vault = touched(state, time.monotonic() - began, did["did"] == "kept")
    return dict(did, vault=vault, pieces_timing=timing.kept())


def _keeping(state) -> dict:
    """Intention: the next waiting file kept on its shelf and read back, or a shelf's own turn; what was done."""
    began, root, seconds = time.monotonic(), store_home(state) / HOME, _seconds()
    left = waiting(state)
    if not left:
        return dict(_shelf_turn(root, seconds), waiting=0, seconds=time.monotonic() - began)
    path = left[0]
    keep_any(root, [path], seconds, _quiet)
    cut = held_by(root, path.name)
    if not cut:
        return {"did": "not kept this turn", "file": path.name, "waiting": len(left), "seconds": time.monotonic() - began}
    entry = [e for e in Shelf(edition(root / cut, current(root / cut))).entries() if e["name"] == path.name][-1]
    return {"did": "kept", "file": path.name, "cut": cut, "plain": entry["plain"], "kept": entry["kept"],
            "xz": len(lzma.compress(path.read_bytes())), "waiting": len(left) - 1, "seconds": time.monotonic() - began}
