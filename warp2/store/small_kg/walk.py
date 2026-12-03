# WARP3/warp2/store/small_kg/walk.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/walk.py
#  Used by   : warp2/store/small_kg/build.py (one segment of the record at a
#              time, in several processes).
#  Uses      : warp2/tags/dehydrated/varint.py, warp2/tags/dehydrated/
#              small_bytes.py (a segment's small bytes, from its file or the
#              KG's corpus); numpy. The codes are codes.py's.
#  Description:
#    ONE SEGMENT OF THE RECORD READ AS NUMBERS, NEVER AS TEXT. Each entry of a
#    segment held small is its web tag's number, its order number as a step,
#    and the places its web tag does not fill (a signature's number, or a time
#    as a step from the time before). Walking the bytes gives, for each entry,
#    every place as a code (codes.py) without a single text being made; the
#    web form's roles (roles.py) say which place is the subject, the relation,
#    the object, the attr, the value, the time and each detail. What comes out
#    is one column of codes per part, one row per entry - what the build
#    replays into facts. Entries whose tags were kept by their digest, or kept
#    whole, are marked (kind SLOW), their places handed on for the build to
#    read the whole way (slow.py).
#  User intention (Andrew, 2026-11-15 13:22): "It should also run everything
#    through dehydrated tags."
# ============================================================================
"""A segment of the record as columns of codes, read from its small bytes alone."""
from __future__ import annotations

import numpy as np

from warp2.tags.dehydrated.varint import Varint

# Intention: the columns of a walked segment, in order; KIND is one of the kinds below.
COLUMNS = ("kind", "seq", "ts", "subject", "relation", "object", "attr", "value", "key", "at", "why", "first",
           "last", "evidence", "confidence", "run", "stamp", "proof", "known")
KEPT, STATED, ENDED, REPEATED, SLOW = 0, 1, 2, 3, 4
_KIND = {"kept": KEPT, "stated": STATED, "ended": ENDED, "repeated": REPEATED, "held": SLOW, "whole": SLOW}
_PARTS = COLUMNS[3:18]


def compiled(roles: list, constants: dict) -> list:
    """Intention: each form's roles as (kind, needs, ts place, [(column, place or -1, constant code)]) - what a walk
    reads per entry. `constants` is the code of each text a form holds itself."""
    out = []
    for role in roles:
        parts = []
        for column, name in enumerate(COLUMNS):
            where = role.get(name) if name in _PARTS or name == "ts" else None
            if where is None:
                continue
            if where[0] == "slot":
                parts.append((column, where[1], 0))
            else:
                parts.append((column, -1, int(constants[where[1]])))
        out.append((_KIND[role["kind"]], int(role["needs"]), parts, 1 if role.get("known") else 0))
    return out


def walk(raw: bytes, entries: int, web_forms, fixed_starts, fixed_places, fixed_numbers, forms: list) -> dict:
    """Intention: one segment's entries as columns of codes. `web_forms[w]` is web tag w's form; its filled places
    are fixed_places/fixed_numbers[fixed_starts[w]:fixed_starts[w+1]]; `forms[f]` is form f compiled. A SLOW entry's
    form and place codes are handed on in slow_index / slow_form / slow_starts / slow_codes."""
    width = len(COLUMNS)
    out = [[0] * entries for _ in range(width)]
    get = Varint.get
    at, seq, time = 0, 0, 0
    slow_index, slow_form, slow_starts, slow_codes = [], [], [0], []
    web_forms = web_forms.tolist() if hasattr(web_forms, "tolist") else web_forms
    for index in range(entries):
        tag, at = get(raw, at)
        form = web_forms[tag]
        kind, needs, parts, known = forms[form]
        step, at = get(raw, at)
        seq += (step >> 1) if not step & 1 else -((step + 1) >> 1)
        slots = [None] * needs
        for place_at in range(int(fixed_starts[tag]), int(fixed_starts[tag + 1])):
            slots[int(fixed_places[place_at])] = (int(fixed_numbers[place_at]) << 2) | 2
        for place in range(needs):
            if slots[place] is not None:
                continue
            value, at = get(raw, at)
            if value & 1:
                half = value >> 1
                time += (half >> 1) if not half & 1 else -((half + 1) >> 1)
                slots[place] = (time << 1) | 1
            else:
                slots[place] = ((value >> 1) << 2) | 2
        out[0][index] = kind
        out[1][index] = seq
        if kind == SLOW:
            slow_index.append(index)
            slow_form.append(form)
            slow_codes.extend(slots)
            slow_starts.append(len(slow_codes))
        out[18][index] = known
        for column, place, constant in parts:
            out[column][index] = slots[place] if place >= 0 else constant
    made = {name: np.asarray(out[column], dtype=np.int64) for column, name in enumerate(COLUMNS)}
    made.update(slow_index=np.asarray(slow_index, dtype=np.int64), slow_form=np.asarray(slow_form, dtype=np.int64),
                slow_starts=np.asarray(slow_starts, dtype=np.int64), slow_codes=np.asarray(slow_codes, dtype=np.int64))
    return made


# Intention: what each worker process reads once - the book's web tags as arrays and the compiled forms.
_HELD: dict = {}


def start_worker(tables_path: str, forms: list) -> None:
    """Intention: a worker process given the web tags (from the build's table file) and the compiled forms."""
    held = np.load(tables_path)
    _HELD.update(web_forms=held["web_forms"], fixed_starts=held["fixed_starts"], fixed_places=held["fixed_places"],
                 fixed_numbers=held["fixed_numbers"], forms=forms)


def walk_job(job: dict) -> dict:
    """Intention: one segment walked in a worker and written to the build folder; what it came to."""
    from warp2.tags.dehydrated.small_bytes import segment_bytes
    raw = segment_bytes(job["home"], job["small"])
    columns = walk(raw, int(job["entries"]), _HELD["web_forms"], _HELD["fixed_starts"], _HELD["fixed_places"],
                   _HELD["fixed_numbers"], _HELD["forms"])
    np.savez_compressed(job["out"], **columns)
    return {"name": job["name"], "entries": int(job["entries"]), "slow": int((columns["kind"] == SLOW).sum())}

