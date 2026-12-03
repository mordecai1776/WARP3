# WARP3/warp2/parts/web.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/parts/web.py
#  Used by   : warp2/models/worker.py (every ask about one part of an existing
#              file is shown the part's web), warp2/parts/fold.py (the parts in
#              the web are the ones opened first).
#  Uses      : warp2/parts/atoms.py (atoms — what the file's parts use and
#              define), warp2/parts/patterns.py (Patterns.siblings — parts of
#              the same shape elsewhere), warp2/store/store.py (`depends_on`
#              facts — who across the tree uses it), warp2/parts/blame.py
#              (what it has changed together with; how its shape has fared).
#  Description:
#    The connection web of the part being worked on: what it uses, what uses
#    it (in its file and across the tree), the file-level names it reads, and
#    proven parts of the same shape. It travels with the part, so the model
#    changing it knows what else it touches.
#  User intention (Andrew, 2026-09-23): the part being worked on "should have a
#    connection web that goes with the part it is working on to tell it what
#    other parts interact with it make sure that is in there."
# ============================================================================
from __future__ import annotations


class PartWeb:
    """What one part of one file is connected to."""

    def __init__(self, store=None, patterns=None, blame=None) -> None:
        """Intention: keep the store, the parts index and the part-level blame record the web is read from."""
        self.store = store
        self.patterns = patterns
        # Intention: the part-level record (warp2/parts/blame.py): what this
        # part really changes with, and how often its shape is refused.
        self.blame = blame

    def of(self, source: str, path: str, place: str) -> dict:
        """The web of `place` in this file; {} when the part is not there.

        Intention: EVERY LINK IS READ, NONE GUESSED — from the part's own
        names (atoms), the KG's `depends_on` facts, and the shape index.
        """
        from warp2.parts.atoms import atoms
        found = [a for a in atoms(source, path) if a.kind in ("FunctionDef", "AsyncFunctionDef", "ClassDef")]
        part = next((a for a in found if a.place == place or a.place.split(".")[-1] == place), None)
        if part is None:
            return {}
        name = part.place.split(".")[-1]
        defined = {a.place.split(".")[-1]: a.place for a in found if a.depth == 0 or "." in a.place}
        top = {a.place for a in found if a.depth == 0}
        web = {
            "part": part.place,
            "uses": sorted({defined[n] for n in part.uses if n in defined and defined[n] != part.place
                            and not defined[n].startswith(part.place + ".")}),
            "used_by": sorted({a.place for a in found if a.place != part.place and name in a.uses
                               and not a.place.startswith(part.place + ".")}),
            "reads": sorted(n for n in part.uses if n.isupper()),
            "across": self._across(path, part.place),
            "same_shape": self._siblings(part.shape, f"{path}::{part.place}"),
            "changes_with": self.blame.changes_with(f"{path}::{part.place}") if self.blame is not None else [],
            "breaks": self.blame.breaks(path) if self.blame is not None else [],
            "shape_record": list(self.blame.blame.get(part.shape, [0, 0])) if self.blame is not None else [0, 0],
        }
        web["used_by"] = [p for p in web["used_by"] if p in top or "." in p]
        return web

    def _across(self, path: str, place: str) -> list:
        """Intention: who ELSEWHERE depends on this part, as the KG has it."""
        if self.store is None:
            return []
        symbol = f"{path}::{place}"
        return sorted({str(f["subject"]) for f in self.store.current(relation="depends_on", obj=symbol)
                       if not str(f["subject"]).startswith(path + "::")})

    def _siblings(self, shape: str, besides: str) -> list:
        """Intention: parts with the same shape — the common set this part is one of."""
        if self.patterns is None:
            return []
        return self.patterns.siblings(shape, besides=besides)

    @staticmethod
    def says(web: dict, most: int = 6) -> str:
        """The web as lines for a prompt; "" when there is none.

        Intention: each list names up to `most` places and says how many more
        there are, so a part used everywhere is still one short block.
        """
        if not web:
            return ""

        def listed(label: str, items: list) -> str:
            """Intention: one prompt line naming up to `most` items and how many more; "" when there are none."""
            if not items:
                return ""
            more = f" (+{len(items) - most} more)" if len(items) > most else ""
            return f"- {label}: " + ", ".join(items[:most]) + more

        rows = [listed("it uses", web.get("uses", [])),
                listed("used in this file by", web.get("used_by", [])),
                listed("used elsewhere by", web.get("across", [])),
                listed("file-level names it reads", web.get("reads", [])),
                listed("same shape as", web.get("same_shape", [])),
                listed("has changed together with", web.get("changes_with", [])),
                listed("changing this file has broken the proof of", web.get("breaks", []))]
        judged, blamed = (web.get("shape_record") or [0, 0])[:2]
        if judged:
            rows.append(f"- parts of this shape were refused {blamed} of {judged} times")
        rows = [row for row in rows if row]
        return (f"connections of `{web['part']}`:\n" + "\n".join(rows)) if rows else ""
