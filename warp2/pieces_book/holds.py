# WARP3/warp2/pieces_book/holds.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/holds.py
#  Used by   : warp2/pieces_book/run.py; tests/.
#  Uses      : warp2/pieces_book/shelf.py (lines_of); (stdlib) json, pathlib.
#  Description:
#    THE HOLDS RECORD: WHAT HOLDS WHAT. For every file kept: each way that kept
#    any of its fields and how many, and how many ways the book had when it was
#    kept. From it: `holding(way)` - the files a way keeps fields of, most
#    first (when a field or a combination of fields shows a form, this is how
#    we go back to what has it); `waiting(now)` - the files kept when the book
#    had fewer ways than it has now, the one that has waited through the most
#    new ways first (those are the ones to keep again). A setting is a
#    combination of fields, so the ways' own masks are the combinations
#    tracked.
#  User intention (Andrew, 2026-11-18 16:03): "have it mine a little each run and a little
#    each time it saves something ... keep track of what holds what fields or
#    parts of combinations of fields". (02:41): "cover as much of the
#    permutation space that we can at the start because we don't know what
#    will pay off." BUILD_LOG 1655p.
# ============================================================================
"""Which ways keep which files' fields, and which files were kept before the book grew."""
from __future__ import annotations

import json
from pathlib import Path

from warp2.pieces_book.shelf import lines_of

NAME = "holds.jsonl"


class Holds:
    """Intention: one line a keeping - the file, the ways that kept its fields, the size of the book then."""

    def __init__(self, folder) -> None:
        """Intention: the record beside the shelf's kept forms."""
        self.path = Path(folder) / NAME

    def note(self, name: str, by_way: dict, book_size: int) -> None:
        """Intention: this file was kept, by these ways (way written out: fields kept), with the book this big."""
        line = {"name": name, "book": book_size, "ways": sorted(by_way.items(), key=lambda kv: -kv[1])}
        with open(self.path, "a", encoding="utf-8") as out:
            out.write(json.dumps(line) + "\n")

    def latest(self) -> dict:
        """Intention: each file's newest line (a file kept again has a newer one)."""
        return {row["name"]: row for row in lines_of(self.path)}

    def holding(self, way: str) -> list:
        """Intention: the files this way keeps fields of - (file, fields), most first."""
        found = [(row["name"], dict(row["ways"]).get(way, 0)) for row in self.latest().values()]
        return sorted([f for f in found if f[1]], key=lambda f: -f[1])

    def waiting(self, now: int) -> list:
        """Intention: files kept when the book was smaller than `now` ways - (file, ways added since), longest wait first."""
        behind = [(row["name"], now - row["book"]) for row in self.latest().values() if row["book"] < now]
        return sorted(behind, key=lambda f: -f[1])
