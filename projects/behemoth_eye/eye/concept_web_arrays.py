# WARP3/projects/behemoth_eye/eye/concept_web_arrays.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/concept_web_arrays.py
#  Used by   : eye/concept_web_parts.py (WebParts.sections: when the Eye was
#              given a home for its web, `web_home`, the edges are written
#              here; expand reads them back); eye/warp_eye.py (the save sets
#              eye.web_home); eye/tests/test_concept_web_edges_are_kept_beside.py.
#  Uses      : eye/relations/web_edges.py (_plain, _KINDS: the same reading of
#              the tables each_edge_of does), eye/relations/pair_rows.py
#              (drawn_rows), eye/hierarchy/relations_file.py
#              (_ArrayWriter: one .npy a block at a time, moved into place),
#              eye/edge_set_digest.py (EdgeSet.add_parts),
#              warp2/record/kept_file.py; numpy; stdlib hashlib, math, pathlib.
#  Description:
#    THE CONCEPT WEB'S EDGES, KEPT BESIDE concept_web.json AS NUMBERS, NOT AS
#    TEXT. Measured 2026-12-10: concept_web.json was 3.84 GB, nearly all of it
#    63.4 million edge rows as JSON text; a full write took 433-675 s of the
#    save (save_phases.jsonl, 7 full writes in 24 h) and wrote a second 3.8 GB
#    copy beside the old file before moving it in, on a disk with 5-40 GB
#    free (train_pairs died of "No space left on device" at 15:56 UTC).
#    Measured in the VM, per million edges: making each edge a dict 3.5 s,
#    its row 5.3 s, the JSON 2.0 s, the edge-set digest 2.3 s.
#    Here the edges go into state/models/eye/concept_web_edges/: names.json
#    and sides.json (each name and side once) and one .npy per column of
#    EDGE_COLUMNS, one entry per edge, in the same order each_edge_of gives
#    them: source, target (int32 places in names), side (uint8 place in
#    sides), value, synonym, opposite, broader, shared, order (float32,
#    rounded as before; NaN where the edge has no such key) and stands
#    (uint8: 1, 0, or 2 where the edge has no "stands"). Every edge, every
#    value, nothing dropped; about 34 bytes an edge instead of about 60.
#    The rows of each book are made a table row at a time with numpy, no
#    dict per edge; the edge-set digest (BUILD_LOG 2228) is taken from the
#    same four parts, so it is the same digest as before.
#    concept_web.json keeps its other sections, and its "edges" section says
#    where the edges are, how many, and the sha256 of their bytes - so the
#    file changes whenever an edge or a value does.
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment ... even if we need to breake things into smaller
#    parts". (Andrew, keep everything, muse-503/510): "A compact version is
#    fine".
# ============================================================================
"""The concept web's edges kept beside concept_web.json as names and number arrays."""
from __future__ import annotations

import hashlib
import math
from pathlib import Path

import numpy as np

# Intention: the folder beside concept_web.json that holds the edges.
FOLDER = "concept_web_edges"
# Intention: one .npy per column, in EDGE_COLUMNS order, with its kind.
COLUMNS = (("source", "<i4"), ("target", "<i4"), ("side", "u1"), ("value", "<f4"), ("synonym", "<f4"),
           ("opposite", "<f4"), ("broader", "<f4"), ("shared", "<f4"), ("stands", "u1"), ("order", "<f4"))
# Intention: the float columns; NaN in them is "the edge has no such key".
FLOATS = ("value", "synonym", "opposite", "broader", "shared", "order")
# Intention: the stands entry of an edge that has no "stands".
NO_STANDS = 2
FORMAT = "concept_web arrays 1: the edges are kept in the folder named by edges.kept_in, one .npy per EDGE_COLUMNS " \
         "column, source/target places in names.json, side a place in sides.json, NaN or stands 2 where the edge " \
         "has no such key (eye/concept_web_arrays.py)"


class Places:
    """Each name (or side) given a place the first time it is met."""

    def __init__(self) -> None:
        """Intention: none met yet."""
        self.found, self.at = [], {}

    def of(self, value: str) -> int:
        """Intention: the place of one name."""
        if value not in self.at:
            self.at[value] = len(self.found)
            self.found.append(value)
        return self.at[value]


