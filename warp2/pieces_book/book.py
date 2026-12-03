# WARP3/warp2/pieces_book/book.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/book.py
#  Used by   : warp2/pieces_book/run.py; tests/.
#  Uses      : warp2/record/kept_file.py (read_kept, write_kept); (stdlib) json, pathlib.
#  Description:
#    THE BOOK ON DISK: EVERY WAY FOUND, WITH HOW OFTEN IT WAS TRIED AND HOW
#    OFTEN IT WAS RIGHT. Written whole after each keeping (book.json beside the
#    shelf), in the order the ways entered. It is the part of the learned state
#    a person or a model can read: which ways the miner found, which ones the
#    walk came to trust. `written` names a way in one short text, the name the
#    holds record uses.
#  User intention (Andrew, 2026-11-18 16:03): "have it mine a little each run and a little
#    each time it saves something ... keep track of what holds what fields or
#    parts of combinations of fields". (02:41): "cover as much of the
#    permutation space that we can at the start because we don't know what
#    will pay off." BUILD_LOG 1655p.
# ============================================================================
"""Every way in the book with its counts, written beside the shelf."""
from __future__ import annotations

import json
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept

NAME = "book.json"


def written(desc: tuple) -> str:
    """Intention: a way as one short text - its kind, its mask, its places."""
    return json.dumps(desc, separators=(",", ":"))


def write_book(folder, st) -> list:
    """Intention: the book as it stands (State.ways and their counts) written whole; its rows given back."""
    rows = [{"way": written(d), "right": g[0], "tried": g[1]} for d, g in zip(st.ways, st.glob)]
    write_kept(Path(folder) / NAME, rows)
    return rows


def read_book(folder) -> list:
    """Intention: the book's rows as last written (none when nothing has been kept)."""
    return read_kept(Path(folder) / NAME, [])


def add_to_book(folder, st) -> list:
    """Intention (1320a): for a shelf whose files are kept alone - one file's ways and counts added into the book
    (a way keeps the place it first took, so a kept file can name its ways by place); the places of st.ways."""
    rows = read_book(folder)
    at = {row["way"]: k for k, row in enumerate(rows)}
    for d, g in zip(st.ways, st.glob):
        k = at.setdefault(written(d), len(rows))
        if k == len(rows):
            rows.append({"way": written(d), "right": 0, "tried": 0})
        rows[k]["right"] += g[0]
        rows[k]["tried"] += g[1]
    write_kept(Path(folder) / NAME, rows)
    return [at[written(d)] for d in st.ways]
