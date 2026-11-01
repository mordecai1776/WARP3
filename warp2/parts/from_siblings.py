# WARP2/warp2/parts/from_siblings.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/parts/from_siblings.py
#  Used by   : warp2/parts/builder.py (PartsBuilder._part — tried after code's
#              own simple bodies and before any model is asked).
#  Uses      : warp2/parts/patterns.py (Patterns.by_sig — every definition
#              called the same way, with its shape), warp2/parts/blame.py
#              (exact — reading one definition back out of its file); stdlib
#              ast, textwrap, pathlib.
#  Description:
#    A new part written by code from the COMMON SET: when the tree already has
#    the same part — same name, same parameters — written the same way in more
#    than one place, the new one is written that way too, with its own
#    signature and intention note kept. Only when there is no such common
#    part, or it fails the part's own check, is a model asked.
#  User intention (Andrew, 2026-09-23): "automate the smallest"; "Every
#    command, action ect, is a extension of a base made of smaller parts
#    combined usually from a common set or series ... that distribution makes
#    a pattern that we can take advantage of"; "take as much load off of
#    everything as possible". Measured that day: 65% of the tree's 46,851
#    parts share a shape with another part; `Game.done` is written the same
#    way in many of the games.
# ============================================================================
from __future__ import annotations

import ast
import textwrap
from pathlib import Path

# Intention: A COMMON PART IS ONE THE TREE HAS WRITTEN THE SAME WAY MORE THAN
# ONCE. One example is a single choice somebody made; two is the start of a
# pattern — the smallest count that is a pattern at all.
COMMON = 2


class FromSiblings:
    """Writes a part from the tree's common way of writing it, or says it cannot."""

    def __init__(self, root, patterns) -> None:
        """Intention: keep the tree root and the parts index the common way of writing a part is read from."""
        self.root = Path(root)
        self.patterns = patterns

    def common(self, sig: str) -> tuple:
        """(file, place) of one member of the most common way this part is written, or ("", "")."""
        found = self.patterns.by_sig(sig) if self.patterns is not None else []
        counts: dict = {}
        for path, place, shape in found:
            counts.setdefault(shape, []).append((path, place))
        ranked = sorted(counts.items(), key=lambda kv: (-len(kv[1]), kv[0]))
        if not ranked or len(ranked[0][1]) < COMMON:
            return "", ""
        return ranked[0][1][0]

    def body_of(self, path: str, place: str) -> list:
        """Intention: the statements of that definition, without its own docstring, at no indent."""
        try:
            source = (self.root / path).read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(source)
        except (OSError, SyntaxError, ValueError):
            return []
        lines = source.splitlines()
        node = _find(tree.body, place.split("."))
        if node is None:
            return []
        body = node.body
        if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
                and isinstance(body[0].value.value, str):
            body = body[1:]
        if not body:
            return []
        start = min([body[0].lineno] + [d.lineno for d in getattr(body[0], "decorator_list", [])])
        return textwrap.dedent("\n".join(lines[start - 1:body[-1].end_lineno])).splitlines()

    def __call__(self, name: str, stub: str, parameters: list) -> tuple:
        """(the complete part, "file::place" it was written from), or ("", "") to hand it to a model."""
        sig = f"{name.split('.')[-1]}({','.join(parameters)})"
        path, place = self.common(sig)
        if not path:
            return "", ""
        body = self.body_of(path, place)
        head = [line for line in stub.rstrip().splitlines() if line.strip() not in ("...", "pass")]
        if not body or not head:
            return "", ""
        indent = " " * (len(head[0]) - len(head[0].lstrip()) + 4)
        return "\n".join(head + [indent + line if line.strip() else "" for line in body]) + "\n", f"{path}::{place}"


def _find(body, names: list):
    """Intention: one definition by its place — `Game.done` is `done` inside `Game`."""
    for node in body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == names[0]:
            return node if len(names) == 1 else _find(node.body, names[1:])
    return None
