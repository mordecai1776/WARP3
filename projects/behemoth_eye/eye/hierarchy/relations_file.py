# WARP3/projects/behemoth_eye/eye/hierarchy/relations_file.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/hierarchy/relations_file.py
#  Used by   : projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all hands
#              it to summary() as `kept`; settle() after hierarchy.json is
#              written); eye/hierarchy/summary.py (side: kept.of(name, book));
#              warp2/app/parts/eye_digest.py (reads the arrays back);
#              eye/tests/test_relations_are_kept_beside_hierarchy.py.
#  Uses      : eye/hierarchy/kept_relations.py (relations_key, the same key),
#              eye/relations/pair_rows.py (standing_rows),
#              eye/own_temporary.py, eye/keeping.py (replace_patiently),
#              warp2/record/kept_file.py; numpy; stdlib hashlib, pathlib.
#  Description:
#    EVERY RELATION THAT STANDS, KEPT BESIDE hierarchy.json AS NUMBERS, NOT
#    AS TEXT. Measured 2026-12-10: hierarchy.json was 5.14 GB, of which
#    5.13 GB was the concept side's relations as JSON rows [a, b, value,
#    shared], each row naming both concepts in full (most are 70-character
#    <wt:...> tags). Each full save wrote a second 5 GB copy beside the old
#    one before moving it into place; at 15:56 UTC a 2.8 h train_pairs step
#    died there with "No space left on device", and the window's digest had
#    to read the whole file as JSON.
#    Here each side's relations go into a folder of their own,
#    state/models/eye/hierarchy_relations/<side>/: names.json (every name,
#    once, in order) and four plain numpy arrays, one entry per relation:
#    i, j (int32, the two names' places), value (float32, rounded to 4 as
#    before) and shared (float32, rounded to 1 as before). Same relations,
#    same order, nothing left out; about 16 bytes a relation instead of
#    about 140. hierarchy.json keeps only where they are and how many:
#    "relations": {"kept_in": "hierarchy_relations/<side>", "count": N,
#    "key": ...}. The arrays are written again only when the side's key
#    (kept_relations.relations_key: the makers' code, the names, the three
#    tables) moved, or a file is missing; each file is written under a
#    temporary name and moved into place, and the key record is written last,
#    so a cut-off write is made again next time.
#  User intention (Andrew, 2026-09-25): "Add an Eye tree tab" - "The shown
#    data needs to be pruned out to what is needed to understand with more of
#    a visuals centered concept". Keep everything: no relation is dropped;
#    only the form it is kept in changes.
# ============================================================================
"""A side's relations kept beside hierarchy.json as names and four number arrays, written only when they moved."""
from __future__ import annotations

from pathlib import Path

import numpy as np

# Intention: the folder beside hierarchy.json that holds each side's relations.
FOLDER = "hierarchy_relations"
# Intention: the four arrays, their kinds, one entry per relation.
ARRAYS = (("i", "<i4"), ("j", "<i4"), ("value", "<f4"), ("shared", "<f4"))


def _numpy(x) -> np.ndarray:
    """Intention: a tensor or array as a numpy array, without changing its numbers."""
    if hasattr(x, "detach"):
        x = x.detach().cpu()
        try:
            return x.numpy()
        except TypeError:
            return x.float().numpy()
    return np.asarray(x)


def each_row_block(book):
    """(i, js, values, shared) for each name that has standing relations with later names, in each_standing's order.

    Intention: the same relations and order as summary.each_standing, a row of the table at a time, as arrays.
    """
    if not book.train.names:
        return
    from ..relations.pair_rows import standing_rows
    table = book.table()
    # Intention (BUILD_LOG 2931): the rows come from pair_rows.standing_rows - through the table's pairs when it is
    # held as pairs - the same rows summary.each_standing walks.
    for i, js, value, share in standing_rows(table, len(book.train.names)):
        values = np.round(_numpy(value).astype(np.float64), 4).astype(np.float32)
        shared = np.round(_numpy(share).astype(np.float64), 1).astype(np.float32)
        yield i, _numpy(js).astype(np.int32), values, shared


