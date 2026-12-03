# WARP3/warp2/parts/patterns.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/parts/patterns.py
#  Used by   : warp2/work/side/break_down.py (keeps it current, one changed
#              file at a time), warp2/parts/web.py (a part's same-shaped
#              siblings), warp2/work/sources.py (`parts_to_split` reads the
#              part sizes it states).
#  Uses      : warp2/parts/atoms.py (atoms), warp2/store/store.py (the KG —
#              recurring shapes and every definition's size and shape are
#              stated there); stdlib hashlib, json, pathlib.
#  Description:
#    The distribution of parts across the whole tree: which shapes recur, how
#    often, and one place each is found. A shape that recurs is the "common
#    set" work is built from; a part can be written from a proven sibling of
#    the same shape instead of from nothing.
#  User intention (Andrew, 2026-09-23): "that distribution makes a pattern that
#    we can take advantage of and to do that to the most we have to start with
#    the smallest parts of everything." "The point of all of that is to take as
#    much load off of everything as possible."
#    Measured that day on projects/: 46,851 parts; 30,407 of them (65%) have a
#    shape found somewhere else too, in 3,948 recurring shapes.
# ============================================================================
from __future__ import annotations

import hashlib
import json
from pathlib import Path

HOME = "parts"
INDEX = "atoms_index.json"
# Intention: the KG's names for what this states.
SHAPE = "shape:"
PART_SIZE = "part_size"
PART_SHAPE = "part_shape"


def _files(root: Path) -> list:
    """Intention: the project files the loop works in — the same set the debts are kept for."""
    home = root / "projects"
    if not home.is_dir():
        return []
    return sorted(p for p in home.rglob("*.py")
                  if not any(part.startswith(("_retired", "__pycache__", ".")) for part in p.relative_to(home).parts))


class Patterns:
    """The tree's parts, kept per file, read again only for a file whose bytes changed."""

    def __init__(self, root, state_dir, store=None) -> None:
        """Intention: keep the tree root, the path of the parts index, and the optional store."""
        self.root = Path(root)
        self.path = Path(state_dir) / HOME / INDEX
        self.store = store

    def load(self) -> dict:
        """Intention: {file: {"sha", "shapes": {shape: count}, "defs": [...]}}; empty when there is none yet."""
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save(self, index: dict) -> None:
        """Intention: write the parts index to its file, making the folder if needed."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(index), encoding="utf-8")

    @staticmethod
    def entry(source: str, path: str) -> dict:
        """One file's part of the index: every shape it holds, and each definition in full."""
        from warp2.parts.atoms import atoms
        found = atoms(source, path)
        shapes: dict = {}
        for atom in found:
            shapes[atom.shape] = shapes.get(atom.shape, 0) + 1
        defs = [{"place": a.place, "kind": a.kind, "size": a.size, "shape": a.shape, "sig": a.sig,
                 "uses": a.uses, "defines": a.defines}
                for a in found if a.kind in ("FunctionDef", "AsyncFunctionDef", "ClassDef")]
        return {"sha": hashlib.sha256(source.encode("utf-8")).hexdigest()[:16],
                "shapes": shapes, "defs": defs}

    def refresh(self, most: int = 0) -> dict:
        """Bring the index up to the tree: changed files re-read, gone files dropped.

        Intention: SMOOTH, NOT A SWEEP. `most` > 0 reads at most that many
        changed files this call, oldest-indexed first, so a turn can take a
        slice and the next turn the rest; 0 reads every changed file.
        """
        index = self.load()
        present = {p.relative_to(self.root).as_posix(): p for p in _files(self.root)}
        gone = [path for path in index if path not in present]
        # Intention: CLEAN — a part that is no longer there stops being stated.
        dropped = []
        for path in gone:
            dropped += [f"{path}::{part['place']}" for part in index.pop(path)["defs"]]
        read = 0
        changed = []
        changed_stamp = False
        for path, full in present.items():
            if most and read >= most:
                break
            # Intention: a file whose size and time are what the index saw is
            # not read at all; one that moved is read and its bytes compared.
            try:
                seen = full.stat()
            except OSError:
                continue
            stamp = [seen.st_size, int(seen.st_mtime)]
            if index.get(path, {}).get("stamp") == stamp:
                continue
            try:
                source = full.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            sha = hashlib.sha256(source.encode("utf-8")).hexdigest()[:16]
            if index.get(path, {}).get("sha") == sha:
                index[path]["stamp"] = stamp
                changed_stamp = True
                continue
            before = {part["place"] for part in index.get(path, {}).get("defs", [])}
            index[path] = dict(self.entry(source, path), stamp=stamp)
            dropped += [f"{path}::{place}" for place in before - {part["place"] for part in index[path]["defs"]}]
            changed.append(path)
            read += 1
        if changed or gone or changed_stamp:
            self._save(index)
            if self.store is not None:
                self._state(index, changed, dropped)
        return {"files": len(present), "read": read, "gone": len(gone), "left": self._left(index, present)}

    def _left(self, index: dict, present: dict) -> int:
        """Intention: how many files still differ from the index — 0 when it is current."""
        return sum(1 for path in present if path not in index)

    def counts(self, index: dict | None = None) -> dict:
        """{shape: how many parts across the tree have it}."""
        index = self.load() if index is None else index
        total: dict = {}
        for entry in index.values():
            for shape, n in entry["shapes"].items():
                total[shape] = total.get(shape, 0) + n
        return total

    def _state(self, index: dict, changed: list, dropped: list) -> None:
        """Intention: INTO THE KG — every definition's size and shape, and each recurring shape's count and a place it is found.

        Only what changed is stated; the store's own rule that a restatement
        is not a new fact keeps it from growing for nothing.
        """
        counts = self.counts(index)
        touched = set()
        for path in changed:
            for part in index[path]["defs"]:
                subject = f"{path}::{part['place']}"
                # Intention: a function's size is what a model must write back
                # to change it; a class is made of its methods, each its own part.
                if part.get("kind") != "ClassDef":
                    self.store.assert_fact(subject, "has", attr=PART_SIZE, value=int(part["size"]))
                self.store.assert_fact(subject, "has", attr=PART_SHAPE, value=part["shape"])
                touched.add(part["shape"])
            touched.update(index[path]["shapes"])
        for subject in dropped:
            for attr in (PART_SIZE, PART_SHAPE):
                for fact in self.store.current(subject=subject, attr=attr):
                    self.store.invalidate(fact["key"], reason=f"{subject} is no longer a part")
        for shape in sorted(touched):
            n = int(counts.get(shape, 0))
            if n > 1:
                self.store.assert_fact(SHAPE + shape, "has", attr="count", value=n)

    def by_sig(self, sig: str) -> list:
        """Every definition called the same way — same name, same parameters — as (file, place, shape)."""
        out = []
        for path, entry in sorted(self.load().items()):
            for part in entry["defs"]:
                if part.get("sig") == sig:
                    out.append((path, part["place"], part["shape"]))
        return out

    def siblings(self, shape: str, besides: str = "") -> list:
        """Other definitions with this shape, as `path::place` — a proven example to work from."""
        out = []
        for path, entry in self.load().items():
            for part in entry["defs"]:
                where = f"{path}::{part['place']}"
                if part["shape"] == shape and where != besides:
                    out.append(where)
        return out
