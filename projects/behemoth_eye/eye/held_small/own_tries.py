# WARP3/projects/behemoth_eye/eye/held_small/own_tries.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/own_tries.py
#  Used by   : eye/held_small/epochs.py (ModelSeparationEpochs.run_epoch - the forms tried in the order mined; form 7
#              tried through OwnTry), eye/held_small/tests/test_the_books_use_the_warps_own_compression.py.
#  Uses      : eye/held_small/forms.py (Own - form 7), eye/held_small/book.py (TensorBook.upgrade_with, its index),
#              eye/held_small/kept_back.py (tell_the_mine - the warp's own mine told of each save),
#              warp2/record/kept_file.py (read_kept, write_kept - the measured speed); numpy; (stdlib) time, pathlib.
#  Description:
#    THE TENSOR BOOKS USE THE WARP'S OWN COMPRESSION, AND MINE WHICH FORM SUITS WHAT.
#    OwnSpeed: how long the warp's own compression takes on this machine for a part of a size (a straight-line fit:
#      what every keeping costs + bytes / speed), measured on every tensor it keeps and kept beside the book - so a tensor is only tried when the epoch has the time it will take; before anything is measured, measured on
#      the tensor's own leading bytes (BUILD_LOG 2235) (a tensor
#      too big for this epoch waits for one that has it; it is not marked tried).
#    BaseChoice: for a tensor, the base that leaves the least to keep - of the same kind and shape in the book (an
#      earlier or later version of the same weights), standing on nothing itself - when its difference has fewer
#      non-nought bytes than the tensor has; else none.
#    OwnTry: form 7 made OUTSIDE the book's write lock (it takes long), read back and checked the same, and written
#      only if the tensor is still where it was and the form is smaller (TensorBook.upgrade_with).
#    FormMine: for each kind of tensor (its values' type and how many dimensions), which form gained most bytes a
#      second so far - kept in the book's own index - and the forms tried in that order, one never tried on that kind
#      first. Every try, won or not, is counted, so the order keeps being mined as the book changes.
#  User intention (Andrew, 2026-11-24 12:52: "It should be useing the warps internal form of compression and it
#    should be mining better forms for things. It should be an entire system we need to get it in there and running").
# ============================================================================
"""The warp's own compression in the tensor books, a base for each version, and the forms mined by what they gain."""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np

SPEED = "own_speed.json"
MINED = ("CREATE TABLE IF NOT EXISTS form_mine (kind TEXT NOT NULL, form INTEGER NOT NULL, tries INTEGER NOT NULL, "
         "won INTEGER NOT NULL, gained INTEGER NOT NULL, seconds REAL NOT NULL, PRIMARY KEY (kind, form)) WITHOUT ROWID")


