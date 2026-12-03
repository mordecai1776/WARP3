# WARP3/warp2/webs/connect/counting.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/connect/counting.py
#  Used by   : warp2/webs/connect/passes.py.
#  Uses      : numpy, warp2/webs/connect/{slices,sources}.py.
#  Description:
#    The second half of a pass, one slice at a time: each thing's source is
#    named (sources.py); a source already counted this pass is not counted
#    again; for every new source, each notion it holds (its forms and loose
#    tags held by two or more things; a count as its count) is counted once,
#    and so is every pair of them. What the pass has counted is kept in the
#    webs database, so the next turn goes on where this one stopped.
#  User intention (Andrew, 2026-11-15 01:43): "The connections that happen
#    between everyone, not just simple forms of small pathways" - a link is
#    counted by the separate sources that show it. BUILD_LOG 1654c.
# ============================================================================
from __future__ import annotations

import numpy as np

from warp2.webs.connect.slices import starts
from warp2.webs.connect.sources import source_of

# Intention: a pair of notion numbers as one number (each below 2^31, as the word table's numbers are).
SHIFT = 31


class Counted:
    """Intention: what the pass holds to count a slice - which notion each tag is, which can be linked, the forms'
    sizes, and the sources already counted."""

    def __init__(self, con) -> None:
        """Intention: read once a turn from the last finished forms and this pass's sources."""
        rows = con.execute("SELECT tag, unit FROM connect_unit").fetchall()
        top = max((max(int(t), int(u)) for t, u in rows), default=0) + 1
        self.unit = np.arange(top, dtype=np.int64)
        self.linkable = np.zeros(top, dtype=bool)
        for tag, unit in rows:
            self.unit[int(tag)] = int(unit)
            self.linkable[int(tag)] = True
        self.form_size = {int(u): int(n) for u, n in
                          con.execute("SELECT unit, COUNT(*) FROM connect_unit GROUP BY unit")}
        self.seen = {int(s) for (s,) in con.execute("SELECT source FROM connect_seen")}

    def units_of(self, tags: np.ndarray) -> tuple:
        """Intention: (each tag's notion, whether it can be linked) - a tag the forms never saw is its own notion
        and is linked to nothing (one thing held it then)."""
        tags = np.asarray(tags, dtype=np.int64)
        here = tags < len(self.unit)
        units = tags.copy()
        units[here] = self.unit[tags[here]]
        linkable = np.zeros(len(tags), dtype=bool)
        linkable[here] = self.linkable[tags[here]]
        return units, linkable


def take(con, held: Counted, things: np.ndarray, tags: np.ndarray, words: np.ndarray) -> dict:
    """Intention: one slice counted - new sources, their notions and pairs added to the pass; what was counted."""
    units, linkable = held.units_of(tags)
    begins = starts(things)
    ends = np.r_[begins[1:], len(things)]
    new_sources, notions, pairs = [], [], []
    for b, e in zip(begins.tolist(), ends.tolist()):
        source = source_of(tags[b:e], words[b:e], units[b:e], held.form_size)
        if source in held.seen:
            continue
        held.seen.add(source)
        new_sources.append((source,))
        mine = np.unique(units[b:e][linkable[b:e]])
        notions.append(mine)
        if len(mine) >= 2:
            i, j = np.triu_indices(len(mine), 1)
            pairs.append((mine[i] << SHIFT) | mine[j])
    con.executemany("INSERT OR IGNORE INTO connect_seen VALUES (?)", new_sources)
    if notions:
        every, counts = np.unique(np.concatenate(notions), return_counts=True)
        con.executemany("INSERT INTO connect_df VALUES (?, ?) ON CONFLICT(unit) DO UPDATE SET n = n + excluded.n",
                        [(int(u), int(n)) for u, n in zip(every, counts)])
    paired = 0
    if pairs:
        codes, counts = np.unique(np.concatenate(pairs), return_counts=True)
        mask = (1 << SHIFT) - 1
        con.executemany("INSERT INTO connect_pair VALUES (?, ?, ?) ON CONFLICT(a, b) DO UPDATE SET n = n + excluded.n",
                        [(int(c >> SHIFT), int(c & mask), int(n)) for c, n in zip(codes, counts)])
        paired = len(codes)
    return {"things": len(begins), "sources": len(new_sources), "pairs": paired}
