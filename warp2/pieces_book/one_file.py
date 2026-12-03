# WARP3/warp2/pieces_book/one_file.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/one_file.py
#  Used by   : warp2/equation_book/kept_files.py (back - the warp's door for reading a kept file);
#              warp2/pieces_book/run.py (the `hold` and `unhold` commands); tests/.
#  Uses      : warp2/pieces_book/{choose,cuts,miner,named,parts}.py; warp2/equation_book/kept_files.py (PIECES, read);
#              warp2/corpus/kinds/framing.py (joined, apart); warp2/util.py (atomic_write_bytes, sha256_hex); (stdlib) json, pathlib.
#  Description:
#    ONE FILE HELD IN THE PIECES BOOK'S FORM, UNDER ITS OWN NAME. `keep_one`
#    proves the file's cut, mines its ways, walks it in parts and gives one
#    run of bytes that needs nothing else to be read: a mark, then the cut,
#    the named ways, the ways and the file's sha256, then the parts' streams.
#    `back_one` gives the file back from that and checks it. The warp reads
#    its kept files through kept_files.read, which knows the mark - so a file
#    held this way is read by every reader as it was before. `hold` puts the
#    kept form in place of a file only when it is smaller and reads back the
#    same; `unhold` puts the plain bytes back. `most_parts` keeps the form
#    that reads back fastest in place of the one that takes the least room.
#  User intention (Andrew, 2026-11-18 17:45): "When it gets fast enough on said parts it
#    needs to have the warp hold them in that form." (2026-11-19 15:11): "ok
#    sounds good do it". BUILD_LOG 1520d.
# ============================================================================
"""One file held in the pieces book's form under its own name, and given back."""
from __future__ import annotations

import json
from pathlib import Path

from warp2.corpus.kinds.framing import apart, joined
from warp2.equation_book import kept_files
from warp2.pieces_book.choose import best_cut
from warp2.pieces_book.cuts import bytes_by, fields_by
from warp2.pieces_book.miner import mine
from warp2.pieces_book.named import ORDER_NOW
from warp2.pieces_book.parts import count_for, read_parts, walk_parts, write_parts
from warp2.pieces_book.shelf import way_back
from warp2.util import atomic_write_bytes, sha256_hex


def _quiet(*said, **how) -> None:
    """Intention: nothing said line by line unless the caller gives its own `say`."""


def keep_one(raw: bytes, seconds: float, most_parts: bool = False, say=_quiet) -> bytes:
    """Intention: the file's bytes in the pieces book's form - half the time to prove the cut, half for the miner;
    read back and checked before it is given. `most_parts`: the form that reads back fastest, not the smallest."""
    raw = bytes(raw)
    cut, _ = best_cut(raw, seconds / 2, say)
    f = fields_by(cut, raw)
    ways, _ = mine(f, [], say, seconds / 2)
    streams = (walk_parts(f, ways, ORDER_NOW, count_for(int(f.size))) if most_parts else write_parts(f, ways, ORDER_NOW))[0]
    head = {"cut": cut, "named": list(ORDER_NOW), "fields": int(f.size), "ways": ways, "sha256": sha256_hex(raw)}
    kept = kept_files.PIECES + joined([json.dumps(head, separators=(",", ":")).encode("utf-8"), *streams])
    if back_one(kept) != raw:
        raise ValueError("the bytes did not come back the same from the pieces book's form")
    return kept


def back_one(kept: bytes) -> bytes:
    """Intention: a file's very bytes from the pieces book's form, checked against the sha256 kept with it."""
    head, *streams = apart(bytes(kept[len(kept_files.PIECES):]))
    head = json.loads(bytes(head))
    ways = [way_back(d) for d in head["ways"]]
    raw = bytes_by(head["cut"], read_parts(head["fields"], [bytes(s) for s in streams], ways, tuple(head["named"])))
    if sha256_hex(raw) != head["sha256"]:
        raise ValueError("what was read from the pieces book's form is not the file that was kept")
    return raw


def hold(path, seconds: float, most_parts: bool = False, say=_quiet) -> tuple:
    """Intention: the file held in the pieces book's form in place of itself when that is smaller - (plain size,
    size on disk now). A file with no bytes, or one that comes out no smaller, is left as it is."""
    raw = kept_files.read(path)
    if not raw:
        return 0, 0
    kept = keep_one(raw, seconds, most_parts, say)
    if len(kept) >= len(raw):
        return len(raw), Path(path).stat().st_size
    atomic_write_bytes(Path(path), kept)
    return len(raw), len(kept)


def unhold(path) -> int:
    """Intention: the file's plain bytes put back in place of its kept form; its plain size."""
    raw = kept_files.read(path)
    atomic_write_bytes(Path(path), raw)
    return len(raw)
