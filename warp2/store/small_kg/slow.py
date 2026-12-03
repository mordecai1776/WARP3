# WARP3/warp2/store/small_kg/slow.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/slow.py
#  Used by   : warp2/store/small_kg/build.py.
#  Uses      : warp2/tags/lane.py (records_of), warp2/tags/facts.py (said),
#              warp2/tags/dehydrated/entry_form.py, warp2/store/small_kg/
#              {codes,walk}.py.
#  Description:
#    THE FEW ENTRIES READ THE WHOLE WAY. An entry whose tags were too big for
#    the lane was kept by its digest in the evidence, and a line not shaped like
#    the lane's entries was kept whole; their web forms do not say where a
#    fact's parts sit. Their places (handed on by the walk) are turned back
#    into their text, the tags fetched from the evidence, read as the fact they
#    say, and each part put in the segment's columns as its code - a book
#    signature when the book holds the text, else one of the small KG's extra
#    names. A line that is no fact stays a kept entry.
#  User intention (Andrew, 2026-11-15 13:59): "The KG should be the dehydrated
#    tag one."
# ============================================================================
"""Entries kept by digest or whole, read the slow way into the walk's columns."""
from __future__ import annotations

import json

from warp2.store.small_kg.codes import Codes
from warp2.store.small_kg.walk import ENDED, REPEATED, STATED
from warp2.tags import facts
from warp2.tags.dehydrated.entry_form import WHOLE, EntryForm
from warp2.tags.lane import records_of

_KIND = {facts.STATED: STATED, facts.ENDED: ENDED, facts.REPEATED: REPEATED}


def _text(code: int, texts: list) -> str:
    """Intention: a place's code as the text it holds (a book signature or a time value)."""
    return Codes.time_text(code) if code & 1 else texts[code >> 2]


def read_slow(columns: dict, texts: list, forms: list, evidence, code_of) -> int:
    """Intention: every slow entry of one walked segment read the whole way and written into `columns` in place;
    `code_of(text)` gives a text's code (adding an extra name when the book does not hold it). How many were facts."""
    found = 0
    starts, codes = columns["slow_starts"].tolist(), columns["slow_codes"].tolist()
    for number, (index, form_number) in enumerate(zip(columns["slow_index"].tolist(), columns["slow_form"].tolist())):
        slots = [_text(code, texts) for code in codes[starts[number]:starts[number + 1]]]
        form = json.loads(forms[form_number])
        try:
            if form[0] == WHOLE:
                entry = json.loads(slots[0])
            else:
                tags, act, ts = EntryForm.unpacked(form, slots)
                entry = {"tags": tags, "act": act, "ts": ts}
            records, act = records_of(entry, evidence)
            told = facts.said(records, act) if records is not None and act else {"kind": facts.KEPT}
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):  # fault: ok a line that is no fact stays a kept entry, as the store's old view counted it
            continue
        kind = _KIND.get(told["kind"])
        if kind is None:
            continue
        put = lambda name, text: columns[name].__setitem__(index, code_of(text) if text not in (None, "") else 0)
        columns["kind"][index] = kind
        put("ts", entry.get("ts"))
        row = told.get("row") or {}
        for name in ("subject", "relation", "object", "attr", "value"):
            # Intention: a fact's own part keeps an empty text as the book holds it - the key is worked out over it.
            columns[name][index] = code_of(row[name]) if row.get(name) is not None else 0
        put("key", told.get("key"))
        put("at", told.get("at"))
        signed = told.get("signed") or {}
        for name in ("why", "first", "last", "evidence", "confidence", "run", "stamp", "proof"):
            put(name, signed.get(name))
        columns["known"][index] = 1 if told.get("row") is not None else 0
        found += 1
    return found