class _ArrayWriter:
    """One .npy file written a block at a time under a temporary name, its length known only at the end."""

    def __init__(self, path: Path, kind: str) -> None:
        """Intention: the temporary file opened; the header is written at close, once the length is known."""
        from ..own_temporary import own_temporary
        self.path, self.kind, self.count = path, kind, 0
        self.temporary = own_temporary(path)
        self.body = own_temporary(path, ".body")
        self.out = open(self.body, "wb")

    def add(self, values: np.ndarray) -> None:
        """Intention: one block of numbers appended."""
        values = np.ascontiguousarray(values, dtype=self.kind)
        self.out.write(values.tobytes())
        self.count += int(values.size)

    def close(self) -> None:
        """Intention: header then body into the temporary file, moved into place - a whole .npy or none."""
        from ..keeping import replace_patiently
        self.out.close()
        with open(self.temporary, "wb") as whole:
            np.lib.format.write_array_header_1_0(
                whole, {"descr": self.kind, "fortran_order": False, "shape": (self.count,)})
            with open(self.body, "rb") as body:
                while True:
                    chunk = body.read(1 << 22)
                    if not chunk:
                        break
                    whole.write(chunk)
        self.body.unlink()
        replace_patiently(self.temporary, self.path)

    def drop(self) -> None:
        """Intention: a write that failed leaves no file of its own behind."""
        try:
            self.out.close()
        except OSError:  # fault: ok - closing a broken handle only
            pass
        for leftover in (self.body, self.temporary):
            try:
                leftover.unlink()
            except OSError:  # fault: ok - not there is the wanted end
                pass


def write_side(folder: Path, book) -> int:
    """Every standing relation of one side written into `folder`; how many. Intention: names, then the arrays."""
    from warp2.record.kept_file import write_kept
    folder.mkdir(parents=True, exist_ok=True)
    write_kept(folder / "names.json", [str(n) for n in book.train.names])
    writers = {name: _ArrayWriter(folder / f"{name}.npy", kind) for name, kind in ARRAYS}
    try:
        for i, js, values, shared in each_row_block(book):
            writers["i"].add(np.full(len(js), i, dtype=np.int32))
            writers["j"].add(js)
            writers["value"].add(values)
            writers["shared"].add(shared)
        for writer in writers.values():
            writer.close()
    except BaseException:
        for writer in writers.values():
            writer.drop()
        raise
    return writers["i"].count


def read_side(folder) -> dict:
    """{"names", "i", "j", "value", "shared"} of one side as written; {} when it is not all there.

    Intention: the reader's door - nothing is unpickled, the arrays are plain numbers.
    """
    from warp2.record.kept_file import read_kept
    folder = Path(folder)
    names = read_kept(folder / "names.json", None)
    if not isinstance(names, list):
        return {}
    try:
        out = {name: np.load(folder / f"{name}.npy", allow_pickle=False) for name, _kind in ARRAYS}
    except (OSError, ValueError):  # fault: ok - a side not written (yet) reads as none
        return {}
    out["names"] = [str(n) for n in names]
    return out


def rows_of(side: dict) -> list:
    """Intention: a side read back as the old rows [a, b, value, shared] - for checks and small readers."""
    names = side.get("names") or []
    return [[names[a], names[b], round(float(v), 4), round(float(s), 1)]
            for a, b, v, s in zip(side["i"].tolist(), side["j"].tolist(), side["value"].tolist(),
                                  side["shared"].tolist())] if names else []


class RelationsFile:
    """Each side's relations kept as arrays beside hierarchy.json, made again only when their key moved."""

    def __init__(self, home) -> None:
        """Intention: the Eye's home; the key record lives in hierarchy_relations/key.json."""
        from warp2.record.kept_file import read_kept
        self.home = Path(home)
        self.folder = self.home / FOLDER
        self.path = self.folder / "key.json"
        kept = read_kept(self.path, {})
        self.kept = kept if isinstance(kept, dict) else {}
        self.how, self.pending = {}, {}

    def _whole(self, side: str) -> bool:
        """Intention: every file of a side is there."""
        here = self.folder / side
        return (here / "names.json").is_file() and all((here / f"{n}.npy").is_file() for n, _k in ARRAYS)

    def of(self, side: str, book) -> dict:
        """Where a side's relations are and how many. Intention: written again only when their key moved."""
        import hashlib
        from .kept_relations import relations_key
        # Intention: this file's own code is in the key too, so a change to how the arrays are written makes them again.
        own = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        key = hashlib.sha256(f"{relations_key(book)}:{own}".encode("utf-8")).hexdigest()
        record = self.kept.get(side) if isinstance(self.kept.get(side), dict) else {}
        if record.get("key") == key and self._whole(side):
            self.how[side] = "kept"
            count = int(record.get("count", 0))
        else:
            self.how[side] = "made"
            count = write_side(self.folder / side, book)
        self.pending[side] = {"key": key, "count": count}
        return {"kept_in": f"{FOLDER}/{side}", "count": count, "key": key}

    def settle(self) -> None:
        """Intention: the key record written last, after hierarchy.json, so a cut-off save makes the arrays again."""
        if not self.pending:
            return
        from warp2.record.kept_file import write_kept
        record = dict(self.kept)
        record.update(self.pending)
        self.folder.mkdir(parents=True, exist_ok=True)
        write_kept(self.path, record)
        self.kept, self.pending = record, {}