class EdgeColumns:
    """The ten column files, written a block at a time, each block's bytes also taken into one sha256."""

    def __init__(self, folder: Path) -> None:
        """Intention: a writer per column, nothing written yet."""
        from .hierarchy.relations_file import _ArrayWriter
        folder.mkdir(parents=True, exist_ok=True)
        self.writers = {name: _ArrayWriter(folder / f"{name}.npy", kind) for name, kind in COLUMNS}
        self.taking = {name: hashlib.sha256() for name, _kind in COLUMNS}
        self.kinds = dict(COLUMNS)

    def add(self, block: dict) -> None:
        """Intention: one block of edges, every column the same length."""
        for name, values in block.items():
            values = np.ascontiguousarray(values, dtype=self.kinds[name])
            self.taking[name].update(values.tobytes())
            self.writers[name].add(values)

    def close(self) -> str:
        """Intention: every column moved into place; the sha256 of all their bytes, column by column."""
        for writer in self.writers.values():
            writer.close()
        whole = hashlib.sha256()
        for name, _kind in COLUMNS:
            whole.update(self.taking[name].digest())
        return whole.hexdigest()

    def drop(self) -> None:
        """Intention: a write that failed leaves no file of its own behind."""
        for writer in self.writers.values():
            writer.drop()


def book_blocks(book, side: str, min_weight: float = 0.0):
    """(i, js, columns) for each name of one book with drawn edges to later names, in each_edge_of's order.

    Intention: the same edges and the same numbers as each_edge_of (relations/web_edges.py), a table row at a time
    as arrays: values rounded in float64 exactly as there, "order" NaN where that edge has none.
    """
    from .relations.pair_rows import drawn_rows
    from .relations.web_edges import _KINDS, _plain
    names = book.train.names
    n = len(names)
    if not n:
        return
    raw = book.table()
    order = _plain(book.order.of())
    where = book.order.index
    place = np.array([where[a] if a in where else -1 for a in names], dtype=np.int64)
    # Intention (BUILD_LOG 2931): the drawn twos come from pair_rows.drawn_rows - through the table's pairs when it
    # is held as pairs - the same rows each_edge_of walks.
    for i, js, t in drawn_rows(raw, n, min_weight, _KINDS):
        columns = {"value": np.round(t["value"], 4), "synonym": np.round(t["synonym"], 4),
                   "opposite": np.round(t["opposite"], 4), "broader": np.round(t["broader"], 4),
                   "shared": np.round(t["shared"], 1), "stands": t["stands"].astype(bool)}
        pa = int(place[i])
        if pa >= 0:
            pbs = place[js]
            ords = np.round(order[pa, np.where(pbs >= 0, pbs, 0)].astype(np.float64), 4)
            columns["order"] = np.where(pbs >= 0, ords, np.nan)
        else:
            columns["order"] = np.full(len(js), np.nan)
        yield i, js, columns


