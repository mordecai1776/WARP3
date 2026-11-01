# WARP2/warp2/parts/part_check.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/parts/part_check.py
#  Used by   : warp2/parts/builder.py (every written part, before it is kept).
#  Uses      : warp2/gate/checks.py (the gate's own clauses), stdlib ast,
#              textwrap.
#  Description:
#    One part checked on its own by the gate's own clauses: it parses, it is
#    the part that was asked for, it has a real body, and it leaves nothing
#    unfinished. A part that fails is asked for again at once, alone —
#    rather than the whole file failing later for one function.
#  User intention (Andrew, 2026-09-18):
#    "do every part of a task with smaller or simpler parts."
# ============================================================================
from __future__ import annotations

import ast
import textwrap

from warp2.gate import checks as c

# Intention: the clauses that can judge one function alone. The rest (imports,
# intention, copies) need the whole file, and the whole file still goes
# through the whole gate after the parts are joined.
CLAUSES = (c.PARSES, c.NO_EMPTY, c.NO_PLACEHOLDERS, c.NO_TODO, c.NO_UNIMPLEMENTED)


class PartCheck:
    """Whether one written part is the part asked for, and finished."""

    def taken(self, name: str, answer: str) -> str:
        """The part named `name` out of what a model returned, or "".

        Intention: a model may return the part alone, inside its class, or in
        a whole file. Only the one definition asked for is taken; nothing else
        it wrote is kept.
        """
        short = name.split(".")[-1]
        text = textwrap.dedent(str(answer or ""))
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError):
            return ""
        lines = text.splitlines()
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == short:
                start = min([node.lineno] + [d.lineno for d in node.decorator_list])
                return textwrap.dedent("\n".join(lines[start - 1:node.end_lineno])) + "\n"
        return ""

    def issue(self, part: str) -> str:
        """Intention: the first complaint the gate's own clauses have, or ""."""
        if not part.strip():
            return "the answer did not contain the part asked for"
        for clause in CLAUSES:
            said = clause.check(part, {})
            if said:
                return said
        return ""
