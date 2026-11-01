# WARP2/warp2/parts/blame.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/parts/blame.py
#  Used by   : warp2/models/worker.py (every answer the gate judges is counted
#              here, part by part), warp2/parts/web.py (a part's shape record
#              and the parts it changes with), warp2/train/weights.py (a part
#              example of a shape models get wrong weighs more),
#              warp2/work/side/break_down.py (the record goes into the KG).
#  Uses      : warp2/parts/atoms.py (atoms), warp2/gate/grandfather.py (items —
#              the names a complaint lists); stdlib json, pathlib.
#  Description:
#    Blame that lands on the part. Every judged answer is broken into its
#    functions: each one's SHAPE is counted as judged, and blamed when the
#    gate's complaint names it. And every answer that changed an existing file
#    records which of its parts changed TOGETHER — the groups parts really
#    work in.
#  User intention (Andrew, 2026-09-23): self-improvement "through refining of
#    the smallest parts and how they interact". His retraining rule
#    (2026-09-11): the mistake sets the weight.
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

HOME = "parts"
BLAME = "blame.json"
GROUPS = "groups.json"
_FUNCTIONS = ("FunctionDef", "AsyncFunctionDef")


def named(issues) -> set:
    """The part names the gate's complaints point at — `f(x)` and `Holder.hold` both name their function."""
    from warp2.gate.grandfather import items
    out = set()
    for issue in issues or ():
        for one in items(str(issue)):
            name = one.split("(", 1)[0].strip()
            if name.replace(".", "").replace("_", "").isalnum():
                out.add(name.split(".")[-1])
    return out


def exact(source: str) -> dict:
    """{place: the function's exact structure} for every function and method; {} when it does not parse."""
    import ast
    found: dict = {}

    def walk(body, prefix):
        """Intention: go through every def and class at any depth and keep each function's exact
        structure by its place.
        """
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                place = f"{prefix}.{node.name}" if prefix else node.name
                if not isinstance(node, ast.ClassDef):
                    found[place] = ast.dump(node, annotate_fields=False)
                walk(node.body, place)

    try:
        walk(ast.parse(str(source or "")).body, "")
    except (SyntaxError, ValueError):
        return {}
    return found


def _table(path: Path) -> dict:
    """Intention: a kept table, or an empty one when it is not there yet."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


class PartBlame:
    """Per shape: how often it was judged and how often it was blamed; per pair of parts: how often they changed together."""

    def __init__(self, state_dir) -> None:
        """Intention: load the blame table and the changed-together table from the state folder."""
        self.home = Path(state_dir) / HOME
        self.blame = _table(self.home / BLAME)
        self.groups = _table(self.home / GROUPS)

    def _save(self) -> None:
        """Intention: both tables written together; a failed write never stops the work being judged."""
        try:
            self.home.mkdir(parents=True, exist_ok=True)
            (self.home / BLAME).write_text(json.dumps(self.blame), encoding="utf-8")
            (self.home / GROUPS).write_text(json.dumps(self.groups), encoding="utf-8")
        except OSError:
            pass

    def judged(self, path: str, content: str, issues, previous: str = "") -> dict:
        """Count one judged answer: each function's shape judged, the named ones blamed; and, when it changed a file, what changed together.

        Intention: a complaint about the whole file (its header, that it does
        not parse) blames no part — only a complaint that names a part lands
        on it.
        """
        from warp2.parts.atoms import atoms
        parts = [a for a in atoms(content, path) if a.kind in _FUNCTIONS]
        blamed = named(issues)
        for part in parts:
            cell = self.blame.setdefault(part.shape, [0, 0])
            cell[0] += 1
            cell[1] += int(part.place.split(".")[-1] in blamed)
        moved = self._changed(content, previous) if previous and not issues else []
        for index, one in enumerate(moved):
            for other in moved[index + 1:]:
                key = "|".join(sorted((f"{path}::{one}", f"{path}::{other}")))
                self.groups[key] = int(self.groups.get(key, 0)) + 1
        self._save()
        return {"parts": len(parts), "blamed": sorted(blamed & {p.place.split(".")[-1] for p in parts}),
                "changed_together": moved}

    @staticmethod
    def _changed(content: str, previous: str) -> list:
        """Intention: the functions whose code is new or different from the file before — what this change actually touched.

        Compared exactly, not by shape: `n + 1` becoming `n + 2` is the same
        shape and a real change.
        """
        now, before = exact(content), exact(previous)
        return sorted(place for place, code in now.items() if before.get(place) != code)

    def broke(self, changed: str, broken: str) -> None:
        """Intention: a change to `changed` was followed by `broken`'s proof failing — kept as a group they are in."""
        key = f"{changed}>{broken}"
        breaks = self.groups.setdefault("_breaks", {})
        breaks[key] = int(breaks.get(key, 0)) + 1
        self._save()

    def breaks(self, path: str) -> list:
        """The files whose proofs failed after this file changed, most often first."""
        found = [(n, key.split(">", 1)[1]) for key, n in self.groups.get("_breaks", {}).items()
                 if key.split(">", 1)[0] == path]
        return [name for _n, name in sorted(found, key=lambda pair: (-pair[0], pair[1]))]

    def rate(self, shape: str) -> float:
        """How surely this shape gets blamed: (blamed + 1) / (judged + 2)."""
        judged, blamed = self.blame.get(shape, [0, 0])
        return (blamed + 1) / (judged + 2)

    def mean_rate(self) -> float:
        """Intention: the rate over every shape, so a shape's reading can be said against it."""
        judged = sum(cell[0] for cell in self.blame.values())
        blamed = sum(cell[1] for cell in self.blame.values())
        return (blamed + 1) / (judged + 2)

    def changes_with(self, subject: str) -> list:
        """The parts that have changed together with this one, most often first."""
        out = []
        for key, count in self.groups.items():
            if key.startswith("_"):
                continue
            one, other = key.split("|", 1)
            if subject in (one, other):
                out.append((int(count), other if one == subject else one))
        return [name for _count, name in sorted(out, key=lambda pair: (-pair[0], pair[1]))]

    def state_into(self, store) -> int:
        """Every judged shape's record into the KG; restatements are not new facts. Returns how many shapes."""
        for shape, (judged, blamed) in self.blame.items():
            store.assert_fact(f"shape:{shape}", "has", attr="judged", value=int(judged))
            store.assert_fact(f"shape:{shape}", "has", attr="blamed", value=int(blamed))
        return len(self.blame)