def write_edges(parts, folder: Path, edge_set) -> int:
    """Every drawn edge of the web (WebParts._drawn's books, then its tasks' uses) into `folder`; how many.

    Intention: the books a row at a time with numpy; each edge also taken into `edge_set` (EdgeSet.add_parts).
    names.json and sides.json are written after the columns; the sha256 and the standing count are left on `parts`.
    """
    from warp2.record.kept_file import write_kept
    eye, side = parts.eye, parts.side
    names, sides = Places(), Places()
    columns = EdgeColumns(folder)
    count, standing = 0, 0
    try:
        books = []
        if side in ("concepts", "both") and eye.concept_relations.train.names:
            books.append((eye.concept_relations, "concepts"))
        if side in ("actions", "both") and eye.action_relations.train.names:
            books.append((eye.action_relations, "actions"))
        for book, book_side in books:
            book_names = [str(a) for a in book.train.names]
            at = np.array([names.of(a) for a in book_names], dtype=np.int64)
            side_at = sides.of(book_side)
            for i, js, cols in book_blocks(book, book_side, parts.min_weight):
                a, stands = book_names[i], cols["stands"]
                for j, s in zip(js.tolist(), stands.tolist()):
                    edge_set.add_parts(a, book_names[j], book_side, s)
                block = {"source": np.full(len(js), at[i]), "target": at[js], "side": np.full(len(js), side_at)}
                block.update({k: cols[k] for k in ("value", "synonym", "opposite", "broader", "shared")})
                block["stands"] = stands.astype(np.uint8)
                block["order"] = cols["order"]
                columns.add(block)
                count += len(js)
                standing += int(np.count_nonzero(stands))
        for part, task in parts._tasks().items():
            task_id = f"task: {part}"
            for used in getattr(task, "used", ()):
                edge_set.add_parts(task_id, used, "task_use", True)
                block = {"source": [names.of(task_id)], "target": [names.of(used)], "side": [sides.of("task_use")],
                         "value": [1.0], "stands": [1]}
                block.update({k: [np.nan] for k in ("synonym", "opposite", "broader", "shared", "order")})
                columns.add(block)
                count += 1
                standing += 1
        sha = columns.close()
    except BaseException:
        columns.drop()
        raise
    write_kept(folder / "names.json", names.found)
    write_kept(folder / "sides.json", sides.found)
    parts.edges_sha256, parts.edges_standing = sha, standing
    return count


def read_edges(folder) -> list:
    """The edges kept in `folder`, each as the whole web gives it (keys it has, and only those).

    Intention: the reader's door for checks and small webs - plain numbers, nothing unpickled; floats come back
    rounded as they were written (4 places, "shared" 1).
    """
    from warp2.record.kept_file import read_kept
    folder = Path(folder)
    names, sides = read_kept(folder / "names.json", None), read_kept(folder / "sides.json", None)
    if not isinstance(names, list) or not isinstance(sides, list):
        return []
    cols = {name: np.load(folder / f"{name}.npy", allow_pickle=False).tolist() for name, _kind in COLUMNS}
    edges = []
    for at in range(len(cols["source"])):
        edge = {"source": names[cols["source"][at]], "target": names[cols["target"][at]],
                "side": sides[cols["side"][at]]}
        for key in ("value", "synonym", "opposite", "broader", "shared", "stands", "order"):
            value = cols[key][at]
            if key == "stands":
                if value != NO_STANDS:
                    edge[key] = bool(value)
            elif not math.isnan(value):
                edge[key] = round(value, 1 if key == "shared" else 4)
        edges.append(edge)
    return edges


def array_sections(parts, home):
    """The web as the save writes it when it has a home: the compact file's sections, with the edges kept in
    home/concept_web_edges and "edges" saying where, how many, and their sha256.

    Intention: the counts at the end are those of what was written; the edge set's digest is set as
    WebParts.edges sets it (BUILD_LOG 2228).
    """
    from .edge_set_digest import EdgeSet
    from .piece_json import Sections
    from .concept_web_parts import EDGE_COLUMNS
    seen = {"nodes": 0, "edges": 0, "groups": 0}
    taking = EdgeSet()

    def nodes() -> list:
        """Intention: the nodes, counted."""
        made = parts.nodes()
        seen["nodes"] = len(made)
        return made

    def edges() -> dict:
        """Intention: the edges written beside the file; where they are said here."""
        seen["edges"] = write_edges(parts, Path(home) / FOLDER, taking)
        parts.edge_set = taking.digest()
        if parts.eye is not None:
            parts.eye.made_edge_set = parts.edge_set
        return {"kept_in": FOLDER, "count": seen["edges"], "sha256": parts.edges_sha256}

    def groups() -> list:
        """Intention: the groups, counted."""
        made = parts.groups()
        seen["groups"] = len(made)
        return made

    def stats() -> dict:
        """Intention: the counts; standing edges as counted while they were written."""
        return parts.stats(seen["nodes"], seen["edges"], getattr(parts, "edges_standing", 0), seen["groups"])

    return Sections([("format", lambda: FORMAT), ("edge_columns", lambda: list(EDGE_COLUMNS)),
                     ("nodes", nodes), ("edges", edges), ("groups", groups), ("stats", stats)])
