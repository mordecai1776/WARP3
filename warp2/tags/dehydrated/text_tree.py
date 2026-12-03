# WARP3/warp2/tags/dehydrated/text_tree.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/text_tree.py
#  Used by   : warp2/train/block_sides.py (a block's words given to the Eye as
#              a tag tree), warp2/tags/dehydrated/tests/test_text_tree.py.
#  Uses      : (stdlib) re.
#  Description:
#    WORDS AS A TAG TREE, AND BACK THE SAME. A text is cut into its pieces -
#    each run of letters and digits, each run of space, each other mark. Each
#    different piece is a signature, kept once: ["s", piece]. Tags join the
#    pieces two by two, then the pairs two by two, up to one tag that is the
#    whole text: ["t", left place, right place]. A pair that was joined
#    before is the same tag again, so a phrase said twice is one tag said
#    twice, and the repeating is seen in the tree itself. The record list is
#    the tag system's own (warp2/tags/tree.py's kind of records), so the
#    Eye's web head reads it as nested tag tokens with nothing new to learn
#    about its shape. `text_of` reads the tree back: every piece in order,
#    the same text to the last space.
#  User intention (Andrew, 2026-11-13 00:08): "Everything should be dehydrated
#    and everything should run from that"; 00:42: "all of it needs to run
#    from dehydrated forms"; 2026-10-29: "if there is repeated data, it should
#    be the same tag over and over again"; 2026-09-23: dehydrated tags "go
#    all the way down". BUILD_LOG 1589.
# ============================================================================
"""A text as signatures kept once and tags that join them, read back exactly."""
from __future__ import annotations

import re

# Intention: a piece is a run of word characters, a run of space, or one other mark - together they are the whole text.
_PIECE = re.compile(r"\w+|\s+|[^\w\s]")


def records_of(text: str) -> list:
    """Intention: the text as a record list - its different pieces as signatures, then the tags that join them, the
    last record the whole text. An empty text is one empty signature."""
    pieces = _PIECE.findall(str(text)) or [""]
    records: list = []
    place_of: dict = {}

    def place(key, record) -> int:
        """Intention: where this record is; added only if it is new."""
        at = place_of.get(key)
        if at is None:
            at = place_of[key] = len(records)
            records.append(record)
        return at

    row = [place(("s", piece), ["s", piece]) for piece in pieces]
    while len(row) > 1:
        joined = [place(("t", row[i], row[i + 1]), ["t", row[i], row[i + 1]]) for i in range(0, len(row) - 1, 2)]
        row = joined + row[len(row) - len(row) % 2:]
    if row[0] != len(records) - 1:
        records.append(["t", "text", row[0]])
    return records


def text_of(records: list) -> str:
    """Intention: the text a record list holds, piece by piece in order - the same text it was made from."""
    out: list = []
    todo = [len(records) - 1]
    while todo:
        record = records[todo.pop()]
        if record[0] == "s":
            out.append(str(record[1]))
        elif isinstance(record[1], int):
            todo.extend((record[2], record[1]))
        else:
            todo.append(record[2])
    return "".join(out)