class OwnSpeed:
    """Intention: how long the warp's own compression takes here for a part of a given size, measured, kept beside
    the book. Kept as the sums of a straight-line fit (seconds = what every keeping costs + bytes / speed): a speed
    kept as one ratio was set by small tensors, where the cost every keeping has outweighs the bytes, and left every
    big tensor owed for ever (BUILD_LOG 2235, measured live: 8 bytes in 0.011 s read as 740 bytes a second)."""

    def __init__(self, home) -> None:
        """Intention: read what was measured, or nothing measured yet. A file from 2234 (bytes, seconds) is read as
        the one keeping it describes."""
        from warp2.record.kept_file import read_kept
        self.file = Path(home) / SPEED
        kept = read_kept(self.file, dict)
        kept = kept if isinstance(kept, dict) else {}
        if "n" not in kept:
            size, took = float(kept.get("bytes", 0)), float(kept.get("seconds", 0.0))
            kept = {"n": 1 if took > 0 else 0, "s": size, "t": took, "ss": size * size, "st": size * took,
                    "largest": size}
        self.kept = kept

    def seconds_for(self, size: int):
        """Intention: the seconds a part of `size` bytes is expected to take; None before anything was measured.
        With one size measured (or no spread in sizes, or a fit that does not grow with size) it is in proportion to
        what was measured - the slower reading, never one that would promise a big tensor for nothing."""
        k = self.kept
        if k["n"] <= 0 or k["t"] <= 0:
            return None
        proportional = k["t"] * size / k["s"] if k["s"] > 0 else k["t"]
        spread = k["n"] * k["ss"] - k["s"] * k["s"]
        if k["n"] < 2 or spread <= 0:
            return proportional
        slope = (k["n"] * k["st"] - k["s"] * k["t"]) / spread
        if slope <= 0:
            return proportional
        return max(0.0, (k["t"] - slope * k["s"]) / k["n"]) + slope * size

    def rate(self):
        """Intention: bytes a second at the largest size measured; None before anything was measured."""
        took = self.seconds_for(int(self.kept["largest"]))
        return self.kept["largest"] / took if took else None

    def fits(self, size: int, left, values: np.ndarray | None = None) -> bool:
        """Intention: whether a tensor of `size` bytes can be kept in the seconds `left`. When the tensor is bigger
        than anything measured, the speed is first measured on its own leading bytes, a doubling at a time, until it
        is clear whether it fits (`probe`) - so a big tensor is neither tried whole unmeasured (the 2234 live turn
        sat 20 minutes in one try) nor owed for ever. No end set: it is tried."""
        if left is None:
            return True
        began = time.perf_counter()
        if values is not None and size > self.kept["largest"]:
            self.probe(values, left)
        took = self.seconds_for(size)
        return took is not None and took <= left - (time.perf_counter() - began)

    def probe(self, values: np.ndarray, left) -> None:
        """Intention (BUILD_LOG 2235): sizes measured on the tensor's own leading bytes, each twice the largest part
        measured (one value's bytes the first time), until the whole tensor is expected to fit in what is left of
        `left` (it is then tried), the next part is not expected to fit (the tensor is owed), or the whole tensor
        was measured. So the probing never takes more than the time left, and a size once measured is never measured
        again. The coder's first use in a process builds its tables, so a process warms it on one value first,
        unmeasured."""
        from warp2.corpus.kinds.pieces import squeezed
        raw = np.ascontiguousarray(values).view(np.uint8).ravel()
        one = max(1, int(values.dtype.itemsize))
        if not _WARM:
            squeezed(raw[:one].tobytes())
            _WARM.append(True)
        began = time.perf_counter()
        while self.kept["largest"] < raw.size:
            remaining = left - (time.perf_counter() - began)
            whole = self.seconds_for(raw.size)
            if whole is not None and whole <= remaining:
                return
            length = min(raw.size, max(one, int(self.kept["largest"]) * 2))
            expected = self.seconds_for(length)
            if expected is not None and expected > remaining:
                return
            at = time.perf_counter()
            squeezed(raw[:length].tobytes())
            self.measured(length, time.perf_counter() - at)

    def measured(self, size: int, seconds: float) -> None:
        """Intention: one keeping folded into the fit and written."""
        from warp2.record.kept_file import write_kept
        size, seconds = float(size), float(seconds)
        if seconds <= 0:
            return
        k = self.kept
        k["n"] += 1
        k["s"] += size
        k["t"] += seconds
        k["ss"] += size * size
        k["st"] += size * seconds
        k["largest"] = max(float(k["largest"]), size)
        write_kept(self.file, k, indent=1, sort_keys=True)


_WARM: list = []   # Intention: whether this process has warmed the warp's own coder (its tables built).


class BaseChoice:
    """Intention: the base, among the tensors of the same kind and shape, that leaves the least to keep."""

    def __init__(self, book) -> None:
        """Intention: the book the base must be in."""
        self.book = book

    def of(self, tag: bytes, values: np.ndarray, rows: list):
        """Intention: (the base's tag, its values) whose difference from `values` has the fewest non-nought bytes -
        fewer than the tensor itself has - or None. A base must stand on nothing itself (no chain of bases)."""
        raw = np.ascontiguousarray(values).view(np.uint8).ravel()
        best, best_count = None, int(np.count_nonzero(raw))
        for row in rows:
            other = bytes(row[0])
            if other == bytes(tag) or str(row[4]) != str(values.dtype.str) or str(row[5]) != ",".join(map(str, values.shape)):
                continue
            now = self.book.where(other)
            if now is None or bytes(now[7] or b""):
                continue
            base = np.ascontiguousarray(self.book.at(tuple(now))).view(np.uint8).ravel()
            if base.size != raw.size:
                continue
            count = int(np.count_nonzero(np.bitwise_xor(raw, base)))
            if count < best_count:
                best, best_count = (other, self.book.at(tuple(now))), count
        return best


