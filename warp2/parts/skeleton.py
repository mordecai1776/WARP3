# WARP3/warp2/parts/skeleton.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/parts/skeleton.py
#  Used by   : warp2/parts/builder.py.
#  Uses      : warp2/work/patch.py (the spans of functions and methods, and
#              splicing one in), stdlib ast.
#  Description:
#    A file's outline: every class and function with its signature and a
#    body of `...`. It says which parts are still empty, shows one part as
#    it stands, and takes a finished part in its place.
#  User intention (Andrew, 2026-09-18):
#    "do every part of a task with smaller or simpler parts." The outline is
#    what makes a file into parts.
# ============================================================================
from __future__ import annotations

import ast

from warp2.work import patch


def _is_stub(node) -> bool:
    """Intention: a body that is only a docstring, `...` or `pass` is still empty."""
    body = [s for s in node.body
            if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)
                    and isinstance(s.value.value, str))]
    if not body:
        return True
    return all(isinstance(s, ast.Pass) or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)
                                            and s.value.value is Ellipsis) for s in body)


class Skeleton:
    """The outline of one file, filled in one part at a time.

    Intention: immutable in use — `fill` answers a new Skeleton — so a part
    that fails to splice leaves the outline exactly as it was.
    """

    def __init__(self, source: str) -> None:
        """Intention: the text of the file as it stands."""
        self.source = str(source or "")

    def parses(self) -> bool:
        """Intention: an outline that is not Python cannot be filled."""
        try:
            ast.parse(self.source)
        except (SyntaxError, ValueError):
            return False
        return True

    def stubs(self) -> list:
        """The parts still empty, in file order: `name` or `Class.name`.

        Intention: the same names `patch` splices by, so a stub named here is
        always one `fill` can replace.
        """
        spans = patch._spans(self.source)
        found = [(start, name) for name, (start, _end, node) in spans.items() if _is_stub(node)]
        return [name for _start, name in sorted(found)]

    def part(self, name: str) -> str:
        """Intention: one part as it stands now — its signature and docstring."""
        return patch.extract_function(self.source, name) or ""

    def parameters(self, name: str) -> list:
        """Intention: the parameter names of one part, for a part code can write itself."""
        found = patch._spans(self.source).get(name)
        if not found:
            return []
        args = found[2].args
        return [a.arg for a in args.posonlyargs + args.args + args.kwonlyargs]

    def fill(self, name: str, code: str) -> "Skeleton":
        """Intention: the outline with one part replaced; raises if it will not splice."""
        return Skeleton(patch.splice_function(self.source, name, code))
