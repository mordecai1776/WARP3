# WARP2/warp2/refine/merge.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/refine/merge.py
#  Used by   : warp2/refine/refinery.py.
#  Uses      : warp2/refine/simhash.py, warp2/refine/rows.py.
#  Description:
#    Crossing datasets into one pool without repeats. The same input from two
#    datasets is one row that keeps both sources; the same input with
#    different answers is one row with all its answers (a row that teaches
#    more than one thing). A near repeat — the same text but for a word or
#    two — joins the row it repeats.
#  User intention (Andrew, 2026-09-23): "We should also be able to cross
#    datasets for when the data has more than one thing in the training and we
#    should be able to combine them without repeats all into the training web."
#    Deduplication is also what the field measured to help (Lee et al.,
#    "Deduplicating Training Data Makes Language Models Better", 2107.06499).
# ============================================================================
from __future__ import annotations

from warp2.refine.rows import text_of
from warp2.refine.simhash import BITS, apart, fingerprint

# Intention: HOW NEAR IS A REPEAT — 3 of 64 bits, the threshold measured for
# near-duplicate web pages (Manku, Jain, Das Sarma, WWW 2007). Four bands of
# 16 bits find every pair within 3 bits (a difference of 3 bits leaves at
# least one band whole).
NEAR = 3
BANDS = 4


class Merge:
    """Many datasets' rows as one pool, each row once."""

    def __init__(self) -> None:
        """Intention: start the empty pool, the fingerprints and bands used to find repeats, and the counts."""
        self.rows: dict = {}
        self.prints: dict = {}
        self.bands: dict = {}
        self.said = {"seen": 0, "exact": 0, "near": 0, "answers_added": 0}

    def add(self, rows) -> dict:
        """Take rows in; a repeat joins the row it repeats. Returns the running counts."""
        for row in rows:
            self.said["seen"] += 1
            if row["id"] in self.rows:
                self.said["exact"] += 1
                self._join(self.rows[row["id"]], row)
                continue
            # Intention: media rows are near only if their media are the same too.
            from warp2.refine.modality import plain_src
            mark = fingerprint(text_of(row) + " " + " ".join(plain_src(m["src"]) for m in row.get("media") or []))
            twin = self._near(mark)
            if twin is not None:
                self.said["near"] += 1
                self._join(self.rows[twin], row)
                continue
            self.rows[row["id"]] = dict(row, sources=list(row["sources"]), targets=list(row["targets"]))
            self.prints[row["id"]] = mark
            for band, key in self._keys(mark):
                self.bands.setdefault((band, key), []).append(row["id"])
        return dict(self.said, rows=len(self.rows))

    def _join(self, kept: dict, repeat: dict) -> None:
        """Intention: a repeat adds only what is new to the row it repeats — a source, an answer."""
        for source in repeat["sources"]:
            if source not in kept["sources"]:
                kept["sources"].append(source)
        for target in repeat["targets"]:
            if target not in kept["targets"]:
                kept["targets"].append(target)
                self.said["answers_added"] += 1

    @staticmethod
    def _keys(mark: int) -> list:
        """Intention: the fingerprint cut into its bands, each a key to look repeats up by."""
        width = BITS // BANDS
        return [(band, mark >> (band * width) & ((1 << width) - 1)) for band in range(BANDS)]

    def _near(self, mark: int):
        """Intention: the id of a kept row within NEAR bits, or None."""
        for key in self._keys(mark):
            for other in self.bands.get(key, ()):
                if apart(mark, self.prints[other]) <= NEAR:
                    return other
        return None

    def pool(self) -> list:
        """Intention: every row once, in a fixed order."""
        return [self.rows[key] for key in sorted(self.rows)]
