# WARP3/warp2/store/small_kg/replay.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/replay.py
#  Used by   : warp2/store/small_kg/build.py, warp2/store/small_kg/kg.py
#              (key_halves: a fact found by its key the way the build keeps it).
#  Uses      : numpy.
#  Description:
#    THE RECORD'S ENTRIES, IN ORDER, BECOME ITS FACTS - IN NUMBERS. A fact is
#    known by its key; the key is worked out from the fact's subject, relation,
#    object, attr and value, or signed on when it could not be (or it is all an
#    end or a repeat was told). So a fact's identity here is its key, as the
#    two 64-bit halves of its 32 hex digits - exactly what the store's old view
#    matched on, an end told only by its key included. Replaying the entries in
#    the order they were written gives what the store's old view gave, rule
#    for rule: a statement makes a new fact only when no fact with its key is
#    standing; an end ends the standing fact with its key; a repeat is counted.
#    Every fact gets the number it had in the view: its place among the facts
#    made, in the order they were made.
#  User intention (Andrew, 2026-11-15 13:59): "The KG should be the dehydrated
#    tag one."
# ============================================================================
"""Entries replayed into facts by identity, all in numbers."""
from __future__ import annotations

import numpy as np

# Intention: the kinds a walked entry has (walk.py).
STATED, ENDED, REPEATED = 1, 2, 3


def key_halves(key: str) -> tuple:
    """Intention: a fact's key as the two 64-bit halves it is (its 32 hex digits); a key not written as hex (a signed
    key from long ago) as its hash and nothing. Same halves, same key - so the identity is the key itself."""
    from warp2.store.small_kg.names import text_hash
    key = str(key)
    if len(key) == 32 and all(c in "0123456789abcdef" for c in key):
        head, tail = key[:16], key[16:]   # fault: ok a key is 32 hex digits: two 64-bit halves of 16 each
        return (int.from_bytes(bytes.fromhex(head), "big", signed=True),
                int.from_bytes(bytes.fromhex(tail), "big", signed=True))
    return text_hash(key), 0


def replay(kinds: np.ndarray, first: np.ndarray, second: np.ndarray, say=print) -> dict:
    """The facts the entries make, rule for rule as the old view made them.

    Intention: `kinds[i]`, `first[i]`, `second[i]` - entry i's kind and identity, entries in the order written.
    Gives: `made` (the entries that made a fact, in order - fact n is made[n-1]); `ended_fact` / `ended_by` (each
    fact ended, and the entry that ended it); `repeated` (the repeat entries, counted by identity by the build).
    """
    kinds = np.asarray(kinds)
    useful = np.nonzero(((kinds == STATED) | (kinds == ENDED) | (kinds == REPEATED)) & ((first != 0) | (second != 0)))[0]
    order = useful[np.lexsort((useful, second[useful], first[useful]))]
    a, b = first[order], second[order]
    new_group = np.ones(len(order), dtype=bool)
    new_group[1:] = (a[1:] != a[:-1]) | (b[1:] != b[:-1])
    starts = np.nonzero(new_group)[0]
    sizes = np.diff(np.append(starts, len(order)))
    say(f"replay: {len(order):,} entries, {len(starts):,} facts by identity, "
        f"{int((sizes > 1).sum()):,} said more than once or ended")
    alone = starts[sizes == 1]
    made_alone = order[alone][kinds[order[alone]] == STATED]
    made, ended_entry, ended_maker = [], [], []
    many = np.nonzero(sizes > 1)[0]
    kinds_of = kinds
    for count, (start, size) in enumerate(zip(starts[many].tolist(), sizes[many].tolist())):
        standing = -1
        for entry in order[start:start + size].tolist():
            kind = kinds_of[entry]
            if kind == STATED:
                if standing < 0:
                    standing = entry
                    made.append(entry)
            elif kind == ENDED and standing >= 0:
                ended_entry.append(entry)
                ended_maker.append(standing)
                standing = -1
        if count and count % 500_000 == 0:
            say(f"replay: {count:,} of {len(many):,} facts said more than once")
    made_all = np.sort(np.concatenate([made_alone, np.asarray(made, dtype=np.int64)]))
    ended_fact = np.searchsorted(made_all, np.asarray(ended_maker, dtype=np.int64)) + 1
    order_ended = np.argsort(ended_fact, kind="stable")
    return {"made": made_all, "ended_fact": ended_fact[order_ended].astype(np.int64),
            "ended_by": np.asarray(ended_entry, dtype=np.int64)[order_ended],
            "repeated": np.nonzero(kinds == REPEATED)[0]}
