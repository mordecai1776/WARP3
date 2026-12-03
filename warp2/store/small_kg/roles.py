# WARP3/warp2/store/small_kg/roles.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/roles.py
#  Used by   : warp2/store/small_kg/{walk,build}.py.
#  Uses      : warp2/tags/facts.py (said), warp2/tags/dehydrated/entry_form.py.
#  Description:
#    WHERE EACH PART OF A FACT SITS IN A WEB FORM. Every entry of the record is
#    a web form with its places filled (a signature's number or a time value).
#    The record has few web forms (115 on the live record) and millions of
#    entries, so each form is read once: its places are filled with markers,
#    the form is read as the fact it says (facts.said), and where each marker
#    comes out is where that part of every entry of the form sits. A part the
#    form itself holds (the relation "has" of a plain property) is kept as its
#    text. Forms whose tags were kept by their digest, or lines kept whole, are
#    marked so their few entries are read the slow, whole way.
#  User intention (Andrew, 2026-11-15 13:22): "It should also run everything
#    through dehydrated tags."
# ============================================================================
"""Each web form's places, by the part of a fact each holds."""
from __future__ import annotations

import json

from warp2.tags import facts
from warp2.tags.dehydrated.entry_form import WHOLE, EntryForm

# Intention: the parts of a fact and of its event, in the order the small KG keeps them.
FACT = ("subject", "relation", "object", "attr", "value")
DETAILS = ("evidence", "confidence", "run", "stamp", "proof")
KINDS = {facts.STATED: "stated", facts.ENDED: "ended", facts.REPEATED: "repeated", facts.KEPT: "kept"}


class Slot(str):
    """Intention: a marker standing in a web form's place, so the place can be told from where it comes out."""

    def __new__(cls, place: int):
        """Intention: a marker text no real signature has, holding its place."""
        made = super().__new__(cls, f"\x00slot{int(place)}\x00")
        made.place = int(place)
        return made

    def __str__(self):
        """Intention: stays itself when a reader turns it into text."""
        return self

    def __int__(self):
        """Intention: stays traceable when a reader turns it into a number."""
        return -1_000_000 - self.place


def _where(value):
    """Intention: ("slot", place) for a marker, ("text", it) for a part the form holds, None for nothing."""
    if isinstance(value, Slot):
        return ("slot", value.place)
    if isinstance(value, int) and value <= -1_000_000:
        return ("slot", -1_000_000 - value)
    if value in (None, ""):
        return None
    return ("text", str(value))


def roles_of(written: str) -> dict:
    """Intention: for one web form (as the book holds it), its kind and where each part sits."""
    form = json.loads(written)
    if form[0] == WHOLE:
        return {"kind": "whole", "needs": 1}
    shape, _act, _at = form
    needs = EntryForm.needs(form)
    if shape and isinstance(shape[0], list) and shape[0][0] == "j":
        return {"kind": "held", "needs": needs}
    markers = [Slot(place) for place in range(needs)]
    tags, act, ts = EntryForm.unpacked(form, markers)
    told = facts.said(tags, act)
    kind = KINDS.get(told["kind"], "kept")
    out = {"kind": kind, "needs": needs, "ts": _where(ts)}
    if kind == "kept":
        return out
    row = told.get("row") or {}
    for name in FACT:
        out[name] = _where(row.get(name))
    signed = told.get("signed") or {}
    out["key"] = _where(told.get("key"))
    out["at"] = _where(told.get("at"))
    if kind == "stated":
        for name in DETAILS:
            out[name] = _where(signed.get(name))
    elif kind == "ended":
        out["why"] = _where(signed.get("why"))
    else:
        out["first"], out["last"] = _where(signed.get("first")), _where(signed.get("last"))
    out["known"] = told.get("row") is not None
    return out
