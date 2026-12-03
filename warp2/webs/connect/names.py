# WARP3/warp2/webs/connect/names.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/connect/names.py
#  Used by   : warp2/webs/connect/passes.py.
#  Uses      : numpy, warp2/webs/connect/folding.py.
#  Description:
#    What every name number in the webs' word table is, as arrays a slice
#    can look up at once: whether it is a word of a thing's text, and the
#    notion it folds into when it is one value of a count (that notion's own
#    name is added to the word table the first time). Read once a turn.
#  User intention (Andrew, 2026-11-10 18:30): "The graph itself should be all
#    dehydrated" - names are numbers; their text is read only to say what
#    they are. BUILD_LOG 1654c.
# ============================================================================
from __future__ import annotations

import numpy as np

from warp2.webs.connect import folding


class Names:
    """Intention: for every name number, whether it is a word and what it folds into (itself when not a count)."""

    def __init__(self, con) -> None:
        """Intention: the word table read once; the counts' notions named in it where they were not yet."""
        rows = con.execute("SELECT id, text FROM name").fetchall()
        wanted = sorted({f for f in (folding.folded(text) for _i, text in rows) if f})
        if wanted:
            con.executemany("INSERT OR IGNORE INTO name (text) VALUES (?)", [(text,) for text in wanted])
            rows = con.execute("SELECT id, text FROM name").fetchall()
        top = max((int(i) for i, _t in rows), default=0) + 1
        self.word = np.zeros(top, dtype=bool)
        self.fold = np.arange(top, dtype=np.int64)
        by_text = {text: int(i) for i, text in rows}
        for i, text in rows:
            self.word[int(i)] = folding.is_word(text)
            notion = folding.folded(text)
            if notion is not None:
                self.fold[int(i)] = by_text[notion]
        self.top = top

    def known(self, ids: np.ndarray) -> np.ndarray:
        """Intention: which of these numbers the word table had when it was read (a name added since is a plain
        name - not a word, not a count - until the next turn reads it)."""
        return np.asarray(ids) < self.top

    def words(self, ids: np.ndarray) -> np.ndarray:
        """Intention: whether each tag is a word of its thing's text."""
        ids = np.asarray(ids, dtype=np.int64)
        out = np.zeros(len(ids), dtype=bool)
        here = self.known(ids)
        out[here] = self.word[ids[here]]
        return out

    def folded(self, ids: np.ndarray) -> np.ndarray:
        """Intention: each tag as the notion it stands for - a count's value as its count, any other as itself."""
        ids = np.asarray(ids, dtype=np.int64)
        out = ids.copy()
        here = self.known(ids)
        out[here] = self.fold[ids[here]]
        return out