class OwnTry:
    """Intention: form 7 for one tensor - made outside the write lock, checked, then written if still smaller."""

    def __init__(self, book) -> None:
        """Intention: the book, and the speed measured beside it."""
        self.book = book
        self.speed = OwnSpeed(book.home)

    def __call__(self, tag: bytes, values: np.ndarray, current_bytes: int, left, base=None,
                 than: int | None = None) -> dict | None:
        """Intention: {"form", "gain_bytes", "seconds"} when the tensor is now kept in form 7; None when it would not
        be smaller (than what it is kept as, or `than`), did not read back the same, moved meanwhile, or the epoch has
        not the time it would take."""
        from .forms import Own
        size = int(np.ascontiguousarray(values).nbytes)
        if not self.speed.fits(size, left, values):
            return None
        found = self.book.where(bytes(tag))
        if found is None:
            return None
        needs = (bytes(base[0]),) if base is not None else ()
        leaned = [base[1]] if base is not None else []
        began = time.perf_counter()
        form = Own()
        kept = form.pack(values, leaned)
        took = time.perf_counter() - began
        self.speed.measured(size, took)
        if len(kept) >= int(current_bytes if than is None else than):
            return None
        back = form.unpack(kept, str(found[4]), tuple(values.shape), leaned)
        if np.ascontiguousarray(back).view(np.uint8).tobytes() != np.ascontiguousarray(values).view(np.uint8).tobytes():
            return None
        row = self.book.upgrade_with(tuple(found), Own.number, needs, kept, than)
        if row is None:
            return None
        from .kept_back import tell_the_mine
        tell_the_mine(self.book.home, took)   # Intention (BUILD_LOG 2234): a save by the warp's own compression, told
        return {"form": Own.number, "gain_bytes": int(current_bytes) - int(row[3]),
                "seconds": round(time.perf_counter() - began, 6), "based": base is not None}


class FormMine:
    """Intention: for each kind of tensor, the forms in the order of the bytes a second they have gained on it."""

    def __init__(self, book) -> None:
        """Intention: the book; its index keeps what was mined."""
        self.book = book
        with self.book.writing():
            self.book.index.execute(MINED)

    @staticmethod
    def kind(values: np.ndarray) -> str:
        """Intention: the kind a tensor is mined under - its values' type and how many dimensions it has."""
        return f"{values.dtype.str}:{values.ndim}"

    def order(self, kind: str, forms: list) -> list:
        """Intention: `forms` (numbers) in the order to try them on this kind - any never tried on it first (so every
        form gets measured), then the most bytes gained a second."""
        with self.book.one_at_a_time:
            got = {int(f): (int(g), float(s)) for f, g, s in self.book.index.execute(
                "SELECT form, gained, seconds FROM form_mine WHERE kind = ?", (kind,))}
        untried = [f for f in forms if f not in got]
        tried = sorted((f for f in forms if f in got), key=lambda f: -(got[f][0] / max(got[f][1], 1e-9)))
        return untried + tried

    def counted(self, kind: str, form: int, gained: int, seconds: float) -> None:
        """Intention: one try of a form on this kind folded in - won when it gained."""
        with self.book.writing():
            self.book.index.execute(
                "INSERT INTO form_mine VALUES (?, ?, 1, ?, ?, ?) ON CONFLICT(kind, form) DO UPDATE SET "
                "tries = tries + 1, won = won + excluded.won, gained = gained + excluded.gained, "
                "seconds = seconds + excluded.seconds",
                (kind, int(form), int(gained > 0), int(max(0, gained)), float(seconds)))

    def table(self) -> list:
        """Intention: everything mined so far, for saying: (kind, form, tries, won, gained, seconds)."""
        with self.book.one_at_a_time:
            return [tuple(r) for r in self.book.index.execute(
                "SELECT kind, form, tries, won, gained, seconds FROM form_mine ORDER BY kind, form")]
