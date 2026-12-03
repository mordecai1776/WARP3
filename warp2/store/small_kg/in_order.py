# WARP3/warp2/store/small_kg/in_order.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/in_order.py
#  Used by   : warp2/store/store.py (Store.things_in_order, Store.said_values);
#              through it warp2/app/parts/library_reads.py (the Library tab).
#  Uses      : warp2/store/small_kg/{kg,names,sorted_pages}.py (a book number's code is (number << 2) | 2, as
#              codes.py Codes.book makes it - here on a whole column at once); numpy.
#  Description:
#    THE KG'S THINGS IN THE ORDER OF THEIR NAMES, WITHOUT READING THE NAMES.
#    The book already keeps every signature's number in the order of the
#    texts. Joined once, that order answers "which things begin so" with two
#    searches of it, and "which things say this" by keeping the places of the
#    numbers that do - so a folder of the Library is a stretch of numbers,
#    and a name is unfolded only when its row is looked at. Things first
#    stated after the fold are not in the book's order; they are given beside
#    it by name (they are few).
#  User intention (Andrew, 2026-11-19 19:02): "it should have no limit and
#    just load what it is looking at and it should have things nested like any
#    other normal system". BUILD_LOG 2030o.
# ============================================================================
"""The KG's things as numbers in name order: a stretch by beginning, or the ones that say a value."""
from __future__ import annotations

import numpy as np

# Intention: a text after every text that begins the same way (the last character there is).
LAST = chr(0x10FFFF)


def text_order(kg) -> np.ndarray:
    """Intention: every signature number of the book in the order of their texts - joined once for a build and
    kept on the KG (the pages are already in this order; no text is read)."""
    held = getattr(kg, "_text_order", None)
    if held is None or held[0] is not kg.names:
        names = kg.names
        pages = [names._sorted_page(page) for page in range(names.by_text.parts)] \
            if names is not None and names.by_text is not None else []
        joined = np.concatenate(pages).astype(np.int64) if pages else np.zeros(0, dtype=np.int64)
        held = kg._text_order = (names, joined)
    return held[1]


def place(kg, order: np.ndarray, text: str, low: int = 0, high: int | None = None) -> int:
    """Intention: the first place in the order (between `low` and `high`) whose text is not before `text`."""
    lo, hi = low, len(order) if high is None else high
    while lo < hi:
        mid = (lo + hi) // 2
        if kg.names.text(int(order[mid])) < text:
            lo = mid + 1
        else:
            hi = mid
    return lo


def _standing_things(kg, numbers: np.ndarray, every: bool) -> np.ndarray:
    """Intention: which of these numbers are things with a folded fact that still stands. `every`: the numbers
    are the whole book, so each page of the subject way is read once in turn."""
    pages = kg.ways.get("subject")
    if pages is None or not len(numbers):
        return np.zeros(len(numbers), dtype=bool)
    codes = (numbers << 2) | 2
    if every:
        found = [subject[kg._live(facts)] for subject, facts in pages.all_of((0, 1))]
        have = np.unique(np.concatenate(found)) if found else np.zeros(0, dtype=np.int64)
    else:
        subject, facts = pages.find_each(codes, columns=(0, 1))
        have = np.unique(subject[kg._live(facts)])
    return np.isin(codes, have)


def _saying(kg, attr: str, value: str) -> np.ndarray:
    """Intention: the codes of the things with a standing folded fact that says `attr` is `value` - read from the
    value way alone (the facts of one value), no fact made into a row."""
    pages, a, v = kg.ways.get("value"), kg.code(attr), kg.code(value)
    if pages is None or a is None or v is None:
        return np.zeros(0, dtype=np.int64)
    facts, subject, attrs = pages.find(v, columns=(1, 2, 3))
    return np.unique(subject[(attrs == a) & kg._live(facts)])


def _standing(row: dict) -> bool:
    """Intention: an edge fact that still stands."""
    return row.get("valid_to") is None and row.get("reason") is None


def _new(kg, texts: set, numbers: np.ndarray) -> list:
    """Intention: of the things the edge names, those the folded answer does not already hold - by name."""
    held = set(numbers.tolist())
    return sorted(text for text in texts if kg.names is None or kg.names.number(text) not in held)


def things(kg, begins: str = "", attr: str | None = None, value: str | None = None) -> dict:
    """Intention: {"numbers": the things asked for, as book numbers in the order of their names; "new": the names
    of those first stated after the fold}. Asked by a beginning of the name (all of them, for an empty one), by
    what they say (`attr` is `value`), or both at once (the things that say it, and the things named so)."""
    order = text_order(kg) if kg.names is not None else np.zeros(0, dtype=np.int64)
    keep, edge = np.zeros(len(order), dtype=bool), set()
    if attr is not None:
        keep |= np.isin((order << 2) | 2, _saying(kg, attr, str(value)))
        edge |= {str(row["subject"]) for row in kg.edge.rows.values()
                 if _standing(row) and row.get("attr") == attr and str(row.get("value")) == str(value)}
    if attr is None or begins:
        lo = place(kg, order, begins) if begins else 0
        hi = place(kg, order, begins + LAST, lo) if begins else len(order)
        keep[lo:hi] |= _standing_things(kg, order[lo:hi], every=not begins)
        edge |= {str(row["subject"]) for row in kg.edge.rows.values()
                 if _standing(row) and str(row.get("subject")).startswith(begins)}
    numbers = order[keep]
    return {"numbers": numbers, "new": _new(kg, edge, numbers)}


def said_values(kg, attr: str) -> dict:
    """Intention: {value: how many standing facts say `attr` is it} - counted on the attr way's codes; only the
    values are made into text."""
    counted: dict = {}
    pages, code = kg.ways.get("attr"), kg.code(attr)
    if pages is not None and code is not None:
        facts, values = pages.find(code, columns=(1, 2))
        codes, many = np.unique(values[kg._live(facts)], return_counts=True)
        for text, n in zip(kg.names.of_codes(codes), many.tolist()):
            counted[str(text)] = n
    for row in kg.edge.rows.values():
        if _standing(row) and row.get("attr") == attr:
            counted[str(row.get("value"))] = counted.get(str(row.get("value")), 0) + 1
    return counted
