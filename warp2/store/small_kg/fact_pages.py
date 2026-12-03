# WARP3/warp2/store/small_kg/fact_pages.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/fact_pages.py
#  Used by   : warp2/store/small_kg/build.py.
#  Uses      : warp2/store/small_kg/pack.py; numpy.
#  Description:
#    THE PAGES A QUESTION UNFOLDS. Written by the build, each column of each
#    page kept by function on its own:
#      * rows.pack - the facts in the order they were made (fact n is row n),
#        ROW_PAGE facts a page, one kept column per part (rows.py reads it);
#        the subject way carries every part as well, so a thing's facts are
#        read together from a few pages;
#      * one pack per way a fact is found - by its subject, relation, object,
#        attr (with value), value, or key - holding the facts in the order of that part,
#        with the parts a question of that kind asks next carried beside it, so
#        "what derives what" is read from the relation pages alone
#        (postings.py reads them);
#      * endings.pack - which facts ended, when and why (endings.py);
#      * repeats.pack - how often each fact was said again (repeats).
#    Each sorted pack's first and last value per page goes in layout.json, so
#    a question unfolds only the pages that can hold what it asks for.
#  User intention (Andrew, 2026-11-15 13:59): "The KG should be the dehydrated
#    tag one. All of its files should be stored through ... compression by
#    function." Design point 5 of 2026-11-13 ("search without expanding"): each
#    tag knows the facts it is part of.
# ============================================================================
"""The build's packs of fact pages, index pages, endings and repeats."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from warp2.store.small_kg.pack import PackWriter

# Intention: facts in one page of rows, and entries in one page of a sorted pack - one unfold each.
ROW_PAGE = 1024
SORTED_PAGE = 8192
# Intention: the parts of a fact, as rows.pack keeps them (fact n's part c is column c of its page).
ROW_COLUMNS = ("seq", "ts", "subject", "relation", "object", "attr", "value", "key", "valid_from", "evidence",
               "confidence", "run", "stamp", "proof")
# Intention: how each kind of question finds facts: the part it sorts by, then the parts carried beside it.
WAYS = {
    # Intention: the subject way carries every part, so all a thing's facts are a few pages read together (a thing is
    # what most questions are about) - its first three carried parts stay relation, object, attr.
    "subject": ("subject", ("relation", "object", "attr") + tuple(c for c in ROW_COLUMNS if c not in
                                                                  ("subject", "relation", "object", "attr"))),
    "relation": ("relation", ("subject", "object")),
    "object": ("object", ("subject", "relation")),
    "attr": ("attr", ("value", "subject")),
    "value": ("value", ("subject", "attr")),
}


def write_rows(folder, columns: dict, keep, say=print) -> int:
    """Intention: rows.pack from the build's columns (each an array of every fact's part, in fact order); its pages."""
    total = len(columns["seq"])
    writer = PackWriter(Path(folder) / "rows.pack")
    pages = (total + ROW_PAGE - 1) // ROW_PAGE
    group = max(1, 64 // len(ROW_COLUMNS))
    for first in range(0, pages, group):
        batch = []
        for page in range(first, min(pages, first + group)):
            lo, hi = page * ROW_PAGE, min(total, (page + 1) * ROW_PAGE)
            batch += [np.asarray(columns[name][lo:hi], dtype=np.int64) for name in ROW_COLUMNS]
        for kept in keep(batch):
            writer.add_kept(kept)
        if first % (group * 40) == 0:
            say(f"rows: page {min(pages, first + group):,} of {pages:,}")
    writer.close()
    return pages


def write_sorted(path, order_columns: list, carried: list, keep, say=print, what: str = "") -> dict:
    """Intention: a sorted pack - entries in the order of `order_columns` (the first sorts first), each page holding
    every order column then every carried column; the first and last of the first order column per page."""
    writer = PackWriter(Path(path))
    total = len(order_columns[0])
    firsts, lasts, batch = [], [], []
    for at in range(0, total, SORTED_PAGE):
        page = [np.asarray(column[at:at + SORTED_PAGE], dtype=np.int64) for column in order_columns + carried]
        firsts.append(int(page[0][0]))
        lasts.append(int(page[0][-1]))
        batch += page
        if len(batch) >= 64:
            for kept in keep(batch):
                writer.add_kept(kept)
            batch = []
        if (at // SORTED_PAGE) % 200 == 0:
            say(f"{what}: {min(total, at + SORTED_PAGE):,} of {total:,}")
    for kept in keep(batch):
        writer.add_kept(kept)
    writer.close()
    return {"firsts": firsts, "lasts": lasts, "entries": total,
            "width": len(order_columns) + len(carried)}


def write_way(folder, name: str, columns: dict, keep, say=print) -> dict:
    """Intention: one way of finding facts (WAYS[name]) written: every fact with that part, in its order (then the
    next part's, then the fact's number), with the parts carried beside it."""
    by, carried = WAYS[name]
    codes = np.asarray(columns[by])
    holding = np.nonzero(codes != 0)[0]
    second = np.asarray(columns[carried[0]])[holding]
    order = holding[np.lexsort((holding, second, codes[holding]))]
    del second
    facts = order + 1
    found = write_sorted(Path(folder) / f"{name}.pack", [codes[order], facts],
                         [np.asarray(columns[part])[order] for part in carried], keep, say, f"by {name}")
    found["carried"] = list(carried)
    return found


def write_keys(folder, first: np.ndarray, second: np.ndarray, keep, say=print) -> dict:
    """Intention: key.pack - every fact's key (its two 64-bit halves, the identity the replay went by) with its
    number, in key order: columns first half, second half, fact."""
    order = np.lexsort((second, first))
    return write_sorted(Path(folder) / "key.pack", [first[order], second[order]], [(order + 1).astype(np.int64)],
                        keep, say, "by key")


def write_endings(folder, ended: np.ndarray, valid_to: np.ndarray, why: np.ndarray, keep, say=print) -> dict:
    """Intention: endings.pack - each ended fact's number (in order), when it ended and why."""
    return write_sorted(Path(folder) / "endings.pack", [ended], [valid_to, why], keep, say, "endings")


def write_repeats(folder, first_id: np.ndarray, second_id: np.ndarray, count: np.ndarray, first: np.ndarray,
                  last: np.ndarray, keep, say=print) -> dict:
    """Intention: repeats.pack - each fact said again (by identity, in order), how often, first and last time."""
    order = np.lexsort((second_id, first_id))
    return write_sorted(Path(folder) / "repeats.pack", [first_id[order], second_id[order]],
                        [count[order], first[order], last[order]], keep, say, "repeats")
