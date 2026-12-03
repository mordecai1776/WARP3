# WARP3/warp2/parts/atoms.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/parts/atoms.py
#  Used by   : warp2/parts/patterns.py (the shapes the whole tree is made of),
#              warp2/parts/web.py (what one part connects to),
#              warp2/work/side/break_down.py (the side step that keeps the
#              tree broken down).
#  Uses      : stdlib ast, hashlib.
#  Description:
#    A file broken into its smallest separable parts: every definition, and
#    inside every definition every statement, down to the single statement.
#    Each part carries where it is, how big it is, what names it uses and
#    defines, and its SHAPE — its structure with every name replaced by the
#    place it first appears, so two parts that do the same thing with
#    different names have the same shape.
#  User intention (Andrew, 2026-09-23):
#    "we need to break down things into as small of parts as we can in order
#    to automate the smallest and divide the work and data to that form ...
#    Every command, action ect, is a extension of a base made of smaller parts
#    combined usually from a common set or series. In reality that
#    distribution makes a pattern that we can take advantage of and to do that
#    to the most we have to start with the smallest parts of everything."
#    Earlier the same day: things can be "just called by where they are in the
#    structure of what it works with". His KG intention since 2026-07-15:
#    "Break down code into its smallest independently meaningful parts."
# ============================================================================
from __future__ import annotations

import ast
import hashlib

_DEFS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


class Atom:
    """One part: its place, its size, its names, and its shape."""

    __slots__ = ("path", "place", "kind", "size", "lines", "uses", "defines", "shape", "depth", "sig")

    def __init__(self, path, place, node, text, depth) -> None:
        """Intention: work out one part's kind, size, names used and defined, shape and call signature."""
        self.path, self.place, self.depth = str(path), str(place), int(depth)
        self.kind = type(node).__name__
        self.size, self.lines = len(text), text.count("\n") + 1
        self.uses = sorted({n.id for n in ast.walk(node) if isinstance(n, ast.Name)
                            and isinstance(n.ctx, ast.Load)})
        self.defines = sorted({n.id for n in ast.walk(node) if isinstance(n, ast.Name)
                               and isinstance(n.ctx, ast.Store)} |
                              ({node.name} if isinstance(node, _DEFS) else set()))
        self.shape = shape_of(node)
        # Intention: HOW A DEFINITION IS CALLED — its name and its parameters,
        # `done(self)` — the one thing a new part is known by before it is written.
        self.sig = ""
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = node.args
            self.sig = f"{node.name}({','.join(a.arg for a in args.posonlyargs + args.args + args.kwonlyargs)})"

    def says(self) -> dict:
        """Intention: plain data, for the index and the KG."""
        return {name: getattr(self, name) for name in self.__slots__}


def _by_place(node) -> None:
    """Intention: every name becomes the place it first appeared — n0, n1 — and every value its kind, in place.

    Walked in one fixed order, so the same structure always numbers its names
    the same way; the shape is the structure alone.
    """
    seen: dict = {}

    def place(name: str) -> str:
        """Intention: give a name the number of the place it first appeared (n0, n1, ...), the same each time."""
        return seen.setdefault(name, f"n{len(seen)}")

    for inner in ast.walk(node):
        if isinstance(inner, ast.Name):
            inner.id = place(inner.id)
        elif isinstance(inner, ast.arg):
            inner.arg, inner.annotation = place(inner.arg), None
        elif isinstance(inner, ast.Attribute):
            inner.attr = place(inner.attr)
        elif isinstance(inner, ast.Constant):
            # Intention: a value is its kind; 3 and 7 are the same shape.
            inner.value = type(inner.value).__name__
        elif isinstance(inner, _DEFS):
            inner.name = place(inner.name)
            inner.decorator_list = []
            if hasattr(inner, "returns"):
                inner.returns = None
            body = inner.body
            if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
                    and isinstance(body[0].value.value, str):
                inner.body = body[1:] or [ast.Pass()]


def shape_of(node) -> str:
    """The part's structure, names by place and values by kind, as a short hash."""
    import copy
    plain = copy.deepcopy(node)
    _by_place(plain)
    return hashlib.sha256(ast.dump(plain, annotate_fields=False).encode("utf-8")).hexdigest()[:16]


def atoms(source: str, path: str = "") -> list:
    """Every part of the file, largest first in each place, down to single statements; [] when it does not parse.

    Intention: A PLACE IS WHERE A PART IS. `Holder.hold` is the method, and
    `Holder.hold/2` the third statement in it — so a part can be named, found
    and asked for by its place alone.
    """
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return []
    lines = source.splitlines(keepends=True)
    out: list = []

    def text_of(node) -> str:
        """Intention: a part's source text, starting at its first decorator."""
        start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
        return "".join(lines[start - 1:(node.end_lineno or node.lineno)])

    def walk(body, prefix: str, depth: int) -> None:
        """Intention: add an Atom for every statement at every depth, named by its place, including
        else, finally and except.
        """
        for index, node in enumerate(body):
            if not hasattr(node, "lineno"):
                continue
            place = (f"{prefix}.{node.name}" if prefix else node.name) if isinstance(node, _DEFS) \
                else f"{prefix}/{index}" if prefix else f"/{index}"
            out.append(Atom(path, place, node, text_of(node), depth))
            for field in ("body", "orelse", "finalbody"):
                inner = getattr(node, field, None)
                if isinstance(inner, list) and inner:
                    walk(inner, place if field == "body" else f"{place}:{field}", depth + 1)
            for handler in getattr(node, "handlers", []) or []:
                walk(handler.body, f"{place}:except", depth + 1)

    walk(tree.body, "", 0)
    return out
